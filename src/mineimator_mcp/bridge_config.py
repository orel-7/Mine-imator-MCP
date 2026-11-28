"""Shared project-scope configuration for the desktop companion and MCP server."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def config_path() -> Path:
    explicit = os.environ.get("MINEIMATOR_BRIDGE_CONFIG")
    if explicit:
        return Path(explicit).expanduser().resolve()
    return Path.home() / ".mineimator_ai_bridge" / "bridge.json"


def read_config() -> dict[str, Any]:
    path = config_path()
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def write_config(project_root: str | Path, enabled: bool) -> Path:
    root = Path(project_root).expanduser().resolve()
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"project_root": str(root), "enabled": enabled}, indent=2), encoding="utf-8")
    return path


def scoped_project(path: str | Path) -> Path:
    """Resolve a project and enforce the folder chosen in the desktop companion."""
    config = read_config()
    if not config.get("enabled") or not config.get("project_root"):
        raise ValueError("MCP access is disabled. Open Mine-imator AI Bridge Desktop, choose a project folder, then click Enable MCP.")
    root = Path(config["project_root"]).expanduser().resolve()
    candidate = Path(path).expanduser().resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Project is outside the folder approved in Mine-imator AI Bridge Desktop") from exc
    if candidate.suffix.lower() != ".miproject":
        raise ValueError("Project path must end in .miproject")
    return candidate


def scoped_asset(path: str | Path) -> Path:
    """Resolve an asset path without granting access outside the approved folder."""
    config = read_config()
    if not config.get("enabled") or not config.get("project_root"):
        raise ValueError("MCP access is disabled. Enable it in Mine-imator AI Bridge Desktop first.")
    root = Path(config["project_root"]).expanduser().resolve()
    candidate = Path(path).expanduser().resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Asset is outside the folder approved in Mine-imator AI Bridge Desktop") from exc
    if not candidate.is_file():
        raise ValueError(f"Asset file not found: {candidate}")
    return candidate


def list_projects() -> list[dict[str, str | int]]:
    config = read_config()
    if not config.get("enabled") or not config.get("project_root"):
        raise ValueError("MCP access is disabled. Enable it in Mine-imator AI Bridge Desktop first.")
    root = Path(config["project_root"]).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("The selected project folder is no longer available")
    return [{"path": str(p), "relative_path": str(p.relative_to(root)), "modified_ns": p.stat().st_mtime_ns} for p in sorted(root.rglob("*.miproject"))]
