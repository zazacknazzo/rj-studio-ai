// Disposable product_server acceptance fixture, before product.cjs.
const { chromium, webkit } = require("playwright");
const assert = require("node:assert/strict");
const root = "http://127.0.0.1:59654";
const password = require("node:fs")
  .readFileSync(".local/acceptance/testonly", "utf8")
  .trim();
async function run(engine, width) {
  const b = await engine.launch({
    executablePath:
      engine === chromium ? process.env.CHROMIUM : process.env.WEBKIT,
  });
  try {
    const p = await b.newPage({ viewport: { width, height: 830 } });
    p.setDefaultTimeout(6000);
    let change = "",
      first,
      reads = [],
      writes = [];
    await p.route("**/*", async (r) => {
      const req = r.request(),
        u = new URL(req.url());
      if (u.origin !== root) return r.abort();
      if (u.pathname === "/api/inbox") {
        const q = req.postDataJSON();
        if (q.conversation) {
          reads.push(q.conversation);
          if (change === "failed") return r.fulfill({ status: 503, json: {} });
          if (change === "late") {
            const response = await r.fetch(),
              data = await response.json();
            data.chat.pending = false;
            return r.fulfill({ response, json: data });
          }
        }
        if (!q.conversation && q.view === "queue") {
          const response = await r.fetch(),
            data = await response.json();
          if (data.items) {
            const [a, c] = data.items;
            if (!change) first = a.id;
            else if (change === "reorder")
              data.items = [{ ...c, name: a.name }, a];
            else if (change === "removed") data.items = [c];
            else if (change === "empty") data.items = [];
            else if (change === "episode") a.navigation = "changed";
            else if (change === "company") data.company = "Outra";
            else if (change === "page") {
              data.items = [c];
              data.next = c.id;
            }
          }
          return r.fulfill({ response, json: data });
        }
      } else if (req.method() !== "GET" && u.pathname !== "/api/login") {
        writes.push(u.pathname);
        return r.abort();
      }
      return r.continue();
    });
    await p.goto(root);
    await p.fill("#email", "operator@aurora.test");
    await p.fill("#password", password);
    await p.click("#auth .primary");
    for (const scenario of [
      "removed",
      "reorder",
      "empty",
      "episode",
      "company",
      "page",
      "missing",
      "expired",
      "session",
      "failed",
      "late",
      "ok",
    ]) {
      change = "";
      reads = [];
      await p.waitForSelector(".first-task");
      change = scenario;
      if (["expired", "session"].includes(change))
        await p.evaluate((mode) => {
          const set = Storage.prototype.setItem;
          Storage.prototype.setItem = function (k, v) {
            if (k === "livia.open") {
              const data = JSON.parse(v);
              if (mode === "expired") data.until = 1;
              else data.session = "other";
              v = JSON.stringify(data);
            }
            set.call(this, k, v);
          };
        }, change);
      if (change === "missing") await p.goto(root + "/inbox.html#mais-antiga");
      else await p.click(".first-task");
      await p.waitForURL("**/inbox.html#pendencias");
      const positive = ["ok", "reorder"].includes(change);
      if (positive) await p.waitForSelector("#feed .bubble");
      else
        await p.waitForFunction(
          () =>
            document.querySelector("#notice")?.textContent ||
            document.querySelector("#feed .bubble"),
        );
      console.log(
        engine.name(),
        width,
        scenario,
        reads.length,
        reads[0] === first,
      );
      if (!positive) assert.equal(await p.locator("#feed .bubble").count(), 0);
      assert.deepEqual(
        reads,
        positive || ["failed", "late"].includes(change) ? [first] : [],
      );
      assert.deepEqual(writes, []);
      await p.goto(root);
    }
    await p.waitForSelector(".first-task");
    const newTab = p.waitForEvent("popup");
    await p.evaluate(
      () => window.open("/inbox.html#mais-antiga", "_blank") && true,
    );
    const tab = await newTab;
    await tab.waitForURL("**/inbox.html#pendencias");
    await tab.waitForSelector("#notice:not(:empty)", {
      state: "attached",
      timeout: 5000,
    });
    assert.equal(await tab.locator("#feed .bubble").count(), 0);
    await tab.close();
    const recent = p.locator('a[href="/inbox.html#abrir"]').first();
    const id = await recent.getAttribute("data-open");
    reads = [];
    await recent.click();
    await p.waitForSelector("#feed .bubble");
    assert.deepEqual(reads, [id]);
    assert.deepEqual(writes, []);
    console.log(engine.name(), width, "new tab + recent OK");
  } finally {
    await b.close();
  }
}
(async () => {
  await run(chromium, 1366);
  await run(webkit, 390);
})();
