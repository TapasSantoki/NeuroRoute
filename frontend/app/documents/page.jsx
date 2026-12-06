"use client";
import Link from "next/link";
import {useEffect,useState} from "react";

export default function Documents(){
  const [library,setLibrary]=useState(null);
  const [message,setMessage]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  async function refresh(){
    const r=await fetch("/api/documents",{cache:"no-store"});
    if(!r.ok) throw Error("Cannot load the upload library.");
    setLibrary(await r.json());
  }
  useEffect(()=>{refresh().catch(e=>setError(e.message));},[]);
  async function update(file,doc){
    setError(""); setMessage(""); setBusy(true);
    try{
      if(file && file.size>library.max_bytes) throw Error("File exceeds the upload limit.");
      setMessage(file?"Uploading and indexing…":"Removing document…");
      const r=await fetch(file?"/api/documents?filename="+encodeURIComponent(file.name):"/api/documents/"+doc.document_id,
        file?{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:file}:{method:"DELETE"});
      if(!r.ok){const body=await r.json().catch(()=>({}));throw Error(body.detail || "Document update failed.");}
      await refresh(); setMessage(file?"Indexed "+file.name:"Removed "+doc.filename);
    }catch(e){setError(e.message);setMessage("");}finally{setBusy(false);}
  }
  return <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
    <Link href="/" className="text-teal-800 underline">← Inference dashboard</Link>
    <header><h1 className="text-3xl font-semibold">Document manager</h1><p className="muted">Uploaded documents are available to queries using the uploaded documents corpus.</p></header>
    <section className="panel"><h2>Upload and index</h2><p className="muted my-2">Text PDFs, UTF-8 Markdown and TXT {library && "· "+library.max_bytes.toLocaleString()+" bytes per file"}</p>
      <input aria-label="Upload document" type="file" accept=".pdf,.md,.txt" disabled={busy || !library} onChange={e=>{const file=e.target.files[0];e.target.value="";if(file)update(file,null);}}/>
      <p role="status">{message}</p>{error && <p role="alert">{error}</p>}</section>
    <section className="panel"><h2>Uploaded documents</h2>{!library?<p>Loading…</p>:!library.documents.length?<p className="muted">No indexed documents.</p>:library.documents.map(d=><article className="border-t py-3" key={d.document_id}>
      <div className="flex items-center justify-between gap-2"><strong>{d.filename}</strong><button className="text-red-800 underline" disabled={busy} onClick={()=>{if(window.confirm("Remove "+d.filename+" from future searches?"))update(null,d);}}>Remove</button></div>
      <p>{d.status} · {d.chunk_count} chunks · {d.size_bytes} bytes</p><small className="break-all">{d.document_id}</small></article>)}</section></main>;
}
