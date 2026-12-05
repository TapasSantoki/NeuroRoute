// Against the running UI and API. EDGE_PATH can point to another Chromium executable.
import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const browser = await chromium.launch({
  executablePath: process.env.EDGE_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
try {
  const page = await browser.newPage();
  await page.goto(process.env.UI_URL || "http://127.0.0.1:3000");
  for (const [route, question] of [
    ["direct", "What does ID stand for?"],
    ["lookup", "What time does event registration close?"],
  ]) {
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
    console.log(route, response.status(), body.trace.at(-1).model, body.citations.map(c => c.section_id));
  }
} finally {
  await browser.close();
}
