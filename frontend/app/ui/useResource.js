"use client";
import {useEffect,useState} from "react";

export default function useResource(url){
  const [state,setState]=useState({});
  useEffect(()=>{
    const controller=new AbortController();
    setState({});
    if(url)fetch(url,{cache:"no-store",signal:controller.signal}).then(async response=>{
      if(!response.ok)throw Error("Request failed (HTTP "+response.status+").");
      return response.json();
    }).then(data=>{if(!controller.signal.aborted)setState({data});}).catch(e=>{if(!controller.signal.aborted)setState({error:e.message});});
    return ()=>controller.abort();
  },[url]);
  return state;
}
