"""Pure evaluation of the five basic Claim types in Step 5B-1."""

from typing import Any

from market_discovery.evaluation.evidence_aggregation import summarize_claim_evidence
from market_discovery.evaluation.gates import BASIC_GATES


class UnsupportedClaimTypeError(ValueError):
    """The Claim type has no gate in this evaluator version."""


_SUPPORTED_REASONS = {
    "WORKAROUND": "Validated direct workflow or workaround evidence satisfies the WORKAROUND gate.",
    "FEATURE": "Validated exact-feature evidence from an official product source satisfies the FEATURE gate.",
    "PRICING": "Validated pricing evidence from an official source satisfies the PRICING gate.",
    "ADOPTION": "Validated direct adoption evidence from an accepted source satisfies the ADOPTION gate.",
    "TRANSACTION": "Validated direct official transaction evidence satisfies the TRANSACTION gate.",
}


def evaluate_claim(
    claim: dict[str, Any],
    sources: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    evidence_links: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return a deterministic result without changing the Claim or its evidence."""
    claim_type = claim.get("claim_type")
    if claim_type not in BASIC_GATES:
        raise UnsupportedClaimTypeError(
            f"Claim type {claim_type!r} is not implemented in this evaluator version"
        )

    summary = summarize_claim_evidence(claim, sources, evidence, evidence_links)
    evidence_by_id = {item["evidence_id"]: item for item in evidence}
    gate = BASIC_GATES[claim_type]
    qualifying_ids = [
        evidence_id for evidence_id in summary["supporting_evidence_ids"]
        if gate(evidence_by_id[evidence_id])
    ]
    nonqualifying_ids = [
        evidence_id for evidence_id in summary["supporting_evidence_ids"]
        if evidence_id not in qualifying_ids
    ]

    if qualifying_ids:
        status = "SUPPORTED"
        reason = _SUPPORTED_REASONS[claim_type]
    elif summary["supporting_evidence_count"]:
        status = "SIGNAL"
        reason = (
            f"Validated supporting evidence exists, but none satisfies the {claim_type} gate."
        )
    else:
        status = "UNTESTED"
        reason = "No validated supporting evidence is linked to this claim."

    return {
        "claim_id": summary["claim_id"],
        "claim_type": claim_type,
        "evaluated_status": status,
        "status_reason": reason,
        "qualifying_supporting_evidence_ids": qualifying_ids,
        "nonqualifying_supporting_evidence_ids": nonqualifying_ids,
        "supporting_evidence_count": summary["supporting_evidence_count"],
        "support_independent_group_count": summary["support_independent_group_count"],
        "contradicting_evidence_ids": summary["contradicting_evidence_ids"],
        "context_only_evidence_ids": summary["context_only_evidence_ids"],
        "excluded_unvalidated_evidence_ids": summary["excluded_unvalidated_evidence_ids"],
    }
