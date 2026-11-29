# agent/mcp: the road into Mixxer

```
an MCP client  ⇄  mixxer-mcp-server.sh  ⇄  TCP, localhost:9877  ⇄  the MCP add-on inside Mixxer
```

| File | What it is |
|---|---|
| `mixxer_mcp.py` | Runs inside Mixxer as it starts (`Open Mixxer for Claude.command` passes it): puts Blender Lab's MCP add-on into Mixxer's own extensions folder the first time, switches it on for this session, sets port 9877, starts its server. Nothing is kept for the next start |
| `mixxer-mcp-server.sh` | What a client registers as its `mixxer` server. Starts `blender-mcp` pointed at port 9877: the copy in `server/` on Mixxer's own Python, else the Claude desktop app's Blender connector, else `blender-mcp` on the PATH. `BLENDER_MCP_SERVER` names another; `MIXXER_MCP_NO_BUNDLED=1` skips the copy here; `MIXXER_MCP_PORT` changes the port |
| `mcp_check.py` | A small MCP client with nothing but Python 3: is it Mixxer on the other end, list the tools, run a line of Python, save the window's picture |
| `blender_mcp_addon-1.0.3.zip` | Blender Lab's MCP add-on, version 1.0.3 (GPL-3.0-or-later, https://www.blender.org/lab/mcp-server/), zipped from the copy the user's Blender installed from lab.blender.org. Unchanged |
| `server/` | A copy of Blender Lab's MCP server (`blmcp/`, the package `blender-mcp` 1.0.0, as the Claude desktop app's Blender connector 1.0.1 had it on the MacBook Pro) and the Python packages it needs (`site/`, as `uv` installed them there on 24 November 2026 for CPython 3.13 on Apple silicon: `mcp` 1.27.0, `pydantic` 2.13.3 and the rest). Unchanged; made by `_work/v57/mkserver.sh`. Each package's licence is in its `*.dist-info` folder; the server comes from https://projects.blender.org/lab/blender_mcp. `upstream_*` are the connector's own README, `pyproject.toml` and manifest |

The add-on and the server here are a pair that was tested together (28 November 2026, `agent/tests/mcp_e2e.py`).
The copy in `server/` runs on Mixxer's own Python 3.13 and has compiled parts for Apple silicon. To use a newer
server, install it (`pip install git+https://projects.blender.org/lab/blender_mcp.git`, Python 3.10 or later) and
point `BLENDER_MCP_SERVER` at its `blender-mcp`.

The add-on runs any Python it is sent, by anyone who can reach the port on this Mac. That is why Mixxer only has it
in a session opened for an agent, listening on `localhost` alone, and why it refuses to start without Blender's
online access (`--online-mode`, for that session).
