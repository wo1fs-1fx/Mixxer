#!/bin/sh
# The MCP server for Mixxer: Blender's own `blender-mcp`, pointed at the port Mixxer's MCP add-on listens on (9877)
# instead of Blender's (9876). Register THIS FILE as the command of an MCP server called "mixxer":
#
#   Claude Code      claude mcp add --transport stdio mixxer -- sh "/full/path/to/agent/mcp/mixxer-mcp-server.sh"
#   Claude desktop   in claude_desktop_config.json:
#                    "mcpServers": {"mixxer": {"command": "/bin/sh",
#                                              "args": ["/full/path/to/agent/mcp/mixxer-mcp-server.sh"]}}
#
# Which blender-mcp it starts, the first that is there:
#   1. $BLENDER_MCP_SERVER (a path you chose);
#   2. the copy that travels with this folder (agent/mcp/server), run by Mixxer's own Python: nothing to install;
#   3. the Claude desktop app's Blender connector;
#   4. blender-mcp on the PATH (pip install git+https://projects.blender.org/lab/blender_mcp.git, Python 3.10+).
# The port: $MIXXER_MCP_PORT, else 9877. The server's background tools (the ones named ..._for_cli) are given
# Mixxer's own Blender ($BLENDER_PATH). It only relays: Mixxer has to be open with its add-on awake
# ("Open Mixxer for Claude.command"). What it chose goes to stderr (an MCP client's log).
D="$(cd "$(dirname "$0")" && pwd)"
BLENDER_MCP_PORT="${MIXXER_MCP_PORT:-9877}"
BLENDER_MCP_HOST="${MIXXER_MCP_HOST:-localhost}"
export BLENDER_MCP_PORT BLENDER_MCP_HOST
APP=""
for A in "$D/../../Mixxer.app" "/Applications/Mixxer.app" "$HOME/Applications/Mixxer.app" "$HOME/Desktop/Mixxer/Mixxer.app"; do
  if [ -x "$A/Contents/MacOS/Blender" ]; then APP="$(cd "$A" && pwd)"; break; fi
done
if [ -z "$BLENDER_PATH" ] && [ -n "$APP" ]; then
  BLENDER_PATH="$APP/Contents/MacOS/Blender"
  export BLENDER_PATH
fi
if [ -n "$BLENDER_MCP_SERVER" ] && [ -x "$BLENDER_MCP_SERVER" ]; then
  echo "mixxer-mcp-server: $BLENDER_MCP_SERVER (BLENDER_MCP_SERVER), port $BLENDER_MCP_PORT" >&2
  exec "$BLENDER_MCP_SERVER" "$@"
fi
if [ -d "$D/server/blmcp" ] && [ -n "$APP" ] && [ -z "$MIXXER_MCP_NO_BUNDLED" ]; then
  for PY in "$APP"/Contents/Resources/*/python/bin/python3*; do
    if [ -x "$PY" ]; then
      echo "mixxer-mcp-server: the server in $D/server, run by Mixxer's Python, port $BLENDER_MCP_PORT" >&2
      # (-X pycache_prefix: what Python compiles is kept under ~/Library/Caches, never written into Mixxer.app)
      exec "$PY" -I -X pycache_prefix="$HOME/Library/Caches/Mixxer/mcp_pycache" -c 'import sys; sys.path[:0] = [sys.argv[1], sys.argv[1] + "/site"]; sys.argv = ["blender-mcp"] + sys.argv[2:]; from blmcp import main; sys.exit(main())' "$D/server" "$@"
    fi
  done
fi
S="$HOME/Library/Application Support/Claude/Claude Extensions/ant.dir.gh.blender.blender-mcp/.venv/bin/blender-mcp"
if [ ! -x "$S" ]; then
  S="$(command -v blender-mcp 2>/dev/null)"
fi
if [ -n "$S" ] && [ -x "$S" ]; then
  echo "mixxer-mcp-server: $S, port $BLENDER_MCP_PORT" >&2
  exec "$S" "$@"
fi
echo "mixxer-mcp-server: no blender-mcp program found. This folder's own copy (agent/mcp/server) needs Mixxer.app" >&2
echo "beside the Mixxer folder's files or in Applications. Otherwise install the Blender connector in the Claude" >&2
echo "desktop app, or: pip install git+https://projects.blender.org/lab/blender_mcp.git (Python 3.10+)," >&2
echo "or set BLENDER_MCP_SERVER to its path." >&2
exit 127
