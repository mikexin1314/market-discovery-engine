"""Status-neutral aggregation checks against the frozen synthetic fixture."""

import copy
import json
from pathlib import Path

import pytest

from market_discovery.evaluation.evidence_aggregation import (
    EvidenceAggregationError,
    summarize_claim_evidence,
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


def _summary(case: dict, claim_id: str) -> dict:
    claim = _item(case["claims"], "claim_id", claim_id)
    return summarize_claim_evidence(
        claim, case["sources"], case["evidence"], case["evidence_links"]
    )


def test_pain_claim_has_two_supporting_evidence_and_origins(case: dict) -> None:
    summary = _summary(case, "CLM-PAIN-001")
    assert summary["supporting_evidence_ids"] == ["EVD-001", "EVD-002"]
    assert summary["supporting_evidence_count"] == 2
    assert summary["support_independence_groups"] == ["IG-PAIN-001", "IG-PAIN-002"]
    assert summary["support_independent_group_count"] == 2
    assert summary["support_source_origin_ids"] == ["ORIGIN-PAIN-001", "ORIGIN-PAIN-002"]
    assert summary["support_source_origin_count"] == 2
    assert _item(case["claims"], "claim_id", "CLM-PAIN-001")["claim_status"] == "UNTESTED"


def test_payment_claim_separates_support_from_context(case: dict) -> None:
    summary = _summary(case, "CLM-PAYMENT-001")
    assert summary["supporting_evidence_ids"] == ["EVD-006"]
    assert summary["supporting_evidence_count"] == 1
    assert summary["context_only_evidence_ids"] == ["EVD-004", "EVD-005", "EVD-008"]
    assert summary["context_only_evidence_count"] == 3
    assert summary["contradicting_evidence_count"] == 0
    assert summary["context_independent_group_count"] == 3
    assert summary["context_source_origin_count"] == 3


def test_transaction_repost_counts_as_one_group_and_one_origin(case: dict) -> None:
    summary = _summary(case, "CLM-TRANSACTION-001")
    assert summary["supporting_evidence_ids"] == ["EVD-006", "EVD-007"]
    assert summary["supporting_evidence_count"] == 2
    assert summary["support_independence_groups"] == ["IG-TXN-001"]
    assert summary["support_independent_group_count"] == 1
    assert summary["support_source_origin_ids"] == ["ORIGIN-TXN-001"]
    assert summary["support_source_origin_count"] == 1


def test_commercial_market_has_only_context_and_no_status_result(case: dict) -> None:
    summary = _summary(case, "CLM-COMMERCIAL-001")
    assert summary["supporting_evidence_count"] == 0
    assert summary["context_only_evidence_ids"] == ["EVD-006", "EVD-007", "EVD-008"]
    assert summary["context_only_evidence_count"] == 3
    assert "claim_status" not in summary
    assert "is_verified" not in summary
    assert "market_exists" not in summary
    assert "payment_verified" not in summary


def test_contradictions_are_preserved_and_grouped(case: dict) -> None:
    summary = _summary(case, "CLM-WORKFLOW-002")
    assert summary["contradicting_evidence_ids"] == ["EVD-009", "EVD-010"]
    assert summary["contradicting_evidence_count"] == 2
    assert summary["contradict_independence_groups"] == ["IG-LIMIT-001"]
    assert summary["contradict_independent_group_count"] == 1
    assert summary["contradict_source_origin_ids"] == ["ORIGIN-LIMIT-001"]
    assert summary["contradict_source_origin_count"] == 1


@pytest.mark.parametrize("status", ["EXTRACTED", "NEEDS_REVIEW", "REJECTED"])
@pytest.mark.parametrize(
    "claim_id,evidence_id,bucket",
    [
        ("CLM-PAYMENT-001", "EVD-006", "supporting_evidence_ids"),
        ("CLM-WORKFLOW-002", "EVD-010", "contradicting_evidence_ids"),
        ("CLM-PAYMENT-001", "EVD-004", "context_only_evidence_ids"),
    ],
)
def test_nonvalidated_evidence_is_excluded_from_every_relation(
    case: dict, status: str, claim_id: str, evidence_id: str, bucket: str
) -> None:
    _item(case["evidence"], "evidence_id", evidence_id)["validation_status"] = status
    summary = _summary(case, claim_id)
    assert evidence_id not in summary[bucket]
    assert summary["excluded_unvalidated_evidence_ids"] == [evidence_id]
    assert summary["excluded_unvalidated_evidence_count"] == 1


def test_missing_source_origin_is_reported_without_becoming_a_new_origin(case: dict) -> None:
    del _item(case["sources"], "source_id", "SRC-001")["source_origin_id"]
    summary = _summary(case, "CLM-PAIN-001")
    assert summary["supporting_evidence_count"] == 2
    assert summary["support_independent_group_count"] == 2
    assert summary["support_source_origin_ids"] == ["ORIGIN-PAIN-002"]
    assert summary["support_source_origin_count"] == 1
    assert summary["evidence_ids_without_source_origin"] == ["EVD-001"]


def test_evidence_group_may_be_absent_because_link_group_is_authoritative(case: dict) -> None:
    del _item(case["evidence"], "evidence_id", "EVD-001")["independence_group"]
    assert _summary(case, "CLM-PAIN-001")["support_independent_group_count"] == 2


def test_source_origin_is_read_from_source_not_evidence(case: dict) -> None:
    _item(case["evidence"], "evidence_id", "EVD-006")["source_origin_id"] = "NOT-THE-SOURCE-ORIGIN"
    assert _summary(case, "CLM-TRANSACTION-001")["support_source_origin_ids"] == ["ORIGIN-TXN-001"]


def test_relation_is_read_from_link_not_evidence_type(case: dict) -> None:
    _item(case["evidence"], "evidence_id", "EVD-004")["evidence_type"] = "PAYMENT"
    summary = _summary(case, "CLM-PAYMENT-001")
    assert "EVD-004" in summary["context_only_evidence_ids"]
    assert "EVD-004" not in summary["supporting_evidence_ids"]


def test_aggregation_is_deterministic_and_does_not_mutate_inputs(case: dict) -> None:
    before = copy.deepcopy(case)
    first = _summary(case, "CLM-PAYMENT-001")
    assert case == before
    for name in ("sources", "evidence", "evidence_links"):
        case[name].reverse()
    assert _summary(case, "CLM-PAYMENT-001") == first


def test_unrelated_claim_links_do_not_participate(case: dict) -> None:
    case["evidence"] = [item for item in case["evidence"] if item["evidence_id"] != "EVD-003"]
    assert _summary(case, "CLM-PAIN-001")["supporting_evidence_count"] == 2


def test_claim_requires_claim_id(case: dict) -> None:
    del _item(case["claims"], "claim_id", "CLM-PAIN-001")["claim_id"]
    with pytest.raises(EvidenceAggregationError, match="claim_id"):
        summarize_claim_evidence(
            case["claims"][0], case["sources"], case["evidence"], case["evidence_links"]
        )


def test_missing_linked_evidence_raises(case: dict) -> None:
    _item(case["evidence_links"], "evidence_link_id", "LNK-001")["evidence_id"] = "MISSING"
    with pytest.raises(EvidenceAggregationError, match="missing Evidence"):
        _summary(case, "CLM-PAIN-001")


def test_missing_linked_source_raises(case: dict) -> None:
    _item(case["evidence"], "evidence_id", "EVD-001")["source_id"] = "MISSING"
    with pytest.raises(EvidenceAggregationError, match="missing Source"):
        _summary(case, "CLM-PAIN-001")


@pytest.mark.parametrize("record_type,record_id,id_field", [
    ("sources", "SRC-001", "source_id"),
    ("evidence", "EVD-001", "evidence_id"),
    ("evidence_links", "LNK-001", "evidence_link_id"),
])
def test_duplicate_input_ids_raise(case: dict, record_type: str, record_id: str, id_field: str) -> None:
    case[record_type].append(copy.deepcopy(_item(case[record_type], id_field, record_id)))
    with pytest.raises(EvidenceAggregationError, match="Duplicate"):
        _summary(case, "CLM-PAIN-001")


def test_duplicate_claim_evidence_link_pair_raises(case: dict) -> None:
    duplicate = copy.deepcopy(_item(case["evidence_links"], "evidence_link_id", "LNK-001"))
    duplicate["evidence_link_id"] = "LNK-DUPLICATE"
    duplicate["relation"] = "CONTRADICTS"
    case["evidence_links"].append(duplicate)
    with pytest.raises(EvidenceAggregationError, match="Duplicate Link"):
        _summary(case, "CLM-PAIN-001")


def test_evidence_and_link_group_conflict_raises(case: dict) -> None:
    _item(case["evidence"], "evidence_id", "EVD-001")["independence_group"] = "DIFFERENT"
    with pytest.raises(EvidenceAggregationError, match="independence_group conflicts"):
        _summary(case, "CLM-PAIN-001")


@pytest.mark.parametrize("record_type,record_id,id_field", [
    ("sources", "SRC-001", "source_id"),
    ("evidence", "EVD-001", "evidence_id"),
    ("evidence_links", "LNK-001", "evidence_link_id"),
    ("claims", "CLM-PAIN-001", "claim_id"),
])
def test_related_run_id_mismatch_raises(
    case: dict, record_type: str, record_id: str, id_field: str
) -> None:
    _item(case[record_type], id_field, record_id)["research_run_id"] = "OTHER-RUN"
    with pytest.raises(EvidenceAggregationError, match="research_run_id"):
        _summary(case, "CLM-PAIN-001")
