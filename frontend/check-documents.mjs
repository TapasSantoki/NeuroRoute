import assert from "node:assert/strict";
import {randomUUID} from "node:crypto";
import {chromium} from "playwright-core";

const url=process.env.UI_URL || "http://127.0.0.1:3000";
const browser=await chromium.launch({executablePath:process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"});
const page=await browser.newPage();
const filename="smoke-"+randomUUID()+".md";
let id;
try {
  await page.goto(url+"/documents");
  await page.locator('input[type="file"]:enabled').waitFor();
  const uploaded=page.waitForResponse(r=>r.request().method()==="POST" && r.url().includes("/api/documents?"));
  await page.getByLabel("Upload document").setInputFiles({name:filename,mimeType:"text/markdown",
    buffer:Buffer.from("# Registration\nAster Lantern event registration closes at 16:45 UTC on 22 March.\n\n# Catering\nGuests may collect tea at the orchard.")});
  const response=await uploaded;
  assert.equal(response.status(),201);
  const doc=await response.json(); id=doc.document_id;
  assert.equal(doc.chunk_count,2);
  await page.getByText(filename,{exact:true}).waitFor();
  await page.goto(url+"/playground");
  await page.getByLabel("Knowledge corpus").selectOption("uploads");
  await page.getByLabel("Ask a question").fill("When does Aster Lantern event registration close?");
  const pending=page.waitForResponse(r=>r.url().includes("/api/query?run=true"),{timeout:60000});
  await page.getByRole("button",{name:"Submit question"}).click();
  const body=await (await pending).json();
  console.log(JSON.stringify({id,request:body.request_id,status:body.status,answer:body.answer,error:body.error,
    citations:body.citations.map(c=>c.section_id),rankings:body.retrieval_diagnostics,totals:body.totals}));
  assert.match(body.answer || "",/16:45|4:45/);
  assert.ok(body.citations.some(c=>c.document_id===id));
  await page.getByRole("heading",{name:"Retrieval rankings"}).waitFor();
  await page.goto(url+"/documents");
  await page.locator("article").filter({hasText:filename}).getByRole("button",{name:"Remove"}).click();
  await page.getByRole("button",{name:"Confirm removal"}).click();
  await page.getByText("Removed "+filename,{exact:true}).waitFor();
  id=null;
} finally {
  if(id) await page.request.delete(url+"/api/documents/"+id);
  await browser.close();
}
