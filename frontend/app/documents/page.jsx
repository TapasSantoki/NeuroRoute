import {readdir,readFile} from "node:fs/promises";
import path from "node:path";
import Library from "./Library";
export default async function Documents(){
 const dir=path.resolve(process.cwd(),"../data/handbook");
 const files=(await readdir(dir)).filter(f=>f.endsWith(".md")).sort();
 const docs=await Promise.all(files.map(async name=>({name,sections:(await readFile(path.join(dir,name),"utf8")).split(/^## /m).slice(1).map(block=>{
   const [title,...lines]=block.trim().split(/\r?\n/);return {title,text:lines.join(" ").trim()};
 })})));
 return <Library handbook={docs}/>;
}
