"""Cross-object identity checks for a research plan, using test-local records."""

import copy

import pytest

from market_discovery.validation.research_planning_integrity import (
    ResearchPlanningIntegrityError,
    validate_research_planning_integrity,
)


@pytest.fixture
def plan() -> dict:
    return {
        "research_run": {
            "research_run_id": "run-001",
            "schema_version": "0.1",
            "scenario_snapshot_id": "snapshot-001",
            "research_scope": {"language": "English"},
            "run_status": "CREATED",
            "current_stage": "S00_CREATE_RUN",
            "created_at": "2026-09-25T10:00:00Z",
            "updated_at": "2026-09-25T10:00:00Z",
        },
        "scenario_snapshot": {
            "scenario_snapshot_id": "snapshot-001",
            "schema_version": "0.1",
            "captured_at": "2026-09-25T10:00:00Z",
            "source_domain": "客服",
            "source_task_map_run_id": "task-map-run-001",
            "source_capability_run_id": "capability-run-001",
            "source_scenario_run_id": "scenario-run-001",
            "scenario_id": "scenario-001",
            "run_id": "scenario-run-001",
            "atomic_task_id": "atomic-task-001",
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
            "validation_status": "VALID",
        },
        "seed": {
            "seed_id": "seed-001",
            "research_run_id": "run-001",
            "scenario_snapshot_id": "snapshot-001",
            "schema_version": "0.1",
            "seed_version": "0.1",
            "created_at": "2026-09-25T10:01:00Z",
            "research_objective": "Investigate the support workflow.",
            "audience_hypotheses": [{
                "audience_hypothesis_id": "AUD-001",
                "label": "Support agent",
                "work_context": "Handling customer requests",
                "relevance_reason": "May perform the workflow",
                "origin": "MODEL_GENERATED",
                "status": "HYPOTHESIS",
            }],
            "pain_hypotheses": [{
                "pain_hypothesis_id": "PH-001",
                "audience_hypothesis_ids": ["AUD-001"],
                "pain_statement": "Manual case summaries may take time.",
                "work_context": "After complex conversations",
                "pain_type": "TIME_COST",
                "origin": "MODEL_GENERATED",
                "status": "HYPOTHESIS",
            }],
            "workaround_hypotheses": [],
            "solution_category_hypotheses": [],
            "research_questions": [{
                "research_question_id": "RQ-001",
                "question": "Do agents write case summaries manually?",
                "target_hypothesis_refs": ["AUD-001", "PH-001"],
                "evidence_needed": "Direct workflow accounts",
            }],
        },
        "claims": [{
            "claim_id": "CLM-001",
            "research_run_id": "run-001",
            "schema_version": "0.1",
            "claim_type": "PAIN",
            "claim_statement": "Agents spend time on manual case summaries.",
            "audience_refs": ["AUD-001"],
            "origin_type": "SEED_HYPOTHESIS",
            "origin_reference_id": "PH-001",
            "claim_status": "UNTESTED",
        }],
        "research_tasks": [{
            "research_task_id": "RT-001",
            "research_run_id": "run-001",
            "claim_id": "CLM-001",
            "schema_version": "0.1",
            "task_type": "PAIN_RESEARCH",
            "research_question": "Do agents spend time on case summaries?",
            "target_evidence_types": ["PAIN", "WORKFLOW"],
            "evidence_requirement": "First-person experience",
            "preferred_source_types": ["USER_REVIEW"],
            "preferred_directness": "DIRECT_PREFERRED",
            "search_round": "DISCOVERY",
            "success_condition": "Relevant evidence found",
            "task_status": "PENDING",
            "created_at": "2026-09-25T10:02:00Z",
        }],
        "search_queries": [{
            "query_id": "Q-001",
            "research_run_id": "run-001",
            "research_task_id": "RT-001",
            "claim_id": "CLM-001",
            "schema_version": "0.1",
            "query_text": "manual customer support case summary",
            "query_intent": "FIND_TIME_COST",
            "target_source_types": ["USER_REVIEW"],
            "language": "en",
            "query_origin": "TEMPLATE",
            "query_status": "PLANNED",
            "created_at": "2026-09-25T10:03:00Z",
        }],
    }


def _validate(plan: dict) -> None:
    validate_research_planning_integrity(
        plan["research_run"], plan["scenario_snapshot"], plan["seed"],
        plan["claims"], plan["research_tasks"], plan["search_queries"],
    )


def _add_optional_hypotheses(plan: dict) -> None:
    plan["seed"]["workaround_hypotheses"] = [{
        "workaround_hypothesis_id": "WH-001",
        "audience_hypothesis_ids": ["AUD-001"],
        "description": "Agents may use a template.",
        "workaround_type": "TEMPLATE",
        "work_context": "After complex conversations",
        "origin": "MODEL_GENERATED",
        "status": "HYPOTHESIS",
    }]
    plan["seed"]["solution_category_hypotheses"] = [{
        "solution_category_hypothesis_id": "SH-001",
        "category_name": "Support workflow software",
        "description": "Possible solution category",
        "scenario_coverage_hypothesis": "May help draft summaries",
        "origin": "MODEL_GENERATED",
        "status": "HYPOTHESIS",
        "target_audience_refs": ["AUD-001"],
    }]


def test_run_snapshot_seed_can_pass_before_claims_tasks_or_queries(plan: dict) -> None:
    plan["claims"] = []
    plan["research_tasks"] = []
    plan["search_queries"] = []
    assert _validate(plan) is None


def test_complete_plan_passes_without_mutation(plan: dict) -> None:
    original = copy.deepcopy(plan)
    assert _validate(plan) is None
    assert plan == original
    assert plan["seed"]["pain_hypotheses"][0]["status"] == "HYPOTHESIS"


def test_run_snapshot_reference_mismatch_fails(plan: dict) -> None:
    plan["research_run"]["scenario_snapshot_id"] = "snapshot-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Research Run run-001.*scenario_snapshot_id"):
        _validate(plan)


@pytest.mark.parametrize("field,value", [("research_run_id", "run-999"), ("scenario_snapshot_id", "snapshot-999")])
def test_seed_identity_mismatch_fails(plan: dict, field: str, value: str) -> None:
    plan["seed"][field] = value
    with pytest.raises(ResearchPlanningIntegrityError, match=f"Seed seed-001.*{field}"):
        _validate(plan)


@pytest.mark.parametrize(
    "collection,id_field",
    [
        ("audience_hypotheses", "audience_hypothesis_id"),
        ("pain_hypotheses", "pain_hypothesis_id"),
        ("workaround_hypotheses", "workaround_hypothesis_id"),
        ("solution_category_hypotheses", "solution_category_hypothesis_id"),
    ],
)
def test_duplicate_hypothesis_id_within_type_fails(plan: dict, collection: str, id_field: str) -> None:
    _add_optional_hypotheses(plan)
    plan["seed"][collection].append(copy.deepcopy(plan["seed"][collection][0]))
    with pytest.raises(ResearchPlanningIntegrityError, match=f"Duplicate .*{id_field}"):
        _validate(plan)


def test_duplicate_hypothesis_id_across_types_fails(plan: dict) -> None:
    plan["seed"]["pain_hypotheses"][0]["pain_hypothesis_id"] = "AUD-001"
    with pytest.raises(ResearchPlanningIntegrityError, match="Hypothesis ID AUD-001.*both"):
        _validate(plan)


@pytest.mark.parametrize(
    "collection,reference_field",
    [
        ("pain_hypotheses", "audience_hypothesis_ids"),
        ("workaround_hypotheses", "audience_hypothesis_ids"),
        ("solution_category_hypotheses", "target_audience_refs"),
    ],
)
def test_hypothesis_missing_audience_reference_fails(
    plan: dict, collection: str, reference_field: str
) -> None:
    _add_optional_hypotheses(plan)
    plan["seed"][collection][0][reference_field] = ["AUD-999"]
    with pytest.raises(ResearchPlanningIntegrityError, match=f"{reference_field}.*AUD-999"):
        _validate(plan)


def test_duplicate_research_question_id_fails(plan: dict) -> None:
    plan["seed"]["research_questions"].append(copy.deepcopy(plan["seed"]["research_questions"][0]))
    with pytest.raises(ResearchPlanningIntegrityError, match="Duplicate Research Question research_question_id RQ-001"):
        _validate(plan)


def test_research_question_missing_hypothesis_reference_fails(plan: dict) -> None:
    plan["seed"]["research_questions"][0]["target_hypothesis_refs"] = ["PH-999"]
    with pytest.raises(ResearchPlanningIntegrityError, match="Research Question RQ-001.*PH-999"):
        _validate(plan)


def test_research_question_can_reference_each_hypothesis_type(plan: dict) -> None:
    _add_optional_hypotheses(plan)
    plan["seed"]["research_questions"][0]["target_hypothesis_refs"] = [
        "AUD-001", "PH-001", "WH-001", "SH-001"
    ]
    _validate(plan)


def test_duplicate_claim_id_fails(plan: dict) -> None:
    plan["claims"].append(copy.deepcopy(plan["claims"][0]))
    with pytest.raises(ResearchPlanningIntegrityError, match="Duplicate Claim claim_id CLM-001"):
        _validate(plan)


def test_claim_run_id_mismatch_fails(plan: dict) -> None:
    plan["claims"][0]["research_run_id"] = "run-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Claim CLM-001.*research_run_id"):
        _validate(plan)


def test_claim_missing_audience_reference_fails(plan: dict) -> None:
    plan["claims"][0]["audience_refs"] = ["AUD-999"]
    with pytest.raises(ResearchPlanningIntegrityError, match="Claim CLM-001 audience_refs.*AUD-999"):
        _validate(plan)


def test_seed_claim_missing_origin_reference_fails(plan: dict) -> None:
    plan["claims"][0].pop("origin_reference_id")
    with pytest.raises(ResearchPlanningIntegrityError, match="Claim CLM-001.*missing origin_reference_id"):
        _validate(plan)


def test_seed_claim_unknown_origin_reference_fails(plan: dict) -> None:
    plan["claims"][0]["origin_reference_id"] = "PH-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Claim CLM-001 origin_reference_id.*PH-999"):
        _validate(plan)


@pytest.mark.parametrize("origin_type", ["EVIDENCE_DERIVED", "HUMAN", "SYSTEM_RULE"])
def test_non_seed_claim_origin_need_not_reference_seed(plan: dict, origin_type: str) -> None:
    plan["claims"][0]["origin_type"] = origin_type
    plan["claims"][0]["origin_reference_id"] = "outside-seed"
    _validate(plan)


def test_multiple_claims_may_share_one_seed_hypothesis(plan: dict) -> None:
    second = copy.deepcopy(plan["claims"][0])
    second["claim_id"] = "CLM-002"
    plan["claims"].append(second)
    _validate(plan)


def test_duplicate_task_id_fails(plan: dict) -> None:
    plan["research_tasks"].append(copy.deepcopy(plan["research_tasks"][0]))
    with pytest.raises(ResearchPlanningIntegrityError, match="Duplicate Research Task research_task_id RT-001"):
        _validate(plan)


def test_task_run_id_mismatch_fails(plan: dict) -> None:
    plan["research_tasks"][0]["research_run_id"] = "run-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Research Task RT-001.*research_run_id"):
        _validate(plan)


def test_task_missing_claim_reference_fails(plan: dict) -> None:
    plan["research_tasks"][0]["claim_id"] = "CLM-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Research Task RT-001 claim_id.*CLM-999"):
        _validate(plan)


def test_task_does_not_require_matching_claim_type(plan: dict) -> None:
    plan["research_tasks"][0]["task_type"] = "CONTRADICTION_RESEARCH"
    _validate(plan)


def test_duplicate_query_id_fails(plan: dict) -> None:
    plan["search_queries"].append(copy.deepcopy(plan["search_queries"][0]))
    with pytest.raises(ResearchPlanningIntegrityError, match="Duplicate Search Query query_id Q-001"):
        _validate(plan)


def test_query_run_id_mismatch_fails(plan: dict) -> None:
    plan["search_queries"][0]["research_run_id"] = "run-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Search Query Q-001.*research_run_id"):
        _validate(plan)


def test_query_missing_task_reference_fails(plan: dict) -> None:
    plan["search_queries"][0]["research_task_id"] = "RT-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Search Query Q-001 research_task_id.*RT-999"):
        _validate(plan)


def test_query_missing_claim_reference_fails(plan: dict) -> None:
    plan["search_queries"][0]["claim_id"] = "CLM-999"
    with pytest.raises(ResearchPlanningIntegrityError, match="Search Query Q-001 claim_id.*CLM-999"):
        _validate(plan)


def test_query_claim_must_match_referenced_task_claim(plan: dict) -> None:
    other = copy.deepcopy(plan["claims"][0])
    other["claim_id"] = "CLM-002"
    plan["claims"].append(other)
    plan["search_queries"][0]["claim_id"] = "CLM-002"
    with pytest.raises(
        ResearchPlanningIntegrityError,
        match="Search Query Q-001 references task RT-001 whose claim_id CLM-001 does not match query claim_id CLM-002",
    ):
        _validate(plan)


def test_query_source_strategy_and_language_may_differ_from_task_and_scope(plan: dict) -> None:
    plan["search_queries"][0]["target_source_types"] = ["PROCUREMENT"]
    plan["search_queries"][0]["language"] = "zh"
    _validate(plan)


@pytest.mark.parametrize(
    "record_key,field,value",
    [
        ("research_run", "run_status", "INVALID"),
        ("scenario_snapshot", "input", "not-an-array"),
        ("seed", "created_at", "yesterday"),
    ],
)
def test_invalid_single_record_schema_fails_before_integrity_checks(
    plan: dict, record_key: str, field: str, value: str
) -> None:
    plan[record_key][field] = value
    with pytest.raises(ResearchPlanningIntegrityError, match="fails .*schema.json"):
        _validate(plan)


@pytest.mark.parametrize("collection,field,value", [
    ("claims", "claim_type", "NOT_A_TYPE"),
    ("research_tasks", "task_type", "NOT_A_TYPE"),
    ("search_queries", "query_intent", "NOT_AN_INTENT"),
])
def test_invalid_collection_item_schema_fails_before_integrity_checks(
    plan: dict, collection: str, field: str, value: str
) -> None:
    plan[collection][0][field] = value
    with pytest.raises(ResearchPlanningIntegrityError, match="fails .*schema.json"):
        _validate(plan)


def test_tasks_require_claims_when_present(plan: dict) -> None:
    plan["claims"] = []
    plan["search_queries"] = []
    with pytest.raises(ResearchPlanningIntegrityError, match="Research Task RT-001 claim_id.*CLM-001"):
        _validate(plan)


def test_queries_require_tasks_when_present(plan: dict) -> None:
    plan["research_tasks"] = []
    with pytest.raises(ResearchPlanningIntegrityError, match="Search Query Q-001 research_task_id.*RT-001"):
        _validate(plan)
