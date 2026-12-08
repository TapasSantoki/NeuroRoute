"use client";

import { useEffect, useRef, useState } from "react";
import RunDetails from "../RunDetails";

const format = (value, unit) => {
  if (value == null) return "Incomplete";
  if (unit === "%") return (100 * value).toFixed(1) + "%";
  if (unit === "USD") return "$" + value.toFixed(8);
  if (unit === "ms") return Math.round(value).toLocaleString() + " ms";
  return value.toLocaleString();
};
const change = value => value == null ? "Not comparable" : (value > 0 ? "+" : "") + value.toFixed(1) + "%";
const modeName = mode => mode === "baseline" ? "Fixed grounded" : mode.replaceAll("_", " ");
const measures = [
  ["Rubric passes", "correct"], ["Initial route matches label", "route_accuracy", "%"],
  ["Provider calls", "calls"], ["Input tokens", "input_tokens"], ["Output tokens", "output_tokens"],
  ["Total estimated API cost", "total_usd", "USD"], ["Incomplete cost rows", "missing_cost"],
  ["Reported input tokens", "known_input"], ["Reported output tokens", "known_output"],
  ["Known provider-step costs (subtotal)", "known_usd", "USD"],
  ["p95 latency", "p95_ms", "ms"], ["Escalation rate", "escalations", "%"],
  ["Abstention rate", "abstentions", "%"], ["Clarification rate", "clarifications", "%"], ["Errors", "errors"],
];
const finalMeasures = [
  ["Rubric misses", "rubric_failures"],
  ["Completed / attempted / planned", "execution_completion"],
  ["Failed executions", "execution_failures"],
  ["Provider failures", "provider_failures"],
  ["Missing input-token totals", "missing_input_tokens"],
  ["Missing output-token totals", "missing_output_tokens"],
  ["Mean latency", "mean_ms", "ms"],
  ["Median latency", "median_ms", "ms"],
  ["Correct unanswerable abstentions", "correct_abstentions_unanswerable"],
  ["Incorrect answerable abstentions", "incorrect_abstentions_answerable"],
  ["Missed answerable clarifications", "missed_answerable_clarifications"],
];

function Chart({ report, metric, label, unit }) {
  const values = Object.keys(report.modes).map(mode => report.modes[mode][metric]);
  const scale = Math.max(...values.filter(v => v != null), 0.0000001);
  return <section className="panel min-w-0"><h2>{label}</h2>
    {Object.keys(report.modes).map((mode, i) => <div key={mode} className="mt-4">
      <div className="flex justify-between gap-2 text-sm"><span className="capitalize">{mode}</span>
        <b>{format(values[i], unit)}</b></div><div className="mt-1 h-2.5 rounded track">
        {values[i] != null && <div className={"h-full"}
          style={{background:i?"var(--olive)":"var(--accent)",width: (100 * values[i] / scale) + "%"}}/>}</div></div>)}
  </section>;
}

export default function Benchmark() {
  const [report, setReport] = useState(null);
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const dialog = useRef(null);
  const scopedV6 = report?.policyVersion === "scoped-evidence-v6";
  const metricValue = (mode, key, unit) => {
    const data = report.modes[mode];
    if (key === "execution_completion") {
      return `${data.execution_counts.completed} / ${data.attempted} / ${data.planned}`;
    }
    if (key === "execution_failures") return data.execution_counts.failed;
    if (key === "rubric_failures") return data.n - data.correct;
    if (key === "correct") return `${data.correct} / ${data.n} (${format(data.accuracy, "%")})`;
    return format(data[key], unit);
  };
  const missingCosts = scopedV6 ? Object.values(report.modes).reduce((sum, mode) => sum + mode.missing_cost, 0) : 0;
  const missingInputs = scopedV6 ? Object.values(report.modes).reduce((sum, mode) => sum + mode.missing_input_tokens, 0) : 0;
  const missingOutputs = scopedV6 ? Object.values(report.modes).reduce((sum, mode) => sum + mode.missing_output_tokens, 0) : 0;
  const providerFailures = scopedV6
    ? Object.values(report.provider_failure_categories).reduce((sum, count) => sum + count, 0) : 0;
  useEffect(() => {
    const version = new URLSearchParams(window.location.search).get("version");
    fetch("/api/evaluation/latest" + (version ? "?version=" + encodeURIComponent(version) : "")).then(async response => {
      if (!response.ok) throw Error("The completed evaluation is unavailable.");
      setReport({...await response.json(), policyVersion: response.headers.get("X-Policy-Version")});
    }).catch(e => setError(e.message));
  }, []);
  useEffect(() => {
    if (!selected) return;
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
    const controller = new AbortController();
    fetch("/api/evaluation/latest/runs/" + selected.request_id + "?version=" + encodeURIComponent(report.run),{signal:controller.signal}).then(async response => {
      if (!response.ok) throw Error("Could not load this trace.");
      const body = await response.json();
      if (!controller.signal.aborted) setDetail(body);
    }).catch(e => {if (!controller.signal.aborted) setError(e.message);});
    return () => controller.abort();
  }, [selected, report]);
  function replay(pair) {
    setError(""); setDetail(null); setSelected(pair);
  }
  const previousUrl = report?.run === "scoped-evidence-v6-final"
    ? "/benchmark?version=meridian-v2"
    : report?.run === "meridian-v1" ? "/benchmark" : "/benchmark?version=meridian-v1";
  const previousLabel = report?.run === "scoped-evidence-v6-final"
    ? "Historical grounded-v2" : report?.run === "meridian-v1" ? "Latest evaluation" : "Original evaluation";
  return <div className="stack"><header>
      {report && <p className="muted mt-1">{report.collection?.planned || report.modes.adaptive.n} planned executions · {report.policyVersion || "See run manifest"} · {report.run} ·{" "}
        <a className="underline" href={previousUrl}>{previousLabel}</a></p>}</header>
    {error && <p role="alert">{error}</p>}{!report && !error && <p>Loading evaluation…</p>}
    {report && <>
      {scopedV6 && <section className="panel" role="note">
        <h2>Collection and usage notes · scoped-evidence-v6</h2>
        <p className="mt-2">{report.collection.completed} of {report.collection.attempted} attempted executions completed; {providerFailures} provider failure retained as an execution miss.</p>
        <p className="muted mt-2">Unknown usage: {missingInputs} input-token totals, {missingOutputs} output-token totals and {missingCosts} complete cost totals. Known provider-step charges below are partial subtotals, not complete-run costs.</p>
      </section>}
      <section className="panel"><span className="chip">{report.target_met == null ? "Incomplete cost comparison" : report.target_met ? (scopedV6 ? "Fixed-grounded target met" : "Demo target met") : (scopedV6 ? "Fixed-grounded target missed" : "Demo target missed")}</span>
        <p className="mt-3">Target: at least 20% lower mean estimated cost or median latency, with at most one fewer correct answer.</p>
        <p className="muted mt-2">Adaptive relative to fixed grounded · {["mean_usd","median_ms"].map((key,i) => {
          const change = report.change_pct[key];
          return (i ? "Median latency " : "Mean cost ") + (change == null ? "incomplete" : (change>0?"+":"")+change.toFixed(1)+"%");
        }).join(" · ")}</p></section>
      <div className="grid gap-4 xl:grid-cols-3">
        <Chart report={report} label="Answer accuracy" metric="accuracy" unit="%"/>
        <Chart report={report} label="Mean estimated cost" metric="mean_usd" unit="USD"/>
        <Chart report={report} label="Median latency" metric="median_ms" unit="ms"/>
      </div>
      {scopedV6 && <section className="panel"><h2>Adaptive compared with each control</h2>
        <p className="muted">Latency and calls use all 30 matched questions. Cost uses only pairs where both requests have complete usage; it is not a full-run cost comparison.</p>
        <div className="overflow-x-auto"><table><thead><tr><th>Control</th><th>Rubric passes</th><th>Mean latency</th><th>Median latency</th><th>p95 latency</th><th>Provider calls</th><th>Matched complete-cost pairs</th></tr></thead><tbody>
          {Object.keys(report.change_pct_by_control).map(mode => {
            const comparison = report.change_pct_by_control[mode];
            const cost = report.matched_comparisons[mode];
            const delta = report.modes.adaptive.correct - report.modes[mode].correct;
            const accuracyDelta = 100 * (report.modes.adaptive.accuracy - report.modes[mode].accuracy);
            return <tr key={mode}><td>{modeName(mode)}</td>
              <td>{report.modes.adaptive.correct}/{report.modes.adaptive.n} vs {report.modes[mode].correct}/{report.modes[mode].n} ({delta > 0 ? "+" : ""}{delta} passes, {accuracyDelta > 0 ? "+" : ""}{accuracyDelta.toFixed(1)} pp)</td>
              <td>{change(comparison.mean_ms)}</td><td>{change(comparison.median_ms)}</td><td>{change(comparison.p95_ms)}</td>
              <td>{report.modes.adaptive.calls} vs {report.modes[mode].calls} ({change(comparison.calls)})</td>
              <td>{cost.matched_complete_cost_questions}: {format(cost.adaptive_cost_usd,"USD")} vs {format(cost.control_cost_usd,"USD")} ({change(cost.cost_change_pct)})</td>
            </tr>;
          })}
        </tbody></table></div></section>}
      {scopedV6 && report.retrieval_quality && (() => {
        const retrieval = report.retrieval_quality;
        const atK = retrieval.at_k;
        return <section className="panel"><h2>Retrieval quality</h2>
          <div className="metrics retrieval-metrics">
            <div className="metric"><span>Eligible queries</span><strong>{retrieval.eligible_query_count}</strong><small>Adaptive · answerable source-labeled cases</small></div>
            <div className="metric"><span>Recall@3</span><strong>{format(atK["3"].recall,"%")}</strong><small>Macro-averaged source recall</small></div>
            <div className="metric"><span>Precision@3</span><strong>{format(atK["3"].precision,"%")}</strong><small>Relevant sources among top 3</small></div>
            <div className="metric"><span>MRR</span><strong>{retrieval.mrr.toFixed(3)}</strong><small>Mean first-relevant rank</small></div>
            <div className="metric"><span>Hit rate@1</span><strong>{format(atK["1"].hit_rate,"%")}</strong><small>Any required source at rank 1</small></div>
          </div>
          <div className="retrieval-detail"><p><b>Evaluated mode:</b> Adaptive NeuroRoute · <b>Ranking stage:</b> deduplicated hybrid candidate ranking · <b>Relevance:</b> source sections named by the frozen rubric.</p>
            <p className="muted">Candidate rankings are distinct from the three passages ultimately forwarded as evidence. Source IDs are deduplicated in rank order. Precision@K divides relevant source hits by K, even if fewer than K sources are ranked; missing rankings would receive no hits. Macro-averages include all eligible answerable lookup/synthesis cases and a failed execution if retrieval diagnostics are usable.</p>
          </div>
          <div className="table-box retrieval-table"><table><thead><tr><th>K</th><th>Hit rate@K</th><th>Recall@K</th><th>Precision@K</th></tr></thead><tbody>
            {[1,3,5].map(k=><tr key={k}><td>{k}</td><td>{format(atK[String(k)].hit_rate,"%")}</td><td>{format(atK[String(k)].recall,"%")}</td><td>{format(atK[String(k)].precision,"%")}</td></tr>)}
          </tbody></table></div>
          <p className="muted mt-3">Source-level relevance is not passage-level independent annotation and does not establish answer correctness or factual entailment. These values cover 16 small, frozen cases, not universal retrieval quality.</p>
        </section>;
      })()}
      <section className="panel"><h2>Run totals, execution and answer quality</h2><p className="muted">Rubric accuracy and execution completion are separate. USD estimates use provider-reported tokens and configured unit prices; billing is determined by Groq.</p>
        <table><thead><tr><th>Metric</th>{Object.keys(report.modes).map(m=><th key={m}>{m==="baseline"?"Fixed grounded":m.replaceAll("_"," ")}</th>)}</tr></thead><tbody>
        {[...measures,...(scopedV6?finalMeasures:[])].map(([label,key,unit])=><tr key={key}><td>{label}</td>
          {Object.keys(report.modes).map(m=><td key={m}>{scopedV6?metricValue(m,key,unit):format(report.modes[m][key],unit)}</td>)}</tr>)}</tbody></table></section>
      <section className="panel"><h2>{scopedV6 ? "Blind-graded question categories" : "Correct answers by class"}</h2>
        <table><thead><tr><th>{scopedV6 ? "Category" : "Class"}</th>{Object.keys(report.modes).map(m=><th key={m}>{modeName(m)}</th>)}</tr></thead><tbody>
          {scopedV6
            ? [["Direct general knowledge","direct_general_knowledge"],["Lookup","lookup"],["Synthesis","synthesis"],["Answerable handbook","answerable_handbook"],["Unanswerable","unanswerable"]].map(([label,key])=><tr key={key}><td>{label}</td>
              {Object.keys(report.modes).map(mode=>{const category=report.modes[mode].question_categories[key];return <td key={mode}>{category.passed} / {category.n} ({format(category.accuracy,"%")})</td>;})}</tr>)
            : report.classifier.labels.map(label=><tr key={label}><td className="capitalize">{label}</td>
              {Object.keys(report.modes).map(mode=><td key={mode}>{report.modes[mode].by_class[label]} / {report.modes[mode].class_counts[label]}</td>)}</tr>)}
        </tbody></table><p className="muted mt-3">{scopedV6 ? "Unanswerable is defined by the frozen ABSTAIN rubric; answerable handbook excludes those cases. Lookup and synthesis totals include their unanswerable cases." : `Classifier accuracy ${format(report.classifier.accuracy,"%")} · Macro-F1 ${report.classifier.macro_f1.toFixed(3)}`}</p></section>
      <section className="panel"><h2>Paired answers</h2><p className="muted">Choose a grade to inspect its recorded answer, evidence and execution.</p>
        <table><thead><tr><th>Question</th>{Object.keys(report.modes).map(m=><th key={m}>{m==="baseline"?"Fixed grounded":m.replaceAll("_"," ")}</th>)}</tr></thead><tbody>
        {report.pairs.filter(p=>p.mode==="adaptive").map(a=><tr key={a.id}><td>{a.question}</td>
          {Object.keys(report.modes).map(mode=>report.pairs.find(b=>b.id===a.id && b.mode===mode)).map(p=><td key={p.mode}>
            <button className="linklike" onClick={()=>replay(p)}>{p.grade.pass?"Pass":"Miss"}</button></td>)}</tr>)}</tbody></table></section>
    </>}
    {selected && <dialog ref={dialog} onClose={()=>{setSelected(null);setDetail(null);}} className="replay-dialog" aria-label="Recorded run">
      <button autoFocus className="outline float-right" onClick={()=>dialog.current.close()}>Close</button>
      <h2>{selected.id} · {selected.mode}</h2><p className="my-3">{selected.question}</p>
      <p className="mb-4 text-sm">Grade: {selected.grade.pass?"Pass":"Miss"} · {selected.grade.reason}</p>
      {detail ? <RunDetails run={detail}/> : <p>{error || "Loading trace…"}</p>}</dialog>}
  </div>;
}
