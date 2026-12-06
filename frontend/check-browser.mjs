// Against the running UI and API. EDGE_PATH can point to another Chromium executable.
import assert from "node:assert/strict";
import { chromium } from "playwright-core";
import { DatabaseSync } from "node:sqlite";
import { appendFileSync } from "node:fs";

const browser = await chromium.launch({
  executablePath: process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", msg => { if (msg.type() === "error") errors.push(msg.text()); });
  await page.goto((process.env.UI_URL || "http://127.0.0.1:3000")+"/playground");
  const examples = [
    ["direct", "What does ID stand for?"],
    ["lookup", "What time does event registration close?"],
  ];
  const day3 = process.argv.includes("--day3");
  if (day3) examples.push(["synthesis", "Can a late volunteer register on January 11 if the coordinator approved in writing?"]);
  for (const [route, question] of examples) {
    await page.getByLabel("Ask a question").fill(question);
    const pending = page.waitForResponse(r => r.url().includes("/api/query?run=true"), { timeout: 60000 });
    await page.getByRole("button", { name: "Submit question" }).click();
    const response = await pending;
    const body = await response.json();
    if (process.env.BROWSER_ATTEMPT_LOG) {
      appendFileSync(process.env.BROWSER_ATTEMPT_LOG, JSON.stringify({question,http:response.status(),response:body})+"\n");
    }
    assert.equal(response.status(), 200, body.error);
    assert.equal(body.plan.route, route);
    assert.equal(body.status, "answered");
    await page.getByText(body.answer, { exact: true }).waitFor();
    if (route === "lookup") {
      assert.match(body.answer, /10\s+(?:January|Jan)|(?:January|Jan)\s+10/i);
      await page.locator("summary").filter({ hasText: "REG-1" }).click();
      await page.getByRole("blockquote").filter({ hasText: "18:00 IST on 10 January" }).waitFor();
    }
    if (day3) {
      if (route === "synthesis") {
        assert.equal(body.answer_confidence, "high");
        assert.equal(body.verification.at(-1).supported, true);
      }
      const db = new DatabaseSync(process.env.QA_RUNS_DB || "artifacts/runs.sqlite3", { readOnly: true });
      try {
        const rows = db.prepare("SELECT cost_usd,input_tokens,output_tokens,elapsed_ms FROM steps WHERE request_id=? ORDER BY sequence").all(body.request_id);
        assert.equal(rows.length, body.trace.length);
        assert.ok(rows.every(row => row.cost_usd !== null));
        const sum = rows.reduce((total, row) => total + row.cost_usd, 0);
        assert.equal(sum.toFixed(8), body.totals.cost_usd.toFixed(8));
        for (const field of ["input_tokens","output_tokens"]) {
          assert.equal(rows.reduce((n,r)=>n+(r[field] ?? 0),0),body.totals[field]);
        }
        assert.ok(rows.reduce((n,r)=>n+r.elapsed_ms,0)<=body.totals.elapsed_ms);
        const saved = db.prepare("SELECT elapsed_ms FROM requests WHERE id=?").get(body.request_id);
        assert.equal(saved.elapsed_ms,body.totals.elapsed_ms);
        const latency = saved.elapsed_ms < 1000 ? Math.round(saved.elapsed_ms)+" ms" : (saved.elapsed_ms/1000).toFixed(2)+" s";
        await page.locator("section").filter({has:page.getByRole("heading",{name:"Response",exact:true})}).getByText(latency,{exact:true}).waitFor();
        await page.getByText(body.totals.input_tokens+" / "+body.totals.output_tokens,{exact:true}).first().waitFor();
        await page.getByText("$" + sum.toFixed(8), { exact: true }).first().waitFor();
        await page.locator(".recent-list button").filter({hasText: question}).first().click();
        await page.getByText(body.answer, {exact: true}).waitFor();
      } finally { db.close(); }
    }
    console.log(route, response.status(), body.trace.at(-1).model, body.answer_confidence,
                body.citations.map(c => c.section_id), body.totals);
  }
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.getByLabel("Ask a question").fill("   ");
  assert.ok(await page.getByRole("button",{name:"Submit question"}).isDisabled());
  await page.locator(".recent-list button").first().click();
  await page.getByRole("heading",{name:"Execution graph"}).waitFor();
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
