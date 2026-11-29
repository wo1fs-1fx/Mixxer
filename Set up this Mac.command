#!/bin/sh
# Mixxer on a Mac it was just copied to. Double-click once (or: sh "Set up this Mac.command" in Terminal):
#   1. clears the "downloaded from somewhere" flag macOS puts on files that came by AirDrop or a download, for
#      this folder only, so Mixxer.app and the .command files here open without Gatekeeper refusing them;
#   2. puts the songs and settings that travelled with the folder where Mixxer looks for them
#      (agent/setup_this_mac.py: it copies, overwrites nothing, and says what it did).
# Safe to run again. `--dry-run` after the name only says what it would do.
D="$(cd "$(dirname "$0")" && pwd)"
echo "Mixxer folder: $D"
if [ "$1" != "--dry-run" ]; then
  xattr -dr com.apple.quarantine "$D" 2>/dev/null
  echo "Cleared the downloaded-file flag on this folder (if it had one)."
fi
if [ -d "$D/Mixxer.app" ]; then
  echo "Checking Mixxer.app (a few seconds) ..."
  if /usr/bin/codesign --verify --deep --strict "$D/Mixxer.app" 2>/dev/null; then
    echo "Mixxer.app is whole: every file is as it was signed."
  else
    echo "NOTE: Mixxer.app is not exactly as it was signed. It still runs. This happens when the zip was unpacked by a"
    echo "tool that does not keep the files' times (unzip it by double-click in the Finder) or the app was changed."
  fi
fi
PY=""
for c in "$D"/Mixxer.app/Contents/Resources/*/python/bin/python3*; do
  if [ -x "$c" ]; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then PY="$(command -v python3 2>/dev/null)"; fi
if [ -z "$PY" ]; then
  echo "No Python found: Mixxer.app should be in this folder (it carries its own)."
  exit 1
fi
"$PY" -B "$D/agent/setup_this_mac.py" --package "$D" "$@"      # -B: Python writes nothing into the app
RC=$?
echo
echo "Next: double-click Mixxer.app to use it; 'Open Mixxer for Claude.command' lets Claude in."
exit $RC
