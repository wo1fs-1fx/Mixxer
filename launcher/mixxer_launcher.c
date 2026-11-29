/* Mixxer.app launcher: sets Mixxer's own settings folder and starts the bundled Blender with the Mixxer app
 * template. Built by build/build_app.py with: clang -O2 -o Contents/MacOS/Mixxer mixxer_launcher.c
 *
 *   BLENDER_USER_RESOURCES = ~/Library/Application Support/Mixxer/blender   (prefs, add-ons: separate from Blender)
 *   BLENDER_USER_CONFIG / _SCRIPTS / _DATAFILES / _EXTENSIONS = its subfolders, created first (Blender ignores a
 *   folder that doesn't exist and would fall back to your own Blender's settings)
 *   config/userpref.blend  = Contents/Resources/mixxer_userpref.blend the first time (a Mac Mixxer never ran on:
 *                            Mixxer's own defaults, no splash or Quick Setup screen; never replaces preferences)
 *   BLENDER_CUSTOM_SPLASH  = Contents/Resources/mixxer_splash.png
 *   exec Contents/MacOS/Blender --app-template Mixxer [your arguments]
 *
 * exec keeps the same process inside Mixxer.app, so the Dock shows Mixxer. */
#include <errno.h>
#include <libgen.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* mkdir -p */
static int mkdirs(const char *path) {
  char tmp[PATH_MAX];
  snprintf(tmp, sizeof(tmp), "%s", path);
  size_t len = strlen(tmp);
  if (len == 0) return -1;
  if (tmp[len - 1] == '/') tmp[len - 1] = 0;
  for (char *p = tmp + 1; *p; p++) {
    if (*p == '/') {
      *p = 0;
      if (mkdir(tmp, 0755) != 0 && errno != EEXIST) return -1;
      *p = '/';
    }
  }
  if (mkdir(tmp, 0755) != 0 && errno != EEXIST) return -1;
  return 0;
}

/* cp src dst, only when dst is missing (through dst.part, so a stopped copy never leaves half a file) */
static void copy_if_missing(const char *src, const char *dst) {
  struct stat st;
  if (stat(dst, &st) == 0 || stat(src, &st) != 0) return;
  char part[PATH_MAX];
  snprintf(part, sizeof(part), "%s.part", dst);
  FILE *in = fopen(src, "rb");
  if (!in) return;
  FILE *out = fopen(part, "wb");
  if (!out) {
    fclose(in);
    return;
  }
  char buf[65536];
  size_t n;
  int ok = 1;
  while ((n = fread(buf, 1, sizeof(buf), in)) > 0) {
    if (fwrite(buf, 1, n, out) != n) {
      ok = 0;
      break;
    }
  }
  if (ferror(in)) ok = 0;
  fclose(in);
  if (fclose(out) != 0) ok = 0;
  if (!ok || rename(part, dst) != 0) unlink(part);
}

int main(int argc, char **argv) {
  char exe[PATH_MAX], real[PATH_MAX], dir[PATH_MAX], blender[PATH_MAX], res[PATH_MAX], splash[PATH_MAX];
  uint32_t sz = sizeof(exe);
  if (_NSGetExecutablePath(exe, &sz) != 0 || realpath(exe, real) == NULL) {
    fprintf(stderr, "Mixxer: cannot find myself\n");
    return 1;
  }
  strncpy(dir, real, sizeof(dir) - 1);
  dir[sizeof(dir) - 1] = 0;
  char *d = dirname(dir); /* .../Mixxer.app/Contents/MacOS */
  snprintf(blender, sizeof(blender), "%s/Blender", d);
  const char *home = getenv("HOME");
  if (home && !getenv("BLENDER_USER_RESOURCES")) {
    snprintf(res, sizeof(res), "%s/Library/Application Support/Mixxer/blender", home);
    /* Blender only uses these folders when they exist: a missing one makes it fall back to the folders of the
     * user's own Blender, and Mixxer would read and save that Blender's preferences. So create them all, point
     * every BLENDER_USER_* variable at them, and refuse to start if that is impossible. */
    const char *subs[] = {"config", "scripts", "datafiles", "extensions"};
    const char *vars[] = {"BLENDER_USER_CONFIG", "BLENDER_USER_SCRIPTS", "BLENDER_USER_DATAFILES",
                          "BLENDER_USER_EXTENSIONS"};
    int ok = mkdirs(res) == 0;
    for (int i = 0; i < 4 && ok; i++) {
      char sub[PATH_MAX];
      snprintf(sub, sizeof(sub), "%s/%s", res, subs[i]);
      if (mkdirs(sub) != 0) {
        ok = 0;
      }
      else {
        setenv(vars[i], sub, 0);
      }
    }
    if (!ok) {
      fprintf(stderr, "Mixxer: cannot create %s (%s); not starting, so Blender's own settings stay untouched\n",
              res, strerror(errno));
      return 1;
    }
    setenv("BLENDER_USER_RESOURCES", res, 0);
    char prefs_src[PATH_MAX], prefs_dst[PATH_MAX];
    snprintf(prefs_src, sizeof(prefs_src), "%s/../Resources/mixxer_userpref.blend", d);
    snprintf(prefs_dst, sizeof(prefs_dst), "%s/config/userpref.blend", res);
    copy_if_missing(prefs_src, prefs_dst);
  }
  snprintf(splash, sizeof(splash), "%s/../Resources/mixxer_splash.png", d);
  struct stat st;
  if (stat(splash, &st) == 0) {
    setenv("BLENDER_CUSTOM_SPLASH", splash, 0);
  }
  char **nargv = calloc((size_t)argc + 4, sizeof(char *));
  int n = 0, background = 0;
  for (int i = 1; i < argc; i++) {
    if (strcmp(argv[i], "-b") == 0 || strcmp(argv[i], "--background") == 0) background = 1;
  }
  nargv[n++] = blender;
  if (!background) {
    nargv[n++] = "--app-template";
    nargv[n++] = "Mixxer";
  }
  for (int i = 1; i < argc; i++) {
    if (strncmp(argv[i], "-psn_", 5) == 0) continue; /* old Finder process serial number */
    nargv[n++] = argv[i];
  }
  nargv[n] = NULL;
  execv(blender, nargv);
  perror("Mixxer: execv");
  return 1;
}
