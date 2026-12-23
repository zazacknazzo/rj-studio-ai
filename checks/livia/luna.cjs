// Disposable operator and intercepted transport from tests/test_pg_pilot.py.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const root = "http://127.0.0.1:59679";
(async () => {
  const { password, expected } = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
  try {
    const p = await browser.newPage();
    p.setDefaultTimeout(12000);
    await p.route("**/*", r => new URL(r.request().url()).origin === root ? r.continue() : r.abort());
    await p.goto(root);
    await p.fill("#email", "ana@aurora.test");
    await p.fill("#password", password);
    await p.click("#auth .primary");
    await p.locator("a[data-open]").first().click();
    await p.waitForSelector(".hintbar:not([hidden])");
    assert.equal(await p.getAttribute("#draft", "placeholder"), expected);
    await p.press("#draft", "Enter");
    assert.equal(await p.inputValue("#draft"), "");
    assert.equal(await p.locator("dialog[open]").count(), 0);
    const receipt = p.waitForResponse(r => r.url().endsWith("/inbox/reply"));
    await p.click("#send");
    const response = await receipt;
    assert.equal(response.status(), 200);
    const form = response.request().postDataJSON();
    assert.equal(form.text, expected);
    assert.match(form.suggestion_revision, /^[a-f0-9]{64}$/);
    assert.equal(await p.locator("dialog[open]").count(), 0);
    console.log("Sugestão idêntica enviada com a seta", JSON.stringify(expected));
  } finally {
    await browser.close();
  }
})();
