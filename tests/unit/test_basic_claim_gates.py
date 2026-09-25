"""Deterministic gates for the five Step 5B-1 Claim types."""

import copy
import json
from pathlib import Path

import pytest

from market_discovery.evaluation.claim_evaluator import (
    UnsupportedClaimTypeError,
    evaluate_claim,
)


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


@pytest.mark.parametrize(
    "claim_id,claim_type,qualifying_ids",
    [
        ("CLM-WORKAROUND-001", "WORKAROUND", ["EVD-001", "EVD-010"]),
        ("CLM-FEATURE-001", "FEATURE", ["EVD-003"]),
        ("CLM-PRICING-001", "PRICING", ["EVD-004"]),
        ("CLM-ADOPTION-001", "ADOPTION", ["EVD-005"]),
        ("CLM-TRANSACTION-001", "TRANSACTION", ["EVD-006"]),
    ],
)
def test_golden_basic_claims_are_supported(
    case: dict, claim_id: str, claim_type: str, qualifying_ids: list[str]
) -> None:
    result = _evaluate(case, claim_id)
    assert result["claim_id"] == claim_id
    assert result["claim_type"] == claim_type
    assert result["evaluated_status"] == "SUPPORTED"
    assert result["qualifying_supporting_evidence_ids"] == qualifying_ids
    assert result["status_reason"]
    assert _item(case["claims"], "claim_id", claim_id)["claim_status"] == "UNTESTED"


def test_transaction_repost_is_nonqualifying_and_does_not_corroborate(case: dict) -> None:
    result = _evaluate(case, "CLM-TRANSACTION-001")
    assert result["supporting_evidence_count"] == 2
    assert result["support_independent_group_count"] == 1
    assert result["qualifying_supporting_evidence_ids"] == ["EVD-006"]
    assert result["nonqualifying_supporting_evidence_ids"] == ["EVD-007"]
    assert result["evaluated_status"] == "SUPPORTED"


def test_pricing_does_not_need_exact_feature_relevance(case: dict) -> None:
    assert _item(case["evidence"], "evidence_id", "EVD-004")["scenario_relevance"] == "SOLUTION_MODULE"
    assert _evaluate(case, "CLM-PRICING-001")["evaluated_status"] == "SUPPORTED"


def test_product_level_adoption_accepts_fixture_customer_record(case: dict) -> None:
    item = _item(case["evidence"], "evidence_id", "EVD-005")
    assert item["authority_basis"] == "CUSTOMER_RECORD"
    assert item["scenario_relevance"] == "PRODUCT"
    assert _evaluate(case, "CLM-ADOPTION-001")["evaluated_status"] == "SUPPORTED"


def test_exact_feature_transaction_can_support_module_transaction_claim(case: dict) -> None:
    assert _item(case["evidence"], "evidence_id", "EVD-006")["scenario_relevance"] == "EXACT_FEATURE"
    assert _evaluate(case, "CLM-TRANSACTION-001")["qualifying_supporting_evidence_ids"] == ["EVD-006"]


@pytest.mark.parametrize(
    "claim_id,evidence_ids,field,value",
    [
        ("CLM-WORKAROUND-001", ["EVD-001", "EVD-010"], "directness", "INDIRECT"),
        ("CLM-FEATURE-001", ["EVD-003"], "scenario_relevance", "PRODUCT"),
        ("CLM-FEATURE-001", ["EVD-003"], "authority_basis", "VENDOR_MARKETING"),
        ("CLM-PRICING-001", ["EVD-004"], "authority_basis", "VENDOR_MARKETING"),
        ("CLM-ADOPTION-001", ["EVD-005"], "directness", "INDIRECT"),
        ("CLM-ADOPTION-001", ["EVD-005"], "scenario_relevance", "CATEGORY"),
        ("CLM-TRANSACTION-001", ["EVD-006"], "directness", "INDIRECT"),
        ("CLM-TRANSACTION-001", ["EVD-006"], "scenario_relevance", "CATEGORY"),
    ],
)
def test_validated_support_that_misses_gate_is_signal(
    case: dict, claim_id: str, evidence_ids: list[str], field: str, value: str
) -> None:
    for evidence_id in evidence_ids:
        _item(case["evidence"], "evidence_id", evidence_id)[field] = value
    result = _evaluate(case, claim_id)
    assert result["evaluated_status"] == "SIGNAL"
    assert result["qualifying_supporting_evidence_ids"] == []
    assert result["nonqualifying_supporting_evidence_ids"]
    assert result["status_reason"] == (
        f"Validated supporting evidence exists, but none satisfies the {result['claim_type']} gate."
    )


def test_indirect_media_transaction_support_is_only_signal(case: dict) -> None:
    case["evidence_links"] = [
        link for link in case["evidence_links"] if link["evidence_link_id"] != "LNK-010"
    ]
    result = _evaluate(case, "CLM-TRANSACTION-001")
    assert result["supporting_evidence_count"] == 1
    assert result["nonqualifying_supporting_evidence_ids"] == ["EVD-007"]
    assert result["evaluated_status"] == "SIGNAL"


@pytest.mark.parametrize("wrong_evidence_id", ["EVD-004", "EVD-005"])
def test_pricing_or_adoption_evidence_cannot_trigger_transaction_gate(
    case: dict, wrong_evidence_id: str
) -> None:
    link = _item(case["evidence_links"], "evidence_link_id", "LNK-010")
    item = _item(case["evidence"], "evidence_id", wrong_evidence_id)
    link["evidence_id"] = wrong_evidence_id
    link["independence_group"] = item["independence_group"]
    case["evidence_links"] = [
        item for item in case["evidence_links"] if item["evidence_link_id"] != "LNK-012"
    ]
    result = _evaluate(case, "CLM-TRANSACTION-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["qualifying_supporting_evidence_ids"] == []
    assert result["nonqualifying_supporting_evidence_ids"] == [wrong_evidence_id]


def test_pricing_evidence_cannot_trigger_adoption_gate(case: dict) -> None:
    link = _item(case["evidence_links"], "evidence_link_id", "LNK-008")
    link["evidence_id"] = "EVD-004"
    link["independence_group"] = "IG-PRICING-001"
    result = _evaluate(case, "CLM-ADOPTION-001")
    assert result["evaluated_status"] == "SIGNAL"
    assert result["nonqualifying_supporting_evidence_ids"] == ["EVD-004"]


def test_context_only_pricing_and_adoption_do_not_upgrade_to_signal(case: dict) -> None:
    claim = _item(case["claims"], "claim_id", "CLM-PAYMENT-001")
    claim["claim_type"] = "TRANSACTION"
    case["evidence_links"] = [
        link for link in case["evidence_links"]
        if link["evidence_link_id"] != "LNK-011"
    ]
    result = _evaluate(case, "CLM-PAYMENT-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["supporting_evidence_count"] == 0
    assert result["context_only_evidence_ids"] == ["EVD-004", "EVD-005", "EVD-008"]


def test_only_contradicting_evidence_remains_untested(case: dict) -> None:
    link = _item(case["evidence_links"], "evidence_link_id", "LNK-005")
    link["evidence_id"] = "EVD-010"
    link["independence_group"] = "IG-LIMIT-001"
    link["relation"] = "CONTRADICTS"
    result = _evaluate(case, "CLM-FEATURE-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["contradicting_evidence_ids"] == ["EVD-010"]
    assert result["qualifying_supporting_evidence_ids"] == []


def test_no_validated_support_remains_untested_and_excluded_is_visible(case: dict) -> None:
    _item(case["evidence"], "evidence_id", "EVD-003")["validation_status"] = "EXTRACTED"
    result = _evaluate(case, "CLM-FEATURE-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["excluded_unvalidated_evidence_ids"] == ["EVD-003"]
    assert result["supporting_evidence_count"] == 0


def test_no_links_remains_untested(case: dict) -> None:
    case["evidence_links"] = [
        link for link in case["evidence_links"] if link["claim_id"] != "CLM-FEATURE-001"
    ]
    assert _evaluate(case, "CLM-FEATURE-001")["evaluated_status"] == "UNTESTED"


@pytest.mark.parametrize(
    "claim_type", ["PAIN", "PAYMENT", "COMMERCIAL_MARKET", "AUDIENCE", "WORKFLOW", "SOLUTION"]
)
def test_unsupported_claim_types_raise_clearly(case: dict, claim_type: str) -> None:
    claim = _item(case["claims"], "claim_id", "CLM-FEATURE-001")
    claim["claim_type"] = claim_type
    with pytest.raises(UnsupportedClaimTypeError, match="not implemented in this evaluator version"):
        _evaluate(case, "CLM-FEATURE-001")


def test_evaluator_is_pure_and_deterministic(case: dict) -> None:
    before = copy.deepcopy(case)
    first = _evaluate(case, "CLM-TRANSACTION-001")
    assert case == before
    for key in ("sources", "evidence", "evidence_links"):
        case[key].reverse()
    assert _evaluate(case, "CLM-TRANSACTION-001") == first
    assert _item(case["claims"], "claim_id", "CLM-TRANSACTION-001")["claim_status"] == "UNTESTED"


def test_aggregation_integrity_errors_are_not_suppressed(case: dict) -> None:
    _item(case["evidence_links"], "evidence_link_id", "LNK-005")["evidence_id"] = "MISSING"
    with pytest.raises(ValueError, match="missing Evidence"):
        _evaluate(case, "CLM-FEATURE-001")
