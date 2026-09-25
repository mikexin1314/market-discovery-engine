"""Offline acceptance of the frozen M1 Evidence Core contracts."""

import copy
import json
from pathlib import Path

import pytest

from market_discovery.evaluation.claim_evaluator import UnsupportedClaimTypeError, evaluate_claim
from market_discovery.evaluation.evidence_aggregation import summarize_claim_evidence
from market_discovery.storage.run_store import RunStore
from market_discovery.validation.schema_validator import validate_against_schema


ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas"
GOLDEN = ROOT / "tests" / "fixtures" / "market_discovery_golden"
EXPECTED = {
    "CLM-PAIN-001": "CORROBORATED",
    "CLM-WORKAROUND-001": "SUPPORTED",
    "CLM-FEATURE-001": "SUPPORTED",
    "CLM-PRICING-001": "SUPPORTED",
    "CLM-ADOPTION-001": "SUPPORTED",
    "CLM-PAYMENT-001": "SUPPORTED",
    "CLM-TRANSACTION-001": "SUPPORTED",
    "CLM-COMMERCIAL-001": "UNTESTED",
    "CLM-WORKFLOW-002": "UNTESTED",
}


def _load(name: str) -> dict | list[dict]:
    return json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def case() -> dict:
    return {name: _load(name) for name in (
        "research_run", "scenario_snapshot", "claims", "sources", "evidence", "evidence_links"
    )}


def _get(items: list[dict], key: str, value: str) -> dict:
    return next(item for item in items if item[key] == value)


def _evaluate(case: dict, claim_id: str) -> dict:
    return evaluate_claim(
        _get(case["claims"], "claim_id", claim_id),
        case["sources"], case["evidence"], case["evidence_links"],
    )


def _summary(case: dict, claim_id: str) -> dict:
    return summarize_claim_evidence(
        _get(case["claims"], "claim_id", claim_id),
        case["sources"], case["evidence"], case["evidence_links"],
    )


def _second_buyer(case: dict) -> None:
    source = copy.deepcopy(_get(case["sources"], "source_id", "SRC-006"))
    source.update({
        "source_id": "SRC-ACCEPTANCE-2",
        "source_url": "https://example.com/synthetic-fixture/acceptance-second-buyer",
        "source_origin_id": "ORIGIN-ACCEPTANCE-2",
    })
    case["sources"].append(source)
    evidence = copy.deepcopy(_get(case["evidence"], "evidence_id", "EVD-006"))
    evidence.update({
        "evidence_id": "EVD-ACCEPTANCE-2",
        "source_id": source["source_id"],
        "source_origin_id": source["source_origin_id"],
        "independence_group": "IG-ACCEPTANCE-2",
        "subject_type": "COMPANY",
        "subject_name": "Buyer-B",
        "excerpt": "Buyer-B paid for the exact conversation summarization feature.",
        "structured_fact": "Buyer-B completed a paid exact-feature transaction.",
    })
    case["evidence"].append(evidence)
    link = copy.deepcopy(_get(case["evidence_links"], "evidence_link_id", "LNK-014"))
    link.update({
        "evidence_link_id": "LNK-ACCEPTANCE-2",
        "evidence_id": evidence["evidence_id"],
        "relation": "SUPPORTS",
        "independence_group": evidence["independence_group"],
    })
    case["evidence_links"].append(link)


def _one_buyer(case: dict) -> None:
    evidence = _get(case["evidence"], "evidence_id", "EVD-006")
    evidence.update({"subject_type": "COMPANY", "subject_name": "Buyer-A"})
    _get(case["evidence_links"], "evidence_link_id", "LNK-014")["relation"] = "SUPPORTS"


def test_complete_offline_flow_validates_persists_aggregates_and_evaluates(
    case: dict, tmp_path: Path
) -> None:
    assert "SYNTHETIC TEST FIXTURE" in (GOLDEN / "README.md").read_text(encoding="utf-8")
    validate_against_schema(case["research_run"], "research_run.schema.json", SCHEMAS)
    validate_against_schema(case["scenario_snapshot"], "scenario_snapshot.schema.json", SCHEMAS)
    for collection, schema in (
        ("claims", "claim.schema.json"),
        ("sources", "source_record.schema.json"),
        ("evidence", "evidence.schema.json"),
        ("evidence_links", "evidence_link.schema.json"),
    ):
        for item in case[collection]:
            validate_against_schema(item, schema, SCHEMAS)

    store = RunStore(tmp_path / "runs", SCHEMAS)
    store.create_run(case["research_run"], case["scenario_snapshot"])
    assert store.load_research_run("golden-run-001") == case["research_run"]
    assert store.load_scenario_snapshot("golden-run-001") == case["scenario_snapshot"]

    assert {item["claim_id"] for item in case["claims"]} == set(EXPECTED)
    for claim_id, expected_status in EXPECTED.items():
        summary = _summary(case, claim_id)
        result = _evaluate(case, claim_id)
        assert summary["claim_id"] == claim_id
        assert result["evaluated_status"] == expected_status


def test_every_evidence_has_one_source_and_every_link_is_traceable(case: dict) -> None:
    sources = {item["source_id"]: item for item in case["sources"]}
    claims = {item["claim_id"]: item for item in case["claims"]}
    evidence = {item["evidence_id"]: item for item in case["evidence"]}
    assert len(sources) == len(case["sources"])
    assert len(claims) == len(case["claims"])
    assert len(evidence) == len(case["evidence"])
    run_id = case["research_run"]["research_run_id"]
    for item in case["evidence"]:
        assert item["source_id"] in sources
        assert item["research_run_id"] == sources[item["source_id"]]["research_run_id"] == run_id
    for link in case["evidence_links"]:
        assert link["claim_id"] in claims
        assert link["evidence_id"] in evidence
        assert link["research_run_id"] == claims[link["claim_id"]]["research_run_id"]
        assert link["research_run_id"] == evidence[link["evidence_id"]]["research_run_id"] == run_id


@pytest.mark.parametrize("status", ["EXTRACTED", "NEEDS_REVIEW", "REJECTED"])
def test_unvalidated_evidence_cannot_affect_formal_evaluation(case: dict, status: str) -> None:
    _get(case["evidence"], "evidence_id", "EVD-003")["validation_status"] = status
    result = _evaluate(case, "CLM-FEATURE-001")
    assert result["evaluated_status"] == "UNTESTED"
    assert result["qualifying_supporting_evidence_ids"] == []
    assert result["excluded_unvalidated_evidence_ids"] == ["EVD-003"]


def test_context_only_never_becomes_support(case: dict) -> None:
    payment = _summary(case, "CLM-PAYMENT-001")
    assert payment["context_only_evidence_ids"] == ["EVD-004", "EVD-005", "EVD-008"]
    assert payment["supporting_evidence_ids"] == ["EVD-006"]
    assert _evaluate(case, "CLM-PAYMENT-001")["qualifying_supporting_evidence_ids"] == ["EVD-006"]
    commercial = _summary(case, "CLM-COMMERCIAL-001")
    assert commercial["context_only_evidence_ids"] == ["EVD-006", "EVD-007", "EVD-008"]
    assert commercial["supporting_evidence_count"] == 0
    assert _evaluate(case, "CLM-COMMERCIAL-001")["evaluated_status"] == "UNTESTED"


@pytest.mark.parametrize("evidence_id", ["EVD-004", "EVD-005", "EVD-008"])
def test_pricing_adoption_or_category_transaction_cannot_prove_payment(
    case: dict, evidence_id: str
) -> None:
    payment_claim = "CLM-PAYMENT-001"
    case["evidence_links"] = [
        link for link in case["evidence_links"]
        if link["claim_id"] != payment_claim or link["evidence_id"] == evidence_id
    ]
    link = next(link for link in case["evidence_links"] if link["claim_id"] == payment_claim)
    link["relation"] = "SUPPORTS"
    item = _get(case["evidence"], "evidence_id", evidence_id)
    assert item["validation_status"] == "VALIDATED"
    assert item["directness"] == "DIRECT"
    assert _evaluate(case, payment_claim)["evaluated_status"] == "SIGNAL"
    assert _evaluate(case, payment_claim)["qualifying_supporting_evidence_ids"] == []


def test_official_transaction_and_repost_are_one_independent_origin(case: dict) -> None:
    summary = _summary(case, "CLM-TRANSACTION-001")
    assert summary["supporting_evidence_count"] == 2
    assert summary["support_independent_group_count"] == 1
    assert summary["support_source_origin_count"] == 1
    assert _evaluate(case, "CLM-TRANSACTION-001")["evaluated_status"] == "SUPPORTED"


def test_pain_needs_independent_support_for_corroboration(case: dict) -> None:
    assert _evaluate(case, "CLM-PAIN-001")["evaluated_status"] == "CORROBORATED"
    _get(case["evidence"], "evidence_id", "EVD-002")["independence_group"] = "IG-PAIN-001"
    _get(case["evidence_links"], "evidence_link_id", "LNK-002")["independence_group"] = "IG-PAIN-001"
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "SUPPORTED"
    assert _summary(case, "CLM-PAIN-001")["support_independent_group_count"] == 1


@pytest.mark.parametrize("relevance", ["EXACT", "STRONG"])
def test_strong_contradiction_blocks_pain_corroboration(case: dict, relevance: str) -> None:
    link = copy.deepcopy(_get(case["evidence_links"], "evidence_link_id", "LNK-017"))
    link.update({
        "evidence_link_id": "LNK-ACCEPTANCE-CONTRA",
        "claim_id": "CLM-PAIN-001",
        "relevance_level": relevance,
    })
    case["evidence_links"].append(link)
    result = _evaluate(case, "CLM-PAIN-001")
    assert result["evaluated_status"] == "SUPPORTED"
    assert "EVD-009" in result["contradicting_evidence_ids"]
    assert "prevents CORROBORATED" in result["status_reason"]


def test_one_transaction_supports_payment_and_transaction_but_not_market(case: dict) -> None:
    _one_buyer(case)
    assert _evaluate(case, "CLM-PAYMENT-001")["evaluated_status"] == "SUPPORTED"
    assert _evaluate(case, "CLM-TRANSACTION-001")["evaluated_status"] == "SUPPORTED"
    market = _evaluate(case, "CLM-COMMERCIAL-001")
    assert market["evaluated_status"] == "SIGNAL"
    assert market["qualifying_supporting_evidence_ids"] == ["EVD-006"]


def test_repeated_multi_buyer_market_requires_all_independence_conditions(case: dict) -> None:
    _one_buyer(case)
    _second_buyer(case)
    assert _evaluate(case, "CLM-COMMERCIAL-001")["evaluated_status"] == "SUPPORTED"


@pytest.mark.parametrize(
    "broken_dimension",
    ["evidence_count", "independence_group", "source_origin_id", "buyer_name",
     "subject_type", "scenario_relevance", "directness", "authority_basis"],
)
def test_repeated_market_fails_when_any_required_dimension_is_broken(
    case: dict, broken_dimension: str
) -> None:
    _one_buyer(case)
    _second_buyer(case)
    second = _get(case["evidence"], "evidence_id", "EVD-ACCEPTANCE-2")
    if broken_dimension == "evidence_count":
        case["evidence_links"] = [
            link for link in case["evidence_links"]
            if link["evidence_link_id"] != "LNK-ACCEPTANCE-2"
        ]
    elif broken_dimension == "independence_group":
        second["independence_group"] = "IG-TXN-001"
        _get(case["evidence_links"], "evidence_link_id", "LNK-ACCEPTANCE-2")["independence_group"] = "IG-TXN-001"
    elif broken_dimension == "source_origin_id":
        _get(case["sources"], "source_id", "SRC-ACCEPTANCE-2")["source_origin_id"] = "ORIGIN-TXN-001"
    elif broken_dimension == "buyer_name":
        second["subject_name"] = "Buyer-A"
    elif broken_dimension == "subject_type":
        second["subject_type"] = "PERSON"
    elif broken_dimension == "scenario_relevance":
        second["scenario_relevance"] = "CATEGORY"
    elif broken_dimension == "directness":
        second["directness"] = "INDIRECT"
    elif broken_dimension == "authority_basis":
        second["authority_basis"] = "MEDIA_REPORT"
    assert _evaluate(case, "CLM-COMMERCIAL-001")["evaluated_status"] == "SIGNAL"


def test_missing_source_origin_is_not_replaced_by_source_id(case: dict) -> None:
    _one_buyer(case)
    _second_buyer(case)
    _get(case["sources"], "source_id", "SRC-ACCEPTANCE-2").pop("source_origin_id")
    summary = _summary(case, "CLM-COMMERCIAL-001")
    assert summary["support_independent_group_count"] == 2
    assert summary["support_source_origin_ids"] == ["ORIGIN-TXN-001"]
    assert summary["evidence_ids_without_source_origin"] == ["EVD-ACCEPTANCE-2"]
    assert _evaluate(case, "CLM-COMMERCIAL-001")["evaluated_status"] == "SIGNAL"


def test_all_schema_claim_types_are_handled_and_unknown_type_fails(case: dict) -> None:
    schema = json.loads((SCHEMAS / "claim.schema.json").read_text(encoding="utf-8"))
    claim = _get(case["claims"], "claim_id", "CLM-FEATURE-001")
    for claim_type in schema["properties"]["claim_type"]["enum"]:
        claim["claim_type"] = claim_type
        assert _evaluate(case, claim["claim_id"])["claim_type"] == claim_type
    claim["claim_type"] = "UNKNOWN"
    with pytest.raises(UnsupportedClaimTypeError):
        _evaluate(case, claim["claim_id"])


def test_evaluator_is_side_effect_free(case: dict) -> None:
    before = copy.deepcopy(case)
    for claim in case["claims"]:
        _evaluate(case, claim["claim_id"])
    assert case == before


def test_snapshot_immutable_through_run_store_public_api(case: dict, tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs", SCHEMAS)
    store.create_run(case["research_run"], case["scenario_snapshot"])
    snapshot_path = store.runs_root / "golden-run-001" / "00_input" / "scenario_snapshot.json"
    snapshot_bytes = snapshot_path.read_bytes()
    assert store.load_scenario_snapshot("golden-run-001") == case["scenario_snapshot"]
    assert not hasattr(store, "save_scenario_snapshot")
    assert not hasattr(store, "update_scenario_snapshot")
    updated = copy.deepcopy(case["research_run"])
    updated["run_status"] = "COMPLETED"
    updated["updated_at"] = "2026-01-15T11:00:00Z"
    store.save_research_run("golden-run-001", updated)
    assert store.load_research_run("golden-run-001") == updated
    assert snapshot_path.read_bytes() == snapshot_bytes
    assert store.load_scenario_snapshot("golden-run-001") == case["scenario_snapshot"]


def test_run_store_rejects_mismatched_snapshot_without_partial_run(case: dict, tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs", SCHEMAS)
    case["scenario_snapshot"]["scenario_snapshot_id"] = "mismatched-snapshot"
    with pytest.raises(ValueError, match="scenario_snapshot_id"):
        store.create_run(case["research_run"], case["scenario_snapshot"])
    assert not (store.runs_root / "golden-run-001").exists()


def test_all_golden_claims_remain_untested_on_disk(case: dict) -> None:
    assert all(claim["claim_status"] == "UNTESTED" for claim in case["claims"])
    for claim_id in EXPECTED:
        _evaluate(case, claim_id)
    assert all(claim["claim_status"] == "UNTESTED" for claim in _load("claims"))


def test_fixture_is_explicitly_synthetic() -> None:
    readme = (GOLDEN / "README.md").read_text(encoding="utf-8")
    assert "SYNTHETIC TEST FIXTURE" in readme
    assert "NOT REAL MARKET EVIDENCE" in readme
