import json
import shutil
from pathlib import Path
import pytest
from mineimator_mcp.engine import ProjectEngine, ProjectValidationError

@pytest.fixture
def project(tmp_path: Path) -> Path:
    target = tmp_path / "scene.miproject"
    shutil.copy(Path(__file__).parent / "fixtures" / "sample.miproject", target)
    return target

def test_plan_preserves_unknown_data_and_creates_backup(project):
    engine = ProjectEngine(project)
    result = engine.apply_plan({"operations": [{"op": "patch", "path": "$.objects", "id": "hero", "value": {"name": "Animated Hero", "alpha": 0.8}}]})
    written = json.loads(project.read_text())
    assert result["ok"]
    assert written["unknown_plugin_data"] == {"opaque": [1, 2, 3]}
    assert written["objects"][0]["skin"] == "hero.png"
    assert written["objects"][0]["alpha"] == 0.8
    assert Path(result["backup"]).is_file()

def test_invalid_transaction_does_not_write(project):
    before = project.read_bytes()
    engine = ProjectEngine(project)
    with pytest.raises(ProjectValidationError):
        engine.apply_plan({"operations": [{"op": "append", "path": "$.objects", "value": {"id": "ok"}}, {"op": "patch", "path": "$.objects", "id": "missing", "value": {"x": 1}}]})
    assert project.read_bytes() == before

def test_external_change_is_rejected(project):
    engine = ProjectEngine(project)
    engine.load()
    project.write_text('{"changed_elsewhere": true}')
    with pytest.raises(ProjectValidationError, match="changed on disk"):
        engine.apply_plan({"operations": []})

def test_undo_restores_prior_version(project):
    engine = ProjectEngine(project)
    original = project.read_bytes()
    engine.apply_plan({"operations": [{"op": "patch", "path": "$.objects", "id": "hero", "value": {"name": "Changed"}}]})
    engine.undo_last_change()
    assert json.loads(project.read_text()) == json.loads(original)

def test_import_asset_copies_real_audio_without_overwriting(project, tmp_path):
    sound = tmp_path / "footstep.mp3"
    sound.write_bytes(b"not-a-real-mp3-but-a-safe-fixture")
    result = ProjectEngine(project).import_asset(sound)
    copied = project.parent / result["project_relative_path"]
    assert copied.read_bytes() == sound.read_bytes()
    with pytest.raises(ProjectValidationError, match="not overwritten"):
        ProjectEngine(project).import_asset(sound)

def test_validation_rejects_broken_timeline_parent(project):
    data = json.loads(project.read_text())
    data["timelines"] = [{"id": "child", "parent": "not-present"}]
    project.write_text(json.dumps(data))
    result = ProjectEngine(project).validate()
    assert result["errors"]
