"""FastMCP stdio server. It intentionally exposes no HTTP or browser UI."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from .mcp_compat import FastMCP, USING_FASTMCP
from .engine import ProjectEngine, ProjectValidationError
from .bridge_config import list_projects as scoped_projects, scoped_asset, scoped_project

mcp = FastMCP("Mine-imator AI Bridge")

def _engine(project_path: str) -> ProjectEngine:
    try:
        return ProjectEngine(scoped_project(project_path))
    except ValueError as exc:
        raise ProjectValidationError(str(exc)) from exc

@mcp.tool()
def list_mineimator_projects() -> dict[str, Any]:
    """List every .miproject under the folder enabled in the desktop bridge."""
    try:
        return {"ok": True, "projects": scoped_projects()}
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

@mcp.tool()
def get_project_overview(project_path: str) -> dict[str, Any]:
    """Inspect a .miproject safely before any edit. Always call this first."""
    try: return _engine(project_path).overview()
    except ProjectValidationError as exc: return {"ok": False, "error": str(exc)}

@mcp.tool()
def create_project(project_path: str, template_path: str, name: str | None = None) -> dict[str, Any]:
    """Create a new .miproject by copying a known-good version-matched template.

    Pass an empty Mine-imator project saved by the same Mine-imator version.
    This avoids guessing undocumented JSON schema fields.
    """
    try:
        created = ProjectEngine.create_from_template(scoped_project(project_path), scoped_project(template_path), name)
        return {"ok": True, "project": str(created.path), "note": "Project created from the supplied Mine-imator template. Inspect it before editing."}
    except ProjectValidationError as exc: return {"ok": False, "error": str(exc)}

@mcp.tool()
def build_scene_plan(project_path: str, plan: dict[str, Any]) -> dict[str, Any]:
    """Atomically apply append/upsert/patch/remove operations. A failed plan writes nothing."""
    try: return _engine(project_path).apply_plan(plan)
    except ProjectValidationError as exc: return {"ok": False, "error": str(exc)}

@mcp.tool()
def validate_project(project_path: str) -> dict[str, Any]:
    """Check known Mine-imator timeline-parent and camera-reference hazards without writing."""
    try:
        result = _engine(project_path).validate()
        return {"ok": not result["errors"], **result}
    except ProjectValidationError as exc: return {"ok": False, "error": str(exc)}

@mcp.tool()
def import_project_asset(project_path: str, asset_path: str, destination_name: str | None = None) -> dict[str, Any]:
    """Copy an approved sound or image into a project's mineimator_ai_assets folder.

    Then inspect the project's existing resource/audio records and attach the
    returned relative path with build_scene_plan; the exact JSON schema varies.
    """
    try:
        return {"ok": True, **_engine(project_path).import_asset(scoped_asset(asset_path), destination_name)}
    except (ProjectValidationError, ValueError) as exc: return {"ok": False, "error": str(exc)}

@mcp.tool()
def undo_last_change(project_path: str) -> dict[str, Any]:
    """Restore the newest automatic backup for a project."""
    try: return {"ok": True, "restored": str(_engine(project_path).undo_last_change())}
    except ProjectValidationError as exc: return {"ok": False, "error": str(exc)}

@mcp.tool()
def get_server_status() -> dict[str, Any]:
    """Return transport and process information for this foreground server."""
    return {"status": "running", "transport": "stdio", "pid": os.getpid(), "web_ui": False, "implementation": "FastMCP" if USING_FASTMCP else "built-in MCP compatibility mode", "cwd": str(Path.cwd())}

def run() -> None:
    mcp.run(transport="stdio")
