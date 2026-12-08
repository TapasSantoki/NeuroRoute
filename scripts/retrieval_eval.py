"""Reproducible source-level retrieval metrics for completed benchmark archives."""
import argparse
import json
from pathlib import Path


def ranked_source_ids(candidates):
    ranked = []
    seen = set()
    for candidate in candidates:
        source_id = candidate.get("section_id")
        if isinstance(source_id, str) and source_id and source_id not in seen:
            seen.add(source_id)
            ranked.append(source_id)
    return ranked


def metrics_for_query(ranked, relevant, k):
    top = ranked[:k]
    relevant_set = set(relevant)
    hits = len(relevant_set.intersection(top))
    return {
        "hit": 1 if hits else 0,
        "recall": hits / len(relevant_set) if relevant_set else 0.0,
        "precision": hits / k,
    }


def reciprocal_rank(ranked, relevant):
    relevant_set = set(relevant)
    for index, source_id in enumerate(ranked, start=1):
        if source_id in relevant_set:
            return 1.0 / index
    return 0.0


def evaluate_archive(folder):
    folder = Path(folder)
    raw = [
        json.loads(line)
        for line in (folder / "raw.jsonl").read_text(encoding="utf8").splitlines()
        if line.strip()
    ]

    eligible = []
    excluded = []
    missing_diagnostics = []
    failed_with_ranking = 0

    for row in raw:
        result = row["result"]
        case = row["case"]
        relevant = [value for value in case.get("source_ids", "").split() if value]
        answerable = (
            result.get("mode") == "adaptive"
            and case.get("label") in ("lookup", "synthesis")
            and case.get("expected_facts") != "ABSTAIN"
        )
        if not answerable:
            excluded.append(case.get("id"))
            continue

        candidates = result.get("retrieval_diagnostics", {}).get("candidates", [])
        ranked = ranked_source_ids(candidates)
        if not candidates:
            missing_diagnostics.append(case.get("id"))
        if result.get("status") == "error" and candidates:
            failed_with_ranking += 1

        eligible.append({
            "case_id": case.get("id"),
            "required": relevant,
            "ranked": ranked,
            "status": result.get("status"),
        })

    ks = (1, 3, 5)
    at_k = {}
    for k in ks:
        per_query = [metrics_for_query(item["ranked"], item["required"], k) for item in eligible]
        at_k[str(k)] = {
            "hit_rate": sum(item["hit"] for item in per_query) / len(per_query) if per_query else None,
            "recall": sum(item["recall"] for item in per_query) / len(per_query) if per_query else None,
            "precision": sum(item["precision"] for item in per_query) / len(per_query) if per_query else None,
        }

    mrr = (
        sum(reciprocal_rank(item["ranked"], item["required"]) for item in eligible) / len(eligible)
        if eligible else None
    )
    return {
        "archive": folder.name,
        "mode": "adaptive",
        "ranking_stage": "deduplicated hybrid candidate ranking",
        "relevance_type": "source_sections",
        "eligible_query_count": len(eligible),
        "excluded_query_count": len(excluded),
        "missing_diagnostics": missing_diagnostics,
        "failed_executions_with_ranking": failed_with_ranking,
        "mrr": mrr,
        "at_k": at_k,
        "eligible_case_ids": [item["case_id"] for item in eligible],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate_archive(args.directory), indent=2))


if __name__ == "__main__":
    main()
