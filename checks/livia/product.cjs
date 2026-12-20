// One fresh 'acceptance' fixture. This test never launches or controls a gateway.
const { chromium, webkit } = require("playwright");
const assert = require("node:assert/strict");
const { readFileSync, mkdirSync } = require("node:fs");
const root = "http://127.0.0.1:59654";
const password = readFileSync(".local/acceptance/testonly", "utf8").trim();
const dir = process.argv[2] || ".local/product-checks";
mkdirSync(dir, { recursive: true, mode: 0o700 });
async function run(browser, width, engine, exercise) {
  const page = await browser.newPage({
    viewport: {
      width,
      height: width === 320 ? 690 : width === 820 ? 1024 : 844,
    },
    hasTouch: width < 1000,
    locale: "pt-BR",
  });
  page.setDefaultTimeout(20000);
  const errors = [],
    calls = [];
  page.on("pageerror", (e) => errors.push(e.message));
  let fail = "",
    expired = false;
  await page.route("**/*", (r) => {
    const req = r.request(),
      u = new URL(req.url());
    if (u.origin !== root || u.pathname.startsWith("/api/real/")) {
      errors.push("Unexpected destination");
      return r.abort();
    }
    if (expired && u.pathname === "/api/state")
      return r.fulfill({ status: 401, json: {} });
    if (req.method() === "POST" && u.pathname === "/api/config") {
      calls.push(req.postDataJSON().action);
      if (fail)
        return r.fulfill({
          status: Number(fail),
          json: { detail: "internal_diagnostic" },
        });
    }
    return r.continue();
  });
  const wait = (s) => page.locator(s).first().waitFor();
  const click = (s) => page.locator(s).first().click();
  const screenshot = async (name) => {
    await page.waitForTimeout(250);
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      width,
    );
    await page.screenshot({
      path: dir + "/" + engine + "-" + width + "-" + name + ".png",
    });
  };
  try {
    await page.goto(root);
    await page.fill("#email", "operator@aurora.test");
    await page.fill("#password", password);
    await click("#auth .primary");
    await wait(".first-task");
    const previous = await page.innerText(".first-task strong");
    if (exercise) {
      const start = Date.now();
      await click(".first-task");
      await wait("#feed .bubble");
      assert.equal(await page.innerText("#name"), previous);
      const action = (label) => wait('#act:enabled:has-text("' + label + '")');
      await action("Assumir");
      await click("#act");
      await action("Resolver");
      const count = Number(await page.innerText("#count"));
      await page.fill("#draft", "Posso ajudar. O que você procura?");
      await page.press("#draft", "Enter");
      await wait(".reply-preview");
      assert((await page.innerText("dialog")).includes(previous));
      await page.keyboard.press("Escape");
      assert((await page.inputValue("#draft")).includes("ajudar"));
      await click("#send");
      await screenshot("revisao");
      await click("dialog .primary");
      await wait('#feed :text("Posso ajudar")');
      await action("Resolver");
      await click("#act");
      await action("Devolver");
      assert.equal(Number(await page.innerText("#count")), count - 1);
      assert.match(await page.innerText("#state"), /pausada/);
      await click("#act");
      await click("dialog .primary");
      await action("Assumir");
      assert.match(await page.innerText("#state"), /Com a Lívia/);
      console.log(
        "Fila, assumir, revisar, cancelar, simular, resolver e devolver",
        Date.now() - start,
      );
    }
    await page.goto(root + "/#personalidade");
    await wait("#tone");
    const start = Date.now();
    const chosen =
      (await page.inputValue("#tone")) === "direto" ? "acolhedor" : "direto";
    await page.selectOption("#tone", chosen);
    await page.goto(root + "/#conhecimento");
    await page.fill("#search", "preco consultoria");
    await click("[data-item='2']");
    const price = await page.inputValue("#statement");
    const change = price.includes("120")
      ? price.replace("120", "125")
      : price.replace("125", "120");
    await page.fill("#statement", change);
    await page.keyboard.press("Escape");
    await click("#undo-exit");
    assert.equal(await page.inputValue("#statement"), change);
    await click("#item .primary");
    await click("[data-action=publish]");
    assert((await page.innerText(".changes")).includes(change));
    assert((await page.innerText(".changes")).includes(price));
    assert((await page.innerText(".changes")).includes("Tom de voz"));
    await screenshot("publicacao");
    await click("[data-return='#tone']");
    await wait("#tone");
    await page.waitForFunction(() => document.activeElement?.id === "tone");
    assert.equal(await page.inputValue("#tone"), chosen);
    const elapsed = Date.now() - start;
    await click("[data-action=publish]");
    fail = "503";
    await click("#apply");
    await wait(".studio .error:not(:empty)");
    assert(!(await page.innerText("body")).includes("internal_diagnostic"));
    assert.equal(await page.inputValue("#tone"), chosen);
    fail = "";
    if (engine === "chromium") {
      await click("[data-action=publish]");
      await click("#apply");

      await page.waitForFunction(
        () => document.querySelector(".publish-bar")?.hidden,
      );
      assert.equal(calls.length, 2);
      await page.goto(root + "/#conhecimento");
      await wait("#records .fact");
      assert((await page.innerText("#records")).includes(change));
    } else {
      fail = "409";
      await click("[data-action=save]");
      await wait("#conflict:not([hidden])");
      await click("[data-action=compare]");
      await wait("#replace");
      await page.keyboard.press("Escape");
      assert.equal(await page.inputValue("#tone"), chosen);
    }
    expired = true;
    await wait("#auth");
    assert.match(await page.innerText("body"), /sessão terminou/i);
    assert.equal(await page.locator(".studio,.fact").count(), 0);
    assert.deepEqual(errors, []);
    console.log(
      engine,
      width,
      "OK revisão conjunta ms",
      elapsed,
      "pedidos",
      calls.join(","),
    );
  } catch (e) {
    await page.screenshot({ path: dir + "/failure.png" });
    throw e;
  } finally {
    await page.close();
  }
}
(async () => {
  assert.deepEqual(await (await fetch(root + "/health-ux33")).json(), {
    stage: "acceptance",
    fixture: "ux33",
  });
  for (const engine of ["chromium", "webkit"]) {
    const browser = await (engine === "chromium" ? chromium : webkit).launch({
      executablePath: process.env[engine.toUpperCase()],
    });
    try {
      for (const w of [1366, 820, 390, 320])
        await run(
          browser,
          w,
          engine,
          engine === "chromium" && w === 1366 && !process.env.STUDIO_ONLY,
        );
    } finally {
      await browser.close();
    }
  }
})();
