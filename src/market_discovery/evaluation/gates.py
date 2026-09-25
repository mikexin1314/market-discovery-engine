"""Minimum evidence conditions for the five Step 5B-1 Claim types."""

from collections.abc import Callable
from typing import Any


EvidenceGate = Callable[[dict[str, Any]], bool]


def _workaround(evidence: dict[str, Any]) -> bool:
    return (
        evidence.get("evidence_type") in {"WORKAROUND", "WORKFLOW"}
        and evidence.get("directness") == "DIRECT"
    )


def _feature(evidence: dict[str, Any]) -> bool:
    return (
        evidence.get("evidence_type") == "FEATURE"
        and evidence.get("scenario_relevance") == "EXACT_FEATURE"
        and evidence.get("authority_basis") == "OFFICIAL_PRODUCT_SOURCE"
    )


def _pricing(evidence: dict[str, Any]) -> bool:
    return (
        evidence.get("evidence_type") == "PRICING"
        and evidence.get("authority_basis")
        in {"OFFICIAL_PRODUCT_SOURCE", "OFFICIAL_TRANSACTION_RECORD"}
        and bool(evidence.get("scenario_relevance"))
    )


def _adoption(evidence: dict[str, Any]) -> bool:
    # The Claim-specific scope relationship is supplied by its SUPPORTS Link.
    return (
        evidence.get("evidence_type") == "ADOPTION"
        and evidence.get("directness") == "DIRECT"
        and evidence.get("authority_basis") in {"CUSTOMER_RECORD", "OFFICIAL_PRODUCT_SOURCE"}
        and evidence.get("scenario_relevance")
        in {"PRODUCT", "SOLUTION_MODULE", "EXACT_FEATURE"}
    )


def _transaction(evidence: dict[str, Any]) -> bool:
    # For this step's module-level Claim, exact-feature or module evidence fits.
    return (
        evidence.get("evidence_type") == "TRANSACTION"
        and evidence.get("directness") == "DIRECT"
        and evidence.get("authority_basis") == "OFFICIAL_TRANSACTION_RECORD"
        and evidence.get("scenario_relevance") in {"EXACT_FEATURE", "SOLUTION_MODULE"}
    )


def _pain(evidence: dict[str, Any]) -> bool:
    return (
        evidence.get("evidence_type") in {"PAIN", "WORKFLOW"}
        and evidence.get("audience_match") in {"EXACT", "CLOSE"}
        and evidence.get("context_match") in {"EXACT", "CLOSE"}
    )


def _exact_direct_payment(evidence: dict[str, Any]) -> bool:
    return (
        evidence.get("evidence_type") in {"PAYMENT", "TRANSACTION"}
        and evidence.get("directness") == "DIRECT"
        and evidence.get("scenario_relevance") == "EXACT_FEATURE"
        and evidence.get("authority_basis")
        in {"OFFICIAL_TRANSACTION_RECORD", "CUSTOMER_RECORD", "FIRST_PERSON_EXPERIENCE"}
    )


def _commercial_market(evidence: dict[str, Any]) -> bool:
    name = evidence.get("subject_name")
    return (
        _exact_direct_payment(evidence)
        and evidence.get("subject_type") in {"COMPANY", "GOVERNMENT"}
        and isinstance(name, str)
        and bool(name.strip())
    )


BASIC_GATES: dict[str, EvidenceGate] = {
    "WORKAROUND": _workaround,
    "FEATURE": _feature,
    "PRICING": _pricing,
    "ADOPTION": _adoption,
    "TRANSACTION": _transaction,
}


HIGH_RISK_GATES: dict[str, EvidenceGate] = {
    "PAIN": _pain,
    "PAYMENT": _exact_direct_payment,
    "COMMERCIAL_MARKET": _commercial_market,
}
