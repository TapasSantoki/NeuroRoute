"use client";

import SourceOptions from "../SourceOptions";
import Link from "next/link";
import {useState} from "react";
import RunDetails from "../RunDetails";

const labels = {adaptive:"Adaptive NeuroRoute", always_small:"Always-small", always_strong:"Always-strong", baseline:"Fixed grounded"};
const metrics = [
  ["Inference latency", "elapsed_ms", v => (v / 1000).toFixed(3) + " s"],
  ["Estimated cost", "cost_usd", v => "$" + v.toFixed(8)],
  ["Provider calls", "provider_calls", String],
  ["Input tokens", "input_tokens", String],
  ["Output tokens", "output_tokens", String],
];

function relative(value, reference) {
  if (value == null || reference == null || reference === 0) return "—";
  const percent = 100 * (value - reference) / reference;
  return (percent > 0 ? "+" : "") + percent.toFixed(1) + "%";
}

export default function Compare() {
  const [source,setSource] = useState({corpus:"handbook",retrieval:"hybrid"});
  const [question,setQuestion] = useState("");
  const [selected,setSelected] = useState(["always_small"]);
  const [batch,setBatch] = useState(null);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  async function submit(event) {
    event.preventDefault();
    setBusy(true); setBatch(null); setError("");
    try {
      const response = await fetch("/api/compare",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...source,question,modes:["adaptive",...selected]})});
      if (!response.ok) throw Error("Comparison unavailable (HTTP " + response.status + ").");
      setBatch(await response.json());
    } catch (e) {setError(e.message);} finally {setBusy(false);}
  }
  const adaptive = batch?.runs.find(run => run.mode === "adaptive");
  return <main className="mx-auto max-w-7xl space-y-5 px-4 py-8 md:px-8">
    <nav className="flex justify-between text-sm font-semibold text-teal-800"><Link href="/">← Inference dashboard</Link><Link href="/benchmark">Archived benchmarks →</Link></nav>
    <header><h1 className="text-3xl font-semibold">Live pipeline comparison</h1><p className="muted">One question, executed sequentially. Each selected pipeline has its own request budget.</p></header>
    <form className="panel space-y-4" onSubmit={submit}>
      <label className="block font-semibold">Comparison question<textarea className="mt-2 block w-full rounded border p-3" rows={2} maxLength={4000} value={question} onChange={e=>setQuestion(e.target.value)} required /></label>
      <SourceOptions source={source} setSource={setSource}/><fieldset disabled={busy}><legend className="mb-2 font-semibold">Compare adaptive NeuroRoute with</legend><div className="flex flex-wrap gap-4">
        {Object.keys(labels).filter(m=>m!=="adaptive").map(m=><label key={m}><input type="checkbox" checked={selected.includes(m)} onChange={e=>setSelected(e.target.checked ? [...selected,m] : selected.filter(s=>s!==m))}/> {labels[m]}</label>)}</div></fieldset>
      <button className="rounded bg-teal-800 px-4 py-2 text-white disabled:opacity-50" disabled={busy || !selected.length || !question.trim()}>{busy?"Running comparison…":"Run comparison"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {batch && <section><h2>{batch.question}</h2><p className="muted mb-3">Differences are relative to adaptive for this request. A dash indicates an unavailable or zero reference.</p>
      {!!batch.skipped_modes.length && <p role="alert">Rate limit reached. Skipped {batch.skipped_modes.map(m=>labels[m]).join(", ")}.</p>}
      <div className="grid gap-4 md:grid-cols-2">{batch.runs.map(run=><article key={run.request_id} className="panel min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{labels[run.mode]}</h3><span className="chip">{run.status}</span></header>
        <p className="my-4 whitespace-pre-wrap">{run.answer || run.error || run.stop_reason.replaceAll("_"," ")}</p>
        <p className="text-sm">{run.trace.map(s=>s.component.replaceAll("_"," ")).join(" → ")}</p>
        <p className="muted">{[...new Set(run.trace.filter(s=>s.usage_source!=="local").map(s=>s.model))].join(" · ") || "Local execution"} · {run.answer_confidence} confidence</p>
        <table><thead><tr><th>Measure</th><th>Value</th><th>Δ adaptive</th></tr></thead><tbody>{metrics.map(([name,key,fmt])=><tr key={key}><td>{name}</td><td>{run.totals[key]==null?"Unknown":fmt(run.totals[key])}</td><td>{run.mode==="adaptive"?"—":relative(run.totals[key],adaptive?.totals[key])}</td></tr>)}</tbody></table>
        <details className="mt-3"><summary>Evidence, verification and trace</summary><RunDetails run={run}/></details>
      </article>)}</div></section>}
  </main>;
}
