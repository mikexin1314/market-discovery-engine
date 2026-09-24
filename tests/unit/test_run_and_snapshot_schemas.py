"""Shape checks for the frozen Research Run and Scenario Snapshot contracts."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker, ValidationError


SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schemas"


def _validator(filename: str) -> Draft202012Validator:
    schema = json.loads((SCHEMA_DIR / filename).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["$id"]
    assert schema["additionalProperties"] is False
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.fixture
def snapshot() -> dict:
    # Mirrors the observed V0.1 types without copying the upstream file.
    return {
        "scenario_snapshot_id": "snapshot-1",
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
def research_run() -> dict:
    return {
        "research_run_id": "research-run-1",
        "schema_version": "0.1",
        "scenario_snapshot_id": "snapshot-1",
        "research_scope": {"language": "zh"},
        "run_status": "CREATED",
        "current_stage": "S00_CREATE_RUN",
        "created_at": "2026-09-25T10:00:00Z",
        "updated_at": "2026-09-25T10:00:00Z",
    }


def test_minimal_snapshot_is_valid(snapshot: dict) -> None:
    _validator("scenario_snapshot.schema.json").validate(snapshot)


@pytest.mark.parametrize("field", ["input", "output", "source_node_path"])
def test_snapshot_rejects_string_instead_of_array(snapshot: dict, field: str) -> None:
    snapshot[field] = "wrong type"
    with pytest.raises(ValidationError):
        _validator("scenario_snapshot.schema.json").validate(snapshot)


@pytest.mark.parametrize("field", ["source_scenario_run_id", "scenario_id"])
def test_snapshot_requires_identifier(snapshot: dict, field: str) -> None:
    del snapshot[field]
    with pytest.raises(ValidationError):
        _validator("scenario_snapshot.schema.json").validate(snapshot)


def test_snapshot_rejects_extra_field(snapshot: dict) -> None:
    snapshot["evidence"] = []
    with pytest.raises(ValidationError):
        _validator("scenario_snapshot.schema.json").validate(snapshot)


@pytest.mark.parametrize(
    "field", ["input", "work_actions", "ai_capabilities", "output", "source_node_path"]
)
def test_snapshot_rejects_empty_upstream_array(snapshot: dict, field: str) -> None:
    snapshot[field] = []
    with pytest.raises(ValidationError):
        _validator("scenario_snapshot.schema.json").validate(snapshot)


def test_minimal_research_run_is_valid(research_run: dict) -> None:
    _validator("research_run.schema.json").validate(research_run)


@pytest.mark.parametrize(
    "field,value", [("run_status", "PENDING"), ("current_stage", "S14_UNKNOWN")]
)
def test_research_run_rejects_invalid_enum(research_run: dict, field: str, value: str) -> None:
    research_run[field] = value
    with pytest.raises(ValidationError):
        _validator("research_run.schema.json").validate(research_run)


def test_research_run_requires_snapshot_id(research_run: dict) -> None:
    del research_run["scenario_snapshot_id"]
    with pytest.raises(ValidationError):
        _validator("research_run.schema.json").validate(research_run)


def test_research_scope_requires_language(research_run: dict) -> None:
    research_run["research_scope"] = {}
    with pytest.raises(ValidationError):
        _validator("research_run.schema.json").validate(research_run)


def test_research_scope_rejects_extra_field(research_run: dict) -> None:
    research_run["research_scope"]["country_code"] = "CN"
    with pytest.raises(ValidationError):
        _validator("research_run.schema.json").validate(research_run)


@pytest.mark.parametrize("field", ["created_at", "updated_at", "completed_at"])
def test_research_run_rejects_invalid_timestamp(research_run: dict, field: str) -> None:
    research_run[field] = "yesterday"
    with pytest.raises(ValidationError):
        _validator("research_run.schema.json").validate(research_run)


def test_research_run_rejects_extra_field(research_run: dict) -> None:
    research_run["claims"] = []
    with pytest.raises(ValidationError):
        _validator("research_run.schema.json").validate(research_run)
