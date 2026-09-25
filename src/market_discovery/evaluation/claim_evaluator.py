"""Pure evaluation of the five basic Claim types in Step 5B-1."""

from typing import Any

from market_discovery.evaluation.evidence_aggregation import summarize_claim_evidence
from market_discovery.evaluation.gates import BASIC_GATES, HIGH_RISK_GATES


class UnsupportedClaimTypeError(ValueError):
    """The Claim type has no gate in this evaluator version."""


_SUPPORTED_REASONS = {
    "WORKAROUND": "Validated direct workflow or workaround evidence satisfies the WORKAROUND gate.",
    "FEATURE": "Validated exact-feature evidence from an official product source satisfies the FEATURE gate.",
    "PRICING": "Validated pricing evidence from an official source satisfies the PRICING gate.",
    "ADOPTION": "Validated direct adoption evidence from an accepted source satisfies the ADOPTION gate.",
    "TRANSACTION": "Validated direct official transaction evidence satisfies the TRANSACTION gate.",
}


_GATES = {**BASIC_GATES, **HIGH_RISK_GATES}


def _pain_result(
    qualifying_ids: list[str],
    summary: dict[str, Any],
    evidence_by_id: dict[str, dict[str, Any]],
    evidence_links: list[dict[str, Any]],
) -> tuple[str, str]:
    if not qualifying_ids:
        return "SIGNAL", "Validated supporting evidence exists, but none meets the PAIN audience and context conditions."

    has_direct = any(evidence_by_id[evidence_id].get("directness") == "DIRECT" for evidence_id in qualifying_ids)
    group_by_evidence = {
        link["evidence_id"]: link["independence_group"]
        for link in evidence_links
        if link.get("claim_id") == summary["claim_id"]
        and link.get("relation") == "SUPPORTS"
        and link.get("evidence_id") in qualifying_ids
    }
    group_count = len(set(group_by_evidence.values()))
    if not has_direct:
        return "SIGNAL", f"{group_count} qualifying independent group(s) exist, but none has direct PAIN evidence."

    validated_contradictions = set(summary["contradicting_evidence_ids"])
    has_strong_contradiction = any(
        link.get("claim_id") == summary["claim_id"]
        and link.get("relation") == "CONTRADICTS"
        and link.get("evidence_id") in validated_contradictions
        and link.get("relevance_level") in {"EXACT", "STRONG"}
        for link in evidence_links
    )
    if group_count >= 2 and not has_strong_contradiction:
        return "CORROBORATED", f"{group_count} independent qualifying PAIN groups include direct evidence and no strong validated contradiction."
    if has_strong_contradiction:
        return "SUPPORTED", f"{group_count} independent qualifying PAIN groups include direct evidence; strong relevant contradicting evidence prevents CORROBORATED."
    return "SUPPORTED", f"{group_count} independent qualifying PAIN group(s) include direct evidence."


def _commercial_market_result(
    qualifying_ids: list[str],
    summary: dict[str, Any],
    evidence_by_id: dict[str, dict[str, Any]],
    sources_by_id: dict[str, dict[str, Any]],
    evidence_links: list[dict[str, Any]],
) -> tuple[str, str]:
    qualifying_set = set(qualifying_ids)
    groups = {
        link["independence_group"]
        for link in evidence_links
        if link.get("claim_id") == summary["claim_id"]
        and link.get("relation") == "SUPPORTS"
        and link.get("evidence_id") in qualifying_set
    }
    origins = {
        source_origin
        for evidence_id in qualifying_ids
        if (source_origin := sources_by_id[evidence_by_id[evidence_id]["source_id"]].get("source_origin_id"))
    }
    buyers = {evidence_by_id[evidence_id]["subject_name"].strip() for evidence_id in qualifying_ids}
    counts = (
        f"{len(qualifying_ids)} qualifying evidence item(s), {len(groups)} independent group(s), "
        f"{len(origins)} source origin(s), and {len(buyers)} buyer(s)"
    )
    if min(len(qualifying_ids), len(groups), len(origins), len(buyers)) >= 2:
        return "SUPPORTED", f"{counts} satisfy the repeated multi-buyer COMMERCIAL_MARKET gate."
    return "SIGNAL", f"{counts} do not satisfy the repeated multi-buyer COMMERCIAL_MARKET gate."


def evaluate_claim(
    claim: dict[str, Any],
    sources: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    evidence_links: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return a deterministic result without changing the Claim or its evidence."""
    claim_type = claim.get("claim_type")
    if claim_type not in _GATES:
        raise UnsupportedClaimTypeError(
            f"Claim type {claim_type!r} is not implemented in this evaluator version"
        )

    summary = summarize_claim_evidence(claim, sources, evidence, evidence_links)
    evidence_by_id = {item["evidence_id"]: item for item in evidence}
    gate = _GATES[claim_type]
    qualifying_ids = [
        evidence_id for evidence_id in summary["supporting_evidence_ids"]
        if gate(evidence_by_id[evidence_id])
    ]
    nonqualifying_ids = [
        evidence_id for evidence_id in summary["supporting_evidence_ids"]
        if evidence_id not in qualifying_ids
    ]

    if not summary["supporting_evidence_count"]:
        status = "UNTESTED"
        reason = "No validated supporting evidence is linked to this claim."
    elif claim_type == "PAIN":
        status, reason = _pain_result(qualifying_ids, summary, evidence_by_id, evidence_links)
    elif claim_type == "COMMERCIAL_MARKET":
        sources_by_id = {item["source_id"]: item for item in sources}
        status, reason = _commercial_market_result(
            qualifying_ids, summary, evidence_by_id, sources_by_id, evidence_links
        )
    elif qualifying_ids:
        status = "SUPPORTED"
        reason = (
            "Validated direct exact-feature payment or transaction evidence satisfies the PAYMENT gate."
            if claim_type == "PAYMENT" else _SUPPORTED_REASONS[claim_type]
        )
    else:
        status = "SIGNAL"
        reason = (
            f"Validated supporting evidence exists, but none satisfies the {claim_type} gate."
        )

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
