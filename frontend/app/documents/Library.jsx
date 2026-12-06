"use client";
import {useEffect,useRef,useState} from "react";
import {Panel} from "../ui/shared";
export default function Library({handbook}){
 const [library,setLibrary]=useState(null),[message,setMessage]=useState(""),[error,setError]=useState("");
 const [busy,setBusy]=useState(false),[pending,setPending]=useState(null),dialog=useRef(null);
 async function refresh(){
   const r=await fetch("/api/documents",{cache:"no-store"});
   if(!r.ok)throw Error("Unable to load uploaded documents.");setLibrary(await r.json());
 }
 useEffect(()=>{refresh().catch(e=>setError(e.message))},[]);
 useEffect(()=>{if(pending)dialog.current.showModal()},[pending]);
 async function update(file,doc){
   if(busy||!library)return;
   setBusy(true);setError("");setMessage("");
   try{
     if(file&&file.size>library.max_bytes)throw Error("File exceeds the upload limit.");
     setMessage(file?"Uploading and indexing…":"Removing document…");
     const r=await fetch(file?"/api/documents?filename="+encodeURIComponent(file.name):"/api/documents/"+doc.document_id,file?{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:file}:{method:"DELETE"});
     if(!r.ok){const body=await r.json().catch(()=>({}));throw Error(body.detail||"Document update failed.")}
     await refresh();setMessage(file?"Indexed "+file.name:"Removed "+doc.filename);
   }catch(e){setError(e.message);setMessage("")}finally{setBusy(false)}
 }
 return <div className="stack"><div className="two"><Panel title="Event handbook"><small>Meridian Build Weekend · bundled corpus</small>{handbook.map(d=><details key={d.name}><summary>{d.name} · {d.sections.length} sections</summary><div className="stack">{d.sections.map(s=><div key={s.title}><h3>{s.title}</h3><p>{s.text}</p></div>)}</div></details>)}</Panel>
 <Panel title="Upload and index"><div className="drop" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(e.dataTransfer.files.length===1)update(e.dataTransfer.files[0]);else setError("Choose one document at a time.")}}><h3>Drop a document</h3><p className="muted">Text PDF, Markdown or TXT {library&&"· "+library.max_bytes.toLocaleString()+" bytes maximum"}</p><input className="my-3 max-w-full" type="file" aria-label="Upload document" disabled={!library||busy} accept=".pdf,.md,.txt" onChange={e=>{const file=e.target.files[0];e.target.value="";if(file)update(file)}}/></div><p role="status">{message}</p>{error&&<p role="alert">{error}</p>}</Panel></div>
 <Panel title="Uploaded documents">{!library?<p>{error?"Library unavailable.":"Loading…"}</p>:!library.documents.length?<p>No indexed documents.</p>:library.documents.map(d=><article key={d.document_id} className="py-3"><div className="row"><h3>{d.filename}</h3><button className="outline" disabled={busy} onClick={()=>setPending(d)}>Remove</button></div><p>{d.status} · {d.chunk_count} chunks · {d.size_bytes} bytes</p><small className="mono">{d.document_id}</small></article>)}</Panel>
 <dialog ref={dialog} onClose={()=>setPending(null)} aria-label="Remove document"><h2>Remove document?</h2><p>Remove {pending?.filename} from future searches?</p><div className="actions"><button className="outline" onClick={()=>dialog.current.close()}>Cancel</button><button className="btn" onClick={()=>{dialog.current.close();update(null,pending)}}>Confirm removal</button></div></dialog></div>;
}
