import assert from "node:assert/strict";
import {openSync,writeSync,closeSync} from "node:fs";
import {DatabaseSync} from "node:sqlite";
import {chromium} from "playwright-core";

const [ui, dbPath, logPath, entryOnly] = process.argv.slice(2);
if (entryOnly) assert.ok(["api","browser"].includes(entryOnly));
const log = openSync(logPath,"wx");
const browser = await chromium.launch({executablePath: process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"});
const db = new DatabaseSync(dbPath,{readOnly:true});
const questions = ["Which city serves as the capital of Australia?",
  "What is the registration deadline for the Orion Hackathon?",
  "What is the registration deadline for the Meridian Hackathon?", "What is 12% of 250?"];
try {
  const page = await browser.newPage();
  await page.goto(ui+"/playground");
  await page.getByLabel("Knowledge corpus").selectOption("handbook");
  await page.getByRole("combobox",{name:/^Retrieval/}).selectOption("hybrid");
  for (const entry of entryOnly ? [entryOnly] : ["api","browser"]) {
    for (const question of questions) {
      let response;
      if(entry==="api"){
        response=await page.request.post(ui+"/api/query?run=true",{data:{question,corpus:"handbook",retrieval:"hybrid",mode:"adaptive"},timeout:45000});
      } else {
        await page.getByLabel("Ask a question").fill(question);
        const pending=page.waitForResponse(r=>r.url().endsWith("/api/query?run=true"),{timeout:45000});
        await page.getByRole("button",{name:"Submit question"}).click();
        response=await pending;
      }
      const body=await response.json();
      writeSync(log, JSON.stringify({entry,question,http:response.status(),result:body})+"\n");
      assert.equal(body.settings.policy_version,"scoped-evidence-v6");
      assert.equal(body.settings.corpus,"handbook");
      assert.equal(body.settings.retrieval,"hybrid");
      const saved=JSON.parse(db.prepare("SELECT result FROM requests WHERE id=?").get(body.request_id).result);
      assert.deepEqual(body,saved);
      if(entry==="browser"){
        await page.getByText(body.answer || body.error || body.stop_reason.replaceAll("_"," "),{exact:true}).first().waitFor();
      }
      console.log(entry, question, response.status(),body.plan.route,body.stop_reason,body.answer,body.error);
      if([401,403,429].includes(response.status()) || /HTTP (401|403|429)/.test(body.error || "")) throw Error("Provider denied further probes");
    }
  }
} finally {db.close();closeSync(log);await browser.close();}
