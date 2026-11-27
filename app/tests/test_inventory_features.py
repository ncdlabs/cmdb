"""Coverage for inventory health, impact, and change history features."""

from __future__ import annotations

import subprocess
from datetime import date, timedelta
from pathlib import Path

import yaml

from cmdb_api.loader import CmdbStore


def _write_ci(root: Path, directory: str, item_id: str, **fields: object) -> None:
    path = root / directory / f"{item_id}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {"id": item_id, **fields}
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "inventory"
    for name in ("servers", "services", "applications", "environments"):
        (root / name).mkdir(parents=True, exist_ok=True)
    return root


def test_inventory_health_reports_quality_and_lifecycle_findings(tmp_path: Path) -> None:
    root = _root(tmp_path)
    _write_ci(root, "environments", "env-prod", kind="environment", name="Production", status="active", updated=date.today().isoformat())
    _write_ci(
        root,
        "servers",
        "srv-one",
        kind="server",
        name="one",
        status="active",
        updated=(date.today() - timedelta(days=400)).isoformat(),
        env="prod",
        criticality="urgent",
        review_by=(date.today() - timedelta(days=1)).isoformat(),
        end_of_life=(date.today() + timedelta(days=20)).isoformat(),
        depends_on=["svc-missing"],
        addresses={"ipv4": "192.0.2.10"},
    )
    _write_ci(
        root,
        "servers",
        "srv-two",
        kind="server",
        name="two",
        status="active",
        updated=date.today().isoformat(),
        owner="ops",
        addresses={"ipv4": "192.0.2.10"},
    )

    health = CmdbStore(root=root).inventory_health()
    codes = {finding["code"] for finding in health["findings"]}
    assert "stale_record" in codes
    assert "missing_owner" in codes
    assert "invalid_criticality" in codes
    assert "review_overdue" in codes
    assert "end_of_life_soon" in codes
    assert "missing_dependency" in codes
    assert "duplicate_address" in codes
    assert "unknown_environment" not in codes


def test_inventory_health_detects_fields_inferred_by_loader(tmp_path: Path) -> None:
    root = _root(tmp_path)
    path = root / "servers" / "srv-incomplete.yaml"
    path.write_text("name: incomplete\nstatus: active\nupdated: '2026-11-27'\n", encoding="utf-8")

    findings = CmdbStore(root=root).inventory_health()["findings"]
    missing = {row["message"] for row in findings if row["code"] == "missing_field"}
    assert "Missing required field: id" in missing
    assert "Missing required field: kind" in missing


def test_dependency_impact_walks_transitively_and_handles_cycles(tmp_path: Path) -> None:
    root = _root(tmp_path)
    _write_ci(root, "servers", "srv-base", kind="server", name="base", status="active", updated="2026-11-27")
    _write_ci(root, "services", "svc-layer", kind="service", name="layer", status="active", updated="2026-11-27", depends_on=["srv-base", "app-top"])
    _write_ci(root, "applications", "app-top", kind="application", name="top", status="active", updated="2026-11-27", depends_on=["svc-layer"])

    impact = CmdbStore(root=root).dependency_impact("srv-base")
    assert impact is not None
    assert impact["count"] == 2
    assert [[row["id"] for row in level["items"]] for level in impact["levels"]] == [["svc-layer"], ["app-top"]]


def test_change_history_reads_app_audit_on_non_git_inventory(tmp_path: Path) -> None:
    root = _root(tmp_path)
    _write_ci(root, "servers", "srv-audit", kind="server", name="audit", status="active", updated="2026-11-27")
    store = CmdbStore(root=root)
    store._append_audit("srv-audit", "Confirm identity", {"status": "unknown"}, {"status": "active"})

    history = store.change_history("srv-audit")
    assert history["available"] is True
    assert history["entries"][0]["author"] == "Confirm identity"
    assert history["entries"][0]["fields"] == [{"field": "status", "before": "unknown", "after": "active"}]


def test_change_history_audit_handles_yaml_date_values(tmp_path: Path) -> None:
    root = _root(tmp_path)
    _write_ci(root, "servers", "srv-date", kind="server", name="date", status="active", updated="2026-11-27")
    store = CmdbStore(root=root)
    store._append_audit("srv-date", "Edit", {"review_by": date(2026, 12, 1)}, {"review_by": date(2027, 1, 1)})

    history = store.change_history("srv-date")
    assert history["available"] is True
    assert history["entries"][0]["fields"] == [{"field": "review_by", "before": "2026-12-01", "after": "2027-01-01"}]


def test_change_history_reads_field_diffs_from_git(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    root = repo / "inventory"
    (root / "servers").mkdir(parents=True)
    _write_ci(root, "servers", "srv-git", kind="server", name="git", status="unknown", updated="2026-11-27")
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "CMDB Test"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "cmdb@example.test"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "Add CI"], check=True, capture_output=True)
    ci_path = root / "servers" / "srv-git.yaml"
    document = yaml.safe_load(ci_path.read_text(encoding="utf-8"))
    document["status"] = "active"
    ci_path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "Activate CI"], check=True, capture_output=True)

    history = CmdbStore(root=root).change_history("srv-git")
    assert history["available"] is True
    latest = history["entries"][0]
    status_change = next(row for row in latest["fields"] if row["field"] == "status")
    assert status_change == {"field": "status", "before": "unknown", "after": "active"}


def test_inventory_health_and_impact_api_routes(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    root = _root(tmp_path)
    _write_ci(root, "servers", "srv-test", kind="server", name="test", status="active", updated=date.today().isoformat())
    monkeypatch.setenv("CMDB_ROOT", str(root))
    monkeypatch.delenv("CMDB_API_TOKEN", raising=False)
    monkeypatch.delenv("CMDB_STATIC", raising=False)
    import cmdb_api.main as main_mod

    main_mod.STORE.root = root
    main_mod.STORE.reload()
    client = TestClient(main_mod.app)

    health = client.get("/api/inventory/health")
    impact = client.get("/api/items/srv-test/impact")
    history = client.get("/api/items/srv-test/history")

    assert health.status_code == 200
    assert health.json()["item_count"] == 1
    assert impact.status_code == 200
    assert impact.json()["count"] == 0
    assert history.status_code == 200
    assert history.json()["available"] is False
