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
  const response = await page.request.get(new URL("/api/evaluation/latest",page.url()).href);
  const report = await response.json();
  const target = response.headers()["x-policy-version"] === "scoped-evidence-v6"
    ? `Fixed-grounded target ${report.target_met ? "met" : "missed"}`
    : report.target_met == null ? "Incomplete cost comparison" : report.target_met ? "Demo target met" : "Demo target missed";
  await page.getByText(target).waitFor();
  const rows = page.getByRole("table").last().locator("tbody tr");
  await rows.first().waitFor();
  assert.equal(await rows.count(), 30);
  const themeColors = [];
  for (const theme of ["light", "dark"]) {
    await page.evaluate(value=>localStorage.setItem("neuroroute.theme",value),theme);
    await page.reload();
    await page.getByText(target).waitFor();
    assert.equal(await page.locator("html").getAttribute("data-theme"),theme);
    themeColors.push(await page.locator(".panel").first().evaluate(element=>getComputedStyle(element).backgroundColor));
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    if (response.headers()["x-policy-version"] === "scoped-evidence-v6") {
      await page.getByText("Collection and usage notes · scoped-evidence-v6").waitFor();
      await page.getByText("Unanswerable",{exact:true}).waitFor();
      await page.getByRole("columnheader",{name:"always small"}).first().waitFor();
      await page.getByRole("columnheader",{name:"always strong"}).first().waitFor();
    }
  }
  assert.notEqual(themeColors[0],themeColors[1]);
  const firstPair = report.pairs.find(pair=>pair.mode==="adaptive");
  await rows.filter({hasText:firstPair.question}).getByRole("button").first().click();
  await page.getByRole("dialog").getByText("Execution graph",{exact:true}).waitFor();
  await page.getByRole("button",{name:"Close"}).click();
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.goto(new URL("/benchmark?version=meridian-v1",page.url()).href);
  await page.getByText(/meridian-v1/).first().waitFor();
  await rows.filter({hasText:"Which items must I show at badge pickup?"}).getByRole("button").first().click();
  await page.getByRole("dialog").getByText("Escalations · 1", {exact:true}).waitFor();
  await page.getByRole("button",{name:"Close"}).click();
  assert.deepEqual(errors, []);
  console.log("30 paired rows, target, light/dark themes, trace replay and mobile width verified");
} finally {await browser.close();}
