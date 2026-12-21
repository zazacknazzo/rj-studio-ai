// Driven by the disposable test_pg_pilot.py fixture. Only its loopback server is allowed.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const root = "http://127.0.0.1:59679";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    const p = await browser.newPage({ viewport: { width: 390, height: 844 } });
    p.setDefaultTimeout(12000);
    const calls = [];
    p.on("pageerror", (e) => console.error(e.message));
    await p.route("**/*", (r) =>
      new URL(r.request().url()).origin === root ? r.continue() : r.abort(),
    );
    p.on("response", (r) => {
      if (r.url().includes("/api/real/"))
        calls.push([new URL(r.url()).pathname, r.status()]);
      if (r.status() >= 400)
        console.error(new URL(r.url()).pathname, r.status());
    });
    await p.goto(root);
    await p.fill("#email", "ana@aurora.test");
    await p.fill("#password", require("node:fs").readFileSync(0, "utf8"));
    await p.click("#auth .primary");
    const row = p.locator('a[data-open]:has-text("mechas")');
    const name = await row.locator("strong").innerText();
    await row.click();
    await p.waitForSelector("#feed .bubble");
    assert.equal(await p.innerText("#name"), name);
    await p.click('#act:enabled:has-text("Assumir")');
    await p.click("dialog .primary");
    await p.fill("#draft", "Vou consultar a equipe.");
    await p.click("#send");
    assert((await p.innerText("dialog")).includes(name));
    await p.keyboard.press("Escape");
    assert.equal(calls.length, 1);
    await p.click("#send");
    await p.click("dialog .primary");
    await p.waitForSelector('#feed :text("Vou consultar a equipe.")');
    assert.deepEqual(calls, [
      ["/api/real/inbox/action", 200],
      ["/api/real/inbox/reply", 200],
    ]);
    console.log("Mobile panel + gateway + Worker OK");
  } finally {
    await browser.close();
  }
})();
