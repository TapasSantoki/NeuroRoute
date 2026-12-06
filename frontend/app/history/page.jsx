"use client";
import {useEffect,useState} from "react";
import useResource from "../ui/useResource";
import RunDetails from "../RunDetails";
import {modeNames,duration} from "../ui/shared";
export default function History(){
 const {data,error}=useResource("/api/history");
 const [id,setId]=useState(""),[query,setQuery]=useState(""),[route,setRoute]=useState("all"),[status,setStatus]=useState("all"),[order,setOrder]=useState("new");
 useEffect(()=>{const read=()=>setId(new URLSearchParams(location.search).get("id")||"");read();window.addEventListener("popstate",read);return ()=>window.removeEventListener("popstate",read)},[]);
 const detail=useResource(id?"/api/history/"+encodeURIComponent(id):null);
 function select(value){setId(value);window.history.pushState(null,"",value?"/history?id="+encodeURIComponent(value):"/history");window.scrollTo(0,0)}
 const rows=(data||[]).filter(r=>(route==="all"||r.route===route)&&(status==="all"||r.status===status)&&[r.question,r.id,modeNames[r.mode]].join(" ").toLowerCase().includes(query.toLowerCase()));
 if(order==="slow")rows.sort((a,b)=>b.elapsed_ms-a.elapsed_ms);
 if(id)return <div className="stack"><div><button className="outline" onClick={()=>select("")}>← All executions</button></div><h2>{data?.find(r=>r.id===id)?.question||"Recorded execution"}</h2><small className="mono">{id}</small>{detail.data?.request_id===id?<RunDetails run={detail.data}/>:<p>{detail.error||"Loading trace…"}</p>}</div>;
 return <div className="stack"><div className="fields"><label className="field">Search history<input type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Question, mode or request ID"/></label>
 {[[route,setRoute,"Pathway","route"],[status,setStatus,"Outcome","status"]].map(([v,set,label,key])=><label key={key} className="field">{label}<select value={v} onChange={e=>set(e.target.value)}><option value="all">All</option>{[...new Set(data?.map(r=>r[key]).filter(Boolean))].map(v=><option key={v}>{v}</option>)}</select></label>)}<label className="field">Order<select value={order} onChange={e=>setOrder(e.target.value)}><option value="new">Newest first</option><option value="slow">Highest latency</option></select></label></div>
 <p className="muted" role="status">{error||(data?rows.length+" matching executions · most recent 50 requests":"Loading history…")}</p><div className="table-box"><table><thead><tr>{["Question","Mode","Pathway","Outcome","Latency","Calls"].map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{rows.map(r=><tr key={r.id}><td><button className="linklike text-left" onClick={()=>select(r.id)}>{r.question}</button></td><td>{modeNames[r.mode]}</td><td>{r.route??"Unknown"}</td><td>{r.status}</td><td>{duration(r.elapsed_ms)}</td><td>{r.provider_calls??"Unknown"}</td></tr>)}</tbody></table></div></div>;
}
