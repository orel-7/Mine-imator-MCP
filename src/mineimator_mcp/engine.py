"""Non-destructive JSON project editing primitives.

Mine-imator project layouts vary between versions.  This module deliberately
edits only documented containers selected by a plan, retaining every other key.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ProjectValidationError(ValueError):
    """A request cannot safely be applied to the selected project."""


def _json_bytes(data: Any) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False).encode("utf-8") + b"\n"


def _fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ProjectEngine:
    """Loads one project and writes it only after an optimistic-concurrency check."""

    def __init__(self, project_path: str | Path):
        self.path = Path(project_path).expanduser().resolve()
        if self.path.suffix.lower() != ".miproject":
            raise ProjectValidationError("Project path must end in .miproject")
        self.data: dict[str, Any] | None = None
        self.loaded_fingerprint: str | None = None

    def load(self) -> dict[str, Any]:
        if not self.path.is_file():
            raise ProjectValidationError(f"Project file not found: {self.path}")
        try:
            parsed = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProjectValidationError(f"Unable to read valid project JSON: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ProjectValidationError("The .miproject root must be a JSON object")
        self.data, self.loaded_fingerprint = parsed, _fingerprint(self.path)
        return self.data

    @classmethod
    def create_from_template(cls, destination: str | Path, template: str | Path, name: str | None = None) -> "ProjectEngine":
        """Create a project by copying a known-good Mine-imator template.

        A version-specific template is essential: Mine-imator has no stable,
        public JSON schema that allows a safe blank project to be invented.
        """
        destination_path = Path(destination).expanduser().resolve()
        template_path = Path(template).expanduser().resolve()
        if destination_path.suffix.lower() != ".miproject" or template_path.suffix.lower() != ".miproject":
            raise ProjectValidationError("Destination and template must both end in .miproject")
        if destination_path.exists():
            raise ProjectValidationError(f"Destination already exists: {destination_path}")
        if not template_path.is_file():
            raise ProjectValidationError(f"Template file not found: {template_path}")
        try:
            data = json.loads(template_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProjectValidationError(f"Template is not valid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ProjectValidationError("Template root must be a JSON object")
        if name:
            # Only alter a conventional root name field when it already exists;
            # otherwise retain version/plugin-defined metadata exactly.
            for key in ("name", "Name", "project_name"):
                if key in data:
                    data[key] = name
                    break
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        destination_path.write_bytes(_json_bytes(data))
        created = cls(destination_path)
        created.load()
        return created

    def _require_loaded(self) -> dict[str, Any]:
        return self.data if self.data is not None else self.load()

    def _backup_dir(self) -> Path:
        return self.path.parent / ".mineimator_ai_backups"

    def save(self, data: dict[str, Any] | None = None) -> Path:
        """Back up then atomically save, refusing an externally changed source."""
        source = data if data is not None else self._require_loaded()
        if self.loaded_fingerprint and _fingerprint(self.path) != self.loaded_fingerprint:
            raise ProjectValidationError("Project changed on disk after it was loaded. Reload and retry; nothing was written.")
        backup_dir = self._backup_dir()
        backup_dir.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        backup = backup_dir / f"{self.path.stem}_{stamp}.miproject"
        shutil.copy2(self.path, backup)
        temporary = self.path.with_suffix(self.path.suffix + ".mineimator-ai.tmp")
        try:
            temporary.write_bytes(_json_bytes(source))
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)
        self.data, self.loaded_fingerprint = source, _fingerprint(self.path)
        return backup

    def undo_last_change(self) -> Path:
        # Establish a fresh fingerprint first, so an external modification is
        # never silently overwritten by an undo request.
        self.load()
        backups = sorted(self._backup_dir().glob(f"{self.path.stem}_*.miproject"), key=lambda p: p.stat().st_mtime)
        if not backups:
            raise ProjectValidationError("No Mine-imator AI backup is available for this project")
        backup = backups[-1]
        # Undo itself has a backup, so undo is recoverable too.
        self.save(json.loads(backup.read_text(encoding="utf-8-sig")))
        return backup

    def overview(self) -> dict[str, Any]:
        data = self._require_loaded()
        found: list[dict[str, Any]] = []
        keyframe_ranges: list[dict[str, Any]] = []

        def walk(value: Any, path: str = "$") -> None:
            if isinstance(value, dict):
                found.append({"path": path, "keys": list(value)[:24]})
                for key, child in value.items():
                    if isinstance(child, list) and re.search(r"keyframe", key, re.I):
                        frames = [x.get("frame") for x in child if isinstance(x, dict) and isinstance(x.get("frame"), (int, float))]
                        keyframe_ranges.append({"path": f"{path}.{key}", "count": len(child), "start": min(frames) if frames else None, "end": max(frames) if frames else None})
                    walk(child, f"{path}.{key}")
            elif isinstance(value, list):
                for i, child in enumerate(value[:100]):
                    walk(child, f"{path}[{i}]")
        walk(data)
        lower = json.dumps(data, ensure_ascii=False).lower()
        containers = self._interesting_containers(data)
        return {
            "project": str(self.path),
            "root_keys": list(data),
            "metadata": {k: v for k, v in data.items() if re.search(r"version|fps|tempo|name|author", k, re.I)},
            "containers": containers,
            "object_count": sum(len(v) for v in containers.values() if isinstance(v, list)),
            "has_cameras": "camera" in lower,
            "has_lights": "light" in lower,
            "keyframe_ranges": keyframe_ranges,
            "structure_samples": found[:80],
            "editing_note": "Unknown keys are retained. Use container paths reported here in scene plans when the default differs.",
        }

    def _interesting_containers(self, data: dict[str, Any]) -> dict[str, list[str]]:
        output: dict[str, list[str]] = {}
        def walk(value: Any, path: str = "$") -> None:
            if isinstance(value, dict):
                for key, child in value.items():
                    next_path = f"{path}.{key}"
                    if isinstance(child, list) and re.search(r"object|timeline|camera|light|skin|resource|texture|keyframe", key, re.I):
                        output[next_path] = [str(x.get("name", x.get("id", i))) if isinstance(x, dict) else str(i) for i, x in enumerate(child[:50])]
                    walk(child, next_path)
            elif isinstance(value, list):
                for i, child in enumerate(value[:100]): walk(child, f"{path}[{i}]")
        walk(data)
        return output

    @staticmethod
    def _at_path(root: dict[str, Any], path: str, create: bool = False) -> Any:
        if not path.startswith("$."):
            raise ProjectValidationError("Paths must start with '$.' (example: $.objects)")
        node: Any = root
        for segment in path[2:].split("."):
            if not segment or "[" in segment or "]" in segment:
                raise ProjectValidationError("Only simple dot paths are supported in mutation plans")
            if not isinstance(node, dict): raise ProjectValidationError(f"{path}: parent is not an object")
            if segment not in node:
                if not create: raise ProjectValidationError(f"Container does not exist: {path}")
                node[segment] = []
            node = node[segment]
        return node

    def apply_plan(self, plan: dict[str, Any]) -> dict[str, Any]:
        """Validate all operations against a copy, then make a single safe write."""
        if not isinstance(plan, dict) or not isinstance(plan.get("operations"), list):
            raise ProjectValidationError("Plan must be an object with an operations list")
        working = copy.deepcopy(self._require_loaded())
        changes: list[str] = []
        for index, op in enumerate(plan["operations"]):
            if not isinstance(op, dict): raise ProjectValidationError(f"Operation {index} must be an object")
            kind, path = op.get("op"), op.get("path")
            if kind not in {"append", "upsert", "patch", "remove"} or not isinstance(path, str):
                raise ProjectValidationError(f"Operation {index}: op must be append/upsert/patch/remove and path is required")
            target = self._at_path(working, path, create=bool(op.get("create_container")))
            if not isinstance(target, list): raise ProjectValidationError(f"Operation {index}: {path} is not a list")
            identity = op.get("id_field", "id")
            value = op.get("value")
            matches = [i for i, item in enumerate(target) if isinstance(item, dict) and item.get(identity) == op.get("id")]
            if kind == "append":
                if not isinstance(value, dict): raise ProjectValidationError(f"Operation {index}: append value must be an object")
                target.append(value)
            elif kind == "upsert":
                if not isinstance(value, dict) or op.get("id") is None: raise ProjectValidationError(f"Operation {index}: upsert needs id and object value")
                value = {**value, identity: op["id"]}
                if matches: target[matches[0]] = {**target[matches[0]], **value}
                else: target.append(value)
            elif kind == "patch":
                if len(matches) != 1 or not isinstance(value, dict): raise ProjectValidationError(f"Operation {index}: patch needs one matching id and object value")
                target[matches[0]].update(value)
            elif kind == "remove":
                if len(matches) != 1: raise ProjectValidationError(f"Operation {index}: remove needs one matching id")
                target.pop(matches[0])
            changes.append(f"{kind} {path}")
        validation = self.validate(working)
        if validation["errors"]:
            raise ProjectValidationError("Project validation failed: " + "; ".join(validation["errors"]))
        backup = self.save(working)
        return {"ok": True, "operations": changes, "backup": str(backup), "warnings": validation["warnings"], "reload_note": "Reload or reopen this project in Mine-imator to see external edits."}

    def validate(self, data: dict[str, Any] | None = None) -> dict[str, list[str]]:
        """Check the Mine-imator reference patterns observed in existing projects.

        This does not impose a full undocumented schema; it only checks parent
        timeline references when a conventional root ``timelines`` list exists.
        """
        root = data if data is not None else self._require_loaded()
        errors: list[str] = []
        warnings: list[str] = []
        timelines = root.get("timelines")
        if isinstance(timelines, list):
            ids = {item.get("id") for item in timelines if isinstance(item, dict) and item.get("id") is not None}
            for index, item in enumerate(timelines):
                if not isinstance(item, dict):
                    continue
                parent = item.get("parent")
                if parent not in (None, "root") and parent not in ids:
                    errors.append(f"timelines[{index}].parent references missing id {parent!r}")
        project = root.get("project")
        if isinstance(project, dict):
            for key in ("view_main_camera", "view_second_camera"):
                value = project.get(key)
                if isinstance(value, int) and value < -1:
                    warnings.append(f"project.{key} is {value}; -1 is the safe no-camera sentinel used by tested Mine-imator projects")
        return {"errors": errors, "warnings": warnings}

    def import_asset(self, source: str | Path, destination_name: str | None = None) -> dict[str, str]:
        """Copy an approved local asset alongside a project without overwriting files."""
        origin = Path(source).resolve()
        if origin.suffix.lower() not in {".mp3", ".wav", ".ogg", ".flac", ".png", ".jpg", ".jpeg"}:
            raise ProjectValidationError("Supported assets are audio files (mp3/wav/ogg/flac) and images (png/jpg/jpeg)")
        name = destination_name or origin.name
        if Path(name).name != name:
            raise ProjectValidationError("destination_name must be a file name, not a path")
        assets = self.path.parent / "mineimator_ai_assets"
        assets.mkdir(exist_ok=True)
        destination = assets / name
        if destination.exists():
            raise ProjectValidationError(f"Asset already exists and was not overwritten: {destination}")
        shutil.copy2(origin, destination)
        return {"asset_path": str(destination), "project_relative_path": destination.relative_to(self.path.parent).as_posix()}
