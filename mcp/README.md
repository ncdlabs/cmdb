# CMDB MCP server

Stdio MCP server for CMDB inventory browsing and management.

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
| `cmdb_scan_network` | `POST /api/network/scan` |
| `cmdb_probe_server` | `POST /api/items/{id}/live` |
| `cmdb_get_settings` | `GET /api/settings` |
| `cmdb_update_settings` | `PUT /api/settings` |
| `cmdb_create_item` | `POST /api/items` |
| `cmdb_update_item` | `PATCH /api/items/{id}` |
| `cmdb_delete_item` | `DELETE /api/items/{id}` |

Write operations require `CMDB_API_TOKEN` when API token protection is enabled. Network scans and SSH probes actively contact hosts; call them only for a requested one-shot action, never on a timer. Probe results are persisted only when `persist=true`. Server confirmation follows the CMDB's configured confirmation behavior, which may include setting SSH details or persisting successful probe data. CI deletion is rejected if another CI depends on the target. Create/edit/delete operations write YAML and append the inventory audit history.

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

Use the HTTP agent API directly (`GET /api/agent`) for read-only access. Use this MCP server when the host speaks MCP over stdio or needs inventory management tools.

## Run manually

```bash
cd mcp
CMDB_BASE_URL=https://cmdb.example.com pipenv run python server.py
```
