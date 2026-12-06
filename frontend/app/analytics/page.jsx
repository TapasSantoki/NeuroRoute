"use client";
import {useState} from "react";
import useResource from "../ui/useResource";
import {Metrics,Panel,Bars,Facts,modeNames,duration} from "../ui/shared";
function counts(rows,key){
 const groups=new Map();
 for(const row of rows){const value=row[key]??"Unknown";groups.set(value,(groups.get(value)||0)+1)}
 return [...groups.entries()];
}
function median(values){
 const sorted=[...values].sort((a,b)=>a-b),middle=Math.floor(sorted.length/2);
 return sorted.length%2?sorted[middle]:(sorted[middle-1]+sorted[middle])/2;
}
function LatencyTrend({rows}){
 const times=rows.map(row=>row.elapsed_ms).reverse();
 const peak=Math.max(...times);
 const points=times.map((time,i)=>[1000*i/Math.max(1,times.length-1),98-94*time/Math.max(1,peak)].join(",")).join(" ");
 return <Panel title="Latency across recent requests"><figure>
   {times.length>1&&<svg className="trend" viewBox="0 0 1000 100" preserveAspectRatio="none" role="img" aria-label={times.length+" executions in chronological order, peak "+duration(peak)}>
     <line x1="0" y1="98" x2="1000" y2="98"/><polyline points={points}/>
   </svg>}
   <figcaption className="row"><small>Oldest · {duration(times[0])}</small><small>Peak · {duration(peak)}</small><small>Newest · {duration(times.at(-1))}</small></figcaption>
 </figure></Panel>;
}
export default function Analytics(){
 const {data,error}=useResource("/api/history"),[mode,setMode]=useState("all");
 if(!data)return <p role="status">{error||"Loading recorded executions…"}</p>;
 const rows=data.filter(r=>mode==="all"||r.mode===mode),known=rows.filter(r=>r.cost_usd!=null),esc=rows.filter(r=>r.escalations!=null);
 const total=known.reduce((n,r)=>n+r.cost_usd,0);
 return <div className="stack"><div className="row"><span className="badge">SQLite · latest {data.length} requests</span><label>Execution mode <select value={mode} onChange={e=>setMode(e.target.value)}><option value="all">All modes</option>{Object.entries(modeNames).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label></div>
 {!rows.length?<p className="empty">No matching executions.</p>:<><Metrics rows={[["Requests",rows.length,"Selected sample"],["Median latency",duration(median(rows.map(r=>r.elapsed_ms))),"End to end"],["Escalated",esc.length===rows.length?rows.filter(r=>r.escalations>0).length:"Unknown","Requests"],["Abstained",rows.filter(r=>r.status==="abstained").length,"Requests"]]}/>
 <div className="two">{[["Requests by pathway","route"],["Execution outcomes","status"],["Answer confidence","confidence"],["Provider calls per request","provider_calls"]].map(([title,key])=><Panel key={key} title={title}><Bars rows={counts(rows,key)}/></Panel>)}
 <Panel title="Cost coverage"><Facts rows={[["Known estimated subtotal",known.length?"$"+total.toFixed(8):"Unknown"],["Requests missing cost",rows.length-known.length],["Total estimated USD",rows.length===known.length?"$"+total.toFixed(8):"Incomplete"]]}/></Panel>
 <Panel title="Median latency by pathway"><Facts rows={counts(rows,"route").map(([path])=>[path,duration(median(rows.filter(r=>(r.route??"Unknown")===path).map(r=>r.elapsed_ms)))])}/></Panel></div><LatencyTrend rows={rows}/></>}</div>;
}
