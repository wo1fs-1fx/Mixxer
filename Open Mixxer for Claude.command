#!/bin/sh
# Open Mixxer for Claude: Mixxer with a door open for an agent (Blender's MCP add-on, port 9877), this session only.
# Double-click it. Quit Mixxer to shut the door. Mixxer opened the usual way (the Dock, a double-click on the app)
# has no door at all. What goes on behind it: agent/mcp/mixxer_mcp.py.
D="$(cd "$(dirname "$0")" && pwd)"
PORT="${MIXXER_MCP_PORT:-9877}"
ON="$D/agent/mcp/mixxer_mcp.py"
APP=""
for A in "$D/Mixxer.app" "/Applications/Mixxer.app" "$HOME/Applications/Mixxer.app" "$HOME/Desktop/Mixxer/Mixxer.app"; do
  if [ -x "$A/Contents/MacOS/Mixxer" ]; then APP="$A"; break; fi
done
if [ -z "$APP" ]; then
  echo "Mixxer.app is not next to this file, nor in Applications. Put this file's folder beside Mixxer.app."; exit 1
fi
if [ ! -f "$ON" ]; then
  echo "agent/mcp/mixxer_mcp.py is not next to this file ($ON): keep this file inside the Mixxer folder."; exit 1
fi
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $PORT is open already: a Mixxer for Claude is running (or something else has the port)."
  lsof -nP -iTCP:"$PORT" -sTCP:LISTEN | tail -1
  exit 0
fi
if pgrep -f "$APP/Contents/MacOS/" >/dev/null 2>&1; then
  echo "Mixxer is open already, without its door for Claude."
  echo "Save your work, quit Mixxer, then open this file again."
  exit 1
fi
LOG="${TMPDIR:-/tmp}/mixxer_for_claude.log"
echo "Opening $APP for Claude (MCP on port $PORT) ..."
MIXXER_MCP_PORT="$PORT" nohup "$APP/Contents/MacOS/Mixxer" --online-mode --python "$ON" >"$LOG" 2>&1 &
i=0
while [ $i -lt 80 ]; do
  if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Mixxer is open and listening on port $PORT. An agent with the 'mixxer' MCP server can work in it now."
    echo "Quit Mixxer to shut the door. (This window can be closed.)"
    exit 0
  fi
  if grep -q "MIXXER_MCP FAILED" "$LOG" 2>/dev/null; then break; fi
  sleep 0.5; i=$((i + 1))
done
echo "Mixxer opened, but its MCP add-on did not start. What it said:"
grep "MIXXER_MCP" "$LOG" 2>/dev/null | tail -5
echo "(the whole log: $LOG)"
exit 1
