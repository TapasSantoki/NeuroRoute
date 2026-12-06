const routes=["direct","calculator","lookup","synthesis"];
export default function RouteMap({route,status}){
 const ys=[33,79,125,171];
 const output=status==="answered"?"Answer":"Outcome";
 return <figure className="map"><svg viewBox="0 0 442 212" role="img" aria-label={"Planner pathways. Selected: "+(route||"none")}>
 <text className="caption" x="24" y="194">POLICY</text><text className="caption" x="188" y="204">PATHWAY</text><text className="caption" x="354" y="194">OUTPUT</text>
 {routes.map((r,i)=><path key={r} className={route===r?"active-wire":"wire"} d={`M104 102 C140 102 139 ${ys[i]} 178 ${ys[i]} M283 ${ys[i]} C316 ${ys[i]} 314 102 351 102`}/>)}
 <rect x="16" y="86" width="90" height="32" rx="3"/><text x="61" y="106" textAnchor="middle">Planner</text><rect x="350" y="86" width="78" height="32" rx="3"/><text x="389" y="106" textAnchor="middle">{output}</text>
 {routes.map((r,i)=><g key={r} className={route===r?"active":""}><rect x="177" y={ys[i]-14} width="106" height="28" rx="3"/><text x="230" y={ys[i]+4} textAnchor="middle">{r[0].toUpperCase()+r.slice(1)}</text></g>)}</svg>
 <div className="map-compact"><span>Planner</span> → <b>{route||"Pathway"}</b> → <span>{output}</span></div></figure>;
}
