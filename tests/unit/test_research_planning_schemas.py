"""Draft 2020-12 contracts for the M2 research planning records."""

import copy
import json
from pathlib import Path

import pytest

from market_discovery.validation.schema_validator import (
    SchemaValidationError,
    validate_against_schema,
)


SCHEMAS = Path(__file__).resolve().parents[2] / "schemas"


@pytest.fixture
def seed() -> dict:
    return {
        "seed_id": "seed-001",
        "research_run_id": "run-001",
        "scenario_snapshot_id": "snapshot-001",
        "schema_version": "0.1",
        "seed_version": "0.1",
        "created_at": "2026-09-25T10:00:00Z",
        "research_objective": "Investigate a customer-support work scenario.",
        "audience_hypotheses": [{
            "audience_hypothesis_id": "audience-hyp-001",
            "label": "Support agents",
            "work_context": "Handling customer requests",
            "relevance_reason": "They may perform the workflow.",
            "origin": "MODEL_GENERATED",
            "status": "HYPOTHESIS",
        }],
        "pain_hypotheses": [{
            "pain_hypothesis_id": "pain-hyp-001",
            "audience_hypothesis_ids": ["audience-hyp-001"],
            "pain_statement": "Manual summary work may take time.",
            "work_context": "After complex conversations",
            "pain_type": "TIME_COST",
            "origin": "MODEL_GENERATED",
            "status": "HYPOTHESIS",
        }],
        "workaround_hypotheses": [],
        "solution_category_hypotheses": [],
        "research_questions": [{
            "research_question_id": "question-001",
            "question": "Do agents actually summarize cases manually?",
            "target_hypothesis_refs": ["audience-hyp-001", "pain-hyp-001"],
            "evidence_needed": "First-person workflow evidence",
        }],
    }


@pytest.fixture
def task() -> dict:
    return {
        "research_task_id": "task-001",
        "research_run_id": "run-001",
        "claim_id": "claim-001",
        "schema_version": "0.1",
        "task_type": "PAIN_RESEARCH",
        "research_question": "Do agents incur manual summary time cost?",
        "target_evidence_types": ["PAIN", "WORKFLOW"],
        "evidence_requirement": "Direct work experience",
        "preferred_source_types": ["USER_REVIEW", "COMMUNITY_POST"],
        "preferred_directness": "DIRECT_PREFERRED",
        "search_round": "DISCOVERY",
        "success_condition": "Relevant evidence is found.",
        "task_status": "PENDING",
        "created_at": "2026-09-25T10:00:00Z",
    }


@pytest.fixture
def query() -> dict:
    return {
        "query_id": "query-001",
        "research_run_id": "run-001",
        "research_task_id": "task-001",
        "claim_id": "claim-001",
        "schema_version": "0.1",
        "query_text": "customer support manual case summary time",
        "query_intent": "FIND_TIME_COST",
        "target_source_types": ["USER_REVIEW", "COMMUNITY_POST"],
        "language": "en",
        "query_origin": "TEMPLATE",
        "query_status": "PLANNED",
        "created_at": "2026-09-25T10:00:00Z",
    }


def _validate(instance: dict, name: str) -> None:
    validate_against_schema(instance, name, SCHEMAS)


def _schema(name: str) -> dict:
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "fixture_name,schema_name",
    [
        ("seed", "market_research_seed.schema.json"),
        ("task", "research_task.schema.json"),
        ("query", "search_query.schema.json"),
    ],
)
def test_minimal_valid_record_passes(request: pytest.FixtureRequest, fixture_name: str, schema_name: str) -> None:
    _validate(request.getfixturevalue(fixture_name), schema_name)


@pytest.mark.parametrize("field", ["audience_hypotheses", "pain_hypotheses", "research_questions"])
def test_seed_requires_nonempty_core_arrays(seed: dict, field: str) -> None:
    seed[field] = []
    with pytest.raises(SchemaValidationError):
        _validate(seed, "market_research_seed.schema.json")


def test_seed_allows_empty_workaround_and_solution_arrays(seed: dict) -> None:
    assert seed["workaround_hypotheses"] == seed["solution_category_hypotheses"] == []
    _validate(seed, "market_research_seed.schema.json")


def test_seed_rejects_invalid_pain_type(seed: dict) -> None:
    seed["pain_hypotheses"][0]["pain_type"] = "UNKNOWN"
    with pytest.raises(SchemaValidationError):
        _validate(seed, "market_research_seed.schema.json")


@pytest.mark.parametrize("collection", ["audience_hypotheses", "pain_hypotheses"])
def test_seed_rejects_claim_status_in_hypothesis(seed: dict, collection: str) -> None:
    seed[collection][0]["status"] = "SUPPORTED"
    with pytest.raises(SchemaValidationError):
        _validate(seed, "market_research_seed.schema.json")


def test_seed_rejects_empty_audience_references(seed: dict) -> None:
    seed["pain_hypotheses"][0]["audience_hypothesis_ids"] = []
    with pytest.raises(SchemaValidationError):
        _validate(seed, "market_research_seed.schema.json")


def test_seed_rejects_duplicate_audience_references(seed: dict) -> None:
    seed["pain_hypotheses"][0]["audience_hypothesis_ids"] = ["audience-hyp-001"] * 2
    with pytest.raises(SchemaValidationError):
        _validate(seed, "market_research_seed.schema.json")


def _populate_optional_hypotheses(seed: dict) -> None:
    seed["workaround_hypotheses"] = [{
        "workaround_hypothesis_id": "workaround-hyp-001",
        "audience_hypothesis_ids": ["audience-hyp-001"],
        "description": "Agents may use templates.",
        "workaround_type": "TEMPLATE",
        "work_context": "After complex conversations",
        "origin": "HUMAN",
        "status": "DEFERRED",
    }]
    seed["solution_category_hypotheses"] = [{
        "solution_category_hypothesis_id": "solution-hyp-001",
        "category_name": "Support workflow software",
        "description": "A possible category to investigate.",
        "scenario_coverage_hypothesis": "It may support case summaries.",
        "origin": "MODEL_GENERATED",
        "status": "HYPOTHESIS",
        "target_audience_refs": ["audience-hyp-001"],
    }]


def test_seed_accepts_populated_optional_hypotheses(seed: dict) -> None:
    _populate_optional_hypotheses(seed)
    _validate(seed, "market_research_seed.schema.json")


@pytest.mark.parametrize("collection", ["workaround_hypotheses", "solution_category_hypotheses"])
def test_seed_rejects_unknown_nested_field(seed: dict, collection: str) -> None:
    _populate_optional_hypotheses(seed)
    seed[collection][0]["payment_verified"] = True
    with pytest.raises(SchemaValidationError):
        _validate(seed, "market_research_seed.schema.json")


@pytest.mark.parametrize("field,value", [("task_type", "UNKNOWN"), ("preferred_directness", "MAYBE"), ("search_round", "LATER"), ("task_status", "INSUFFICIENT")])
def test_task_rejects_invalid_enums(task: dict, field: str, value: str) -> None:
    task[field] = value
    with pytest.raises(SchemaValidationError):
        _validate(task, "research_task.schema.json")


def test_task_rejects_unknown_evidence_type(task: dict) -> None:
    task["target_evidence_types"] = ["UNKNOWN"]
    with pytest.raises(SchemaValidationError):
        _validate(task, "research_task.schema.json")


@pytest.mark.parametrize("field", ["target_evidence_types", "preferred_source_types"])
def test_task_rejects_empty_required_arrays(task: dict, field: str) -> None:
    task[field] = []
    with pytest.raises(SchemaValidationError):
        _validate(task, "research_task.schema.json")


@pytest.mark.parametrize("budget_field", ["max_query_variants", "max_candidate_sources", "max_sources_opened", "max_search_rounds"])
def test_task_rejects_budget_below_one(task: dict, budget_field: str) -> None:
    task["research_budget"] = {budget_field: 0}
    with pytest.raises(SchemaValidationError):
        _validate(task, "research_task.schema.json")


def test_task_accepts_positive_budget_without_defaults(task: dict) -> None:
    task["research_budget"] = {"max_query_variants": 2}
    before = copy.deepcopy(task)
    _validate(task, "research_task.schema.json")
    assert task == before


def test_task_rejects_invalid_completion_reason(task: dict) -> None:
    task["completion_reason"] = "INSUFFICIENT"
    with pytest.raises(SchemaValidationError):
        _validate(task, "research_task.schema.json")


@pytest.mark.parametrize("field,value", [("query_text", ""), ("query_intent", "GENERAL_SEARCH"), ("query_origin", "SEARCH"), ("query_status", "DONE")])
def test_query_rejects_invalid_required_value(query: dict, field: str, value: str) -> None:
    query[field] = value
    with pytest.raises(SchemaValidationError):
        _validate(query, "search_query.schema.json")


def test_query_rejects_empty_target_sources(query: dict) -> None:
    query["target_source_types"] = []
    with pytest.raises(SchemaValidationError):
        _validate(query, "search_query.schema.json")


def test_query_rejects_invalid_executed_at_with_format_checker(query: dict) -> None:
    query["executed_at"] = "yesterday"
    with pytest.raises(SchemaValidationError):
        _validate(query, "search_query.schema.json")


@pytest.mark.parametrize(
    "fixture_name,schema_name",
    [
        ("seed", "market_research_seed.schema.json"),
        ("task", "research_task.schema.json"),
        ("query", "search_query.schema.json"),
    ],
)
def test_top_level_extra_field_is_rejected(
    request: pytest.FixtureRequest, fixture_name: str, schema_name: str
) -> None:
    instance = request.getfixturevalue(fixture_name)
    instance["payment_verified"] = True
    with pytest.raises(SchemaValidationError):
        _validate(instance, schema_name)


@pytest.mark.parametrize(
    "fixture_name,schema_name,id_field",
    [
        ("seed", "market_research_seed.schema.json", "seed_id"),
        ("task", "research_task.schema.json", "research_task_id"),
        ("query", "search_query.schema.json", "query_id"),
    ],
)
def test_primary_id_cannot_be_empty(
    request: pytest.FixtureRequest, fixture_name: str, schema_name: str, id_field: str
) -> None:
    instance = request.getfixturevalue(fixture_name)
    instance[id_field] = ""
    with pytest.raises(SchemaValidationError):
        _validate(instance, schema_name)


@pytest.mark.parametrize("fixture_name,schema_name", [("seed", "market_research_seed.schema.json"), ("task", "research_task.schema.json"), ("query", "search_query.schema.json")])
def test_required_created_at_uses_format_checker(
    request: pytest.FixtureRequest, fixture_name: str, schema_name: str
) -> None:
    instance = request.getfixturevalue(fixture_name)
    instance["created_at"] = "not-a-timestamp"
    with pytest.raises(SchemaValidationError):
        _validate(instance, schema_name)


def test_planning_evidence_type_enum_matches_m1_evidence_schema() -> None:
    planning = _schema("research_task.schema.json")
    existing = _schema("evidence.schema.json")
    assert set(planning["properties"]["target_evidence_types"]["items"]["enum"]) == set(
        existing["properties"]["evidence_type"]["enum"]
    )


def test_planning_source_type_enums_match_m1_source_schema() -> None:
    existing = set(_schema("source_record.schema.json")["properties"]["source_type"]["enum"])
    task = _schema("research_task.schema.json")
    query = _schema("search_query.schema.json")
    assert set(task["$defs"]["source_type"]["enum"]) == existing
    assert set(query["properties"]["target_source_types"]["items"]["enum"]) == existing
    assert task["properties"]["preferred_source_types"]["$ref"] == "#/$defs/source_types"
    assert task["$defs"]["source_types"]["items"]["$ref"] == "#/$defs/source_type"
    assert task["properties"]["excluded_source_types"]["items"]["$ref"] == "#/$defs/source_type"
