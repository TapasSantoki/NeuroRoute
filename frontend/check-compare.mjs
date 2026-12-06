import assert from "node:assert/strict";
import {chromium} from "playwright-core";

const browser = await chromium.launch({executablePath:process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", e=>errors.push(e.message));
  await page.goto((process.env.UI_URL || "http://127.0.0.1:3000") + "/compare");
  await page.getByLabel("Comparison question").fill("What is 12% of 250?");
  await page.getByLabel("Always-strong").check();
  await page.getByLabel("Fixed grounded").check();
  const response = page.waitForResponse(r=>r.url().endsWith("/api/compare"),{timeout:120000});
  await page.getByRole("button",{name:"Run comparison"}).click();
  const batch = await (await response).json();
  assert.deepEqual(batch.skipped_modes,[]);
  assert.equal(batch.runs.length,4);
  const measurements=page.getByRole("region",{name:"Single-query measurements"});
  const calls=measurements.getByRole("row").filter({has:page.getByRole("rowheader",{name:"Provider calls",exact:true})});
  await calls.waitFor();
  const measuredCalls=await calls.locator("td").allTextContents();
  assert.deepEqual(measuredCalls.map(text=>Number(text.split("Δ")[0])),batch.runs.map(run=>run.totals.provider_calls));
  for (const [i,run] of batch.runs.entries()) {
    const card = page.locator("article").nth(i);
    await card.getByText(run.status,{exact:true}).waitFor();
    assert.equal((await (await page.request.get(new URL("/api/history/"+run.request_id,page.url()).href)).json()).request_id,run.request_id);
    console.log(run.mode,run.request_id,run.status,run.answer,run.error,run.totals);
    if (run.mode!=="baseline") assert.match(run.answer || "", /30/);
    await card.locator("summary").first().click();
    await card.getByRole("heading",{name:"Execution graph"}).waitFor();
  }
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);
} finally {await browser.close();}
