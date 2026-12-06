export default function SourceOptions({source,setSource}) {
  return <div className="my-4 flex flex-wrap gap-4 text-sm">
    <label>Knowledge corpus <select className="rounded border p-1" value={source.corpus}
      onChange={e=>setSource({...source,corpus:e.target.value})}><option value="handbook">Event handbook</option><option value="uploads">Uploaded documents</option></select></label>
    <label>Retrieval <select className="rounded border p-1" value={source.retrieval}
      onChange={e=>setSource({...source,retrieval:e.target.value})}><option value="hybrid">Hybrid · FAISS + BM25</option><option value="dense">Dense only · FAISS</option></select></label>
  </div>;
}
