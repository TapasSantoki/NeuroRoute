import json

from scripts.retrieval_eval import (
    evaluate_archive,
    reciprocal_rank,
    ranked_source_ids,
)


def write_archive(tmp_path, rows):
    folder = tmp_path / "archive"
    folder.mkdir()
    with (folder / "raw.jsonl").open("w", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")
    return folder


def row(case_id="lookup-1", label="lookup", facts="Required fact", status="answered",
        candidates=None, mode="adaptive"):
    return {
        "case": {
            "id": case_id,
            "label": label,
            "expected_facts": facts,
            "source_ids": "",
        },
        "result": {
            "mode": mode,
            "status": status,
            "retrieval_diagnostics": {"candidates": candidates or []},
        },
    }


def test_deduplicates_source_ids_in_rank_order():
    candidates = [
        {"section_id": "A"},
        {"section_id": "B"},
        {"section_id": "A"},
        {"section_id": "C"},
    ]
    assert ranked_source_ids(candidates) == ["A", "B", "C"]


def test_mrr_for_first_relevant_rank():
    assert reciprocal_rank(["A", "B", "C"], ["C"]) == 1 / 3
    assert reciprocal_rank(["A", "B"], ["C"]) == 0


def test_single_and_multi_source_relevance(tmp_path):
    candidates = [{"section_id": "A"}, {"section_id": "B"}, {"section_id": "C"}]
    single = {
        "case": {"id": "lookup-1", "label": "lookup", "expected_facts": "Fact", "source_ids": "B"},
        "result": {"mode": "adaptive", "status": "answered",
                   "retrieval_diagnostics": {"candidates": candidates}},
    }
    multi = {
        "case": {"id": "synthesis-1", "label": "synthesis", "expected_facts": "Fact", "source_ids": "A C"},
        "result": {"mode": "adaptive", "status": "answered",
                   "retrieval_diagnostics": {"candidates": candidates}},
    }
    folder = write_archive(tmp_path, [single, multi])
    report = evaluate_archive(folder)
    assert report["eligible_query_count"] == 2
    assert report["at_k"]["1"]["recall"] == 0.25
    assert report["at_k"]["1"]["precision"] == 0.5
    assert report["at_k"]["3"]["precision"] == 0.5
    assert report["mrr"] == 0.75


def test_missing_results_and_failed_execution_remain_in_denominator(tmp_path):
    missing = row("lookup-1", candidates=None)
    missing["case"]["source_ids"] = "A"
    failed = row("synthesis-1", label="synthesis", status="error",
                 candidates=[{"section_id": "A"}, {"section_id": "B"}])
    failed["case"]["source_ids"] = "A"
    direct = row("direct-1", label="direct", facts="", candidates=[{"section_id": "A"}])
    abstain = row("lookup-2", facts="ABSTAIN", candidates=[{"section_id": "A"}])
    folder = write_archive(tmp_path, [missing, failed, direct, abstain])

    report = evaluate_archive(folder)
    assert report["eligible_query_count"] == 2
    assert report["excluded_query_count"] == 2
    assert report["missing_diagnostics"] == ["lookup-1"]
    assert report["failed_executions_with_ranking"] == 1
    assert report["at_k"]["1"]["hit_rate"] == 0.5
    assert report["at_k"]["3"]["precision"] == (1 / 3) / 2
    assert report["mrr"] == 0.5


def test_rankings_shorter_than_k_use_k_denominator(tmp_path):
    short = row("lookup-1", candidates=[{"section_id": "A"}])
    short["case"]["source_ids"] = "A"
    folder = write_archive(tmp_path, [short])
    report = evaluate_archive(folder)
    assert report["at_k"]["5"]["hit_rate"] == 1.0
    assert report["at_k"]["5"]["recall"] == 1.0
    assert report["at_k"]["5"]["precision"] == 0.2


def test_frozen_archive_metrics(tmp_path):
    folder = __import__("pathlib").Path(__file__).parents[1] / "benchmarks" / "scoped-evidence-v6-final"
    report = evaluate_archive(folder)
    assert report["eligible_query_count"] == 16
    assert report["missing_diagnostics"] == []
    assert report["at_k"]["1"]["hit_rate"] == 1.0
    assert report["at_k"]["1"]["recall"] == 0.8125
    assert report["at_k"]["3"]["recall"] == 1.0
    assert report["mrr"] == 1.0
