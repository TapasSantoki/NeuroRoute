"use client";
import {useState} from "react";
import {usePreferences} from "./ui/Shell";
export function useQuerySource(){
  const {source:defaults}=usePreferences();
  const [override,setOverride]=useState(null);
  return [override??defaults,setOverride];
}
export default function SourceOptions({source,setSource}){
 return <div className="fields my-3"><label className="field">Knowledge corpus<select value={source.corpus} onChange={e=>setSource({...source,corpus:e.target.value})}><option value="handbook">Event handbook</option><option value="uploads">Uploaded documents</option></select></label>
 <label className="field">Retrieval<select value={source.retrieval} onChange={e=>setSource({...source,retrieval:e.target.value})}><option value="hybrid">Hybrid · FAISS + BM25</option><option value="dense">Dense only · FAISS</option></select></label></div>;
}
