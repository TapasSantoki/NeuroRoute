"use client";

import { useEffect, useState } from "react";

import RunDetails from "./RunDetails";
import SourceOptions from "./SourceOptions";
import Link from "next/link";
const time = value => (value / 1000).toFixed(2) + " s";

export default function Home() {
  const [source,setSource] = useState({corpus:"handbook",retrieval:"hybrid"});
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
        body:JSON.stringify({...source,question})});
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
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3"><p className="muted">Meridian Build Weekend</p><Link className="font-semibold text-teal-800 underline" href="/documents">Documents</Link><Link className="font-semibold text-teal-800 underline" href="/compare">Live comparison</Link><Link className="font-semibold text-teal-800 underline" href="/benchmark">Benchmark comparison →</Link></div></header>
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
      <div className="min-w-0 space-y-5"><form onSubmit={submit} className="panel">
        <label htmlFor="question" className="font-semibold">Ask a question</label>
        <textarea id="question" required rows={3} maxLength={4000} value={question} onChange={e=>setQuestion(e.target.value)}
          placeholder="What time does event registration close?" className="my-3 block w-full rounded-lg border border-slate-300 p-3"/>
        <SourceOptions source={source} setSource={setSource}/><button disabled={busy || !question.trim()} className="rounded-lg bg-teal-800 px-4 py-2 font-semibold text-white disabled:opacity-50">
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
