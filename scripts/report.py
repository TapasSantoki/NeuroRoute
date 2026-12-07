"""Rebuild a paired report from preserved rows and independent, blinded grades."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean, median

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score

from scripts.evaluate import EVALUATION_MODES, cases, save

MODES = ("adaptive", "baseline")
LABELS = ["direct", "lookup", "synthesis"]


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def all_known_sum(values):
    return None if None in values else sum(values)


def validate_execution_ledger(folder, manifest, expected):
    ledger_name = manifest.get("execution_ledger")
    if ledger_name is None:
        return None
    if not isinstance(ledger_name, str) or Path(ledger_name).name != ledger_name:
        raise ValueError("Invalid execution ledger path")
    path = folder / ledger_name
    if not path.is_file():
        raise ValueError("Execution ledger is missing")
    ledger = load(path)
    if ledger.get("run_status") != "completed" or ledger.get("grading_status") != "ready":
        raise ValueError("Evaluation run is incomplete; aggregate report is unavailable")
    executions = ledger.get("executions")
    if not isinstance(executions, list):
        raise ValueError("Execution ledger is invalid")
    pairs = [(item.get("case_id"), item.get("mode")) for item in executions]
    if len(pairs) != len(expected) or set(pairs) != expected or len(set(pairs)) != len(pairs):
        raise ValueError("Execution ledger does not match the complete evaluation plan")
    if any(item.get("status") not in ("completed", "failed") or not item.get("raw_recorded")
           for item in executions):
        raise ValueError("Execution ledger contains unmatched or unfinished executions")
    if ledger.get("planned_count") != len(expected) or ledger.get("raw_response_count") != len(expected):
        raise ValueError("Execution ledger does not contain all planned responses")
    counts = {status: sum(item.get("status") == status for item in executions)
              for status in ("unattempted", "in_progress", "completed", "failed", "interrupted")}
    if ledger.get("counts") != counts:
        raise ValueError("Execution ledger counts are inconsistent")
    return ledger


def failed_execution(row):
    return row["result"]["status"] == "error" or row.get("http_status", 200) >= 400


def failure_category(row):
    error = (row["result"].get("error") or "").upper()
    for status in (400, 429, 503):
        if f"HTTP {status}" in error:
            return f"HTTP {status}"
    status = row.get("http_status")
    return f"HTTP {status}" if status is not None and status >= 400 else "execution error"


def question_category(case, category):
    unanswerable = case["expected_facts"] == "ABSTAIN"
    if category == "direct_general_knowledge":
        return case["label"] == "direct"
    if category in ("lookup", "synthesis"):
        return case["label"] == category
    if category == "answerable_handbook":
        return case["label"] in ("lookup", "synthesis") and not unanswerable
    if category == "unanswerable":
        return unanswerable
    raise ValueError(f"Unknown question category: {category}")


def four_mode_metrics(rows, execution_entries):
    result = metrics(rows)
    entries = [item for item in execution_entries if item["mode"] == rows[0]["result"]["mode"]]
    counts = {status: sum(item["status"] == status for item in entries)
              for status in ("unattempted", "in_progress", "completed", "failed", "interrupted")}
    totals = [row["result"]["totals"] for row in rows]
    steps = [step for row in rows for step in row["result"]["trace"] if step["usage_source"] != "local"]
    result.update(
        planned=len(entries),
        attempted=sum(counts[s] for s in ("in_progress", "completed", "failed", "interrupted")),
        execution_counts=counts,
        rubric_failures=len(rows) - result["correct"],
        provider_failures=sum(failed_execution(row) for row in rows),
        mean_ms=mean(total["elapsed_ms"] for total in totals),
        missing_input_tokens=sum(total["input_tokens"] is None for total in totals),
        missing_output_tokens=sum(total["output_tokens"] is None for total in totals),
        unknown_provider_step_usage={
            field: sum(step.get(field) is None for step in steps)
            for field in ("input_tokens", "output_tokens", "cost_usd")
        },
    )
    categories = {}
    for category in ("direct_general_knowledge", "lookup", "synthesis", "answerable_handbook", "unanswerable"):
        selected = [row for row in rows if question_category(row["case"], category)]
        passed = sum(row["grade"]["pass"] for row in selected)
        categories[category] = {
            "n": len(selected),
            "passed": passed,
            "failed": len(selected) - passed,
            "accuracy": passed / len(selected) if selected else None,
        }
    answerable = [row for row in rows if not question_category(row["case"], "unanswerable")]
    unanswerable = [row for row in rows if question_category(row["case"], "unanswerable")]
    result["question_categories"] = categories
    result["correct_abstentions_unanswerable"] = sum(
        row["grade"]["pass"] and row["result"]["status"] in ("abstained", "clarification")
        for row in unanswerable
    )
    result["incorrect_abstentions_answerable"] = sum(
        not row["grade"]["pass"] and row["result"]["status"] == "abstained"
        for row in answerable
    )
    result["missed_answerable_clarifications"] = sum(
        not row["grade"]["pass"] and row["result"]["status"] == "clarification"
        for row in answerable
    )
    return result


def matched_cost_comparisons(raw, selected):
    by_mode = {
        mode: {row["case"]["id"]: row for row in raw if row["result"]["mode"] == mode}
        for mode in selected
    }
    adaptive = by_mode["adaptive"]
    comparisons = {}
    for mode in selected:
        if mode == "adaptive":
            continue
        common = set(adaptive) & set(by_mode[mode])
        known = sorted(
            case_id for case_id in common
            if adaptive[case_id]["result"]["totals"]["cost_usd"] is not None
            and by_mode[mode][case_id]["result"]["totals"]["cost_usd"] is not None
        )
        adaptive_cost = sum(adaptive[case_id]["result"]["totals"]["cost_usd"] for case_id in known)
        control_cost = sum(by_mode[mode][case_id]["result"]["totals"]["cost_usd"] for case_id in known)
        comparisons[mode] = {
            "matched_questions": len(common),
            "matched_complete_cost_questions": len(known),
            "adaptive_cost_usd": adaptive_cost,
            "control_cost_usd": control_cost,
            "cost_change_pct": 100 * (adaptive_cost / control_cost - 1) if control_cost else None,
        }
    return comparisons


def metrics(rows):
    results = [row["result"] for row in rows]
    n = len(rows)
    totals = [r["totals"] for r in results]
    latency = [t["elapsed_ms"] for t in totals]
    correct = sum(row["grade"]["pass"] for row in rows)
    costs = [t["cost_usd"] for t in totals]
    total_cost = all_known_sum(costs)
    steps = [s for r in results for s in r["trace"] if s["usage_source"] != "local"]
    return dict(n=n, correct=correct, accuracy=correct/n,
                route_accuracy=mean(row["case"]["label"] == row["result"]["plan"]["route"] for row in rows),
                class_counts=dict(Counter(row["case"]["label"] for row in rows)),
                by_class={label:sum(row["grade"]["pass"] for row in rows if row["case"]["label"] == label)
                          for label in LABELS},
                calls=sum(t["provider_calls"] for t in totals),
                input_tokens=all_known_sum([t["input_tokens"] for t in totals]),
                output_tokens=all_known_sum([t["output_tokens"] for t in totals]),
                known_input=sum(s["input_tokens"] or 0 for s in steps),
                known_output=sum(s["output_tokens"] or 0 for s in steps),
                total_usd=total_cost, known_usd=sum(s["cost_usd"] or 0 for s in steps),
                missing_cost=costs.count(None), mean_usd=None if total_cost is None else total_cost/n,
                median_ms=median(latency), p95_ms=float(np.percentile(latency,95)),
                escalations=mean(bool(r["escalations"]) for r in results),
                abstentions=mean(r["status"] == "abstained" for r in results),
                clarifications=mean(r["status"] == "clarification" for r in results),
                errors=sum(r["status"] == "error" for r in results),
                outcomes=dict(Counter(r["status"] for r in results)))


def make_report(folder):
    held = {case["id"]: case for case in cases()}
    manifest = load(folder / "manifest.json")
    selected = manifest.get("modes", MODES)
    if tuple(selected) not in (MODES, EVALUATION_MODES):
        raise ValueError("Unsupported evaluation mode contract")
    expected = {(case_id, mode) for case_id in held for mode in selected}
    ledger = validate_execution_ledger(folder, manifest, expected)
    raw = [json.loads(line) for line in (folder/"raw.jsonl").read_text(encoding="utf8").splitlines()]
    key, grades = load(folder/"key.json"), load(folder/"grades.json")
    pairs = [(row["case"]["id"], row["result"]["mode"]) for row in raw]
    if set(pairs) != expected or len(pairs) != len(expected):
        raise ValueError("Missing or duplicate evaluation pair")
    if any(row["case"] != held[row["case"]["id"]] for row in raw):
        raise ValueError("Collected rubric does not match the frozen dataset")
    if set(key) != set(grades) or len(key) != len(expected) or set(map(tuple,key.values())) != expected:
        raise ValueError("Grade manifest does not match paired cases")
    mapped = {tuple(pair):grades[code] for code,pair in key.items()}
    comparison = []
    for row,pair in zip(raw,pairs):
        grade = mapped[pair]
        if type(grade["pass"]) is not bool or not grade["reason"].strip():
            raise ValueError("Every case needs an explicit grade and reason")
        if failed_execution(row) and grade["pass"]:
            raise ValueError("HTTP and provider errors must be scored as misses")
        row["grade"] = grade
        comparison.append(dict(id=pair[0],mode=pair[1],question=row["case"]["question"],
                               grade=grade,request_id=row["result"]["request_id"]))
    if tuple(selected) == EVALUATION_MODES:
        execution_entries = (ledger["executions"] if ledger else [
            {"mode": row["result"]["mode"],
             "status": "failed" if failed_execution(row) else "completed"}
            for row in raw
        ])
        modes = {
            mode: four_mode_metrics(
                [row for row in raw if row["result"]["mode"] == mode], execution_entries
            )
            for mode in selected
        }
    else:
        modes = {m:metrics([r for r in raw if r["result"]["mode"]==m]) for m in selected}
    adaptive, baseline = modes["adaptive"], modes["baseline"]
    def relative_changes(control, include_mean=False):
        fields = ("mean_usd", "median_ms", "p95_ms", "calls", "accuracy",
                  "input_tokens", "output_tokens", "route_accuracy")
        if include_mean:
            fields = ("mean_ms",) + fields
        return {k: 100 * (adaptive[k] - control[k]) / control[k]
                if control[k] and adaptive[k] is not None else None for k in fields}

    change = relative_changes(baseline)
    subset = [row for row in raw if row["result"]["mode"] == "adaptive"]
    actual = [row["case"]["label"] for row in subset]
    predicted = [row["result"]["prediction"]["label"] for row in subset]
    efficiency = any(change[k] is not None and change[k] <= -20 for k in ("mean_usd","median_ms"))
    quality_ok = adaptive["correct"] >= baseline["correct"]-1
    target = quality_ok and efficiency
    if quality_ok and not efficiency and change["mean_usd"] is None:
        target = None
    report = dict(run=folder.name, started_utc=manifest["started_utc"], modes=modes,
                change_pct=change, target_met=target,
                classifier=dict(labels=LABELS,accuracy=mean(a==p for a,p in zip(actual,predicted)),
                                macro_f1=float(f1_score(actual,predicted,average="macro")),
                                confusion=confusion_matrix(actual,predicted,labels=LABELS).tolist()),
                pairs=comparison)
    if "modes" in manifest:
        include_mean = tuple(selected) == EVALUATION_MODES
        report["change_pct_by_control"] = {
            m: relative_changes(modes[m], include_mean)
            for m in selected if m != "adaptive"
        }
    if tuple(selected) == EVALUATION_MODES:
        report["matched_comparisons"] = matched_cost_comparisons(raw, selected)
        report["provider_failure_categories"] = dict(Counter(
            failure_category(row) for row in raw if failed_execution(row)
        ))
        if ledger:
            report["collection"] = {
                "planned": ledger["planned_count"],
                "attempted": sum(
                    ledger["counts"][status]
                    for status in ("in_progress", "completed", "failed", "interrupted")
                ),
                "completed": ledger["counts"]["completed"],
                "failed": ledger["counts"]["failed"],
                "interrupted": ledger["counts"]["interrupted"],
                "unattempted": ledger["counts"]["unattempted"],
            }
    return report


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    folder=parser.parse_args().directory
    report=make_report(folder)
    save(folder/"summary.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="pairs"},indent=2))
