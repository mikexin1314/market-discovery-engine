"""Cross-record identity and reference checks for an offline research plan."""

from pathlib import Path
from typing import Any

from market_discovery.validation.schema_validator import (
    SchemaValidationError,
    validate_against_schema,
)


SCHEMAS_ROOT = Path(__file__).resolve().parents[3] / "schemas"


class ResearchPlanningIntegrityError(ValueError):
    """A research planning record is malformed or references inconsistent data."""


def _validate_record(record: dict[str, Any], schema_name: str, label: str) -> None:
    try:
        validate_against_schema(record, schema_name, SCHEMAS_ROOT)
    except SchemaValidationError as exc:
        raise ResearchPlanningIntegrityError(f"{label} fails {schema_name}: {exc}") from exc


def _validate_collection(
    records: list[dict[str, Any]], schema_name: str, label: str, id_field: str
) -> None:
    if not isinstance(records, list):
        raise ResearchPlanningIntegrityError(f"{label} must be an array")
    for index, record in enumerate(records):
        identifier = record.get(id_field) if isinstance(record, dict) else None
        _validate_record(record, schema_name, f"{label}[{index}] {id_field}={identifier!r}")


def _unique_index(
    records: list[dict[str, Any]], id_field: str, label: str
) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for record in records:
        identifier = record[id_field]
        if identifier in indexed:
            raise ResearchPlanningIntegrityError(f"Duplicate {label} {id_field} {identifier}")
        indexed[identifier] = record
    return indexed


def _require_equal(actual: str, expected: str, owner: str, field: str) -> None:
    if actual != expected:
        raise ResearchPlanningIntegrityError(
            f"{owner} has {field} {actual!r}; expected {expected!r}"
        )


def validate_research_planning_integrity(
    research_run: dict[str, Any],
    scenario_snapshot: dict[str, Any],
    seed: dict[str, Any],
    claims: list[dict[str, Any]],
    research_tasks: list[dict[str, Any]],
    search_queries: list[dict[str, Any]],
) -> None:
    """Validate schemas first, then references; never mutate the supplied records."""
    _validate_record(
        research_run, "research_run.schema.json",
        f"Research Run {research_run.get('research_run_id')!r}" if isinstance(research_run, dict) else "Research Run",
    )
    _validate_record(
        scenario_snapshot, "scenario_snapshot.schema.json",
        f"Scenario Snapshot {scenario_snapshot.get('scenario_snapshot_id')!r}"
        if isinstance(scenario_snapshot, dict) else "Scenario Snapshot",
    )
    _validate_record(
        seed, "market_research_seed.schema.json",
        f"Market Research Seed {seed.get('seed_id')!r}" if isinstance(seed, dict) else "Market Research Seed",
    )
    _validate_collection(claims, "claim.schema.json", "Claims", "claim_id")
    _validate_collection(research_tasks, "research_task.schema.json", "Research Tasks", "research_task_id")
    _validate_collection(search_queries, "search_query.schema.json", "Search Queries", "query_id")

    run_id = research_run["research_run_id"]
    snapshot_id = scenario_snapshot["scenario_snapshot_id"]
    _require_equal(
        research_run["scenario_snapshot_id"], snapshot_id,
        f"Research Run {run_id}", "scenario_snapshot_id",
    )
    _require_equal(seed["research_run_id"], run_id, f"Seed {seed['seed_id']}", "research_run_id")
    _require_equal(
        seed["scenario_snapshot_id"], snapshot_id,
        f"Seed {seed['seed_id']}", "scenario_snapshot_id",
    )

    hypothesis_specs = (
        ("audience_hypotheses", "audience_hypothesis_id", "Audience hypothesis"),
        ("pain_hypotheses", "pain_hypothesis_id", "Pain hypothesis"),
        ("workaround_hypotheses", "workaround_hypothesis_id", "Workaround hypothesis"),
        ("solution_category_hypotheses", "solution_category_hypothesis_id", "Solution Category hypothesis"),
    )
    hypothesis_kinds: dict[str, str] = {}
    for collection, id_field, label in hypothesis_specs:
        for identifier in _unique_index(seed[collection], id_field, label):
            if identifier in hypothesis_kinds:
                raise ResearchPlanningIntegrityError(
                    f"Hypothesis ID {identifier} is used by both {hypothesis_kinds[identifier]} and {label}"
                )
            hypothesis_kinds[identifier] = label
    audience_ids = {
        item["audience_hypothesis_id"] for item in seed["audience_hypotheses"]
    }

    for collection, id_field, label, reference_field in (
        ("pain_hypotheses", "pain_hypothesis_id", "Pain hypothesis", "audience_hypothesis_ids"),
        ("workaround_hypotheses", "workaround_hypothesis_id", "Workaround hypothesis", "audience_hypothesis_ids"),
        ("solution_category_hypotheses", "solution_category_hypothesis_id", "Solution Category hypothesis", "target_audience_refs"),
    ):
        for item in seed[collection]:
            for audience_id in item.get(reference_field, []):
                if audience_id not in audience_ids:
                    raise ResearchPlanningIntegrityError(
                        f"{label} {item[id_field]} {reference_field} references missing Audience hypothesis {audience_id}"
                    )

    _unique_index(seed["research_questions"], "research_question_id", "Research Question")
    for question in seed["research_questions"]:
        for hypothesis_id in question["target_hypothesis_refs"]:
            if hypothesis_id not in hypothesis_kinds:
                raise ResearchPlanningIntegrityError(
                    f"Research Question {question['research_question_id']} target_hypothesis_refs "
                    f"references missing Hypothesis {hypothesis_id}"
                )

    claims_by_id = _unique_index(claims, "claim_id", "Claim")
    for claim in claims:
        claim_id = claim["claim_id"]
        _require_equal(claim["research_run_id"], run_id, f"Claim {claim_id}", "research_run_id")
        for audience_id in claim.get("audience_refs", []):
            if audience_id not in audience_ids:
                raise ResearchPlanningIntegrityError(
                    f"Claim {claim_id} audience_refs references missing Audience hypothesis {audience_id}"
                )
        if claim["origin_type"] == "SEED_HYPOTHESIS":
            origin_id = claim.get("origin_reference_id")
            if origin_id is None:
                raise ResearchPlanningIntegrityError(
                    f"Claim {claim_id} with SEED_HYPOTHESIS origin is missing origin_reference_id"
                )
            if origin_id not in hypothesis_kinds:
                raise ResearchPlanningIntegrityError(
                    f"Claim {claim_id} origin_reference_id references missing Seed Hypothesis {origin_id}"
                )

    tasks_by_id = _unique_index(research_tasks, "research_task_id", "Research Task")
    for task in research_tasks:
        task_id = task["research_task_id"]
        _require_equal(task["research_run_id"], run_id, f"Research Task {task_id}", "research_run_id")
        if task["claim_id"] not in claims_by_id:
            raise ResearchPlanningIntegrityError(
                f"Research Task {task_id} claim_id references missing Claim {task['claim_id']}"
            )

    _unique_index(search_queries, "query_id", "Search Query")
    for query in search_queries:
        query_id = query["query_id"]
        _require_equal(query["research_run_id"], run_id, f"Search Query {query_id}", "research_run_id")
        task_id = query["research_task_id"]
        if task_id not in tasks_by_id:
            raise ResearchPlanningIntegrityError(
                f"Search Query {query_id} research_task_id references missing Research Task {task_id}"
            )
        claim_id = query["claim_id"]
        if claim_id not in claims_by_id:
            raise ResearchPlanningIntegrityError(
                f"Search Query {query_id} claim_id references missing Claim {claim_id}"
            )
        task_claim_id = tasks_by_id[task_id]["claim_id"]
        if claim_id != task_claim_id:
            raise ResearchPlanningIntegrityError(
                f"Search Query {query_id} references task {task_id} whose claim_id {task_claim_id} "
                f"does not match query claim_id {claim_id}"
            )
