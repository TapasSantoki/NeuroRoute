// Against the running UI and API. EDGE_PATH can point to another Chromium executable.
import assert from "node:assert/strict";
import { chromium } from "playwright-core";
import { DatabaseSync } from "node:sqlite";

const browser = await chromium.launch({
  executablePath: process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
try {
  const page = await browser.newPage();
  await page.goto(process.env.UI_URL || "http://127.0.0.1:3000");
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
      const db = new DatabaseSync("artifacts/runs.sqlite3", { readOnly: true });
      try {
        const rows = db.prepare("SELECT cost_usd FROM steps WHERE request_id=? ORDER BY sequence").all(body.request_id);
        assert.equal(rows.length, body.trace.length);
        assert.ok(rows.every(row => row.cost_usd !== null));
        const sum = rows.reduce((total, row) => total + row.cost_usd, 0);
        assert.equal(sum.toFixed(8), body.totals.cost_usd.toFixed(8));
        await page.getByText("$" + sum.toFixed(8), { exact: true }).first().waitFor();
        await page.locator("aside button").filter({hasText: question}).first().click();
        await page.getByText(body.answer, {exact: true}).waitFor();
      } finally { db.close(); }
    }
    console.log(route, response.status(), body.trace.at(-1).model, body.answer_confidence,
                body.citations.map(c => c.section_id), body.totals);
  }
} finally {
  await browser.close();
}
