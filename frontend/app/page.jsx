"use client";

import { useEffect, useState } from "react";

const words = value => value.replaceAll("_", " ");
const money = value => value == null ? "Unknown" : "$" + value.toFixed(8);
const time = value => value < 1000 ? Math.round(value) + " ms" : (value / 1000).toFixed(2) + " s";

function RunDetails({ run }) {
  const { totals, prediction } = run;
  return <div className="space-y-5">
    <section className="panel"><div className="flex flex-wrap justify-between gap-2">
      <h2>Response</h2><span className="chip">{run.mode} · {run.plan.route}</span></div>
      <p className="my-5 whitespace-pre-wrap text-lg">{run.answer || run.error || words(run.stop_reason)}</p>
      <p className="muted">Answer confidence: {run.answer_confidence} · {words(run.stop_reason)}</p>
      <div className="mt-4 grid grid-cols-2 gap-4 border-t pt-4 md:grid-cols-4">
        {[["Provider calls", totals.provider_calls], ["Input / output tokens", (totals.input_tokens ?? "—") + " / " + (totals.output_tokens ?? "—")],
          ["Latency", time(totals.elapsed_ms)], ["Estimated USD", money(totals.cost_usd)]].map(([label,value]) =>
          <div key={label}><small>{label}</small><b className="block font-mono text-sm">{value}</b></div>)}
      </div></section>
    <section className="panel"><h2>Execution graph</h2><p className="muted mt-1">{words(run.plan.reason)} · {run.status}</p>
      <ol className="mt-5 flex flex-wrap items-stretch gap-2" aria-label="Executed components">
        {run.trace.map((s,i) => <li key={s.sequence} className="flex items-center gap-2">
          {i > 0 && <span aria-hidden="true" className="text-teal-700">→</span>}
          <div className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2">
            <b className="text-sm">{words(s.component)}</b><small className="block">{s.status} · {time(s.elapsed_ms)}</small>
          </div></li>)}
      </ol>
      <details className="mt-4"><summary>Step usage and decisions</summary><div className="overflow-x-auto">
        <table><thead><tr>{["Component","Model","Reason","Tokens in / out","Estimated USD"].map(x=><th key={x}>{x}</th>)}</tr></thead>
        <tbody>{run.trace.map(s=><tr key={s.sequence}><td>{words(s.component)}</td><td>{s.model || "Local"}</td>
          <td>{words(s.reason)}</td><td>{s.input_tokens ?? "—"} / {s.output_tokens ?? "—"}</td><td>{money(s.cost_usd)}</td></tr>)}</tbody></table>
      </div></details></section>
    <div className="grid gap-5 lg:grid-cols-2">
      <section className="panel"><h2>Query classification</h2><p className="muted mt-1">Predicted class · {prediction.label}</p>
        {Object.entries(prediction.probabilities).map(([label,p])=><div key={label} className="mt-3">
          <div className="flex justify-between text-sm"><span>{label}</span><span>{(100*p).toFixed(1)}%</span></div>
          <progress value={p} max="1" aria-label={label} className="w-full accent-teal-700"/></div>)}</section>
      <section className="panel"><h2>Confidence and verification</h2>
        <p className="mt-3 text-sm">{run.signals.map(words).join(" → ")}</p>
        {run.verification.map((v,i)=><p key={i} className="mt-2 text-sm"><b>{v.supported ? "Supported" : "Rejected"}</b> · {v.reason} {v.evidence_ids.join(", ")}</p>)}
        <h3 className="mt-4 font-semibold">Escalations · {run.escalations.length}</h3>
        {run.escalations.map(e=><p key={e} className="text-sm">{words(e)}</p>)}</section>
    </div>
    {!!run.evidence.length && <section className="panel"><h2>Retrieved passages</h2>
      {run.evidence.map(c=><details key={c.section_id} className="mt-3 border-t pt-3">
        <summary>{c.section_id} · {c.title} {run.citations.some(s=>s.section_id===c.section_id) && "· Cited"}</summary>
        <blockquote className="my-3 border-l-2 border-teal-500 pl-3">{c.text}</blockquote>
        <small>{c.document} · cosine {c.similarity?.toFixed(3)}</small></details>)}</section>}
  </div>;
}

export default function Home() {
  const [question,setQuestion]=useState("");
  const [run,setRun]=useState(null);
  const [history,setHistory]=useState([]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  async function refresh() {
    const response=await fetch("/api/history",{cache:"no-store"});
    if (!response.ok) throw Error("Execution history is unavailable.");
    setHistory(await response.json());
  }
  useEffect(()=>{refresh().catch(e=>setError(e.message));},[]);
  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError(""); setRun(null);
    try {
      const response=await fetch("/api/query?run=true",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({question})});
      const data=await response.json();
      if (!data.plan) throw Error("The API could not process this question.");
      setRun(data); await refresh();
    } catch (e) {setError(e.message);}
    finally {setBusy(false);}
  }
  async function open(row) {
    setBusy(true); setError("");
    try {
      const response=await fetch("/api/history/"+row.id);
      if (!response.ok) throw Error("Cannot open this run.");
      setRun(await response.json()); setQuestion(row.question);
    } catch(e) {setError(e.message);}
    finally {setBusy(false);}
  }
  return <main className="mx-auto max-w-7xl px-4 py-8 md:px-8">
    <header className="mb-7 border-b border-slate-300 pb-5"><p className="font-semibold text-teal-700">NeuroRoute</p>
      <h1 className="mt-1 text-3xl font-semibold tracking-tight">Inference dashboard</h1>
      <p className="muted">Meridian Build Weekend</p></header>
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
      <div className="min-w-0 space-y-5"><form onSubmit={submit} className="panel">
        <label htmlFor="question" className="font-semibold">Ask a question</label>
        <textarea id="question" required rows={3} maxLength={4000} value={question} onChange={e=>setQuestion(e.target.value)}
          placeholder="What time does event registration close?" className="my-3 block w-full rounded-lg border border-slate-300 p-3"/>
        <button disabled={busy || !question.trim()} className="rounded-lg bg-teal-800 px-4 py-2 font-semibold text-white disabled:opacity-50">
          {busy ? "Loading…" : "Submit question"}</button></form>
        {error && <p role="alert">{error}</p>}{run && <RunDetails run={run}/>}
      </div>
      <aside className="panel"><h2>Execution history</h2>{history.length===0 && <p className="muted mt-3">No executions recorded.</p>}
        <ul className="mt-2 max-h-[68vh] overflow-auto">{history.map(row=><li key={row.id}>
          <button disabled={busy} onClick={()=>open(row)} className="w-full border-t py-3 text-left hover:text-teal-800">
            <span className="block text-sm font-medium">{row.question}</span><small>{row.status} · {time(row.elapsed_ms)} · {row.created} UTC</small>
          </button></li>)}</ul></aside>
    </div></main>;
}
