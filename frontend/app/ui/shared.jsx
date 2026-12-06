export function Panel({title,children}){
  return <section className="panel">{title&&<div className="panel-head"><h2>{title}</h2></div>}{children}</section>;
}
export function Metrics({rows}){
  return <div className="metrics">{rows.map(([label,value,note])=><div key={label} className="metric"><span>{label}</span><strong>{value??"Unknown"}</strong><small>{note}</small></div>)}</div>;
}
export function Facts({rows}){
  return <dl>{rows.map(([label,value])=><div key={label} className="kv"><dt>{label}</dt><dd className="mono">{value??"Unknown"}</dd></div>)}</dl>;
}
export function Bars({rows}){
  const max=Math.max(1,...rows.map(([,v])=>v));
  return <div className="bars">{rows.map(([label,value],i)=><div className="bar-row" key={label}><span>{label}</span><div className="track"><i style={{width:100*value/max+"%","--series":"var(--"+["accent","olive","clay","lichen"][i%4]+")"}}/></div><span className="num">{value}</span></div>)}</div>;
}
export const modeNames={adaptive:"NeuroRoute",always_small:"Always-small",always_strong:"Always-strong",baseline:"Fixed grounded"};
export const duration=ms=>ms==null?"Unknown":ms<1000?Math.round(ms)+" ms":(ms/1000).toFixed(2)+" s";
