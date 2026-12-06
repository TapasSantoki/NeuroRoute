// Exercise the production application and real API without consuming provider quota.
import assert from "node:assert/strict";
import {mkdir} from "node:fs/promises";
import {join} from "node:path";
import {chromium} from "playwright-core";
const base=process.env.UI_URL||"http://127.0.0.1:3000";
const browser=await chromium.launch({executablePath:process.env.EDGE_PATH||"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"});
const pages=[["/","Overview"],["/playground","Inference Playground"],["/compare","Compare"],["/documents","Documents"],["/analytics","Analytics"],["/benchmark","Benchmarks"],["/history","Execution History"],["/architecture","System Architecture"],["/settings","Settings"]];
try{
 const page=await browser.newPage({viewport:{width:1440,height:940},colorScheme:"dark",reducedMotion:"reduce"});
 const errors=[];page.on("pageerror",e=>errors.push(e.message));page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
 const api=async path=>{const response=await page.request.get(base+"/api/"+path);assert(response.ok(),path);return response.json()};
 const config=await api("system"), archive=await api("evaluation/latest");
 async function visit(path){await page.goto(base+path);await page.waitForLoadState("networkidle")}
 await visit("/settings");assert.equal(await page.locator("html").getAttribute("data-theme"),"light");
 await page.getByRole("radio",{name:/System/}).check();await page.emulateMedia({colorScheme:"light"});await page.waitForFunction(()=>document.documentElement.dataset.theme==="light");
 await page.emulateMedia({colorScheme:"dark"});await page.waitForFunction(()=>document.documentElement.dataset.theme==="dark");
 await page.reload();assert(await page.getByRole("radio",{name:/System/}).isChecked());
 await page.getByRole("button",{name:"Switch to light theme"}).click();
 await page.getByLabel("Knowledge corpus").selectOption("uploads");await visit("/playground");assert.equal(await page.getByLabel("Knowledge corpus").inputValue(),"uploads");
 await visit("/settings");await page.getByLabel("Knowledge corpus").selectOption("handbook");
 await visit("/playground");await page.getByLabel("Ask a question").fill("What is 12% of 250?");
 const pending=page.waitForResponse(r=>r.url().endsWith("/api/query?run=true"));await page.getByRole("button",{name:"Submit question"}).click();
 const calc=await (await pending).json();assert.equal(calc.plan.route,"calculator");assert.equal(calc.answer,"30");assert.equal(calc.totals.provider_calls,0);await page.getByText("Result · 30").waitFor();
 assert.equal((await api("history/"+calc.request_id)).answer,calc.answer);
 for(const width of [1440,390]){
   await page.setViewportSize({width,height:width===1440?940:844});
   for(const theme of ["light","dark"]){
     await visit("/settings");await page.locator('input[name=appearance][value='+theme+']').check();
     for(const [path,title] of pages){
       await visit(path);await page.getByRole("heading",{name:title,exact:true,level:1}).waitFor();
       assert.equal(await page.locator("html").getAttribute("data-theme"),theme);
       if(path==="/")await page.getByText(archive.modes.adaptive.correct+" / "+archive.modes.adaptive.n,{exact:true}).waitFor();
       if(path==="/settings")await page.getByText(config.settings.policy_version,{exact:true}).waitFor();
       if(path==="/analytics"){
         await page.getByText(/SQLite · latest/).waitFor();
         await page.getByRole("heading",{name:"Latency across recent requests"}).waitFor();
       }
       if(path==="/benchmark")await page.getByText(new RegExp(archive.run)).first().waitFor();
       if(path==="/documents")await page.locator("input[type=file]:enabled").waitFor();
       if(path==="/history")await page.locator("tbody tr").first().waitFor();
       assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),path+" overflow at "+width);
       if(process.env.SCREENSHOT_DIR && ((path==="/"&&width===1440&&theme==="light")||(path==="/analytics"&&width===390&&theme==="dark"))){
         await mkdir(process.env.SCREENSHOT_DIR,{recursive:true});
         await page.screenshot({path:join(process.env.SCREENSHOT_DIR,path==="/"?"overview-desktop.png":"analytics-mobile-dark.png")});
       }
     }
   }
 }
 await page.getByRole("button",{name:"Open navigation"}).click();await page.getByRole("link",{name:"Execution History",exact:true}).click();
 await page.getByRole("heading",{name:"Execution History",level:1}).waitFor();
 await page.getByLabel("Search history").fill(calc.request_id);await page.getByRole("button",{name:"What is 12% of 250?",exact:true}).click();
 await page.getByText("Result · 30").waitFor();assert.equal(new URL(page.url()).searchParams.get("id"),calc.request_id);
 await page.evaluate(()=>document.fonts.ready);
 assert(await page.evaluate(()=>["Manrope","JetBrains Mono"].every(f=>[...document.fonts].some(x=>x.family.replaceAll('"',"")===f&&x.status==="loaded"))));
 assert.deepEqual(errors,[]);
 console.log("36 real application page/theme/viewport checks passed, including SQLite replay, calculator, theme and query defaults, local fonts, mobile navigation and no console errors.");
} finally {await browser.close()}
