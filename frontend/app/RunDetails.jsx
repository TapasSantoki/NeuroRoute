import {Facts} from "./ui/shared";
const words = value => value.replaceAll("_", " ");
const money = value => value == null ? "Unknown" : "$" + value.toFixed(8);
const time = value => value < 1000 ? Math.round(value) + " ms" : (value / 1000).toFixed(2) + " s";

const stageLabels = {
  classifier: "Classification",
  policy: "Planning",
  calculator: "Calculator",
  retrieve_top_3: "Retrieval",
  small_answer: "Model generation",
  strong_answer: "Model generation",
  small_cited_answer: "Model generation",
  strong_draft: "Model generation",
  small_verify: "Verification",
};

function stageLabel(step, escalations) {
  if (step.component === "strong_draft" && escalations.length) return "Revision";
  return stageLabels[step.component] || words(step.component);
}

export default function RunDetails({ run }) {
  const { totals, prediction } = run;
  const decisions = run.plan.decisions;
  const executedComponents = new Set(run.trace.map(step => step.component));
  const skippedSteps = (run.plan.steps || []).filter(step => !executedComponents.has(step));
  const verification = run.verification.at(-1);
  const issue = run.signals.filter(s => s !== run.stop_reason).at(-1);
  const outcome = run.status === "abstained" && run.stop_reason === "confidence_insufficient"
    ? "Answer withheld after the evidence checks" + (issue ? " · " + words(issue) : "") : words(run.stop_reason);
  return <div className="space-y-5">
    <section className="panel"><div className="flex flex-wrap justify-between gap-2">
      <h2>Response</h2><span className="chip">{run.mode} · {run.plan.route}</span></div>
      <p className="answer my-4 whitespace-pre-wrap">{run.answer || run.error || outcome}</p>
      <div className="chips">{run.citations.map(c=><button key={c.section_id} className="chip" onClick={()=>{
        const el=document.getElementById(run.request_id+"-"+c.section_id);
        if(el){el.open=true;el.querySelector("summary")?.focus();el.scrollIntoView({block:"center"})}
      }}>{c.section_id}</button>)}</div>
      <p className="muted">Answer confidence: {run.answer_confidence ?? "Unavailable"} · {words(run.stop_reason)}</p>
      <div className="mt-4 grid grid-cols-2 gap-4 border-t pt-4 md:grid-cols-4">
        {[["Provider calls", totals.provider_calls], ["Input / output tokens", (totals.input_tokens ?? "—") + " / " + (totals.output_tokens ?? "—")],
          ["Latency", time(totals.elapsed_ms)], ["Estimated USD", money(totals.cost_usd)]].map(([label,value]) =>
          <div key={label}><small>{label}</small><b className="block font-mono text-sm">{value}</b></div>)}
      </div></section>
    <section className="panel"><h2>Execution graph</h2>
      <div className="execution-summary" aria-label="Execution summary">
        <div><small>Selected pathway</small><b>{words(run.plan.route)}</b></div>
        <div><small>Planner reason</small><b>{words(run.plan.reason)}</b></div>
        <div><small>Stop reason</small><b>{words(run.stop_reason)}</b></div>
        <div><small>Provider calls</small><b>{totals.provider_calls}</b></div>
        {run.verification.length > 0 && <div><small>Verification</small><b>{verification?.supported ? "Supported" : "Rejected"}</b></div>}
        {run.escalations.length > 0 && <div><small>Escalations</small><b>{run.escalations.length}</b></div>}
      </div>
      {decisions && <details open><summary>Initial planner decisions</summary><Facts rows={[
        ["Pathway",run.plan.route],["Complexity",decisions.complexity],["Input modality",decisions.modality],
        ["Retrieval",decisions.needs_retrieval?"Required":"Skipped"],["Calculator",decisions.needs_tool?"Required":"Skipped"],
        ["Verification",decisions.needs_verification?"Required":"Skipped"],["Planned steps",run.plan.steps.map(words).join(" → ") || "None"],
        ["Initial model budget",run.plan.model_call_budget+" calls"],["Request ceiling",decisions.max_provider_calls+" calls · "+money(decisions.max_cost_usd)+" · "+decisions.deadline_seconds+" s"],
        ["Output ceiling",decisions.max_output_tokens_per_call+" tokens per call"],["Reasons",decisions.reasons.map(words).join(" · ")]
      ]}/></details>}
      <div className="execution-plan"><div><small>Initial plan</small><span>{run.plan.steps.map(words).join(" → ") || "No provider or tool steps"}</span></div>
        {skippedSteps.length > 0 && <div className="skipped-plan"><small>Not executed</small><span>{skippedSteps.map(words).join(" · ")}</span></div>}
      </div>
      <ol className="execution-flow" aria-label="Executed components in true sequence">
        {run.trace.map((s) => <li key={s.sequence} className={"execution-step execution-"+s.status}>
          <div className="node">
            <span className="execution-stage">{stageLabel(s, run.escalations)}</span>
            <b className="text-sm">{words(s.component)}</b>
            {s.component === "calculator" && s.completion && <span className="execution-result">Result · {s.completion}</span>}
            <span className={"execution-status execution-status-"+s.status}>{s.status}</span>
            <small className="execution-model">{s.model || "Local"}</small>
            <small className="execution-metric">Latency · {time(s.elapsed_ms)}</small>
            <small className="execution-metric">Tokens · {s.input_tokens ?? "Unknown"} / {s.output_tokens ?? "Unknown"}</small>
            <small className="execution-metric">Cost · {money(s.cost_usd)}</small>
            {s.validation && <small className="execution-validation">Validation · {words(s.validation)}</small>}
          </div>
        </li>)}
      </ol>
      <details className="mt-4"><summary>Step usage and decisions</summary><div className="overflow-x-auto">
        <table><thead><tr>{["Component","Model","Reason","Tokens in / out","Estimated USD"].map(x=><th key={x}>{x}</th>)}</tr></thead>
        <tbody>{run.trace.map(s=><tr key={s.sequence}><td>{words(s.component)}</td><td>{s.model || "Local"}</td>
          <td>{words(s.reason)}{s.validation && <small className="block">{words(s.validation)}</small>}</td><td>{s.input_tokens ?? "—"} / {s.output_tokens ?? "—"}</td><td>{money(s.cost_usd)}</td></tr>)}</tbody></table>
      </div></details></section>
    <div className="two">
      <section className="panel"><h2>Query classification</h2><p className="muted mt-1">Predicted class · {prediction.label}</p>
        {Object.entries(prediction.probabilities).map(([label,p])=><div key={label} className="mt-3">
          <div className="flex justify-between text-sm"><span>{label}</span><span>{(100*p).toFixed(1)}%</span></div>
          <progress value={p} max="1" aria-label={label} className="w-full "/></div>)}</section>
      <section className="panel"><h2>Confidence and verification</h2>
        <p className="mt-3 text-sm">{run.signals.map(words).join(" → ")}</p>
        {run.verification.map((v,i)=><p key={i} className="mt-2 text-sm"><b>{v.supported ? "Supported" : "Rejected"}</b> · {v.reason} {v.evidence_ids.join(", ")}</p>)}
        <h3 className="mt-4 font-semibold">Escalations · {run.escalations.length}</h3>
        {run.escalations.map(e=><p key={e} className="text-sm">{words(e)}</p>)}</section>
    </div>
    {run.retrieval_diagnostics?.strategy && <section className="panel overflow-x-auto"><h2>Retrieval rankings</h2>
      <p>{run.settings.corpus} · {run.retrieval_diagnostics.strategy} · {run.evidence.length} retrieved passages</p>
      <small className="break-all">Corpus version · {run.retrieval_diagnostics.corpus_version}</small>
      <table><thead><tr>{["Chunk","Rank","Dense rank","Cosine","BM25 rank","BM25","RRF"].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{run.retrieval_diagnostics.candidates.map(c=><tr key={c.section_id}><td>{c.section_id}</td><td>{c.rank}</td><td>{c.dense_rank ?? "—"}</td><td>{c.cosine.toFixed(3)}</td><td>{c.bm25_rank ?? "—"}</td><td>{c.bm25?.toFixed(3) ?? "—"}</td><td>{c.rrf?.toFixed(5) ?? "—"}</td></tr>)}</tbody></table></section>}
    {!!run.evidence.length && <section className="panel"><h2>Retrieved passages</h2>
      {run.evidence.map(c=><details id={run.request_id+"-"+c.section_id} key={c.section_id} className="mt-3 border-t pt-3">
        <summary>{c.section_id} · {c.title} {run.citations.some(s=>s.section_id===c.section_id) && "· Cited"}</summary>
        <blockquote className="my-3 ">{c.text}</blockquote>
        <small>{c.document}{c.page && " · page "+c.page} · cosine {c.similarity?.toFixed(3)}</small></details>)}</section>}
  </div>;
}

