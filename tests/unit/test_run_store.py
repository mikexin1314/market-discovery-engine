"""Storage and schema-validation checks using only temporary run directories."""

import copy
import json
from pathlib import Path

import pytest

from market_discovery.storage import run_store as run_store_module
from market_discovery.storage.run_store import RunStore
from market_discovery.validation.schema_validator import (
    SchemaValidationError,
    validate_against_schema,
)


SCHEMAS_ROOT = Path(__file__).resolve().parents[2] / "schemas"


@pytest.fixture
def research_run() -> dict:
    return {
        "research_run_id": "run-001",
        "schema_version": "0.1",
        "scenario_snapshot_id": "snapshot-001",
        "research_scope": {"language": "zh"},
        "run_status": "CREATED",
        "current_stage": "S00_CREATE_RUN",
        "created_at": "2026-09-25T10:00:00Z",
        "updated_at": "2026-09-25T10:00:00Z",
    }


@pytest.fixture
def scenario_snapshot() -> dict:
    return {
        "scenario_snapshot_id": "snapshot-001",
        "schema_version": "0.1",
        "captured_at": "2026-09-25T10:00:00Z",
        "source_domain": "客服",
        "source_task_map_run_id": "task-map-run-1",
        "source_capability_run_id": "capability-run-1",
        "source_scenario_run_id": "scenario-run-1",
        "scenario_id": "scenario-1",
        "run_id": "scenario-run-1",
        "atomic_task_id": "atomic-task-1",
        "role": "客服专员",
        "trigger_context": "A customer sends a request.",
        "goal": "Summarize the request.",
        "work_task": "Create an intake summary.",
        "input": ["Customer message"],
        "work_actions": ["Read the message"],
        "ai_intervention": "Draft a summary.",
        "ai_capabilities": ["读取", "生成"],
        "output": ["Request summary"],
        "human_review": "Review the draft for accuracy.",
        "source_node_path": ["Customer service", "Intake", "Summary"],
        "prompt_version": "v1",
        "validation_status": "completed",
    }


@pytest.fixture
def store(tmp_path: Path) -> RunStore:
    return RunStore(runs_root=tmp_path / "runs", schemas_root=SCHEMAS_ROOT)


def test_schema_validator_accepts_valid_run_without_mutation(research_run: dict) -> None:
    original = copy.deepcopy(research_run)
    validate_against_schema(research_run, "research_run.schema.json", SCHEMAS_ROOT)
    assert research_run == original


def test_schema_validator_reports_schema_path_and_message(research_run: dict) -> None:
    research_run["run_status"] = "INVALID"
    with pytest.raises(SchemaValidationError) as exc_info:
        validate_against_schema(research_run, "research_run.schema.json", SCHEMAS_ROOT)
    message = str(exc_info.value)
    assert "research_run.schema.json" in message
    assert "run_status" in message
    assert "INVALID" in message


def test_schema_validator_uses_format_checker(research_run: dict) -> None:
    research_run["created_at"] = "yesterday"
    with pytest.raises(SchemaValidationError, match="created_at"):
        validate_against_schema(research_run, "research_run.schema.json", SCHEMAS_ROOT)


def test_schema_validator_requires_draft_2020_12(tmp_path: Path, research_run: dict) -> None:
    schema = json.loads((SCHEMAS_ROOT / "research_run.schema.json").read_text(encoding="utf-8"))
    schema["$schema"] = "https://json-schema.org/draft/2019-09/schema"
    (tmp_path / "research_run.schema.json").write_text(json.dumps(schema), encoding="utf-8")
    with pytest.raises(ValueError, match="Draft 2020-12"):
        validate_against_schema(research_run, "research_run.schema.json", tmp_path)


def test_create_run_writes_both_files_and_loads_equal_data(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    run_file = run_dir / "research_run.json"
    snapshot_file = run_dir / "00_input" / "scenario_snapshot.json"
    assert run_file.is_file()
    assert snapshot_file.is_file()
    assert store.load_research_run("run-001") == research_run
    assert store.load_scenario_snapshot("run-001") == scenario_snapshot
    assert run_file.read_bytes().endswith(b"\n")
    assert snapshot_file.read_bytes().endswith(b"\n")
    assert "客服" in snapshot_file.read_text(encoding="utf-8")
    assert "\\u5ba2" not in snapshot_file.read_text(encoding="utf-8")


def test_create_run_rejects_snapshot_reference_mismatch_without_directory(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    scenario_snapshot["scenario_snapshot_id"] = "another-snapshot"
    with pytest.raises(ValueError, match="scenario_snapshot_id"):
        store.create_run(research_run, scenario_snapshot)
    assert not (store.runs_root / "run-001").exists()


def test_invalid_research_run_creates_no_directory(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    research_run["run_status"] = "INVALID"
    with pytest.raises(SchemaValidationError):
        store.create_run(research_run, scenario_snapshot)
    assert not (store.runs_root / "run-001").exists()


def test_invalid_snapshot_creates_no_directory(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    scenario_snapshot["input"] = "wrong type"
    with pytest.raises(SchemaValidationError):
        store.create_run(research_run, scenario_snapshot)
    assert not (store.runs_root / "run-001").exists()


def test_duplicate_create_does_not_overwrite_files(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    run_file = run_dir / "research_run.json"
    snapshot_file = run_dir / "00_input" / "scenario_snapshot.json"
    original_run = run_file.read_bytes()
    original_snapshot = snapshot_file.read_bytes()
    research_run["run_status"] = "ACTIVE"
    with pytest.raises(FileExistsError, match="already exists"):
        store.create_run(research_run, scenario_snapshot)
    assert run_file.read_bytes() == original_run
    assert snapshot_file.read_bytes() == original_snapshot


@pytest.mark.parametrize("run_id", ["..", "../escape", "run/other", "run\\other", "/absolute", "C:\\absolute", "research..001"])
def test_create_rejects_unsafe_run_id(
    store: RunStore, research_run: dict, scenario_snapshot: dict, run_id: str
) -> None:
    research_run["research_run_id"] = run_id
    with pytest.raises(ValueError, match="Unsafe research_run_id"):
        store.create_run(research_run, scenario_snapshot)
    assert not store.runs_root.exists()


@pytest.mark.parametrize("run_id", ["run-001", "abc_123", "research.001"])
def test_create_allows_ordinary_run_id(
    store: RunStore, research_run: dict, scenario_snapshot: dict, run_id: str
) -> None:
    research_run["research_run_id"] = run_id
    assert store.create_run(research_run, scenario_snapshot).is_dir()


def test_save_research_run_updates_atomically_without_changing_snapshot(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    snapshot_file = run_dir / "00_input" / "scenario_snapshot.json"
    original_snapshot = snapshot_file.read_bytes()
    research_run["run_status"] = "ACTIVE"
    research_run["updated_at"] = "2026-09-25T11:00:00Z"
    store.save_research_run("run-001", research_run)
    assert store.load_research_run("run-001") == research_run
    assert json.loads((run_dir / "research_run.json").read_text(encoding="utf-8")) == research_run
    assert snapshot_file.read_bytes() == original_snapshot


def test_save_rejects_payload_run_id_mismatch(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    store.create_run(research_run, scenario_snapshot)
    research_run["research_run_id"] = "another-run"
    with pytest.raises(ValueError, match="does not match"):
        store.save_research_run("run-001", research_run)
    assert store.load_research_run("run-001")["research_run_id"] == "run-001"


def test_load_research_run_fails_on_broken_json(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    (run_dir / "research_run.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON"):
        store.load_research_run("run-001")


def test_load_research_run_fails_on_schema_invalid_json(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    research_run["run_status"] = "INVALID"
    (run_dir / "research_run.json").write_text(json.dumps(research_run), encoding="utf-8")
    with pytest.raises(SchemaValidationError, match="run_status"):
        store.load_research_run("run-001")


def test_load_snapshot_fails_on_schema_invalid_json(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    scenario_snapshot["input"] = "wrong type"
    (run_dir / "00_input" / "scenario_snapshot.json").write_text(
        json.dumps(scenario_snapshot), encoding="utf-8"
    )
    with pytest.raises(SchemaValidationError, match="input"):
        store.load_scenario_snapshot("run-001")


def test_load_snapshot_fails_on_broken_json(
    store: RunStore, research_run: dict, scenario_snapshot: dict
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    (run_dir / "00_input" / "scenario_snapshot.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON"):
        store.load_scenario_snapshot("run-001")


@pytest.mark.parametrize("method", ["load_research_run", "load_scenario_snapshot"])
def test_load_missing_run_fails_clearly(store: RunStore, method: str) -> None:
    with pytest.raises(FileNotFoundError, match="Run Store file not found"):
        getattr(store, method)("missing-run")


def test_create_failure_removes_only_new_run_directory(
    store: RunStore, research_run: dict, scenario_snapshot: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    existing = store.create_run(research_run, scenario_snapshot)
    existing_run_bytes = (existing / "research_run.json").read_bytes()
    research_run["research_run_id"] = "run-002"
    original_write = run_store_module._atomic_write_json

    def fail_on_snapshot(path: Path, document: dict) -> None:
        if path.name == "scenario_snapshot.json":
            raise OSError("simulated snapshot write failure")
        original_write(path, document)

    monkeypatch.setattr(run_store_module, "_atomic_write_json", fail_on_snapshot)
    with pytest.raises(OSError, match="simulated"):
        store.create_run(research_run, scenario_snapshot)
    assert not (store.runs_root / "run-002").exists()
    assert (existing / "research_run.json").read_bytes() == existing_run_bytes


def test_failed_atomic_replace_preserves_old_research_run(
    store: RunStore, research_run: dict, scenario_snapshot: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = store.create_run(research_run, scenario_snapshot)
    run_file = run_dir / "research_run.json"
    original_bytes = run_file.read_bytes()
    real_replace = run_store_module.os.replace

    def fail_replace(source: Path, destination: Path) -> None:
        if destination == run_file:
            raise OSError("simulated replace failure")
        real_replace(source, destination)

    monkeypatch.setattr(run_store_module.os, "replace", fail_replace)
    research_run["run_status"] = "ACTIVE"
    with pytest.raises(OSError, match="simulated"):
        store.save_research_run("run-001", research_run)
    assert run_file.read_bytes() == original_bytes
    assert json.loads(run_file.read_text(encoding="utf-8"))["run_status"] == "CREATED"
    assert list(run_dir.glob(".research_run.json.*.tmp")) == []
