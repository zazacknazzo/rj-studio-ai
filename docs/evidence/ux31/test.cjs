const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({
    executablePath:
      process.env.CHROMIUM ||
      process.env.HOME +
        "/Library/Caches/ms-playwright/chromium_headless_shell-1259/chrome-headless-shell-mac-arm64/chrome-headless-shell",
  });
  try {
    for (let width of [1366, 390, 320]) {
      let p = await b.newPage({
        viewport: { width, height: width === 1366 ? 800 : 780 },
      });
      p.setDefaultTimeout(10000);
      p.on("pageerror", (e) => console.error(e));
      p.on("dialog", (d) => d.accept());
      let click = (s) => p.locator(s).first().click(),
        snap = async (name) => {
          await p.screenshot({ path: width + "-" + name + ".png" });
          console.log(
            width,
            name,
            await p.evaluate(() => document.body.scrollWidth),
          );
        };
      await p.goto(process.argv[2]);
      if (width < 850) {
        await snap("lista");
        await click('.row:has-text("Marina")');
      }
      await snap("conversas");
      await click("header button:last-child");
      if (width < 850) await click("#close");
      await click("footer .primary");
      await p.fill("article textarea", "Podemos verificar!");
      if (width < 850) await click("#back");
      await click("nav button:nth-of-type(2)");
      await snap("pendencias");
      await click(".row");
      assert.equal(
        await p.locator("article header b").innerText(),
        "Camila Rocha",
      );
      await click("#back");
      await click('.row:has-text("Marina")');
      assert.equal(
        await p.inputValue("article textarea"),
        "Podemos verificar!",
      );
      await p.press("article textarea", "Enter");
      await click("footer button");
      await click("#ok");
      assert.equal(await p.evaluate(() => count()), 7);
      await click("footer button");
      await click("#ok");
      assert.equal(await p.evaluate(() => current.owner), "Lívia");
      await p.reload();
      if (width < 850) await click('.row:has-text("Marina")');
      await click("footer .primary");
      await p.fill("article textarea", "Teste");
      let sim = async (i) => {
        await click(width < 850 ? "footer .mobile" : "nav button:last-child");
        await p.locator("dialog button").nth(i).click();
      };
      await sim(4);
      assert(await p.isDisabled("article textarea"));
      await p.evaluate(() => send());
      assert.equal(await p.evaluate(() => current.messages.length), 6);
      await click("footer .warning button");
      for (let i of [1, 2]) {
        await sim(i);
        assert(await p.isDisabled("article textarea"));
        await click(".warning button");
      }
      await sim(6);
      await p.evaluate(() => (document.querySelector("#feed").scrollTop = 500));
      await sim(5);
      assert.equal(
        await p.evaluate(() => document.querySelector("#feed").scrollTop),
        500,
      );
      await sim(3);
      assert.equal(await p.evaluate(() => current.owner), "Paula");
      await click(".warning button");
      assert.equal(await p.locator("article textarea").count(), 0);
      await sim(7);
      await p.waitForSelector("article");
      if (width < 850) await click("#back");
      await p.fill("#search", "zzz");
      assert.match(await p.innerText("#rows"), /Nenhum/);
      await p.keyboard.press("Tab");
      assert(
        await p.evaluate(() => document.activeElement.tagName === "SELECT"),
      );
      await p.fill("#search", "escova");
      await click('.row:has-text("Marina")');
      await p.reload();
      if (width < 850) await click('.row:has-text("Marina")');
      await click("footer .primary");
      await snap("sugestao");
      assert.match(
        await p.getAttribute("article textarea", "placeholder"),
        /sábado/,
      );
      await click("#edit");
      assert.match(await p.inputValue("article textarea"), /sábado/);
      await p.fill("article textarea", "Própria");
      await sim(5);
      assert.equal(await p.locator("#edit").count(), 0);
      assert.equal(await p.inputValue("article textarea"), "Própria");
      if (width < 850) await click("#back");
      assert.match(await p.locator(".row").first().innerText(), /Marina/);
      await p.reload();
      if (width < 850) await click('.row:has-text("Marina")');
      await click("footer .primary");
      await click("#dismiss");
      await p.fill("article textarea", "Resposta minha");
      assert.equal(await p.inputValue("article textarea"), "Resposta minha");
      assert.equal(await p.locator("#edit").count(), 0);
      for (const i of [1, 3, 8, 9, 11, 12, 13, 10, 0]) {
        await p.reload();
        if (width < 850) await click('.row:has-text("Marina")');
        await click("footer .primary");
        if (i) await sim(i);
        else await click("#send");
        await p.evaluate(() => assist(0, 1, "send"));
        assert.equal(
          await p.evaluate(() => current.messages.length),
          [8, 10, 0].includes(i) ? 6 : 5,
        );
        assert.equal(await p.evaluate(() => current.pending), true);
        assert.equal(await p.locator("#edit").count(), 0);
      }
      await p.close();
    }
  } finally {
    await b.close();
  }
})();
