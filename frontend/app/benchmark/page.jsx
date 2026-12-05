"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import RunDetails from "../RunDetails";

const format = (value, unit) => {
  if (value == null) return "Incomplete";
  if (unit === "%") return (100 * value).toFixed(1) + "%";
  if (unit === "USD") return "$" + value.toFixed(6);
  if (unit === "ms") return Math.round(value).toLocaleString() + " ms";
  return value.toLocaleString();
};
const measures = [
  ["Correct answers", "correct"], ["Initial route matches label", "route_accuracy", "%"],
  ["Provider calls", "calls"], ["Input tokens", "input_tokens"], ["Output tokens", "output_tokens"],
  ["Total estimated API cost", "total_usd", "USD"], ["Incomplete cost rows", "missing_cost"],
  ["Reported input tokens", "known_input"], ["Reported output tokens", "known_output"],
  ["Known step costs (subtotal)", "known_usd", "USD"],
  ["p95 latency", "p95_ms", "ms"], ["Escalation rate", "escalations", "%"],
  ["Abstention rate", "abstentions", "%"], ["Clarification rate", "clarifications", "%"], ["Errors", "errors"],
];

function Chart({ report, metric, label, unit }) {
  const values = Object.keys(report.modes).map(mode => report.modes[mode][metric]);
  const scale = Math.max(...values.filter(v => v != null), 0.0000001);
  return <section className="panel min-w-0"><h2>{label}</h2>
    {Object.keys(report.modes).map((mode, i) => <div key={mode} className="mt-4">
      <div className="flex justify-between gap-2 text-sm"><span className="capitalize">{mode}</span>
        <b>{format(values[i], unit)}</b></div><div className="mt-1 h-2.5 rounded bg-slate-100">
        {values[i] != null && <div className={"h-full rounded " + (i ? "bg-slate-500" : "bg-teal-700")}
          style={{width: (100 * values[i] / scale) + "%"}}/>}</div></div>)}
  </section>;
}

export default function Benchmark() {
  const [report, setReport] = useState(null);
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const dialog = useRef(null);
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
  return <main className="mx-auto max-w-6xl space-y-5 px-4 py-8 md:px-8">
    <header className="border-b pb-5"><Link href="/" className="text-sm font-semibold text-teal-800">← Inference dashboard</Link>
      <h1 className="mt-4 text-3xl font-semibold tracking-tight">Benchmark comparison</h1>
      {report && <p className="muted mt-1">{report.modes.adaptive.n} paired handbook questions · {report.run} · {report.policyVersion || "See run manifest"} ·{" "}
        <a className="underline" href={report.run === "meridian-v1" ? "/benchmark" : "/benchmark?version=meridian-v1"}>
          {report.run === "meridian-v1" ? "Latest evaluation" : "Original evaluation"}</a></p>}</header>
    {error && <p role="alert">{error}</p>}{!report && !error && <p>Loading evaluation…</p>}
    {report && <>
      <section className="panel"><span className="chip">{report.target_met == null ? "Incomplete cost comparison" : report.target_met ? "Demo target met" : "Demo target missed"}</span>
        <p className="mt-3">Target: at least 20% lower mean estimated cost or median latency, with at most one fewer correct answer.</p>
        <p className="muted mt-2">Adaptive relative to fixed grounded · {["mean_usd","median_ms"].map((key,i) => {
          const change = report.change_pct[key];
          return (i ? "Median latency " : "Mean cost ") + (change == null ? "incomplete" : (change>0?"+":"")+change.toFixed(1)+"%");
        }).join(" · ")}</p></section>
      <div className="grid gap-4 md:grid-cols-3">
        <Chart report={report} label="Answer accuracy" metric="accuracy" unit="%"/>
        <Chart report={report} label="Mean estimated cost" metric="mean_usd" unit="USD"/>
        <Chart report={report} label="Median latency" metric="median_ms" unit="ms"/>
      </div>
      <section className="panel"><h2>Run totals and rates</h2><p className="muted">USD estimates use reported tokens and configured unit prices. Billing is determined by Groq.</p>
        <table><thead><tr><th>Metric</th>{Object.keys(report.modes).map(m=><th key={m}>{m==="baseline"?"Fixed grounded":m.replaceAll("_"," ")}</th>)}</tr></thead><tbody>
        {measures.map(([label,key,unit])=><tr key={key}><td>{label}</td>
          {Object.keys(report.modes).map(m=><td key={m}>{format(report.modes[m][key],unit)}</td>)}</tr>)}</tbody></table></section>
      <section className="panel"><h2>Correct answers by class</h2>
        <table><thead><tr><th>Class</th>{Object.keys(report.modes).map(m=><th key={m}>{m==="baseline"?"Fixed grounded":m.replaceAll("_"," ")}</th>)}</tr></thead><tbody>
          {report.classifier.labels.map(label=><tr key={label}><td className="capitalize">{label}</td>
            {Object.keys(report.modes).map(mode=><td key={mode}>{report.modes[mode].by_class[label]} / {report.modes[mode].class_counts[label]}</td>)}</tr>)}
        </tbody></table><p className="muted mt-3">Classifier accuracy {format(report.classifier.accuracy,"%")} · Macro-F1 {report.classifier.macro_f1.toFixed(3)}</p></section>
      <section className="panel"><h2>Paired answers</h2><p className="muted">Choose a grade to inspect its recorded answer, evidence and execution.</p>
        <table><thead><tr><th>Question</th>{Object.keys(report.modes).map(m=><th key={m}>{m==="baseline"?"Fixed grounded":m.replaceAll("_"," ")}</th>)}</tr></thead><tbody>
        {report.pairs.filter(p=>p.mode==="adaptive").map(a=><tr key={a.id}><td>{a.question}</td>
          {Object.keys(report.modes).map(mode=>report.pairs.find(b=>b.id===a.id && b.mode===mode)).map(p=><td key={p.mode}>
            <button className="font-semibold text-teal-800 underline" onClick={()=>replay(p)}>{p.grade.pass?"Pass":"Miss"}</button></td>)}</tr>)}</tbody></table></section>
    </>}
    {selected && <dialog ref={dialog} onClose={()=>{setSelected(null);setDetail(null);}} className="fixed inset-0 z-10 m-auto max-h-[90dvh] w-[min(94vw,56rem)] overflow-auto rounded-xl border p-5 shadow-2xl backdrop:bg-slate-900/40" aria-label="Recorded run">
      <button autoFocus className="float-right rounded border px-3 py-1" onClick={()=>dialog.current.close()}>Close</button>
      <h2>{selected.id} · {selected.mode}</h2><p className="my-3">{selected.question}</p>
      <p className="mb-4 text-sm">Grade: {selected.grade.pass?"Pass":"Miss"} · {selected.grade.reason}</p>
      {detail ? <RunDetails run={detail}/> : <p>{error || "Loading trace…"}</p>}</dialog>}
  </main>;
}
