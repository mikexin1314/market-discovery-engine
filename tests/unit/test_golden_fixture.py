"""Check only the static synthetic fixture's schemas and intended relationships."""

import json
from pathlib import Path

import pytest

from market_discovery.validation.schema_validator import validate_against_schema


ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = ROOT / "fixtures" / "market_discovery_golden"
SCHEMAS_ROOT = ROOT.parent / "schemas"


@pytest.fixture(scope="module")
def data() -> dict:
    names = [
        "research_run",
        "scenario_snapshot",
        "claims",
        "sources",
        "evidence",
        "evidence_links",
    ]
    return {
        name: json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))
        for name in names
    }


def _by_id(items: list[dict], field: str) -> dict[str, dict]:
    result = {item[field]: item for item in items}
    assert len(result) == len(items)
    return result


def _link(data: dict, claim_id: str, evidence_id: str) -> dict:
    matches = [
        link for link in data["evidence_links"]
        if link["claim_id"] == claim_id and link["evidence_id"] == evidence_id
    ]
    assert len(matches) == 1
    return matches[0]


def test_fixture_is_clearly_marked_synthetic() -> None:
    readme = (FIXTURE_DIR / "README.md").read_text(encoding="utf-8")
    assert readme.startswith("SYNTHETIC TEST FIXTURE")
    assert "NOT REAL MARKET EVIDENCE" in readme
    assert "fictional test data" in readme


def test_research_run_matches_schema(data: dict) -> None:
    validate_against_schema(data["research_run"], "research_run.schema.json", SCHEMAS_ROOT)


def test_scenario_snapshot_matches_schema(data: dict) -> None:
    validate_against_schema(data["scenario_snapshot"], "scenario_snapshot.schema.json", SCHEMAS_ROOT)


@pytest.mark.parametrize(
    "name,schema_name",
    [
        ("claims", "claim.schema.json"),
        ("sources", "source_record.schema.json"),
        ("evidence", "evidence.schema.json"),
        ("evidence_links", "evidence_link.schema.json"),
    ],
)
def test_each_collection_item_matches_schema(data: dict, name: str, schema_name: str) -> None:
    assert data[name]
    for item in data[name]:
        validate_against_schema(item, schema_name, SCHEMAS_ROOT)


def test_fixture_has_expected_item_counts(data: dict) -> None:
    assert len(data["claims"]) == 9
    assert len(data["sources"]) == 9
    assert len(data["evidence"]) == 10
    assert len(data["evidence_links"]) == 18


def test_research_run_references_snapshot(data: dict) -> None:
    assert data["research_run"]["scenario_snapshot_id"] == data["scenario_snapshot"]["scenario_snapshot_id"]


@pytest.mark.parametrize("name", ["claims", "sources", "evidence", "evidence_links"])
def test_all_items_belong_to_the_research_run(data: dict, name: str) -> None:
    run_id = data["research_run"]["research_run_id"]
    assert all(item["research_run_id"] == run_id for item in data[name])


def test_every_evidence_traces_to_a_source(data: dict) -> None:
    sources = _by_id(data["sources"], "source_id")
    for item in data["evidence"]:
        source = sources[item["source_id"]]
        assert item["source_origin_id"] == source["source_origin_id"]


def test_every_link_traces_to_claim_and_evidence(data: dict) -> None:
    claims = _by_id(data["claims"], "claim_id")
    evidence = _by_id(data["evidence"], "evidence_id")
    _by_id(data["evidence_links"], "evidence_link_id")
    for link in data["evidence_links"]:
        assert link["claim_id"] in claims
        assert link["evidence_id"] in evidence
        assert link["independence_group"] == evidence[link["evidence_id"]]["independence_group"]


def test_pain_has_two_independent_supporting_origins(data: dict) -> None:
    sources = _by_id(data["sources"], "source_id")
    evidence = _by_id(data["evidence"], "evidence_id")
    links = [
        link for link in data["evidence_links"]
        if link["claim_id"] == "CLM-PAIN-001" and link["relation"] == "SUPPORTS"
    ]
    assert len(links) >= 2
    assert {link["independence_group"] for link in links} >= {"IG-PAIN-001", "IG-PAIN-002"}
    origins = {sources[evidence[link["evidence_id"]]["source_id"]]["source_origin_id"] for link in links}
    assert {"ORIGIN-PAIN-001", "ORIGIN-PAIN-002"} <= origins


def test_pricing_is_context_only_for_payment(data: dict) -> None:
    assert _link(data, "CLM-PRICING-001", "EVD-004")["relation"] == "SUPPORTS"
    link = _link(data, "CLM-PAYMENT-001", "EVD-004")
    assert link["relation"] == "CONTEXT_ONLY"
    assert "not that a buyer paid" in link["reasoning_note"]


def test_adoption_is_context_only_for_payment(data: dict) -> None:
    assert _link(data, "CLM-ADOPTION-001", "EVD-005")["relation"] == "SUPPORTS"
    link = _link(data, "CLM-PAYMENT-001", "EVD-005")
    assert link["relation"] == "CONTEXT_ONLY"
    assert "does not establish payment" in link["reasoning_note"]


def test_official_paid_contract_supports_transaction_and_exact_payment(data: dict) -> None:
    evidence = _by_id(data["evidence"], "evidence_id")
    assert evidence["EVD-006"]["scenario_relevance"] == "EXACT_FEATURE"
    assert evidence["EVD-006"]["authority_basis"] == "OFFICIAL_TRANSACTION_RECORD"
    assert _link(data, "CLM-TRANSACTION-001", "EVD-006")["relation"] == "SUPPORTS"
    assert _link(data, "CLM-PAYMENT-001", "EVD-006")["relation"] == "SUPPORTS"


def test_transaction_repost_shares_origin_cluster_and_independence_group(data: dict) -> None:
    sources = _by_id(data["sources"], "source_id")
    evidence = _by_id(data["evidence"], "evidence_id")
    assert sources["SRC-006"]["source_origin_id"] == sources["SRC-007"]["source_origin_id"] == "ORIGIN-TXN-001"
    assert sources["SRC-006"]["evidence_cluster_id"] == sources["SRC-007"]["evidence_cluster_id"] == "CLUSTER-TXN-001"
    assert evidence["EVD-006"]["independence_group"] == evidence["EVD-007"]["independence_group"] == "IG-TXN-001"
    assert _link(data, "CLM-TRANSACTION-001", "EVD-007")["relation"] == "SUPPORTS"


def test_category_transaction_is_context_only_for_exact_feature_payment(data: dict) -> None:
    evidence = _by_id(data["evidence"], "evidence_id")
    assert evidence["EVD-008"]["scenario_relevance"] == "CATEGORY"
    link = _link(data, "CLM-PAYMENT-001", "EVD-008")
    assert link["relation"] == "CONTEXT_ONLY"
    assert "does not prove payment for the exact" in link["reasoning_note"]


def test_contradicting_evidence_is_preserved(data: dict) -> None:
    contradictions = [link for link in data["evidence_links"] if link["relation"] == "CONTRADICTS"]
    assert contradictions
    assert _link(data, "CLM-WORKFLOW-002", "EVD-010")["relation"] == "CONTRADICTS"


def test_one_transaction_does_not_preset_a_stable_market_status(data: dict) -> None:
    claims = _by_id(data["claims"], "claim_id")
    assert claims["CLM-COMMERCIAL-001"]["claim_status"] == "UNTESTED"
    for evidence_id in ("EVD-006", "EVD-007", "EVD-008"):
        assert _link(data, "CLM-COMMERCIAL-001", evidence_id)["relation"] == "CONTEXT_ONLY"


def test_all_claims_remain_untested(data: dict) -> None:
    assert {claim["claim_status"] for claim in data["claims"]} == {"UNTESTED"}


def test_fixture_urls_use_reserved_example_domain(data: dict) -> None:
    assert all(source["source_url"].startswith("https://example.com/synthetic-fixture/") for source in data["sources"])
