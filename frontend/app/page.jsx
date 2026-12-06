"use client";
import {useState} from "react";
import Link from "next/link";
import RouteMap from "./ui/RouteMap";
import {Metrics,Panel,Bars,duration} from "./ui/shared";
import useResource from "./ui/useResource";
export default function Overview(){
 const history=useResource("/api/history"),benchmark=useResource("/api/evaluation/latest");
 const [choice,setChoice]=useState("");
 const rows=history.data||[], routes=["lookup","synthesis","direct","calculator"];
 const adaptive=rows.filter(r=>r.mode==="adaptive"),examples=routes.map(route=>adaptive.find(r=>r.route===route)).filter(Boolean);
 const run=examples.find(r=>r.route===choice)||examples[0],report=benchmark.data,summary=report?.modes.adaptive;
 return <><section className="hero"><div className="hero-copy"><p className="eyebrow">Pathway explorer</p><h2>{run?.question||(history.error?"Execution history unavailable":history.data?"No adaptive executions yet":"Loading executions…")}</h2>
 <div className="chips">{routes.map(path=><button className="chip" key={path} aria-pressed={run?.route===path} disabled={!examples.some(r=>r.route===path)} onClick={()=>setChoice(path)}>{path}</button>)}</div>
 {run&&<><small>Recorded execution · {run.created} UTC</small><Link className="inline-link" href={"/history?id="+run.id}>Inspect execution →</Link></>}</div><RouteMap route={run?.route} status={run?.status}/></section>
 <header className="section-head"><h2>Adaptive performance</h2><Link href="/benchmark">View benchmarks →</Link></header>
 {summary?<Metrics rows={[["Rubric passes",summary.correct+" / "+summary.n,report.run+" archive"],["Median latency",duration(summary.median_ms),"Archived adaptive runs"],["Provider calls",summary.calls,"All attempts included"],["Routing accuracy",(100*summary.route_accuracy).toFixed(1)+"%","Against held-out labels"]]}/>:<p>{benchmark.error||"Loading published evaluation…"}</p>}
 <div className="two"><section><div className="section-head"><h2>Recorded pathways</h2></div><Panel title="Recent adaptive runs">{adaptive.length?<Bars rows={Object.entries(adaptive.reduce((counts,r)=>{const k=r.route||"Unknown";counts[k]=(counts[k]||0)+1;return counts},{}))}/>:<p>{history.error||"No recorded runs available."}</p>}</Panel></section>
 <section><div className="section-head"><h2>Recent executions</h2><Link href="/history">Open history →</Link></div><div className="table-box"><table><thead><tr><th>Question</th><th>Calls</th></tr></thead><tbody>{rows.slice(0,5).map(r=><tr key={r.id}><td><Link href={"/history?id="+r.id}>{r.question}</Link></td><td>{r.provider_calls??"Unknown"}</td></tr>)}</tbody></table>{!rows.length&&<p className="empty">{history.error||"No recorded executions."}</p>}</div></section></div></>;
}
