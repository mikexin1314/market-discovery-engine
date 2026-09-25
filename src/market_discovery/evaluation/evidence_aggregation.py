"""Deterministic, status-neutral aggregation of evidence linked to one Claim."""

from typing import Any


class EvidenceAggregationError(ValueError):
    """Related evidence data is missing, duplicated, or inconsistent."""


def _index_unique(items: list[dict[str, Any]], id_field: str, label: str) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            raise EvidenceAggregationError(f"{label} item must be an object")
        identifier = item.get(id_field)
        if not isinstance(identifier, str) or not identifier:
            raise EvidenceAggregationError(f"{label} item is missing {id_field}")
        if identifier in indexed:
            raise EvidenceAggregationError(f"Duplicate {label} {id_field}: {identifier}")
        indexed[identifier] = item
    return indexed


def summarize_claim_evidence(
    claim: dict[str, Any],
    sources: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    evidence_links: list[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize validated linked evidence without evaluating Claim Status.

    Only Links for this Claim participate. IDs, groups, and origins are sorted so
    equivalent inputs produce the same summary regardless of collection order.
    """
    if not isinstance(claim, dict):
        raise EvidenceAggregationError("Claim must be an object")
    claim_id = claim.get("claim_id")
    if not isinstance(claim_id, str) or not claim_id:
        raise EvidenceAggregationError("Claim is missing claim_id")
    run_id = claim.get("research_run_id")
    if not isinstance(run_id, str) or not run_id:
        raise EvidenceAggregationError(f"Claim {claim_id} is missing research_run_id")

    sources_by_id = _index_unique(sources, "source_id", "Source")
    evidence_by_id = _index_unique(evidence, "evidence_id", "Evidence")
    links_by_id = _index_unique(evidence_links, "evidence_link_id", "Evidence Link")

    buckets = {
        relation: {"evidence_ids": set(), "groups": set(), "origins": set()}
        for relation in ("SUPPORTS", "CONTRADICTS", "CONTEXT_ONLY")
    }
    excluded_ids: set[str] = set()
    missing_origin_ids: set[str] = set()
    seen_claim_evidence_pairs: set[tuple[str, str]] = set()

    for link in links_by_id.values():
        if link.get("claim_id") != claim_id:
            continue
        link_id = link["evidence_link_id"]
        evidence_id = link.get("evidence_id")
        if not isinstance(evidence_id, str) or evidence_id not in evidence_by_id:
            raise EvidenceAggregationError(f"Evidence Link {link_id} references missing Evidence: {evidence_id!r}")
        pair = (claim_id, evidence_id)
        if pair in seen_claim_evidence_pairs:
            raise EvidenceAggregationError(f"Duplicate Link for Claim {claim_id} and Evidence {evidence_id}")
        seen_claim_evidence_pairs.add(pair)

        item = evidence_by_id[evidence_id]
        source_id = item.get("source_id")
        if not isinstance(source_id, str) or source_id not in sources_by_id:
            raise EvidenceAggregationError(f"Evidence {evidence_id} references missing Source: {source_id!r}")
        source = sources_by_id[source_id]
        for label, record in (("Evidence Link", link), ("Evidence", item), ("Source", source)):
            if record.get("research_run_id") != run_id:
                raise EvidenceAggregationError(
                    f"{label} for Evidence {evidence_id} has research_run_id different from Claim {claim_id}"
                )

        group = link.get("independence_group")
        if not isinstance(group, str) or not group:
            raise EvidenceAggregationError(f"Evidence Link {link_id} is missing independence_group")
        evidence_group = item.get("independence_group")
        if evidence_group is not None and evidence_group != group:
            raise EvidenceAggregationError(
                f"Evidence {evidence_id} independence_group conflicts with Evidence Link {link_id}"
            )

        relation = link.get("relation")
        if relation not in buckets:
            raise EvidenceAggregationError(f"Evidence Link {link_id} has invalid relation: {relation!r}")
        if item.get("validation_status") != "VALIDATED":
            excluded_ids.add(evidence_id)
            continue

        bucket = buckets[relation]
        bucket["evidence_ids"].add(evidence_id)
        bucket["groups"].add(group)
        origin = source.get("source_origin_id")
        if origin:
            bucket["origins"].add(origin)
        else:
            missing_origin_ids.add(evidence_id)

    support = buckets["SUPPORTS"]
    contradict = buckets["CONTRADICTS"]
    context = buckets["CONTEXT_ONLY"]
    return {
        "claim_id": claim_id,
        "supporting_evidence_ids": sorted(support["evidence_ids"]),
        "contradicting_evidence_ids": sorted(contradict["evidence_ids"]),
        "context_only_evidence_ids": sorted(context["evidence_ids"]),
        "excluded_unvalidated_evidence_ids": sorted(excluded_ids),
        "evidence_ids_without_source_origin": sorted(missing_origin_ids),
        "support_independence_groups": sorted(support["groups"]),
        "contradict_independence_groups": sorted(contradict["groups"]),
        "context_independence_groups": sorted(context["groups"]),
        "support_source_origin_ids": sorted(support["origins"]),
        "contradict_source_origin_ids": sorted(contradict["origins"]),
        "context_source_origin_ids": sorted(context["origins"]),
        "supporting_evidence_count": len(support["evidence_ids"]),
        "contradicting_evidence_count": len(contradict["evidence_ids"]),
        "context_only_evidence_count": len(context["evidence_ids"]),
        "excluded_unvalidated_evidence_count": len(excluded_ids),
        "support_independent_group_count": len(support["groups"]),
        "contradict_independent_group_count": len(contradict["groups"]),
        "context_independent_group_count": len(context["groups"]),
        "support_source_origin_count": len(support["origins"]),
        "contradict_source_origin_count": len(contradict["origins"]),
        "context_source_origin_count": len(context["origins"]),
    }
