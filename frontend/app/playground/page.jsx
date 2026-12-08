"use client";
import {useEffect,useState} from "react";
import RunDetails from "../RunDetails";
import SourceOptions,{useQuerySource} from "../SourceOptions";
import {Panel,duration} from "../ui/shared";
import Link from "next/link";
const presets=[
 {label:"Direct",question:"What does RAM stand for?",description:"General knowledge · Small model"},
 {label:"Calculator",question:"Calculate 12% of 200",description:"Deterministic · Zero LLM calls"},
 {label:"Lookup",question:"When does event registration close?",description:"Hybrid retrieval · Cited answer"},
 {label:"Synthesis",question:"Can a sponsored guest visit the exhibition and then work in Maple Room?",description:"Complex evidence · Verification"},
 {label:"Abstention",question:"What time does Zephyr Summit registration close?",description:"Unsupported entity · Early stop"},
];
export default function Playground(){
 const [source,setSource]=useQuerySource(),[question,setQuestion]=useState(""),[run,setRun]=useState(null);
 const [history,setHistory]=useState([]),[busy,setBusy]=useState(false),[error,setError]=useState("");
 async function recent(){
   const r=await fetch("/api/history",{cache:"no-store"});
   if(!r.ok)throw Error("Execution history unavailable.");
   setHistory(await r.json());
 }
 useEffect(()=>{recent().catch(e=>setError(e.message))},[]);
 async function submit(e){
   e.preventDefault();setBusy(true);setError("");setRun(null);
   try{
     const response=await fetch("/api/query?run=true",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question,...source})});
     const body=await response.json();
     if(!body.plan)throw Error("Query unavailable (HTTP "+response.status+").");
     setRun(body);await recent();
   }catch(e){setError(e.message)}finally{setBusy(false)}
 }
 async function replay(row){
   setBusy(true);setError("");
   try{
     const r=await fetch("/api/history/"+row.id);
     if(!r.ok)throw Error("Cannot open saved execution.");
     setQuestion(row.question);setRun(await r.json());
   }catch(e){setError(e.message)}finally{setBusy(false)}
 }
 return <div className="split"><div className="stack"><Panel title="Query composer"><form onSubmit={submit}><label className="field">Ask a question<textarea required maxLength={4000} value={question} onChange={e=>setQuestion(e.target.value)} placeholder="When does event registration close?"/></label>
 <section className="preset-section" aria-labelledby="preset-heading"><h3 id="preset-heading" className="eyebrow">EXPLORE INFERENCE PATHWAYS</h3><div className="preset-list">{presets.map(preset=><button type="button" key={preset.label} className="preset" aria-pressed={question===preset.question} disabled={busy} onClick={()=>setQuestion(preset.question)}><span className="preset-label">{preset.label}</span><span className="preset-description">{preset.description}</span></button>)}</div><p className="preset-guidance">Lookup, Synthesis and Abstention use the event handbook with hybrid retrieval for the clearest demonstration.</p></section>
 <SourceOptions source={source} setSource={setSource}/><button className="btn" disabled={busy||!question.trim()}>{busy?"Loading…":"Submit question"}</button></form></Panel>
 {error&&<p role="alert">{error}</p>}<Panel title="Recent executions"><div className="recent-list">{history.slice(0,6).map(r=><button key={r.id} disabled={busy} onClick={()=>replay(r)}>{r.question}<small className="block">{r.status} · {duration(r.elapsed_ms)}</small></button>)}</div>{!history.length&&<p className="muted">No executions loaded.</p>}<Link className="inline-link" href="/history">Open execution history →</Link></Panel></div>
 <div aria-live="polite">{run?<RunDetails run={run}/>:<Panel title="Execution trace"><p className="muted">{busy?"Awaiting the recorded response…":"Submit a question or open a recent execution to inspect its answer, pathway and evidence."}</p></Panel>}</div></div>;
}
