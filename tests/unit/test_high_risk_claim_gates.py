"""PAIN, PAYMENT, and COMMERCIAL_MARKET rules using frozen fixture copies."""

import copy
import json
from pathlib import Path

import pytest

from market_discovery.evaluation.claim_evaluator import evaluate_claim


FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "market_discovery_golden"


@pytest.fixture(scope="module")
def golden() -> dict:
    return {
        name: json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("claims", "sources", "evidence", "evidence_links")
    }


@pytest.fixture
def case(golden: dict) -> dict:
    return copy.deepcopy(golden)


def _item(items: list[dict], key: str, value: str) -> dict:
    return next(item for item in items if item[key] == value)


def _evaluate(case: dict, claim_id: str) -> dict:
    claim = _item(case["claims"], "claim_id", claim_id)
    return evaluate_claim(claim, case["sources"], case["evidence"], case["evidence_links"])


def _one_commercial_buyer(case: dict) -> None:
    official = _item(case["evidence"], "evidence_id", "EVD-006")
    official["subject_type"] = "COMPANY"
    official["subject_name"] = "Buyer-A"
    official["excerpt"] = official["excerpt"].replace("BuyerCo", "Buyer-A")
    official["structured_fact"] = official["structured_fact"].replace("BuyerCo", "Buyer-A")
    _item(case["sources"], "source_id", "SRC-006")["source_title"] = "Buyer-A completed procurement record"
    repost = _item(case["evidence"], "evidence_id", "EVD-007")
    repost["excerpt"] = repost["excerpt"].replace("BuyerCo", "Buyer-A")
    repost["structured_fact"] = repost["structured_fact"].replace("BuyerCo", "Buyer-A")
    _item(case["sources"], "source_id", "SRC-007")["source_title"] = "News repost of Buyer-A procurement"
    _item(case["evidence_links"], "evidence_link_id", "LNK-014")["relation"] = "SUPPORTS"


def _two_commercial_buyers(case: dict) -> None:
    _one_commercial_buyer(case)
    source = copy.deepcopy(_item(case["sources"], "source_id", "SRC-006"))
    source.update({
        "source_id": "SRC-010",
        "source_url": "https://example.com/synthetic-fixture/src-010",
        "source_origin_id": "ORIGIN-TXN-003",
        "evidence_cluster_id": "CLUSTER-TXN-003",
        "source_title": "Buyer-B completed procurement record",
    })
    case["sources"].append(source)

    second = copy.deepcopy(_item(case["evidence"], "evidence_id", "EVD-006"))
    second.update({
        "evidence_id": "EVD-011",
        "source_id": "SRC-010",
        "source_origin_id": "ORIGIN-TXN-003",
        "independence_group": "IG-TXN-003",
        "subject_type": "COMPANY",
        "subject_name": "Buyer-B",
    })
    second["excerpt"] = second["excerpt"].replace("Buyer-A", "Buyer-B")
    second["structured_fact"] = second["structured_fact"].replace("Buyer-A", "Buyer-B")
    case["evidence"].append(second)

    link = copy.deepcopy(_item(case["evidence_links"], "evidence_link_id", "LNK-014"))
    link.update({
        "evidence_link_id": "LNK-019",
        "evidence_id": "EVD-011",
        "independence_group": "IG-TXN-003",
    })
    case["evidence_links"].append(link)


@pytest.mark.parametrize(
    "claim_id,expected_status",
    [
        ("CLM-WORKAROUND-001", "SUPPORTED"),
        ("CLM-FEATURE-001", "SUPPORTED"),
        ("CLM-PRICING-001", "SUPPORTED"),
        ("CLM-ADOPTION-001", "SUPPORTED"),
        ("CLM-TRANSACTION-001", "SUPPORTED"),
        ("CLM-PAIN-001", "CORROBORATED"),
        ("CLM-PAYMENT-001", "SUPPORTED"),
        ("CLM-COMMERCIAL-001", "UNTESTED"),
    ],
)
def test_golden_fixture_eight_claim_outcomes(
    case: dict, claim_id: str, expected_status: str
) -> None:
    assert _evaluate(case, claim_id)["evaluated_status"] == expected_status
    assert _item(case["claims"], "claim_id", claim_id)["claim_status"] == "UNTESTED"


def test_golden_pain_uses_two_qualifying_independent_groups(case: dict) -> None:
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-001", "EVD-002"]
    assert result["support_independent_group_count"] == 2
    assert result["evaluated_status"] == "CORROBORATED"
    assert "2 independent" in result["status_reason"]


def test_pain_without_validated_support_is_untested(case: dict) -> None:
    for link_id in ("LNK-001", "LNK-002"):
        _item(case["evidence_links"], "evidence_link_id", link_id)["relation"] = "CONTEXT_ONLY"
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["context_only_evidence_ids"] == ["EVD-001", "EVD-002"]


def test_pain_with_only_contradictions_is_untested(case: dict) -> None:
    for link_id in ("LNK-001", "LNK-002"):
        _item(case["evidence_links"], "evidence_link_id", link_id)["relation"] = "CONTRADICTS"
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["contradicting_evidence_ids"] == ["EVD-001", "EVD-002"]


@pytest.mark.parametrize("field", ["audience_match", "context_match"])
def test_partial_pain_match_is_only_signal(case: dict, field: str) -> None:
    for evidence_id in ("EVD-001", "EVD-002"):
        _item(case["evidence"], "evidence_id", evidence_id)[field] = "PARTIAL"
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["qualifying_supporting_evidence_ids"] == []
    assert result["supporting_evidence_count"] == 2


def test_one_direct_qualifying_pain_evidence_is_supported(case: dict) -> None:
    case["evidence_links"] = [
        link for link in case["evidence_links"] if link["evidence_link_id"] != "LNK-002"
    ]
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "SUPPORTED"
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-001"]


def test_nonqualifying_pain_group_does_not_corroborate(case: dict) -> None:
    _item(case["evidence"], "evidence_id", "EVD-002")["audience_match"] = "PARTIAL"
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["supporting_evidence_count"] == 2
    assert result["support_independent_group_count"] == 2
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-001"]
    assert result["evaluated_status"] == "SUPPORTED"


def test_indirect_only_pain_remains_signal(case: dict) -> None:
    for evidence_id in ("EVD-001", "EVD-002"):
        _item(case["evidence"], "evidence_id", evidence_id)["directness"] = "INDIRECT"
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-001", "EVD-002"]


@pytest.mark.parametrize(
    "relevance,expected", [("STRONG", "SUPPORTED"), ("EXACT", "SUPPORTED"), ("MODERATE", "CORROBORATED")]
)
def test_strong_validated_contradiction_blocks_pain_corroboration(
    case: dict, relevance: str, expected: str
) -> None:
    link = copy.deepcopy(_item(case["evidence_links"], "evidence_link_id", "LNK-017"))
    link.update({
        "evidence_link_id": "LNK-PAIN-CONTRA",
        "claim_id": "CLM-PAIN-001",
        "relevance_level": relevance,
    })
    case["evidence_links"].append(link)
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == expected
    assert result["contradicting_evidence_ids"] == ["EVD-009"]
    if expected == "SUPPORTED":
        assert "contradicting evidence prevents CORROBORATED" in result["status_reason"]


def test_unvalidated_strong_contradiction_does_not_block_pain(case: dict) -> None:
    link = copy.deepcopy(_item(case["evidence_links"], "evidence_link_id", "LNK-017"))
    link.update({"evidence_link_id": "LNK-PAIN-CONTRA", "claim_id": "CLM-PAIN-001"})
    case["evidence_links"].append(link)
    _item(case["evidence"], "evidence_id", "EVD-009")["validation_status"] = "NEEDS_REVIEW"
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "CORROBORATED"
    assert result["excluded_unvalidated_evidence_ids"] == ["EVD-009"]


def test_golden_payment_has_only_exact_transaction_qualifying(case: dict) -> None:
    result = _evaluate(case, "CLM-PAYMENT-001")
    assert result["evaluated_status"] == "SUPPORTED"
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-006"]
    assert result["context_only_evidence_ids"] == ["EVD-004", "EVD-005", "EVD-008"]
    assert result["supporting_evidence_count"] == 1


def test_payment_with_only_context_is_untested(case: dict) -> None:
    case["evidence_links"] = [
        link for link in case["evidence_links"] if link["evidence_link_id"] != "LNK-011"
    ]
    result = _evaluate(case, "CLM-PAYMENT-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["context_only_evidence_ids"] == ["EVD-004", "EVD-005", "EVD-008"]


@pytest.mark.parametrize(
    "evidence_id,link_id", [("EVD-004", "LNK-007"), ("EVD-005", "LNK-009"), ("EVD-008", "LNK-013")]
)
def test_pricing_adoption_or_category_support_is_not_qualifying_payment(
    case: dict, evidence_id: str, link_id: str
) -> None:
    case["evidence_links"] = [
        link for link in case["evidence_links"] if link["evidence_link_id"] != "LNK-011"
    ]
    _item(case["evidence_links"], "evidence_link_id", link_id)["relation"] = "SUPPORTS"
    result = _evaluate(case, "CLM-PAYMENT-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["qualifying_supporting_evidence_ids"] == []
    assert result["nonqualifying_supporting_evidence_ids"] == [evidence_id]


@pytest.mark.parametrize(
    "field,value",
    [
        ("directness", "INDIRECT"),
        ("scenario_relevance", "CATEGORY"),
        ("authority_basis", "MEDIA_REPORT"),
    ],
)
def test_nonqualifying_transaction_support_is_payment_signal(
    case: dict, field: str, value: str
) -> None:
    _item(case["evidence"], "evidence_id", "EVD-006")[field] = value
    result = _evaluate(case, "CLM-PAYMENT-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["nonqualifying_supporting_evidence_ids"] == ["EVD-006"]


def test_multiple_qualifying_payment_items_never_corroborate(case: dict) -> None:
    second = copy.deepcopy(_item(case["evidence"], "evidence_id", "EVD-006"))
    second["evidence_id"] = "EVD-011"
    case["evidence"].append(second)
    link = copy.deepcopy(_item(case["evidence_links"], "evidence_link_id", "LNK-011"))
    link.update({"evidence_link_id": "LNK-020", "evidence_id": "EVD-011"})
    case["evidence_links"].append(link)
    result = _evaluate(case, "CLM-PAYMENT-001")
    assert result["supporting_evidence_count"] == 2
    assert result["evaluated_status"] == "SUPPORTED"


def test_golden_commercial_market_is_untested_with_only_context(case: dict) -> None:
    result = _evaluate(case, "CLM-COMMERCIAL-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["supporting_evidence_count"] == 0
    assert result["context_only_evidence_ids"] == ["EVD-006", "EVD-007", "EVD-008"]


def test_one_commercial_buyer_is_only_signal(case: dict) -> None:
    _one_commercial_buyer(case)
    result = _evaluate(case, "CLM-COMMERCIAL-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-006"]
    assert "1 buyer(s)" in result["status_reason"]


def test_same_transaction_news_repost_cannot_establish_commercial_market(case: dict) -> None:
    _one_commercial_buyer(case)
    repost = _item(case["evidence"], "evidence_id", "EVD-007")
    repost["subject_type"] = "COMPANY"
    repost["subject_name"] = "Buyer-A"
    _item(case["evidence_links"], "evidence_link_id", "LNK-015")["relation"] = "SUPPORTS"
    result = _evaluate(case, "CLM-COMMERCIAL-001")
    assert result["supporting_evidence_count"] == 2
    assert result["support_independent_group_count"] == 1
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-006"]
    assert result["nonqualifying_supporting_evidence_ids"] == ["EVD-007"]
    assert result["evaluated_status"] == "SIGNAL"


def test_two_independent_exact_feature_buyers_support_commercial_market(case: dict) -> None:
    _two_commercial_buyers(case)
    result = _evaluate(case, "CLM-COMMERCIAL-001")
    assert result["evaluated_status"] == "SUPPORTED"
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-006", "EVD-011"]
    assert result["support_independent_group_count"] == 2
    assert "2 qualifying evidence" in result["status_reason"]
    assert "2 independent group(s)" in result["status_reason"]
    assert "2 source origin(s)" in result["status_reason"]
    assert "2 buyer(s)" in result["status_reason"]


@pytest.mark.parametrize(
    "failure",
    ["same_group", "same_origin", "same_buyer", "category", "missing_buyer", "missing_origin", "wrong_subject_type"],
)
def test_commercial_market_failure_cases_remain_signal(case: dict, failure: str) -> None:
    _two_commercial_buyers(case)
    second = _item(case["evidence"], "evidence_id", "EVD-011")
    second_source = _item(case["sources"], "source_id", "SRC-010")
    second_link = _item(case["evidence_links"], "evidence_link_id", "LNK-019")
    if failure == "same_group":
        second["independence_group"] = "IG-TXN-001"
        second_link["independence_group"] = "IG-TXN-001"
    elif failure == "same_origin":
        second_source["source_origin_id"] = "ORIGIN-TXN-001"
        second["source_origin_id"] = "ORIGIN-TXN-001"
    elif failure == "same_buyer":
        second["subject_name"] = "Buyer-A"
    elif failure == "category":
        second["scenario_relevance"] = "CATEGORY"
    elif failure == "missing_buyer":
        del second["subject_name"]
    elif failure == "missing_origin":
        del second_source["source_origin_id"]
        del second["source_origin_id"]
    elif failure == "wrong_subject_type":
        second["subject_type"] = "PERSON"
    result = _evaluate(case, "CLM-COMMERCIAL-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["supporting_evidence_count"] == 2
    if failure in {"category", "missing_buyer", "wrong_subject_type"}:
        assert result["nonqualifying_supporting_evidence_ids"] == ["EVD-011"]


def test_high_risk_evaluator_is_pure_and_deterministic(case: dict) -> None:
    _two_commercial_buyers(case)
    original = copy.deepcopy(case)
    first = _evaluate(case, "CLM-COMMERCIAL-001")
    assert case == original
    for name in ("sources", "evidence", "evidence_links"):
        case[name].reverse()
    assert _evaluate(case, "CLM-COMMERCIAL-001") == first
    assert _item(case["claims"], "claim_id", "CLM-COMMERCIAL-001")["claim_status"] == "UNTESTED"
