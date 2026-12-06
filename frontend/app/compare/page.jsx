"use client";

import SourceOptions,{useQuerySource} from "../SourceOptions";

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
  const [source,setSource] = useQuerySource();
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
  return <div className="stack">
    <form className="panel stack" onSubmit={submit}><h2>Comparison setup</h2>
      <label className="block font-semibold">Comparison question<textarea className="mt-2 block" rows={2} maxLength={4000} value={question} onChange={e=>setQuestion(e.target.value)} required /></label>
      <SourceOptions source={source} setSource={setSource}/><fieldset disabled={busy}><legend className="mb-2 font-semibold">Compare adaptive NeuroRoute with</legend><div className="flex flex-wrap gap-4">
        {Object.keys(labels).filter(m=>m!=="adaptive").map(m=><label key={m}><input type="checkbox" checked={selected.includes(m)} onChange={e=>setSelected(e.target.checked ? [...selected,m] : selected.filter(s=>s!==m))}/> {labels[m]}</label>)}</div></fieldset>
      <button className="btn justify-self-start" disabled={busy || !selected.length || !question.trim()}>{busy?"Running comparison…":"Run comparison"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {batch && <section><h2>{batch.question}</h2><p className="muted mb-3">Differences are relative to adaptive for this request. A dash indicates an unavailable or zero reference.</p>
      {!!batch.skipped_modes.length && <p role="alert">Rate limit reached. Skipped {batch.skipped_modes.map(m=>labels[m]).join(", ")}.</p>}
      <div className="table-box mb-4" role="region" aria-label="Single-query measurements" tabIndex={0}>
        <table><caption className="sr">Single-query measurements and differences from adaptive</caption>
          <thead><tr><th>Measure</th>{batch.runs.map(run=><th key={run.request_id}>{labels[run.mode]}</th>)}</tr></thead>
          <tbody>{metrics.map(([name,key,fmt])=><tr key={key}><th scope="row">{name}</th>{batch.runs.map(run=><td key={run.request_id} className="mono">
            {run.totals[key]==null?"Unknown":fmt(run.totals[key])}
            {run.mode!=="adaptive"&&<small className="block">Δ {relative(run.totals[key],adaptive?.totals[key])}</small>}
          </td>)}</tr>)}</tbody>
        </table>
      </div>
      <div className="two">{batch.runs.map(run=><article key={run.request_id} className="panel min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{labels[run.mode]}</h3><span className="chip">{run.status}</span></header>
        <p className="my-4 whitespace-pre-wrap">{run.answer || run.error || run.stop_reason.replaceAll("_"," ")}</p>
        <p className="text-sm">{run.trace.map(s=>s.component.replaceAll("_"," ")).join(" → ")}</p>
        <p className="muted">{[...new Set(run.trace.filter(s=>s.usage_source!=="local").map(s=>s.model))].join(" · ") || "Local execution"} · {run.answer_confidence} confidence</p>
        <details className="mt-3"><summary>Evidence, verification and trace</summary><RunDetails run={run}/></details>
      </article>)}</div></section>}
  </div>;
}
