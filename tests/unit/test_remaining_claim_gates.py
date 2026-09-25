"""AUDIENCE, WORKFLOW, and SOLUTION gates with test-local evidence."""

import copy
import json
from pathlib import Path

import pytest

from market_discovery.evaluation.claim_evaluator import (
    UnsupportedClaimTypeError,
    evaluate_claim,
)


FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "market_discovery_golden"


def _fixture(name: str) -> list[dict]:
    return json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _item(items: list[dict], key: str, value: str) -> dict:
    return next(item for item in items if item[key] == value)


@pytest.fixture
def case() -> dict:
    claims = _fixture("claims")
    sources = _fixture("sources")
    evidence = _fixture("evidence")
    links = _fixture("evidence_links")
    claim = copy.deepcopy(_item(claims, "claim_id", "CLM-WORKAROUND-001"))
    claim.update({"claim_id": "CLM-LOCAL-001", "claim_type": "AUDIENCE"})
    link = copy.deepcopy(_item(links, "evidence_link_id", "LNK-003"))
    link.update({"evidence_link_id": "LNK-LOCAL-001", "claim_id": claim["claim_id"]})
    return {
        "claim": claim,
        "sources": [copy.deepcopy(_item(sources, "source_id", "SRC-001"))],
        "evidence": [copy.deepcopy(_item(evidence, "evidence_id", "EVD-001"))],
        "links": [link],
    }


def _evaluate(case: dict) -> dict:
    return evaluate_claim(case["claim"], case["sources"], case["evidence"], case["links"])


def _add_independent_support(case: dict) -> None:
    source = copy.deepcopy(case["sources"][0])
    source.update({
        "source_id": "SRC-LOCAL-002",
        "source_url": "https://example.com/synthetic-fixture/second-workflow",
        "source_origin_id": "ORIGIN-LOCAL-002",
    })
    case["sources"].append(source)
    evidence = copy.deepcopy(case["evidence"][0])
    evidence.update({
        "evidence_id": "EVD-LOCAL-002",
        "source_id": source["source_id"],
        "source_origin_id": source["source_origin_id"],
        "independence_group": "IG-LOCAL-002",
        "excerpt": "I also perform this workflow at another support team.",
        "structured_fact": "A second practitioner performs the workflow.",
    })
    case["evidence"].append(evidence)
    link = copy.deepcopy(case["links"][0])
    link.update({
        "evidence_link_id": "LNK-LOCAL-002",
        "evidence_id": evidence["evidence_id"],
        "independence_group": evidence["independence_group"],
    })
    case["links"].append(link)


def _add_strong_contradiction(case: dict) -> None:
    evidence = copy.deepcopy(case["evidence"][0])
    evidence.update({"evidence_id": "EVD-LOCAL-CONTRA", "excerpt": "This workflow is not performed.",
                     "structured_fact": "A practitioner denies this workflow."})
    case["evidence"].append(evidence)
    link = copy.deepcopy(case["links"][0])
    link.update({"evidence_link_id": "LNK-LOCAL-CONTRA", "evidence_id": evidence["evidence_id"],
                 "relation": "CONTRADICTS", "relevance_level": "STRONG"})
    case["links"].append(link)


@pytest.mark.parametrize("claim_type", ["AUDIENCE", "WORKFLOW", "SOLUTION"])
@pytest.mark.parametrize("relation", ["CONTEXT_ONLY", "CONTRADICTS"])
def test_no_support_remains_untested_and_preserves_relation(
    case: dict, claim_type: str, relation: str
) -> None:
    case["claim"]["claim_type"] = claim_type
    case["links"][0]["relation"] = relation
    result = _evaluate(case)
    assert result["evaluated_status"] == "UNTESTED"
    field = "context_only_evidence_ids" if relation == "CONTEXT_ONLY" else "contradicting_evidence_ids"
    assert result[field] == ["EVD-001"]
    assert result["qualifying_supporting_evidence_ids"] == []


@pytest.mark.parametrize("claim_type", ["AUDIENCE", "WORKFLOW", "SOLUTION"])
def test_unvalidated_support_is_untested(case: dict, claim_type: str) -> None:
    case["claim"]["claim_type"] = claim_type
    case["evidence"][0]["validation_status"] = "EXTRACTED"
    result = _evaluate(case)
    assert result["evaluated_status"] == "UNTESTED"
    assert result["excluded_unvalidated_evidence_ids"] == ["EVD-001"]


def test_audience_direct_workflow_support(case: dict) -> None:
    result = _evaluate(case)
    assert result["evaluated_status"] == "SUPPORTED"
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-001"]


def test_audience_two_independent_origins_corroborate(case: dict) -> None:
    _add_independent_support(case)
    result = _evaluate(case)
    assert result["evaluated_status"] == "CORROBORATED"
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-001", "EVD-LOCAL-002"]
    assert "2 independent group(s)" in result["status_reason"]
    assert "2 source origin(s)" in result["status_reason"]


def test_audience_partial_match_is_signal(case: dict) -> None:
    case["evidence"][0]["audience_match"] = "PARTIAL"
    assert _evaluate(case)["evaluated_status"] == "SIGNAL"


@pytest.mark.parametrize("field", ["evidence_type", "context_match", "authority_basis"])
def test_audience_gate_rejects_wrong_dimension(case: dict, field: str) -> None:
    case["evidence"][0][field] = {
        "evidence_type": "PAIN", "context_match": "PARTIAL", "authority_basis": "MEDIA_REPORT"
    }[field]
    assert _evaluate(case)["evaluated_status"] == "SIGNAL"


def test_audience_official_product_requires_support_link(case: dict) -> None:
    case["evidence"][0].update({"evidence_type": "AUDIENCE", "authority_basis": "OFFICIAL_PRODUCT_SOURCE"})
    assert _evaluate(case)["evaluated_status"] == "SUPPORTED"
    case["links"][0]["relation"] = "CONTEXT_ONLY"
    assert _evaluate(case)["evaluated_status"] == "UNTESTED"


@pytest.mark.parametrize("claim_type", ["AUDIENCE", "WORKFLOW"])
def test_strong_contradiction_blocks_corroboration(case: dict, claim_type: str) -> None:
    case["claim"]["claim_type"] = claim_type
    _add_independent_support(case)
    _add_strong_contradiction(case)
    result = _evaluate(case)
    assert result["evaluated_status"] == "SUPPORTED"
    assert result["contradicting_evidence_ids"] == ["EVD-LOCAL-CONTRA"]
    assert "strong relevant contradicting evidence prevents CORROBORATED" in result["status_reason"]


@pytest.mark.parametrize("claim_type", ["AUDIENCE", "WORKFLOW"])
def test_missing_source_origin_cannot_corroborate(case: dict, claim_type: str) -> None:
    case["claim"]["claim_type"] = claim_type
    _add_independent_support(case)
    case["sources"][1].pop("source_origin_id")
    result = _evaluate(case)
    assert result["evaluated_status"] == "SUPPORTED"
    assert "2 independent group(s)" in result["status_reason"]
    assert "1 source origin(s)" in result["status_reason"]


@pytest.mark.parametrize("claim_type", ["AUDIENCE", "WORKFLOW"])
def test_duplicate_independence_group_cannot_corroborate(case: dict, claim_type: str) -> None:
    case["claim"]["claim_type"] = claim_type
    _add_independent_support(case)
    case["evidence"][1]["independence_group"] = "IG-PAIN-001"
    case["links"][1]["independence_group"] = "IG-PAIN-001"
    assert _evaluate(case)["evaluated_status"] == "SUPPORTED"


def test_audience_indirect_evidence_supports_but_does_not_corroborate(case: dict) -> None:
    _add_independent_support(case)
    for item in case["evidence"]:
        item["directness"] = "INDIRECT"
    assert _evaluate(case)["evaluated_status"] == "SUPPORTED"


def test_workflow_direct_support(case: dict) -> None:
    case["claim"]["claim_type"] = "WORKFLOW"
    assert _evaluate(case)["evaluated_status"] == "SUPPORTED"


def test_workflow_two_independent_origins_corroborate(case: dict) -> None:
    case["claim"]["claim_type"] = "WORKFLOW"
    _add_independent_support(case)
    assert _evaluate(case)["evaluated_status"] == "CORROBORATED"


def test_workflow_indirect_is_signal(case: dict) -> None:
    case["claim"]["claim_type"] = "WORKFLOW"
    case["evidence"][0]["directness"] = "INDIRECT"
    assert _evaluate(case)["evaluated_status"] == "SIGNAL"


@pytest.mark.parametrize("field", ["evidence_type", "audience_match", "context_match", "authority_basis"])
def test_workflow_gate_rejects_wrong_dimension(case: dict, field: str) -> None:
    case["claim"]["claim_type"] = "WORKFLOW"
    case["evidence"][0][field] = {
        "evidence_type": "AUDIENCE", "audience_match": "PARTIAL",
        "context_match": "PARTIAL", "authority_basis": "OFFICIAL_PRODUCT_SOURCE",
    }[field]
    assert _evaluate(case)["evaluated_status"] == "SIGNAL"


def test_golden_workflow_contradiction_remains_untested() -> None:
    claims = _fixture("claims")
    result = evaluate_claim(
        _item(claims, "claim_id", "CLM-WORKFLOW-002"),
        _fixture("sources"), _fixture("evidence"), _fixture("evidence_links"),
    )
    assert result["evaluated_status"] == "UNTESTED"
    assert result["contradicting_evidence_ids"] == ["EVD-009", "EVD-010"]


@pytest.mark.parametrize("evidence_type", ["FEATURE", "SOLUTION"])
@pytest.mark.parametrize("relevance", ["EXACT_FEATURE", "SOLUTION_MODULE", "PRODUCT"])
def test_solution_official_evidence_supports(case: dict, evidence_type: str, relevance: str) -> None:
    case["claim"]["claim_type"] = "SOLUTION"
    case["evidence"][0].update({
        "evidence_type": evidence_type,
        "authority_basis": "OFFICIAL_PRODUCT_SOURCE",
        "scenario_relevance": relevance,
    })
    assert _evaluate(case)["evaluated_status"] == "SUPPORTED"


@pytest.mark.parametrize("relevance", ["CATEGORY", "ADJACENT"])
def test_solution_category_or_adjacent_is_signal(case: dict, relevance: str) -> None:
    case["claim"]["claim_type"] = "SOLUTION"
    case["evidence"][0].update({
        "evidence_type": "SOLUTION",
        "authority_basis": "OFFICIAL_PRODUCT_SOURCE",
        "scenario_relevance": relevance,
    })
    assert _evaluate(case)["evaluated_status"] == "SIGNAL"


@pytest.mark.parametrize("field", ["evidence_type", "authority_basis", "scenario_relevance"])
def test_solution_gate_rejects_wrong_dimension(case: dict, field: str) -> None:
    case["claim"]["claim_type"] = "SOLUTION"
    case["evidence"][0].update({
        "evidence_type": "SOLUTION", "authority_basis": "OFFICIAL_PRODUCT_SOURCE",
        "scenario_relevance": "PRODUCT",
    })
    case["evidence"][0][field] = {
        "evidence_type": "WORKFLOW", "authority_basis": "MEDIA_REPORT",
        "scenario_relevance": "CATEGORY",
    }[field]
    assert _evaluate(case)["evaluated_status"] == "SIGNAL"


def test_solution_never_corroborates(case: dict) -> None:
    case["claim"]["claim_type"] = "SOLUTION"
    case["evidence"][0].update({
        "evidence_type": "SOLUTION", "authority_basis": "OFFICIAL_PRODUCT_SOURCE",
        "scenario_relevance": "PRODUCT",
    })
    _add_independent_support(case)
    case["evidence"][1].update({
        "evidence_type": "SOLUTION", "authority_basis": "OFFICIAL_PRODUCT_SOURCE",
        "scenario_relevance": "PRODUCT",
    })
    assert _evaluate(case)["evaluated_status"] == "SUPPORTED"


@pytest.mark.parametrize(
    "claim_id,expected",
    [
        ("CLM-PAIN-001", "CORROBORATED"),
        ("CLM-WORKAROUND-001", "SUPPORTED"),
        ("CLM-FEATURE-001", "SUPPORTED"),
        ("CLM-PRICING-001", "SUPPORTED"),
        ("CLM-ADOPTION-001", "SUPPORTED"),
        ("CLM-PAYMENT-001", "SUPPORTED"),
        ("CLM-TRANSACTION-001", "SUPPORTED"),
        ("CLM-COMMERCIAL-001", "UNTESTED"),
    ],
)
def test_golden_core_claim_regression(claim_id: str, expected: str) -> None:
    result = evaluate_claim(
        _item(_fixture("claims"), "claim_id", claim_id),
        _fixture("sources"), _fixture("evidence"), _fixture("evidence_links"),
    )
    assert result["evaluated_status"] == expected


def test_evaluator_covers_every_claim_schema_type(case: dict) -> None:
    schema = json.loads((Path(__file__).resolve().parents[2] / "schemas" / "claim.schema.json").read_text(encoding="utf-8"))
    for claim_type in schema["properties"]["claim_type"]["enum"]:
        case["claim"]["claim_type"] = claim_type
        try:
            _evaluate(case)
        except UnsupportedClaimTypeError as error:
            pytest.fail(f"Claim Schema type {claim_type} is unsupported: {error}")


def test_unknown_claim_type_remains_unsupported(case: dict) -> None:
    case["claim"]["claim_type"] = "NOT_A_CLAIM_TYPE"
    with pytest.raises(UnsupportedClaimTypeError):
        _evaluate(case)


@pytest.mark.parametrize("claim_type", ["AUDIENCE", "WORKFLOW", "SOLUTION"])
def test_new_evaluation_is_deterministic_and_side_effect_free(case: dict, claim_type: str) -> None:
    case["claim"]["claim_type"] = claim_type
    before = copy.deepcopy(case)
    first = _evaluate(case)
    assert case == before
    for key in ("sources", "evidence", "links"):
        case[key].reverse()
    assert _evaluate(case) == first
    assert case["claim"]["claim_status"] == "UNTESTED"
