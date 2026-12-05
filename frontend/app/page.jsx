"use client";

import { useState } from "react";

export default function Home() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setResult(null);
    setError("");
    try {
      const response = await fetch("/api/query?run=true", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const data = await response.json();
      if (data.plan) setResult(data);
      if (!response.ok) setError(data.error || "The API could not complete this request.");
    } catch {
      setError("Cannot reach the planning service. Check that FastAPI is running.");
    } finally {
      setBusy(false);
    }
  }

  return <main className="mx-auto max-w-3xl px-6 py-12">
    <header className="border-b border-stone-300 pb-6"><p className="font-semibold text-teal-800">NeuroRoute</p>
      <h1 className="mt-2 font-serif text-4xl">Meridian Build Weekend</h1></header>
    <form onSubmit={submit} className="my-8 space-y-3">
      <label htmlFor="question" className="block font-semibold">Ask a question</label>
      <textarea id="question" required maxLength={4000} rows={3} value={question}
        onChange={e => setQuestion(e.target.value)} placeholder="What time does event registration close?"
        className="w-full rounded border border-stone-400 p-3 focus:outline-teal-700" />
      <button disabled={busy || !question.trim()} className="rounded bg-teal-800 px-5 py-2 text-white disabled:opacity-50">
        {busy ? "Working…" : "Submit question"}</button>
    </form>
    <div aria-live="polite">
      {error && <p role="alert" className="text-red-800">{error}</p>}
      {result && <section className="space-y-4 border-t border-stone-300 py-5">
        <p className="font-semibold capitalize">{result.plan.route} pathway</p>
        {result.answer && <p className="whitespace-pre-wrap">{result.answer}</p>}
        {result.stop_reason === "synthesis_pending" && <p>This question needs the synthesis pathway. Verification is scheduled for Day 3.</p>}
        {result.citations.map(c => <details key={c.section_id} className="rounded border bg-white p-3">
          <summary>{c.section_id} · {c.title}</summary>
          <blockquote className="my-2">{c.text}</blockquote><small>{c.document}</small>
        </details>)}
        <details><summary>Execution trace</summary><ol className="list-decimal pl-6">
          {result.trace.map(step => <li key={step.sequence}>{step.component} · {step.status} · {step.elapsed_ms.toFixed(1)} ms</li>)}
        </ol></details>
      </section>}
    </div>
  </main>;
}
