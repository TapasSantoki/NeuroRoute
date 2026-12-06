"use client";
import Link from "next/link";
import {usePathname} from "next/navigation";
import {createContext,useContext,useEffect,useRef,useState} from "react";
import Icon from "./Icon";

const groups=[
 ["Workspace",[["/","Overview","overview"],["/playground","Inference Playground","playground"],["/compare","Compare","compare"],["/documents","Documents","documents"]]],
 ["Observability",[["/analytics","Analytics","analytics"],["/benchmark","Benchmarks","benchmarks"],["/history","Execution History","history"]]],
 ["System",[["/architecture","System Architecture","architecture"],["/settings","Settings","settings"]]]
];
const descriptions={
 "/":"Explore how NeuroRoute answers a question, then inspect the work behind it.",
 "/playground":"Ask a question and follow its planner, evidence and stopping decision.",
 "/compare":"Compare the work each execution mode performs on the same question.",
 "/documents":"Manage the documents available to the retrieval engine.",
 "/analytics":"Explore the most recent executions recorded in SQLite.",
 "/benchmark":"Compare paired results from the frozen evaluation set.",
 "/history":"Filter recorded requests and inspect the original execution trace.",
 "/architecture":"Follow a request through the classifier, planner and execution engine.",
 "/settings":"Manage appearance and query defaults, and inspect the active service configuration."
};
const Preferences=createContext(null);
export const usePreferences=()=>useContext(Preferences);
const defaultSource={corpus:"handbook",retrieval:"hybrid"};
function read(key){try{return localStorage.getItem("neuroroute."+key)}catch{return null}}
function save(key,value){try{localStorage.setItem("neuroroute."+key,value)}catch{}}
function validTheme(value){return ["light","dark","system"].includes(value)?value:"light"}
export default function Shell({children}){
 const path=usePathname(), name=groups.flatMap(g=>g[1]).find(r=>r[0]===path)?.[1]||"NeuroRoute";
 const [theme,setTheme]=useState("light"),[dark,setDark]=useState(false),[ready,setReady]=useState(false);
 const [source,setSource]=useState(defaultSource),[rail,setRail]=useState(false),[open,setOpen]=useState(false);
 const menu=useRef(null),sidebar=useRef(null);
 useEffect(()=>{
   function load(){setTheme(validTheme(read("theme")));setSource({corpus:read("corpus")==="uploads"?"uploads":"handbook",retrieval:read("retrieval")==="dense"?"dense":"hybrid"});setRail(read("rail")==="true");}
   load();setReady(true);window.addEventListener("storage",load);return ()=>window.removeEventListener("storage",load);
 },[]);
 useEffect(()=>{
   if(!ready)return;
   const mq=matchMedia("(prefers-color-scheme: dark)");
   function apply(){const active=theme==="dark"||(theme==="system"&&mq.matches);setDark(active);document.documentElement.dataset.theme=active?"dark":"light";}
   apply();mq.addEventListener("change",apply);return ()=>mq.removeEventListener("change",apply);
 },[theme,ready]);
 useEffect(()=>{setOpen(false);document.title=name+" · NeuroRoute"},[path,name]);
 useEffect(()=>{
   if(!open)return;
   sidebar.current.querySelector("[aria-current]")?.focus();
   const media=matchMedia("(max-width:900px)");
   const resize=()=>{if(!media.matches)setOpen(false)};
   function key(e){
     if(e.key==="Escape"){setOpen(false);menu.current?.focus();}
     if(e.key==="Tab"){
       const items=sidebar.current.querySelectorAll("a,button"),first=items[0],last=items[items.length-1];
       if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}
       if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}
     }
   }
   media.addEventListener("change",resize);window.addEventListener("keydown",key);
   return ()=>{media.removeEventListener("change",resize);window.removeEventListener("keydown",key)};
 },[open]);
 function appearance(value){setTheme(value);save("theme",value)}
 function defaults(value){setSource(value);save("corpus",value.corpus);save("retrieval",value.retrieval)}
 function close(){setOpen(false);requestAnimationFrame(()=>menu.current?.focus())}
 return <Preferences.Provider value={{theme,appearance,source,defaults}}><a className="skip" href="#content">Skip to content</a>
 <div id="shell" className={[rail?"rail":"",open?"menu-open":""].join(" ")}>
 <aside id="navigation" ref={sidebar}><Link className="brand" onClick={()=>setOpen(false)} href="/" aria-label="NeuroRoute overview"><span className="mark"><Icon name="logo"/></span><span className="brand-name">NeuroRoute</span></Link>
 <nav aria-label="Main navigation">{groups.map(([group,items])=><div key={group}><p className="nav-label">{group}</p>{items.map(([url,label,glyph])=><Link key={url} onClick={()=>setOpen(false)} href={url} className="nav-link" title={label} aria-label={label} aria-current={path===url?"page":undefined}><Icon name={glyph}/><span>{label}</span></Link>)}</div>)}</nav><div className="side-foot"><div><Icon name="system"/>Meridian Build Weekend</div></div><button onClick={close} className="outline mobile-nav">Close menu</button></aside>
 {open&&<button className="dismiss" tabIndex={-1} aria-label="Dismiss navigation" onClick={close}/>}
 <div id="workspace" inert={open||undefined}><header className="top"><button className="icon-button mobile-nav" ref={menu} onClick={()=>setOpen(true)} aria-label="Open navigation" aria-controls="navigation" aria-expanded={open}><Icon name="menu"/></button><button className="icon-button desktop-nav" aria-label={rail?"Expand navigation":"Collapse navigation"} onClick={()=>{setRail(!rail);save("rail",String(!rail))}}><Icon name="rail"/></button>
 <div className="crumb"><span>Workspace</span><i>/</i><b>{name}</b></div><span className="grow"/><button className="icon-button" onClick={()=>appearance(dark?"light":"dark")} aria-label={"Switch to "+(dark?"light":"dark")+" theme"}><Icon name={dark?"sun":"moon"}/></button></header>
 <main id="content" tabIndex={-1}><header className="page-head"><div><h1>{name}</h1><p className="lede">{descriptions[path]}</p></div>{path==="/"&&<Link className="btn" href="/playground">Open playground →</Link>}</header>{children}</main></div></div></Preferences.Provider>;
}
