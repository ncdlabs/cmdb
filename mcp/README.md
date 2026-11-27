# CMDB MCP server

Stdio MCP wrapper for CMDB inventory reads plus two explicit manual write actions.

## Setup

```bash
cd mcp
pipenv install
```

Env:

| Variable | Default | Purpose |
|----------|---------|---------|
| `CMDB_BASE_URL` | `https://cmdb.example.com` | CMDB origin (no trailing slash) |
| `CMDB_API_TOKEN` | unset | Sent as `X-CMDB-Token` for protected write routes |

## Tools

| Tool | Maps to |
|------|---------|
| `cmdb_meta` | `GET /api/meta` |
| `cmdb_search` | `GET /api/agent/search` |
| `cmdb_get` | `GET /api/agent/ci/{id}` |
| `cmdb_context` | `GET /api/agent/context/{id}` |
| `cmdb_by_address` | `GET /api/agent/by-address` |
| `cmdb_by_role` | `GET /api/agent/by-role` |
| `cmdb_confirm_server_identity` | `POST /api/items/{id}/confirm` |
| `cmdb_add_servers` | `POST /api/network/devices` |

Writes are persistent and require `CMDB_API_TOKEN` when API token protection is enabled. `cmdb_add_servers` only adds caller-selected server records; it does not launch a scan. Live SSH probes, LAN scans, settings changes, and arbitrary CI/file edits or deletion are **not** exposed. Server confirmation follows the CMDB's configured confirmation behavior, which may include setting SSH details or persisting successful probe data.

## Codex

Example registration (adjust paths to your clone and Pipenv venv):

```bash
codex mcp add cmdb --env CMDB_BASE_URL=https://cmdb.example.com -- \
  $(cd mcp && pipenv --venv)/bin/python \
  /path/to/cmdb-frontend/mcp/server.py
```

Config lands in `~/.codex/config.toml` under `[mcp_servers.cmdb]`.
Reload / start a new Codex task after adding — existing sessions do not pick up new MCP servers automatically.

Verify: `codex mcp get cmdb` · `codex mcp list`

## Cursor

Add to MCP settings (path adjusted to your clone):

```json
{
  "mcpServers": {
    "cmdb": {
      "command": "pipenv",
      "args": ["run", "python", "server.py"],
      "cwd": "/path/to/cmdb-frontend/mcp",
      "env": {
        "CMDB_BASE_URL": "https://cmdb.example.com",
        "CMDB_API_TOKEN": "<token-if-required>"
      }
    }
  }
}
```

Local API during development:

```json
"env": { "CMDB_BASE_URL": "http://127.0.0.1:8000" }
```

## Other agents

Use the HTTP agent API directly (`GET /api/agent`) for read-only access. Use this MCP server when the host speaks MCP over stdio or needs the supported manual write actions.

## Run manually

```bash
cd mcp
CMDB_BASE_URL=https://cmdb.example.com pipenv run python server.py
```
