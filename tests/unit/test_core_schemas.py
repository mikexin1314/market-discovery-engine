"""Shape checks for the four frozen M1 core data contracts."""

import json
from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker, ValidationError


SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schemas"
SCHEMA_FILES = {
    "claim": "claim.schema.json",
    "source": "source_record.schema.json",
    "evidence": "evidence.schema.json",
    "link": "evidence_link.schema.json",
}


@pytest.fixture(scope="module", params=SCHEMA_FILES)
def validator(request: pytest.FixtureRequest) -> tuple[str, Draft202012Validator]:
    name = request.param
    schema = json.loads((SCHEMA_DIR / SCHEMA_FILES[name]).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["$id"]
    assert schema["additionalProperties"] is False
    return name, Draft202012Validator(schema, format_checker=FormatChecker())


def _validate(name: str, document: dict) -> None:
    schema = json.loads((SCHEMA_DIR / SCHEMA_FILES[name]).read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(document)


def _claim() -> dict:
    return {
        "claim_id": "claim-1",
        "research_run_id": "run-1",
        "schema_version": "0.1",
        "claim_type": "PAIN",
        "claim_statement": "Support staff spend time summarizing requests.",
        "origin_type": "SEED_HYPOTHESIS",
        "claim_status": "UNTESTED",
    }


def _source() -> dict:
    return {
        "source_id": "source-1",
        "research_run_id": "run-1",
        "schema_version": "0.1",
        "discovery_method": "SEARCH",
        "discovered_at": "2026-09-25T10:00:00Z",
        "source_type": "USER_REVIEW",
        "source_url": "https://example.org/review/1",
        "captured_at": "2026-09-25T10:05:00Z",
        "source_status": "READ",
    }


def _evidence() -> dict:
    return {
        "evidence_id": "evidence-1",
        "research_run_id": "run-1",
        "source_id": "source-1",
        "schema_version": "0.1",
        "evidence_type": "PAIN",
        "excerpt": "Writing a summary for every request takes time.",
        "structured_fact": "A reviewer reports time spent summarizing requests.",
        "directness": "DIRECT",
        "authority_basis": "FIRST_PERSON_EXPERIENCE",
        "audience_match": "EXACT",
        "context_match": "EXACT",
        "extracted_at": "2026-09-25T10:10:00Z",
        "validation_status": "EXTRACTED",
    }


def _link() -> dict:
    return {
        "evidence_link_id": "link-1",
        "research_run_id": "run-1",
        "claim_id": "claim-1",
        "evidence_id": "evidence-1",
        "relation": "SUPPORTS",
        "relevance_level": "EXACT",
        "reasoning_note": "The reviewer describes the same work.",
        "independence_group": "origin-1",
        "created_at": "2026-09-25T10:15:00Z",
    }


def test_schema_is_draft_2020_12(validator: tuple[str, Draft202012Validator]) -> None:
    assert isinstance(validator[1], Draft202012Validator)


def test_minimal_claim_is_valid() -> None:
    _validate("claim", _claim())


@pytest.mark.parametrize("field,value", [("claim_type", "UNKNOWN"), ("claim_status", "VERIFIED")])
def test_claim_rejects_invalid_enum(field: str, value: str) -> None:
    document = _claim()
    document[field] = value
    with pytest.raises(ValidationError):
        _validate("claim", document)


def test_claim_rejects_undeclared_field() -> None:
    document = _claim()
    document["source_url"] = "https://example.org"
    with pytest.raises(ValidationError):
        _validate("claim", document)


def test_minimal_source_is_valid() -> None:
    _validate("source", _source())


def test_source_rejects_invalid_type() -> None:
    document = _source()
    document["source_type"] = "SOCIAL_MEDIA"
    with pytest.raises(ValidationError):
        _validate("source", document)


def test_source_requires_url() -> None:
    document = _source()
    del document["source_url"]
    with pytest.raises(ValidationError):
        _validate("source", document)


def test_minimal_pain_evidence_is_valid_without_scenario_relevance() -> None:
    _validate("evidence", _evidence())


@pytest.mark.parametrize(
    "evidence_type",
    ["SOLUTION", "FEATURE", "PRICING", "ADOPTION", "PAYMENT", "TRANSACTION"],
)
def test_commercial_evidence_requires_scenario_relevance(evidence_type: str) -> None:
    document = _evidence()
    document["evidence_type"] = evidence_type
    with pytest.raises(ValidationError):
        _validate("evidence", document)
    document["scenario_relevance"] = "PRODUCT"
    _validate("evidence", document)


def test_evidence_rejects_invalid_validation_status() -> None:
    document = _evidence()
    document["validation_status"] = "VERIFIED"
    with pytest.raises(ValidationError):
        _validate("evidence", document)


def test_evidence_requires_excerpt() -> None:
    document = _evidence()
    del document["excerpt"]
    with pytest.raises(ValidationError):
        _validate("evidence", document)


def test_supports_link_is_valid() -> None:
    _validate("link", _link())


def test_link_rejects_invalid_relation() -> None:
    document = _link()
    document["relation"] = "PROVES"
    with pytest.raises(ValidationError):
        _validate("link", document)


def test_link_requires_independence_group() -> None:
    document = _link()
    del document["independence_group"]
    with pytest.raises(ValidationError):
        _validate("link", document)


@pytest.mark.parametrize(
    "name,document,field,value",
    [
        ("source", _source(), "source_url", "not a URI"),
        ("source", _source(), "captured_at", "yesterday"),
        ("evidence", _evidence(), "extracted_at", "yesterday"),
        ("link", _link(), "created_at", "yesterday"),
        ("claim", _claim(), "evaluated_at", "yesterday"),
    ],
)
def test_format_checker_rejects_invalid_uri_or_timestamp(
    name: str, document: dict, field: str, value: str
) -> None:
    invalid = deepcopy(document)
    invalid[field] = value
    with pytest.raises(ValidationError):
        _validate(name, invalid)
