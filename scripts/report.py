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
        return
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
    validate_execution_ledger(folder, manifest, expected)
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
        if (row["result"]["status"] == "error" or row.get("http_status", 200) >= 400) and grade["pass"]:
            raise ValueError("HTTP and provider errors must be scored as misses")
        row["grade"] = grade
        comparison.append(dict(id=pair[0],mode=pair[1],question=row["case"]["question"],
                               grade=grade,request_id=row["result"]["request_id"]))
    modes = {m:metrics([r for r in raw if r["result"]["mode"]==m]) for m in selected}
    adaptive, baseline = modes["adaptive"], modes["baseline"]
    def relative_changes(control):
        fields = ("mean_usd", "median_ms", "p95_ms", "calls", "accuracy",
                  "input_tokens", "output_tokens", "route_accuracy")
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
        report["change_pct_by_control"] = {m: relative_changes(modes[m]) for m in selected if m != "adaptive"}
    return report


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    folder=parser.parse_args().directory
    report=make_report(folder)
    save(folder/"summary.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="pairs"},indent=2))
