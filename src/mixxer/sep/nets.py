"""Inference-only networks for the stem splitters Mixxer runs besides Demucs, on the Apple GPU (MPS):

  BSRoformer   band-split RoFormer (BS-RoFormer SW: bass, drums, other, vocals, guitar, piano)
  TFCTDFNet    MDX23C, a TFC-TDF U-Net (DrumSep: kick, snare, toms, hi-hat, ride, crash)

Adapted from lucidrains/BS-RoFormer (MIT), ZFTurbo/Music-Source-Separation-Training (MIT, the TFC-TDF v3 net from
kuielab) and nomadkaraoke/python-audio-separator (MIT): the same layers under the same names, so the published
checkpoints load as they are (strictly), without the training code, beartype or rotary-embedding-torch. The STFT and
its inverse run on the CPU (complex numbers); everything else runs on the GPU in float32.

demix() is the reference implementation's chunked overlap-add: chunks of the model's length, `overlap` of them over
every sample, a linear fade over a tenth of a chunk at their edges, reflect padding at the song's ends.
"""
import numpy as np
import torch
import torch.nn.functional as F
from torch import nn


# ====================================================================================== BS-RoFormer
DEFAULT_FREQS_PER_BANDS = ((2,) * 24 + (4,) * 12 + (12,) * 8 + (24,) * 8 + (48,) * 8 + (128, 129))


class RMSNorm(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.scale = dim ** 0.5
        self.gamma = nn.Parameter(torch.ones(dim))

    def forward(self, x):
        return F.normalize(x, dim=-1) * self.scale * self.gamma


class RotaryEmbedding(nn.Module):
    """rotary-embedding-torch's RotaryEmbedding(dim) as the RoFormers use it: positions 0..n-1, theta 10000, every
    pair of a head's features rotated (interleaved). Its 'freqs' is a parameter in the checkpoints."""

    def __init__(self, dim, theta=10000.0):
        super().__init__()
        freqs = 1.0 / (theta ** (torch.arange(0, dim, 2)[:dim // 2].float() / dim))
        self.freqs = nn.Parameter(freqs, requires_grad=False)
        self._angles = {}

    def _cos_sin(self, n, device):
        key = (n, str(device))
        cs = self._angles.get(key)
        if cs is None:
            pos = torch.arange(n, device=device, dtype=torch.float32)
            a = torch.outer(pos, self.freqs.to(device=device, dtype=torch.float32)).repeat_interleave(2, dim=-1)
            cs = (a.cos(), a.sin())
            self._angles[key] = cs
        return cs

    def rotate(self, t):
        """t: (..., n, d) -> rotated by position along n."""
        cos, sin = self._cos_sin(t.shape[-2], t.device)
        x = t.float()
        pairs = x.reshape(*x.shape[:-1], -1, 2)
        half = torch.stack((-pairs[..., 1], pairs[..., 0]), dim=-1).reshape(x.shape)
        return (x * cos + half * sin).to(t.dtype)


class FeedForward(nn.Module):
    def __init__(self, dim, mult=4):
        super().__init__()
        inner = int(dim * mult)
        self.net = nn.Sequential(RMSNorm(dim), nn.Linear(dim, inner), nn.GELU(), nn.Dropout(0.0),
                                 nn.Linear(inner, dim), nn.Dropout(0.0))

    def forward(self, x):
        return self.net(x)


class Attention(nn.Module):
    def __init__(self, dim, heads=8, dim_head=64, rotary_embed=None):
        super().__init__()
        self.heads = heads
        inner = heads * dim_head
        self.rotary_embed = rotary_embed
        self.norm = RMSNorm(dim)
        self.to_qkv = nn.Linear(dim, inner * 3, bias=False)
        self.to_gates = nn.Linear(dim, heads)
        self.to_out = nn.Sequential(nn.Linear(inner, dim, bias=False), nn.Dropout(0.0))

    def forward(self, x):
        x = self.norm(x)
        b, n, _ = x.shape
        qkv = self.to_qkv(x).reshape(b, n, 3, self.heads, -1).permute(2, 0, 3, 1, 4)    # qkv b h n d
        q, k, v = qkv[0], qkv[1], qkv[2]
        if self.rotary_embed is not None:
            q = self.rotary_embed.rotate(q)
            k = self.rotary_embed.rotate(k)
        out = F.scaled_dot_product_attention(q, k, v)
        gates = self.to_gates(x).permute(0, 2, 1).unsqueeze(-1).sigmoid()                 # b h n 1
        out = (out * gates).permute(0, 2, 1, 3).reshape(b, n, -1)                         # b n (h d)
        return self.to_out(out)


class Transformer(nn.Module):
    def __init__(self, dim, depth, dim_head=64, heads=8, ff_mult=4, rotary_embed=None):
        super().__init__()
        self.layers = nn.ModuleList([nn.ModuleList([Attention(dim, heads, dim_head, rotary_embed),
                                                    FeedForward(dim, ff_mult)]) for _ in range(depth)])
        self.norm = nn.Identity()

    def forward(self, x):
        for attn, ff in self.layers:
            x = attn(x) + x
            x = ff(x) + x
        return self.norm(x)


class BandSplit(nn.Module):
    def __init__(self, dim, dim_inputs):
        super().__init__()
        self.dim_inputs = tuple(dim_inputs)
        self.to_features = nn.ModuleList([nn.Sequential(RMSNorm(d), nn.Linear(d, dim)) for d in self.dim_inputs])

    def forward(self, x):
        return torch.stack([f(s) for s, f in zip(x.split(self.dim_inputs, dim=-1), self.to_features)], dim=-2)


def _mlp(dim_in, dim_out, dim_hidden, depth):
    dims = (dim_in,) + (dim_hidden,) * (depth - 1) + (dim_out,)
    net = []
    for i, (a, b) in enumerate(zip(dims[:-1], dims[1:])):
        net.append(nn.Linear(a, b))
        if i < len(dims) - 2:
            net.append(nn.Tanh())
    return nn.Sequential(*net)


class MaskEstimator(nn.Module):
    def __init__(self, dim, dim_inputs, depth, mlp_expansion_factor=4):
        super().__init__()
        hidden = dim * mlp_expansion_factor
        self.to_freqs = nn.ModuleList([nn.Sequential(_mlp(dim, d * 2, hidden, depth), nn.GLU(dim=-1))
                                       for d in dim_inputs])

    def forward(self, x):
        return torch.cat([m(band) for band, m in zip(x.unbind(dim=-2), self.to_freqs)], dim=-1)


class BSRoformer(nn.Module):
    """Band-split RoFormer, inference only. forward(audio (b, channels, t) on the model's device) -> (b, stems,
    channels, t) on the CPU."""

    def __init__(self, dim, depth, stereo=True, num_stems=1, time_transformer_depth=1, freq_transformer_depth=1,
                 freqs_per_bands=DEFAULT_FREQS_PER_BANDS, dim_head=64, heads=8, stft_n_fft=2048, stft_hop_length=512,
                 stft_win_length=2048, mask_estimator_depth=2, mlp_expansion_factor=4, **_unused):
        super().__init__()
        self.audio_channels = 2 if stereo else 1
        self.num_stems = int(num_stems)
        self.n_fft, self.hop, self.win = int(stft_n_fft), int(stft_hop_length), int(stft_win_length)
        t_rot, f_rot = RotaryEmbedding(dim_head), RotaryEmbedding(dim_head)
        self.layers = nn.ModuleList([
            nn.ModuleList([Transformer(dim, time_transformer_depth, dim_head, heads, rotary_embed=t_rot),
                           Transformer(dim, freq_transformer_depth, dim_head, heads, rotary_embed=f_rot)])
            for _ in range(depth)])
        self.final_norm = RMSNorm(dim)
        n_freqs = self.n_fft // 2 + 1
        if sum(freqs_per_bands) != n_freqs:
            raise ValueError('the bands cover %d frequencies, the STFT has %d' % (sum(freqs_per_bands), n_freqs))
        dims = tuple(2 * f * self.audio_channels for f in freqs_per_bands)
        self.band_split = BandSplit(dim, dims)
        self.mask_estimators = nn.ModuleList([MaskEstimator(dim, dims, mask_estimator_depth, mlp_expansion_factor)
                                              for _ in range(self.num_stems)])

    def forward(self, audio):
        dev = audio.device
        b, s, t = audio.shape
        window = torch.hann_window(self.win)
        spec = torch.stft(audio.reshape(b * s, t).float().cpu(), n_fft=self.n_fft, hop_length=self.hop,
                          win_length=self.win, window=window, normalized=False, return_complex=True)
        spec = torch.view_as_real(spec)                                                # (b s) f n c
        f, n = spec.shape[1], spec.shape[2]
        spec = spec.reshape(b, s, f, n, 2).permute(0, 2, 1, 3, 4).reshape(b, f * s, n, 2)   # b (f s) n c
        x = spec.permute(0, 2, 1, 3).reshape(b, n, f * s * 2).to(dev)                 # b n ((f s) c)
        x = self.band_split(x)                                                         # b n bands d
        for time_tr, freq_tr in self.layers:
            bb, tt, ff, dd = x.shape
            x = time_tr(x.permute(0, 2, 1, 3).reshape(bb * ff, tt, dd))
            x = x.reshape(bb, ff, tt, dd).permute(0, 2, 1, 3).reshape(bb * tt, ff, dd)
            x = freq_tr(x).reshape(bb, tt, ff, dd)
        x = self.final_norm(x)
        mask = torch.stack([m(x) for m in self.mask_estimators], dim=1)                # b stems n ((f s) c)
        mask = mask.reshape(b, self.num_stems, n, f * s, 2).permute(0, 1, 3, 2, 4)      # b stems (f s) n c
        sp = spec.to(dev).unsqueeze(1)
        re = sp[..., 0] * mask[..., 0] - sp[..., 1] * mask[..., 1]
        im = sp[..., 0] * mask[..., 1] + sp[..., 1] * mask[..., 0]
        out = torch.complex(re.float().cpu(), im.float().cpu())                       # b stems (f s) n
        out = out.reshape(b, self.num_stems, f, s, n).permute(0, 1, 3, 2, 4).reshape(b * self.num_stems * s, f, n)
        audio_out = torch.istft(out, n_fft=self.n_fft, hop_length=self.hop, win_length=self.win, window=window,
                                normalized=False)
        return audio_out.reshape(b, self.num_stems, s, -1)


# ====================================================================================== MDX23C (TFC-TDF v3)
def _norm(kind):
    def make(c):
        if kind == 'BatchNorm':
            return nn.BatchNorm2d(c)
        if kind == 'InstanceNorm':
            return nn.InstanceNorm2d(c, affine=True)
        if kind and 'GroupNorm' in kind:
            return nn.GroupNorm(num_groups=int(kind.replace('GroupNorm', '')), num_channels=c)
        return nn.Identity()
    return make


def _act(kind):
    if kind == 'gelu':
        return nn.GELU()
    if kind == 'relu':
        return nn.ReLU()
    if kind and kind.startswith('elu'):
        return nn.ELU(float(kind[3:]))
    raise ValueError('unknown activation %r' % kind)


class _Upscale(nn.Module):
    def __init__(self, in_c, out_c, scale, norm, act):
        super().__init__()
        self.conv = nn.Sequential(norm(in_c), act, nn.ConvTranspose2d(in_c, out_c, kernel_size=scale, stride=scale,
                                                                      bias=False))

    def forward(self, x):
        return self.conv(x)


class _Downscale(nn.Module):
    def __init__(self, in_c, out_c, scale, norm, act):
        super().__init__()
        self.conv = nn.Sequential(norm(in_c), act, nn.Conv2d(in_c, out_c, kernel_size=scale, stride=scale,
                                                             bias=False))

    def forward(self, x):
        return self.conv(x)


class _TFCTDF(nn.Module):
    def __init__(self, in_c, c, blocks, f, bn, norm, act):
        super().__init__()
        self.blocks = nn.ModuleList()
        for _ in range(blocks):
            block = nn.Module()
            block.tfc1 = nn.Sequential(norm(in_c), act, nn.Conv2d(in_c, c, 3, 1, 1, bias=False))
            block.tdf = nn.Sequential(norm(c), act, nn.Linear(f, f // bn, bias=False), norm(c), act,
                                      nn.Linear(f // bn, f, bias=False))
            block.tfc2 = nn.Sequential(norm(c), act, nn.Conv2d(c, c, 3, 1, 1, bias=False))
            block.shortcut = nn.Conv2d(in_c, c, 1, 1, 0, bias=False)
            self.blocks.append(block)
            in_c = c

    def forward(self, x):
        for block in self.blocks:
            s = block.shortcut(x)
            x = block.tfc1(x)
            x = x + block.tdf(x)
            x = block.tfc2(x)
            x = x + s
        return x


class TFCTDFNet(nn.Module):
    """MDX23C, inference only. forward(audio (b, 2, chunk) on the model's device) -> (b, stems, 2, chunk) on the
    CPU. cfg: the checkpoint's config (audio: n_fft, hop_length, dim_f, num_channels; model: norm, act, num_subbands,
    num_scales, scale, num_blocks_per_scale, num_channels, growth, bottleneck_factor; stems)."""

    def __init__(self, cfg):
        super().__init__()
        a, m = cfg['audio'], cfg['model']
        norm = _norm(m.get('norm'))
        act = _act(m.get('act', 'gelu'))
        self.n_fft, self.hop, self.dim_f = int(a['n_fft']), int(a['hop_length']), int(a['dim_f'])
        self.num_target_instruments = len(cfg['stems'])
        self.num_subbands = k = int(m['num_subbands'])
        dim_c = k * int(a.get('num_channels', 2)) * 2
        n, scale, blocks = int(m['num_scales']), tuple(m['scale']), int(m['num_blocks_per_scale'])
        c, g, bn = int(m['num_channels']), int(m['growth']), int(m['bottleneck_factor'])
        f = self.dim_f // k
        self.first_conv = nn.Conv2d(dim_c, c, 1, 1, 0, bias=False)
        self.encoder_blocks = nn.ModuleList()
        for _ in range(n):
            block = nn.Module()
            block.tfc_tdf = _TFCTDF(c, c, blocks, f, bn, norm, act)
            block.downscale = _Downscale(c, c + g, scale, norm, act)
            f = f // scale[1]
            c += g
            self.encoder_blocks.append(block)
        self.bottleneck_block = _TFCTDF(c, c, blocks, f, bn, norm, act)
        self.decoder_blocks = nn.ModuleList()
        for _ in range(n):
            block = nn.Module()
            block.upscale = _Upscale(c, c - g, scale, norm, act)
            f = f * scale[1]
            c -= g
            block.tfc_tdf = _TFCTDF(2 * c, c, blocks, f, bn, norm, act)
            self.decoder_blocks.append(block)
        self.final_conv = nn.Sequential(nn.Conv2d(c + dim_c, c, 1, 1, 0, bias=False), act,
                                        nn.Conv2d(c, self.num_target_instruments * dim_c, 1, 1, 0, bias=False))

    def _stft(self, x):
        dev = x.device
        b, c, t = x.shape
        window = torch.hann_window(self.n_fft, periodic=True)
        spec = torch.stft(x.reshape(-1, t).float().cpu(), n_fft=self.n_fft, hop_length=self.hop, window=window,
                          center=True, return_complex=True)
        spec = torch.view_as_real(spec).permute(0, 3, 1, 2)                           # (b c) 2 f n
        spec = spec.reshape(b, c, 2, spec.shape[-2], spec.shape[-1]).reshape(b, c * 2, spec.shape[-2], -1)
        return spec[..., :self.dim_f, :].to(dev)

    def _istft(self, x):
        x = x.float().cpu()
        batch = x.shape[:-3]
        c, f, t = x.shape[-3:]
        n = self.n_fft // 2 + 1
        x = torch.cat([x, torch.zeros(*batch, c, n - f, t)], -2)
        x = x.reshape(*batch, c // 2, 2, n, t).reshape(-1, 2, n, t).permute(0, 2, 3, 1)
        x = torch.complex(x[..., 0].contiguous(), x[..., 1].contiguous())
        window = torch.hann_window(self.n_fft, periodic=True)
        y = torch.istft(x, n_fft=self.n_fft, hop_length=self.hop, window=window, center=True)
        return y.reshape(*batch, 2, -1)

    def forward(self, audio):
        x = self._stft(audio)
        k = self.num_subbands
        b, c, f, t = x.shape
        mix = x = x.reshape(b, c, k, f // k, t).reshape(b, c * k, f // k, t)          # complex as channels, subbands
        first = x = self.first_conv(x)
        x = x.transpose(-1, -2)
        skips = []
        for block in self.encoder_blocks:
            x = block.tfc_tdf(x)
            skips.append(x)
            x = block.downscale(x)
        x = self.bottleneck_block(x)
        for block in self.decoder_blocks:
            x = block.upscale(x)
            x = torch.cat([x, skips.pop()], 1)
            x = block.tfc_tdf(x)
        x = x.transpose(-1, -2)
        x = x * first
        x = self.final_conv(torch.cat([mix, x], 1))
        b, c, f, t = x.shape
        x = x.reshape(b, c // k, k, f, t).reshape(b, c // k, f * k, t)
        x = x.reshape(b, self.num_target_instruments, -1, f * k, t)
        return self._istft(x)


# ====================================================================================== loading and running
def build(kind, cfg):
    if kind == 'roformer':
        return BSRoformer(**cfg['model'])
    if kind == 'mdx23c':
        return TFCTDFNet(cfg)
    raise ValueError('unknown network %r' % kind)


def load_weights(model, path):
    """The checkpoint's weights into model, strictly (a checkpoint is a plain state dict, or one under 'state_dict'
    / 'model'). Loaded with weights_only: a checkpoint can't run code. -> (missing, unexpected) key lists (both
    empty, or it raises)."""
    state = torch.load(path, map_location='cpu', weights_only=True)
    if isinstance(state, dict):
        for key in ('state_dict', 'model', 'model_state_dict'):
            if key in state and isinstance(state[key], dict):
                state = state[key]
                break
    state = {(k[7:] if k.startswith('module.') else k): v for k, v in state.items()}
    res = model.load_state_dict(state, strict=False)
    missing = [k for k in res.missing_keys]
    unexpected = [k for k in res.unexpected_keys]
    if missing or unexpected:
        raise RuntimeError('the checkpoint does not fit the network: %d missing (%s), %d unexpected (%s)' % (
            len(missing), ', '.join(missing[:4]), len(unexpected), ', '.join(unexpected[:4])))
    return missing, unexpected


def demix(model, mix, chunk, overlap, device, progress=None):
    """mix: (2, samples) float32 -> (stems, 2, samples) float32 numpy. The reference overlap-add (see the module
    docstring); progress(fraction) after every chunk."""
    C, N = int(chunk), max(1, int(overlap))
    fade = C // 10
    step = C // N
    border = C - step
    x = torch.from_numpy(np.ascontiguousarray(mix, dtype=np.float32))
    length = x.shape[-1]
    padded = length > 2 * border and border > 0
    if padded:
        x = F.pad(x[None], (border, border), mode='reflect')[0]
    total = x.shape[-1]
    window = torch.ones(C)
    if fade > 0:
        window[:fade] = torch.linspace(0, 1, fade)
        window[-fade:] = torch.linspace(1, 0, fade)
    starts = list(range(0, total, step))
    result = None
    counter = torch.zeros(total)
    with torch.inference_mode():
        for k, i in enumerate(starts):
            part = x[:, i:i + C]
            n = part.shape[-1]
            if n < C:
                mode = 'reflect' if n > C // 2 else 'constant'
                part = F.pad(part[None], (0, C - n), mode=mode)[0]
            y = model(part[None].to(device))[0].float().cpu()                         # stems 2 C
            if result is None:
                result = torch.zeros(y.shape[0], y.shape[1], total)
            w = window.clone()
            if i == 0:
                w[:fade] = 1.0
            elif i + step >= total:
                w[-fade:] = 1.0
            result[..., i:i + n] += y[..., :n] * w[:n]
            counter[i:i + n] += w[:n]
            if progress:
                progress((k + 1) / float(len(starts)))
    out = result / counter.clamp(min=1e-8)
    if padded:
        out = out[..., border:total - border]
    return np.nan_to_num(out.numpy())
