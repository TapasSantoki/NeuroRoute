"use client";
import {usePreferences} from "../ui/Shell";
import {Panel,Facts} from "../ui/shared";
import useResource from "../ui/useResource";
import Icon from "../ui/Icon";
import SourceOptions from "../SourceOptions";
export default function Settings(){
 const {theme,appearance,source,defaults}=usePreferences(),{data,error}=useResource("/api/system");
 return <div className="two"><div className="stack"><Panel title="Appearance"><fieldset><legend className="sr">Appearance</legend>{[["light","Light","Soft Ivory & Muted Forest","sun"],["dark","Dark","Dark Forest & Sage","moon"],["system","System","Follow your device appearance","system"]].map(([key,title,hint,icon])=><label className="radio-choice" key={key}><Icon name={icon}/><span className="grow"><b>{title}</b><br/><small>{hint}</small></span><input type="radio" name="appearance" value={key} checked={theme===key} onChange={()=>appearance(key)}/></label>)}</fieldset></Panel><Panel title="Query defaults"><SourceOptions source={source} setSource={defaults}/><small>Applied to new playground and comparison sessions in this browser.</small></Panel></div>
 <Panel title="Application configuration">{data?<Facts rows={[["Policy",data.settings.policy_version],["Classifier",data.classifier_loaded?"Loaded":"Unavailable"],["Handbook vector index",data.index_loaded?"Loaded":"Unavailable"],["Small model",data.models.small],["Strong model",data.models.strong],["Call cap",data.settings.max_calls],["Timeout",data.settings.seconds+" s"],["Estimated cost cap","$"+data.settings.max_usd],["Retrieval version",data.settings.retrieval_version]]}/>:<p>{error||"Reading configuration…"}</p>}</Panel></div>;
}
