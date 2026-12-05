import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const browser = await chromium.launch({
  executablePath: process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", error=>errors.push(error.message));
  page.on("console", msg=>{if(msg.type()==="error") errors.push(msg.text());});
  await page.goto((process.env.UI_URL || "http://127.0.0.1:3000") + "/benchmark");
  const report = await (await page.request.get(new URL("/api/evaluation/latest",page.url()).href)).json();
  await page.getByText(report.target_met == null ? "Incomplete cost comparison" : report.target_met?"Demo target met":"Demo target missed").waitFor();
  const rows = page.getByRole("table").last().locator("tbody tr");
  await rows.first().waitFor();
  assert.equal(await rows.count(), 30);
  const raw = await Promise.all(report.pairs.filter(p=>p.mode==="adaptive").map(async p=>{
    const body=await (await page.request.get(new URL("/api/evaluation/latest/runs/"+p.request_id,page.url()).href)).json();
    return {p,body};
  }));
  for (const choose of [r=>r.body.plan.route==="direct" && r.body.status==="answered",
                        r=>r.body.citations.length>0]) {
    const row=raw.find(choose);
    assert.ok(row, "Expected an archived demonstration trace");
    await rows.filter({hasText:row.p.question}).getByRole("button").first().click();
    await page.getByRole("dialog").getByText("Execution graph",{exact:true}).waitFor();
    await page.getByRole("button",{name:"Close"}).click();
  }
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.goto(new URL("/benchmark?version=meridian-v1",page.url()).href);
  await page.getByText(/paired handbook questions · meridian-v1/).waitFor();
  await rows.filter({hasText:"Which items must I show at badge pickup?"}).getByRole("button").first().click();
  await page.getByRole("dialog").getByText("Escalations · 1", {exact:true}).waitFor();
  await page.getByRole("button",{name:"Close"}).click();
  assert.deepEqual(errors, []);
  console.log("30 paired rows, target, direct/cited/escalated trace replay and mobile width verified");
} finally {await browser.close();}
