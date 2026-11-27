"""MCP server for CMDB inventory browsing and management."""

from __future__ import annotations

import json
import os
from typing import Any
from urllib.parse import quote

import httpx
from mcp.server.fastmcp import FastMCP

DEFAULT_BASE_URL = "https://cmdb.example.com"

mcp = FastMCP(
    "cmdb",
    instructions=(
        "CMDB inventory browse and management tools. "
        "Write, scan, and probe operations use CMDB_API_TOKEN when the API requires it. "
        "Prefer cmdb_context for one-shot CI + dependency graphs. "
        "Use cmdb_by_address to resolve IPs/hostnames. "
        "LAN scans and live SSH probes are one-shot actions, never poll them. "
        "CI deletion is rejected when other CIs depend on the target."
    ),
)


def _base_url() -> str:
    return os.environ.get("CMDB_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def _request_json(
    method: str,
    path: str,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 30.0,
) -> Any:
    url = f"{_base_url()}{path}"
    headers = {}
    token = os.environ.get("CMDB_API_TOKEN", "").strip()
    if token:
        headers["X-CMDB-Token"] = token
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        resp = client.request(
            method,
            url,
            params={k: v for k, v in (params or {}).items() if v is not None},
            json=body,
            headers=headers,
        )
        resp.raise_for_status()
        ctype = resp.headers.get("content-type", "")
        if "text/markdown" in ctype or path.endswith(".md"):
            return resp.text
        if "application/json" in ctype or resp.text[:1] in "{[":
            return resp.json()
        return resp.text


def _get_json(path: str, params: dict[str, Any] | None = None) -> Any:
    return _request_json("GET", path, params=params)


def _dump(data: Any) -> str:
    if isinstance(data, str):
        return data
    return json.dumps(data, indent=2, default=str)


@mcp.tool()
def cmdb_meta() -> str:
    """Inventory metadata: totals, kind/status counts, load errors."""
    return _dump(_get_json("/api/meta"))


@mcp.tool()
def cmdb_search(
    q: str | None = None,
    kind: str | None = None,
    status: str | None = None,
    env: str | None = None,
    role: str | None = None,
    runtime: str | None = None,
) -> str:
    """Search CMDB CIs. kind: server|service|application|environment. role/runtime optional."""
    return _dump(
        _get_json(
            "/api/agent/search",
            {
                "q": q,
                "kind": kind,
                "status": status,
                "env": env,
                "role": role,
                "runtime": runtime,
            },
        )
    )


@mcp.tool()
def cmdb_get(item_id: str) -> str:
    """Full CI detail including depends_on_resolved, dependents, and placement."""
    return _dump(_get_json(f"/api/agent/ci/{quote(item_id, safe='')}"))


@mcp.tool()
def cmdb_context(item_id: str, format: str = "json") -> str:  # noqa: A002
    """One-shot context bundle (CI + deps + dependents + related servers). format: json|md."""
    params = {"format": format} if format and format != "json" else None
    data = _get_json(f"/api/agent/context/{quote(item_id, safe='')}", params)
    return _dump(data)


@mcp.tool()
def cmdb_by_address(q: str) -> str:
    """Resolve IPv4, hostname, Tailscale IP, DNS alias, or SSH host to server CIs."""
    return _dump(_get_json("/api/agent/by-address", {"q": q}))


@mcp.tool()
def cmdb_by_role(role: str) -> str:
    """List servers that declare the given roles[] entry."""
    return _dump(_get_json("/api/agent/by-role", {"role": role}))


@mcp.tool()
def cmdb_confirm_server_identity(item_id: str) -> str:
    """Confirm a server currently marked unknown, promoting it to active.

    This is a persistent inventory change. The CMDB may also apply its configured
    confirmation behavior, such as setting SSH details or persisting a probe result.
    Requires CMDB_API_TOKEN when the CMDB API has token protection enabled.
    """
    safe_id = quote(item_id, safe="")
    return _dump(_request_json("POST", f"/api/items/{safe_id}/confirm"))


@mcp.tool()
def cmdb_add_servers(devices: list[dict[str, Any]]) -> str:
    """Add explicitly selected server records to inventory.

    Each device needs an IP address and may include id, name, hostname, ipv4,
    ipv6, env, status, ports, ssh_user, notes, mac, and source. This writes
    inventory files and requires CMDB_API_TOKEN when token protection is enabled.
    """
    if not devices:
        raise ValueError("Select at least one device to add")
    if len(devices) > 64:
        raise ValueError("A maximum of 64 devices can be added per call")
    return _dump(_request_json("POST", "/api/network/devices", body={"devices": devices}))


@mcp.tool()
def cmdb_scan_network() -> str:
    """Run a one-shot LAN scan and return discovered hosts and changes since the last scan.

    This performs network probes and may save a scan snapshot. Never invoke on a timer.
    Requires CMDB_API_TOKEN when API token protection is enabled.
    """
    return _dump(_request_json("POST", "/api/network/scan", timeout=180.0))


@mcp.tool()
def cmdb_probe_server(item_id: str, persist: bool = False) -> str:
    """Run one SSH probe for a server. With persist=true, write observed hardware, OS, and network fields."""
    safe_id = quote(item_id, safe="")
    return _dump(
        _request_json(
            "POST",
            f"/api/items/{safe_id}/live",
            params={"persist": str(persist).lower()},
            timeout=60.0,
        )
    )


@mcp.tool()
def cmdb_get_settings() -> str:
    """Read effective CMDB settings and deployment facts."""
    return _dump(_get_json("/api/settings"))


@mcp.tool()
def cmdb_update_settings(settings: dict[str, Any]) -> str:
    """Update PVC-backed operational settings (default SSH user, LAN CIDRs, environment, discovery and confirmation behavior)."""
    if not settings:
        raise ValueError("Provide at least one setting to update")
    return _dump(_request_json("PUT", "/api/settings", body=settings))


@mcp.tool()
def cmdb_create_item(item: dict[str, Any]) -> str:
    """Create a CI. Supply an id, kind (server/service/application/environment), name, and the desired inventory fields."""
    return _dump(_request_json("POST", "/api/items", body=item))


@mcp.tool()
def cmdb_update_item(item_id: str, fields: dict[str, Any]) -> str:
    """Update fields on a CI. Its id and kind are immutable; updated is set by the CMDB."""
    if not fields:
        raise ValueError("Provide at least one field to update")
    safe_id = quote(item_id, safe="")
    return _dump(_request_json("PATCH", f"/api/items/{safe_id}", body=fields))


@mcp.tool()
def cmdb_delete_item(item_id: str) -> str:
    """Delete a CI YAML file. The CMDB rejects deletion while any other CI depends on it."""
    safe_id = quote(item_id, safe="")
    return _dump(_request_json("DELETE", f"/api/items/{safe_id}"))


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
