// mixxer-audiotap: Mixxer's live audio source. Streams what this Mac is playing (a Core Audio process tap, macOS
// 14.2+), one app's audio, an input device, or an audio file to stdout for Mixxer's live mode.
//
//   mixxer-audiotap --list                          JSON on stdout: permissions, apps playing audio, input devices
//   mixxer-audiotap --system [--exclude-pid N]      everything the Mac plays (except process N: Mixxer itself)
//   mixxer-audiotap --app BUNDLE_ID_PREFIX          one app (every process whose bundle ID starts with the prefix)
//   mixxer-audiotap --device UID                    an input device (BlackHole, Loopback, an interface, a mic ...)
//   mixxer-audiotap --file PATH [--start S] [--loop] an audio file played in real time (no sound: for tests)
//
// stdout: float32 little-endian stereo frames, interleaved, at the source's rate (raw PCM, no header).
// stderr: one JSON object per line. {"event": "format", "rate": 48000, ...} once the audio flows; {"event":
//         "permission", ...}, {"event": "error", "message": ...}, {"event": "notice", ...} otherwise.
// Exit codes: 0 stopped, 2 bad arguments, 3 permission denied, 4 source not available, 5 Core Audio error.
// It stops when stdin closes (Mixxer quit or stopped streaming) or on SIGTERM; its tap and private aggregate
// device go with it. Nothing is recorded to disk.

#import <Foundation/Foundation.h>
#import <AudioToolbox/AudioToolbox.h>
#import <CoreAudio/AudioHardwareTapping.h>
#import <CoreAudio/CATapDescription.h>
#import <CoreAudio/CoreAudio.h>
#include <dlfcn.h>
#include <errno.h>
#include <mach/mach_time.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <unistd.h>

// ============================================================================================ status lines (stderr)
static void emit(NSDictionary *d) {
    @autoreleasepool {
        NSData *j = [NSJSONSerialization dataWithJSONObject:d options:0 error:nil];
        if (!j) return;
        fwrite(j.bytes, 1, j.length, stderr);
        fputc('\n', stderr);
        fflush(stderr);
    }
}

static void error_msg(NSString *msg, OSStatus st) {
    emit(@{@"event": @"error", @"message": msg, @"status": @(st)});
}

// ============================================================================================ the output ring
// The audio thread copies stereo frames into the ring (never blocks: frames that don't fit are dropped); a writer
// thread drains it into stdout with blocking writes (partial writes handled, so the stream never misaligns).
#define RING_FRAMES (1u << 19)
static float g_ring[RING_FRAMES * 2];
static _Atomic uint64_t g_w = 0, g_r = 0, g_dropped = 0, g_frames = 0, g_calls = 0;
static volatile sig_atomic_t g_stop = 0;

static void ring_push(const float *stereo, uint32_t n) {
    uint64_t w = atomic_load_explicit(&g_w, memory_order_relaxed);
    uint64_t r = atomic_load_explicit(&g_r, memory_order_acquire);
    uint64_t room = RING_FRAMES - (w - r);
    if (n > room) {
        atomic_fetch_add(&g_dropped, n - room);
        n = (uint32_t)room;
    }
    for (uint32_t i = 0; i < n; i++) {
        uint64_t k = (w + i) & (RING_FRAMES - 1);
        g_ring[2 * k] = stereo[2 * i];
        g_ring[2 * k + 1] = stereo[2 * i + 1];
    }
    atomic_store_explicit(&g_w, w + n, memory_order_release);
    atomic_fetch_add(&g_frames, n);
}

static void *writer_thread(void *arg) {
    (void)arg;
    static float buf[8192 * 2];
    while (!g_stop) {
        uint64_t r = atomic_load_explicit(&g_r, memory_order_relaxed);
        uint64_t w = atomic_load_explicit(&g_w, memory_order_acquire);
        if (w == r) {
            usleep(3000);
            continue;
        }
        uint64_t n = w - r;
        if (n > 8192) n = 8192;
        for (uint64_t i = 0; i < n; i++) {
            uint64_t k = (r + i) & (RING_FRAMES - 1);
            buf[2 * i] = g_ring[2 * k];
            buf[2 * i + 1] = g_ring[2 * k + 1];
        }
        atomic_store_explicit(&g_r, r + n, memory_order_release);
        const char *p = (const char *)buf;
        size_t left = (size_t)n * 2 * sizeof(float);
        while (left > 0) {
            ssize_t k = write(1, p, left);
            if (k < 0) {
                if (errno == EINTR) continue;
                g_stop = 1;   // Mixxer went away
                break;
            }
            p += k;
            left -= (size_t)k;
        }
    }
    return NULL;
}

static void *stdin_thread(void *arg) {
    (void)arg;
    char b[256];
    for (;;) {
        ssize_t k = read(0, b, sizeof b);
        if (k == 0 || (k < 0 && errno != EINTR)) break;
    }
    g_stop = 1;
    return NULL;
}

static void on_signal(int sig) {
    (void)sig;
    g_stop = 1;
}

// ============================================================================================ privacy (TCC)
// The public API has no way to ask whether system-audio recording is allowed; the TCC framework's preflight answers
// without prompting (0 allowed, 1 denied, else not decided yet) and its request shows macOS's own prompt, for the app
// that started this helper (Mixxer). If the framework isn't there, Core Audio asks by itself when recording starts.
typedef int (*TCCPreflightFn)(CFStringRef, CFDictionaryRef);
typedef void (*TCCRequestFn)(CFStringRef, CFDictionaryRef, void (^)(Boolean));

static void *tcc(void) {
    static void *h = NULL;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        h = dlopen("/System/Library/PrivateFrameworks/TCC.framework/Versions/A/TCC", RTLD_NOW);
    });
    return h;
}

static int tcc_preflight(CFStringRef service) {
    void *h = tcc();
    TCCPreflightFn f = h ? (TCCPreflightFn)dlsym(h, "TCCAccessPreflight") : NULL;
    return f ? f(service, NULL) : -1;
}

static NSString *tcc_state(int v) {
    return v == 0 ? @"allowed" : v == 1 ? @"denied" : v < 0 ? @"unknown" : @"not decided";
}

// -> 1 allowed, 0 denied, -1 no answer / not available
static int tcc_request(CFStringRef service, double timeout_s) {
    void *h = tcc();
    TCCRequestFn f = h ? (TCCRequestFn)dlsym(h, "TCCAccessRequest") : NULL;
    if (!f) return -1;
    __block int result = -1;
    dispatch_semaphore_t sem = dispatch_semaphore_create(0);
    f(service, NULL, ^(Boolean granted) {
        result = granted ? 1 : 0;
        dispatch_semaphore_signal(sem);
    });
    if (dispatch_semaphore_wait(sem, dispatch_time(DISPATCH_TIME_NOW, (int64_t)(timeout_s * NSEC_PER_SEC))) != 0)
        return -1;
    return result;
}

// -> YES when recording may go ahead (exits with code 3 when the answer is no)
static BOOL ensure_permission(CFStringRef service, NSString *what) {
    int pf = tcc_preflight(service);
    emit(@{@"event": @"permission", @"what": what, @"state": tcc_state(pf)});
    if (pf == 0 || pf < 0) return YES;
    if (pf == 1) {
        emit(@{@"event": @"error", @"code": @"denied", @"what": what,
               @"message": [NSString stringWithFormat:@"Mixxer isn't allowed to record %@", what]});
        exit(3);
    }
    emit(@{@"event": @"permission", @"what": what, @"state": @"asking"});
    int r = tcc_request(service, 180.0);
    if (r == 0) {
        emit(@{@"event": @"error", @"code": @"denied", @"what": what,
               @"message": [NSString stringWithFormat:@"Mixxer isn't allowed to record %@", what]});
        exit(3);
    }
    emit(@{@"event": @"permission", @"what": what, @"state": r == 1 ? @"allowed" : @"unknown"});
    return YES;
}

// ============================================================================================ Core Audio helpers
static OSStatus prop_size(AudioObjectID obj, AudioObjectPropertySelector sel, AudioObjectPropertyScope scope,
                          UInt32 *size) {
    AudioObjectPropertyAddress a = {sel, scope, kAudioObjectPropertyElementMain};
    return AudioObjectGetPropertyDataSize(obj, &a, 0, NULL, size);
}

static OSStatus prop_get(AudioObjectID obj, AudioObjectPropertySelector sel, AudioObjectPropertyScope scope,
                         UInt32 qsize, const void *qual, UInt32 *size, void *data) {
    AudioObjectPropertyAddress a = {sel, scope, kAudioObjectPropertyElementMain};
    return AudioObjectGetPropertyData(obj, &a, qsize, qual, size, data);
}

static NSString *cfstring_prop(AudioObjectID obj, AudioObjectPropertySelector sel) {
    CFStringRef s = NULL;
    UInt32 sz = sizeof(s);
    if (prop_get(obj, sel, kAudioObjectPropertyScopeGlobal, 0, NULL, &sz, &s) != noErr || s == NULL) return nil;
    return (__bridge_transfer NSString *)s;
}

static UInt32 channel_count(AudioObjectID dev, AudioObjectPropertyScope scope) {
    UInt32 sz = 0;
    if (prop_size(dev, kAudioDevicePropertyStreamConfiguration, scope, &sz) != noErr || sz == 0) return 0;
    AudioBufferList *bl = (AudioBufferList *)malloc(sz);
    UInt32 n = 0;
    if (prop_get(dev, kAudioDevicePropertyStreamConfiguration, scope, 0, NULL, &sz, bl) == noErr)
        for (UInt32 i = 0; i < bl->mNumberBuffers; i++) n += bl->mBuffers[i].mNumberChannels;
    free(bl);
    return n;
}

static Float64 nominal_rate(AudioObjectID dev) {
    Float64 r = 0;
    UInt32 sz = sizeof(r);
    prop_get(dev, kAudioDevicePropertyNominalSampleRate, kAudioObjectPropertyScopeGlobal, 0, NULL, &sz, &r);
    return r;
}

static NSArray<NSNumber *> *all_devices(void) {
    UInt32 sz = 0;
    if (prop_size(kAudioObjectSystemObject, kAudioHardwarePropertyDevices, kAudioObjectPropertyScopeGlobal, &sz))
        return @[];
    UInt32 n = sz / sizeof(AudioObjectID);
    AudioObjectID *ids = (AudioObjectID *)calloc(n ? n : 1, sizeof(AudioObjectID));
    NSMutableArray *out = [NSMutableArray array];
    if (prop_get(kAudioObjectSystemObject, kAudioHardwarePropertyDevices, kAudioObjectPropertyScopeGlobal, 0, NULL,
                 &sz, ids) == noErr)
        for (UInt32 i = 0; i < sz / sizeof(AudioObjectID); i++) [out addObject:@(ids[i])];
    free(ids);
    return out;
}

static AudioObjectID default_output(void) {
    AudioObjectID d = kAudioObjectUnknown;
    UInt32 sz = sizeof(d);
    if (prop_get(kAudioObjectSystemObject, kAudioHardwarePropertyDefaultSystemOutputDevice,
                 kAudioObjectPropertyScopeGlobal, 0, NULL, &sz, &d) != noErr || d == kAudioObjectUnknown) {
        sz = sizeof(d);
        prop_get(kAudioObjectSystemObject, kAudioHardwarePropertyDefaultOutputDevice, kAudioObjectPropertyScopeGlobal,
                 0, NULL, &sz, &d);
    }
    return d;
}

static AudioObjectID process_object(pid_t pid) {
    AudioObjectID obj = kAudioObjectUnknown;
    UInt32 sz = sizeof(obj);
    if (prop_get(kAudioObjectSystemObject, kAudioHardwarePropertyTranslatePIDToProcessObject,
                 kAudioObjectPropertyScopeGlobal, sizeof(pid), &pid, &sz, &obj) != noErr)
        return kAudioObjectUnknown;
    return obj;
}

// processes known to Core Audio: [(object, pid, bundle id, playing)]
static NSArray<NSDictionary *> *audio_processes(void) {
    UInt32 sz = 0;
    NSMutableArray *out = [NSMutableArray array];
    if (prop_size(kAudioObjectSystemObject, kAudioHardwarePropertyProcessObjectList, kAudioObjectPropertyScopeGlobal,
                  &sz) != noErr || sz == 0)
        return out;
    AudioObjectID *ids = (AudioObjectID *)malloc(sz);
    if (prop_get(kAudioObjectSystemObject, kAudioHardwarePropertyProcessObjectList, kAudioObjectPropertyScopeGlobal,
                 0, NULL, &sz, ids) == noErr) {
        for (UInt32 i = 0; i < sz / sizeof(AudioObjectID); i++) {
            pid_t pid = 0;
            UInt32 s2 = sizeof(pid);
            prop_get(ids[i], kAudioProcessPropertyPID, kAudioObjectPropertyScopeGlobal, 0, NULL, &s2, &pid);
            UInt32 running = 0;
            s2 = sizeof(running);
            prop_get(ids[i], kAudioProcessPropertyIsRunningOutput, kAudioObjectPropertyScopeGlobal, 0, NULL, &s2,
                     &running);
            NSString *bid = cfstring_prop(ids[i], kAudioProcessPropertyBundleID) ?: @"";
            [out addObject:@{@"object": @(ids[i]), @"pid": @(pid), @"bundle": bid, @"playing": @(running != 0)}];
        }
    }
    free(ids);
    return out;
}

// ============================================================================================ the audio callback
// Picks two channels (left, right) out of whatever buffer layout arrives (interleaved or not, several streams) and
// pushes them as interleaved stereo.
static UInt32 g_first_channel = 0;      // channels before ours (an aggregate's sub-device inputs)

static const float *chan_ptr(const AudioBufferList *bl, UInt32 ch, UInt32 *stride, UInt32 *frames) {
    UInt32 base = 0;
    for (UInt32 b = 0; b < bl->mNumberBuffers; b++) {
        UInt32 nc = bl->mBuffers[b].mNumberChannels;
        if (nc == 0) continue;
        if (ch < base + nc) {
            *stride = nc;
            *frames = bl->mBuffers[b].mDataByteSize / (UInt32)(sizeof(float) * nc);
            return (const float *)bl->mBuffers[b].mData + (ch - base);
        }
        base += nc;
    }
    return NULL;
}

static UInt32 total_channels(const AudioBufferList *bl) {
    UInt32 n = 0;
    for (UInt32 b = 0; b < bl->mNumberBuffers; b++) n += bl->mBuffers[b].mNumberChannels;
    return n;
}

static void push_buffers(const AudioBufferList *bl) {
    if (bl == NULL || bl->mNumberBuffers == 0) return;
    UInt32 total = total_channels(bl);
    if (total == 0) return;
    UInt32 c0 = g_first_channel < total ? g_first_channel : 0;
    UInt32 c1 = (c0 + 1 < total) ? c0 + 1 : c0;
    UInt32 sl = 1, sr = 1, nl = 0, nr = 0;
    const float *L = chan_ptr(bl, c0, &sl, &nl);
    const float *R = chan_ptr(bl, c1, &sr, &nr);
    if (L == NULL || R == NULL) return;
    UInt32 n = nl < nr ? nl : nr;
    float tmp[2048 * 2];
    for (UInt32 off = 0; off < n; off += 2048) {
        UInt32 m = n - off < 2048 ? n - off : 2048;
        for (UInt32 i = 0; i < m; i++) {
            tmp[2 * i] = L[(off + i) * sl];
            tmp[2 * i + 1] = R[(off + i) * sr];
        }
        ring_push(tmp, m);
    }
}

static AudioObjectID g_tap = kAudioObjectUnknown, g_agg = kAudioObjectUnknown, g_dev = kAudioObjectUnknown;
static AudioDeviceIOProcID g_proc = NULL;

static OSStatus start_io(AudioObjectID dev) {
    dispatch_queue_t q = dispatch_queue_create("mixxer.audiotap.io",
                                               dispatch_queue_attr_make_with_qos_class(DISPATCH_QUEUE_SERIAL,
                                                                                       QOS_CLASS_USER_INTERACTIVE, 0));
    OSStatus st = AudioDeviceCreateIOProcIDWithBlock(&g_proc, dev, q,
        ^(const AudioTimeStamp *now, const AudioBufferList *in, const AudioTimeStamp *inTime, AudioBufferList *out,
          const AudioTimeStamp *outTime) {
            (void)now; (void)inTime; (void)out; (void)outTime;
            atomic_fetch_add(&g_calls, 1);
            push_buffers(in);
        });
    if (st != noErr) return st;
    st = AudioDeviceStart(dev, g_proc);
    if (st == noErr) g_dev = dev;
    return st;
}

static BOOL float32_format(const AudioStreamBasicDescription *f) {
    return f->mFormatID == kAudioFormatLinearPCM && (f->mFormatFlags & kAudioFormatFlagIsFloat) &&
           f->mBitsPerChannel == 32;
}

// ============================================================================================ sources
// A tap of `procs` (included, or excluded when `exclusive`), read through a private aggregate device.
static int start_tap(NSArray<NSNumber *> *procs, BOOL exclusive, NSString *label) {
    if (@available(macOS 14.2, *)) {
    } else {
        emit(@{@"event": @"error", @"code": @"os",
               @"message": @"Streaming what this Mac plays needs macOS 14.2 or later"});
        return 4;
    }
    ensure_permission(CFSTR("kTCCServiceAudioCapture"), @"system audio");
    CATapDescription *desc = exclusive ? [[CATapDescription alloc] initStereoGlobalTapButExcludeProcesses:procs]
                                       : [[CATapDescription alloc] initStereoMixdownOfProcesses:procs];
    desc.name = @"Mixxer live";
    desc.UUID = [NSUUID UUID];
    desc.privateTap = YES;
    desc.muteBehavior = CATapUnmuted;
    OSStatus st = AudioHardwareCreateProcessTap(desc, &g_tap);
    if (st != noErr || g_tap == kAudioObjectUnknown) {
        error_msg(@"Couldn't create the audio tap", st);
        return 5;
    }
    AudioStreamBasicDescription fmt = {0};
    UInt32 sz = sizeof(fmt);
    st = prop_get(g_tap, kAudioTapPropertyFormat, kAudioObjectPropertyScopeGlobal, 0, NULL, &sz, &fmt);
    if (st != noErr) {
        error_msg(@"Couldn't read the tap's format", st);
        return 5;
    }
    if (!float32_format(&fmt)) {
        error_msg([NSString stringWithFormat:@"Unexpected tap format (flags %u, %u bits)",
                   (unsigned)fmt.mFormatFlags, (unsigned)fmt.mBitsPerChannel], -1);
        return 5;
    }
    NSString *tapUID = desc.UUID.UUIDString;
    // 1st try: an aggregate device made of the tap alone; 2nd: clocked by the output device (its own inputs, if it
    // has any, come first in the buffers: skipped)
    AudioObjectID out = default_output();
    NSString *outUID = out != kAudioObjectUnknown ? cfstring_prop(out, kAudioDevicePropertyDeviceUID) : nil;
    for (int attempt = 0; attempt < 2; attempt++) {
        if (attempt == 1 && outUID == nil) break;
        NSMutableDictionary *agg = [@{
            @kAudioAggregateDeviceNameKey: @"Mixxer live",
            @kAudioAggregateDeviceUIDKey: [[NSUUID UUID] UUIDString],
            @kAudioAggregateDeviceIsPrivateKey: @YES,
            @kAudioAggregateDeviceIsStackedKey: @NO,
            @kAudioAggregateDeviceTapAutoStartKey: @YES,
            @kAudioAggregateDeviceTapListKey: @[@{@kAudioSubTapUIDKey: tapUID, @kAudioSubTapDriftCompensationKey: @YES}],
        } mutableCopy];
        g_first_channel = 0;
        if (attempt == 1) {
            agg[@kAudioAggregateDeviceMainSubDeviceKey] = outUID;
            agg[@kAudioAggregateDeviceSubDeviceListKey] = @[@{@kAudioSubDeviceUIDKey: outUID}];
            g_first_channel = channel_count(out, kAudioObjectPropertyScopeInput);
        } else {
            agg[@kAudioAggregateDeviceSubDeviceListKey] = @[];
        }
        st = AudioHardwareCreateAggregateDevice((__bridge CFDictionaryRef)agg, &g_agg);
        if (st != noErr) {
            g_agg = kAudioObjectUnknown;
            continue;
        }
        uint64_t calls0 = atomic_load(&g_calls);
        st = start_io(g_agg);
        if (st == noErr) {
            // the first IO cycle within 1.5 s (silence counts): an aggregate that never runs falls back to the next
            for (int i = 0; i < 30 && atomic_load(&g_calls) == calls0; i++) usleep(50000);
            if (atomic_load(&g_calls) != calls0) {
                emit(@{@"event": @"format", @"rate": @(fmt.mSampleRate), @"channels": @2, @"source": label,
                       @"clock": attempt == 0 ? @"tap" : (cfstring_prop(out, kAudioObjectPropertyName) ?: @"output")});
                return 0;
            }
            AudioDeviceStop(g_agg, g_proc);
            g_dev = kAudioObjectUnknown;
            st = kAudioHardwareNotRunningError;
        }
        if (g_proc) {
            AudioDeviceDestroyIOProcID(g_agg, g_proc);
            g_proc = NULL;
        }
        AudioHardwareDestroyAggregateDevice(g_agg);
        g_agg = kAudioObjectUnknown;
    }
    error_msg(@"Couldn't start reading the audio tap", st);
    return 5;
}

static int start_system(pid_t exclude_pid) {
    NSMutableArray *ex = [NSMutableArray array];
    if (exclude_pid > 0) {
        AudioObjectID p = process_object(exclude_pid);
        if (p != kAudioObjectUnknown) [ex addObject:@(p)];
    }
    AudioObjectID me = process_object(getpid());
    if (me != kAudioObjectUnknown) [ex addObject:@(me)];
    return start_tap(ex, YES, @"system");
}

static int start_app(NSString *prefix) {
    NSMutableArray *inc = [NSMutableArray array];
    for (NSDictionary *p in audio_processes())
        if ([p[@"bundle"] length] && [p[@"bundle"] hasPrefix:prefix]) [inc addObject:p[@"object"]];
    if (inc.count == 0) {
        emit(@{@"event": @"error", @"code": @"no-app",
               @"message": [NSString stringWithFormat:@"%@ isn't playing anything (or isn't open)", prefix]});
        return 4;
    }
    return start_tap(inc, NO, prefix);
}

static int start_device(NSString *uid) {
    AudioObjectID dev = kAudioObjectUnknown;
    for (NSNumber *d in all_devices()) {
        NSString *u = cfstring_prop(d.unsignedIntValue, kAudioDevicePropertyDeviceUID);
        if ([u isEqualToString:uid]) dev = d.unsignedIntValue;
    }
    if (dev == kAudioObjectUnknown || channel_count(dev, kAudioObjectPropertyScopeInput) == 0) {
        emit(@{@"event": @"error", @"code": @"no-device", @"message": @"That input device isn't connected"});
        return 4;
    }
    ensure_permission(CFSTR("kTCCServiceMicrophone"), @"audio input");
    g_first_channel = 0;
    OSStatus st = start_io(dev);
    if (st != noErr) {
        error_msg(@"Couldn't start the input device", st);
        return 5;
    }
    emit(@{@"event": @"format", @"rate": @(nominal_rate(dev)), @"channels": @2,
           @"source": cfstring_prop(dev, kAudioObjectPropertyName) ?: uid});
    return 0;
}

static int run_file(NSString *path, double start_s, BOOL loop) {
    ExtAudioFileRef f = NULL;
    OSStatus st = ExtAudioFileOpenURL((__bridge CFURLRef)[NSURL fileURLWithPath:path], &f);
    if (st != noErr) {
        error_msg([NSString stringWithFormat:@"Couldn't open %@", path.lastPathComponent], st);
        return 4;
    }
    AudioStreamBasicDescription ff = {0};
    UInt32 sz = sizeof(ff);
    ExtAudioFileGetProperty(f, kExtAudioFileProperty_FileDataFormat, &sz, &ff);
    double rate = ff.mSampleRate > 0 ? ff.mSampleRate : 48000.0;
    AudioStreamBasicDescription cf = {0};
    cf.mSampleRate = rate;
    cf.mFormatID = kAudioFormatLinearPCM;
    cf.mFormatFlags = kAudioFormatFlagIsFloat | kAudioFormatFlagIsPacked;
    cf.mChannelsPerFrame = 2;
    cf.mBitsPerChannel = 32;
    cf.mBytesPerFrame = 8;
    cf.mFramesPerPacket = 1;
    cf.mBytesPerPacket = 8;
    st = ExtAudioFileSetProperty(f, kExtAudioFileProperty_ClientDataFormat, sizeof(cf), &cf);
    if (st != noErr) {
        error_msg(@"Couldn't decode the file", st);
        return 5;
    }
    if (start_s > 0) ExtAudioFileSeek(f, (SInt64)(start_s * rate));
    emit(@{@"event": @"format", @"rate": @(rate), @"channels": @2, @"source": path.lastPathComponent});
    mach_timebase_info_data_t tb;
    mach_timebase_info(&tb);
    uint64_t t0 = mach_absolute_time();
    uint64_t sent = 0;
    float buf[1024 * 2];
    while (!g_stop) {
        AudioBufferList bl;
        bl.mNumberBuffers = 1;
        bl.mBuffers[0].mNumberChannels = 2;
        bl.mBuffers[0].mDataByteSize = sizeof(buf);
        bl.mBuffers[0].mData = buf;
        UInt32 n = 1024;
        st = ExtAudioFileRead(f, &n, &bl);
        if (st != noErr) {
            error_msg(@"Reading the file failed", st);
            break;
        }
        if (n == 0) {
            if (!loop) break;
            ExtAudioFileSeek(f, 0);
            continue;
        }
        ring_push(buf, n);
        sent += n;
        // real time: wait until this audio would have played
        double due = (double)sent / rate;
        double now = (double)(mach_absolute_time() - t0) * tb.numer / tb.denom / 1e9;
        if (due > now) usleep((useconds_t)((due - now) * 1e6));
    }
    ExtAudioFileDispose(f);
    // let the writer drain what is left
    for (int i = 0; i < 200 && atomic_load(&g_r) != atomic_load(&g_w); i++) usleep(5000);
    return 0;
}

// ============================================================================================ --list
static int list_json(void) {
    @autoreleasepool {
        NSMutableArray *inputs = [NSMutableArray array];
        AudioObjectID outdev = default_output();
        for (NSNumber *d in all_devices()) {
            AudioObjectID dev = d.unsignedIntValue;
            UInt32 ins = channel_count(dev, kAudioObjectPropertyScopeInput);
            if (ins == 0) continue;
            NSString *name = cfstring_prop(dev, kAudioObjectPropertyName) ?: @"?";
            NSString *uid = cfstring_prop(dev, kAudioDevicePropertyDeviceUID) ?: @"";
            if ([name hasPrefix:@"Mixxer live"] || uid.length == 0) continue;
            [inputs addObject:@{@"name": name, @"uid": uid, @"channels": @(ins), @"rate": @(nominal_rate(dev))}];
        }
        NSMutableDictionary *apps = [NSMutableDictionary dictionary];
        for (NSDictionary *p in audio_processes()) {
            NSString *b = p[@"bundle"];
            if (!b.length || [p[@"pid"] intValue] == getpid()) continue;
            // a helper process plays for its app: com.google.Chrome.helper -> com.google.Chrome
            NSString *app = b;
            for (NSString *suffix in @[@".helper", @".Helper", @".WebContent", @".audio"]) {
                NSRange r = [app rangeOfString:suffix];
                if (r.location != NSNotFound) app = [app substringToIndex:r.location];
            }
            NSMutableDictionary *e = apps[app];
            if (!e) apps[app] = e = [@{@"bundle": app, @"playing": @NO} mutableCopy];
            if ([p[@"playing"] boolValue]) e[@"playing"] = @YES;
        }
        NSString *outname = outdev != kAudioObjectUnknown ? cfstring_prop(outdev, kAudioObjectPropertyName) : nil;
        BOOL tap_api = NO;
        if (@available(macOS 14.2, *)) tap_api = YES;
        NSDictionary *res = @{
            @"tap_api": @(tap_api),
            @"os": [[NSProcessInfo processInfo] operatingSystemVersionString],
            @"permission": @{@"system_audio": tcc_state(tcc_preflight(CFSTR("kTCCServiceAudioCapture"))),
                             @"audio_input": tcc_state(tcc_preflight(CFSTR("kTCCServiceMicrophone")))},
            @"output": outname ?: @"",
            @"inputs": inputs,
            @"apps": [apps allValues],
        };
        NSData *j = [NSJSONSerialization dataWithJSONObject:res options:NSJSONWritingPrettyPrinted error:nil];
        fwrite(j.bytes, 1, j.length, stdout);
        fputc('\n', stdout);
        fflush(stdout);
    }
    return 0;
}

// ============================================================================================ main
static void cleanup(void) {
    if (g_dev != kAudioObjectUnknown && g_proc) {
        AudioDeviceStop(g_dev, g_proc);
        AudioDeviceDestroyIOProcID(g_dev, g_proc);
        g_proc = NULL;
    }
    if (g_agg != kAudioObjectUnknown) {
        AudioHardwareDestroyAggregateDevice(g_agg);
        g_agg = kAudioObjectUnknown;
    }
    if (@available(macOS 14.2, *)) {
        if (g_tap != kAudioObjectUnknown) {
            AudioHardwareDestroyProcessTap(g_tap);
            g_tap = kAudioObjectUnknown;
        }
    }
}

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSString *mode = nil, *arg = nil;
        pid_t exclude = 0;
        double start_s = 0.0;
        BOOL loop = NO;
        for (int i = 1; i < argc; i++) {
            NSString *a = @(argv[i]);
            if ([a isEqualToString:@"--list"] || [a isEqualToString:@"--system"]) mode = a;
            else if (([a isEqualToString:@"--app"] || [a isEqualToString:@"--device"] || [a isEqualToString:@"--file"])
                     && i + 1 < argc) { mode = a; arg = @(argv[++i]); }
            else if ([a isEqualToString:@"--exclude-pid"] && i + 1 < argc) exclude = (pid_t)atoi(argv[++i]);
            else if ([a isEqualToString:@"--start"] && i + 1 < argc) start_s = atof(argv[++i]);
            else if ([a isEqualToString:@"--loop"]) loop = YES;
        }
        if (mode == nil) {
            fprintf(stderr, "usage: mixxer-audiotap --list | --system [--exclude-pid N] | --app BUNDLE_ID | "
                            "--device UID | --file PATH [--start S] [--loop]\n");
            return 2;
        }
        if ([mode isEqualToString:@"--list"]) return list_json();
        signal(SIGPIPE, SIG_IGN);
        signal(SIGTERM, on_signal);
        signal(SIGINT, on_signal);
        pthread_t wt, it;
        pthread_create(&wt, NULL, writer_thread, NULL);
        pthread_create(&it, NULL, stdin_thread, NULL);
        pthread_detach(it);
        int rc;
        if ([mode isEqualToString:@"--file"]) {
            rc = run_file(arg, start_s, loop);
        } else {
            rc = [mode isEqualToString:@"--system"] ? start_system(exclude)
               : [mode isEqualToString:@"--app"]    ? start_app(arg)
                                                    : start_device(arg);
            if (rc == 0) {
                uint64_t last = 0, quiet_since = mach_absolute_time();
                mach_timebase_info_data_t tb;
                mach_timebase_info(&tb);
                BOOL told = NO;
                while (!g_stop) {
                    usleep(100000);
                    uint64_t n = atomic_load(&g_frames);
                    if (n != last) {
                        last = n;
                        quiet_since = mach_absolute_time();
                        told = NO;
                    } else if (!told && (double)(mach_absolute_time() - quiet_since) * tb.numer / tb.denom > 3e9) {
                        // no buffers at all for 3 s (not silence: nothing arrives): the device went away
                        emit(@{@"event": @"notice", @"code": @"stalled", @"message": @"No audio is arriving"});
                        told = YES;
                    }
                }
            }
        }
        g_stop = 1;
        cleanup();
        pthread_join(wt, NULL);
        if (atomic_load(&g_dropped))
            emit(@{@"event": @"notice", @"code": @"dropped", @"frames": @(atomic_load(&g_dropped))});
        return rc;
    }
}
