// Run only against checks/livia/inbox_server.py. No WhatsApp, credentials or live accounts.
const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
const url = "http://127.0.0.1:59633/";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    for (const width of [1366, 390, 320]) {
      const p = await browser.newPage({
        viewport: { width, height: width === 1366 ? 800 : 780 },
      });
      p.setDefaultTimeout(18000);
      const errors = [];
      p.on("pageerror", (e) => errors.push(e.message));
      const click = (sel) => p.locator(sel).first().click(),
        visible = (sel) => p.waitForSelector(sel);
      const snap = async (name) => {
        assert.equal(await p.evaluate(() => document.body.scrollWidth), width);
        assert(
          await p.evaluate(() =>
            Array.from(
              document.querySelectorAll(
                "main,section,article,footer,header,nav,#rows,#feed",
              ),
            ).every((el) => el.scrollWidth <= el.clientWidth + 1),
          ),
        );
        if (name === "pendencias")
          assert(
            await p.evaluate(() => {
              const h = document.querySelector("h1"),
                note = document.querySelector("#source");
              return (
                h.scrollWidth <= h.clientWidth + 1 &&
                (h.getBoundingClientRect().bottom <=
                  note.getBoundingClientRect().top ||
                  h.getBoundingClientRect().right <=
                    note.getBoundingClientRect().left)
              );
            }),
          );
        await p.waitForSelector("#notice:empty", { state: "attached" });
        await p.screenshot({ path: width + "-" + name + ".png" });
        console.log(width, name);
      };
      const back = async () => {
        if (width < 850) await click("#back");
      };
      const open = async () => {
        await click('.row:has-text("0101")');
        await visible("#draft");
      };
      await p.goto(url);
      await visible(".row");
      assert.match(await p.innerText("#source"), /sintéticos/);
      if (width < 850) {
        await snap("lista");
        await open();
      }
      await visible(".hintbar");
      await snap("conversas");
      assert.equal(await p.inputValue("#draft"), "");
      const text = await p.getAttribute("#draft", "placeholder");
      assert.match(text, /sábado/);
      await p.press("#draft", "Enter");
      assert.equal(
        await p.locator('.bubble:has-text("Você · simulação")').count(),
        0,
      );
      assert(await p.isEnabled("#send"));
      await p.locator("#send").evaluate((el) => {
        el.click();
        el.click();
      });
      await visible('.bubble:has-text("Você · simulação")');
      assert.equal(
        await p.locator('.bubble:has-text("Você · simulação")').count(),
        1,
      );
      assert((await p.locator(".bubble").last().innerText()).includes(text));
      assert(await p.isHidden(".hintbar"));
      await p.reload();
      await visible(".row");
      if (width < 850) await open();
      await click("#edit");
      assert.equal(await p.inputValue("#draft"), text);
      await p.fill("#draft", text + " Posso ligar?");
      await click("#send");
      await visible('.bubble:has-text("Posso ligar?")');
      await p.reload();
      await visible(".row");
      if (width < 850) await open();
      await visible(".hintbar");
      await click("#dismiss");
      assert(await p.isHidden(".hintbar"));
      await p.fill("#draft", "Minha própria resposta");
      await p.press("#draft", "Enter");
      await visible('.bubble:has-text("Minha própria resposta")');
      await p.reload();
      await visible(".row");
      if (width < 850) await open();
      await visible(".hintbar");
      await click("#details");
      if (width < 850) {
        await snap("detalhes");
        await click("#close");
      }
      await p.fill("#draft", "Texto próprio " + width);
      assert(await p.isHidden(".hintbar"));
      await click("#lookup");
      await p.fill("#find", "Referência 15 ");
      await visible('.bubble:has-text("Referência 15 ")');
      assert.equal(await p.locator(".bubble").count(), 1);
      await click("#lookup");
      await visible("#feed .more");
      await p.evaluate(() => (document.querySelector("#feed").scrollTop = 0));
      await click("#feed .more");
      await p.waitForFunction(
        () => document.querySelectorAll(".bubble").length === 80,
      );
      assert(
        await p.evaluate(() => document.querySelector("#feed").scrollTop > 100),
      );
      await p.evaluate(() => (document.querySelector("#feed").scrollTop = 345));
      const at = () =>
        p.evaluate(() => {
          const el = document.querySelector("#feed");
          return [...el.querySelectorAll(".bubble")].find(
            (b) =>
              b.getBoundingClientRect().bottom > el.getBoundingClientRect().top,
          )?.dataset.id;
        });
      const id = await at();
      await back();
      await click('.row:has-text("0102")');
      await visible("#draft");
      assert.equal(await p.inputValue("#draft"), "");
      await back();
      await open();
      assert.equal(await at(), id);
      assert.equal(await p.inputValue("#draft"), "Texto próprio " + width);
      await back();
      await click("#rows .more");
      await p.waitForFunction(
        () => document.querySelectorAll(".row").length === 36,
      );
      await p.fill("#search", "Referência 15 ");
      await p.waitForFunction(
        () => document.querySelectorAll(".row").length === 1,
      );
      await click("#queue");
      await p.waitForFunction(
        () => document.querySelectorAll(".queue .row").length === 6,
      );
      assert.equal(await p.innerText("#count"), "6");
      await snap("pendencias");
      await p.selectOption("#filter", "technical");
      await p.waitForFunction(
        () => document.querySelectorAll(".row").length === 1,
      );
      await click(".row");
      await visible("#draft");
      assert(await p.isHidden(".hintbar"));
      await click("#back");
      assert.equal(await p.inputValue("#filter"), "technical");
      await click("#all");
      await visible("section:not(.queue) .row");
      assert.equal(await p.inputValue("#search"), "Referência 15 ");
      if (width < 850) await open();
      await visible("#draft");
      assert.equal(await p.inputValue("#draft"), "Texto próprio " + width);
      if (width === 1366) {
        await p.reload();
        await visible("#draft");
        assert.equal(await p.inputValue("#draft"), "Texto próprio " + width);
        await p.focus("#draft");
        await p.keyboard.press("ArrowLeft");
        const before = await p.evaluate(
          () => document.activeElement.selectionStart,
        );
        // Feed a synthetic delta into the rendered tab while the operator is editing.
        let delivered = false;
        await p.route("**/api/inbox", async (route) => {
          const form = route.request().postDataJSON();
          const res = await route.fetch({
              // Force a changed list too, as a real arrival invalidates both cursors.
              postData: { ...form, cursor: null },
            }),
            json = await res.json();
          if (!delivered && json.chat && json.delta) {
            delivered = true;
            json.cursor = "e".repeat(64);
            json.items.unshift({
              id: "m9999",
              at: new Date().toISOString(),
              author: "Cliente",
              text: "Chegada durante a digitação <img src=x onerror=alert(1)>",
            });
          }
          await route.fulfill({ response: res, json });
        });
        const response = await p.waitForResponse(
          (r) =>
            r.url().endsWith("/api/inbox") && !!r.request().postDataJSON().head,
        );
        const req = response.request().postDataJSON();
        assert(req.cursor && req.fingerprint);
        await visible('.bubble:has-text("Chegada durante")');
        assert.equal(await p.locator(".bubble img").count(), 0);
        assert.equal(await p.inputValue("#draft"), "Texto próprio " + width);
        await p.unroute("**/api/inbox");
        assert.equal(
          await p.evaluate(() => document.activeElement.id),
          "draft",
        );
        assert.equal(
          await p.evaluate(() => document.activeElement.selectionStart),
          before,
        );
        await p.context().setOffline(true);
        await visible("#alert");
        assert(await p.isDisabled("#send"));
        await snap("offline");
        await p.context().setOffline(false);
        await click("#alert button");
        await p.waitForSelector("#alert", { state: "hidden" });
        assert.equal(await p.inputValue("#draft"), "Texto próprio " + width);
        await p.fill("#draft", "");
        await visible(".hintbar");
        await p.evaluate(() => {
          const el = document.querySelector("#feed");
          el.scrollTop = el.scrollHeight;
        });
        await visible("#send:enabled");
        // Simulate a concurrent withdrawal between display and click.
        await p.route("**/api/inbox", async (route) => {
          const form = route.request().postDataJSON();
          const res = await route.fetch({
              postData: form.head ? { ...form, cursor: null } : form,
            }),
            json = await res.json();
          if (json.chat) json.suggestion = null;
          await route.fulfill({ response: res, json });
        });
        await click("#send");
        await visible('#notice:has-text("mudou")');
        assert.equal(
          await p.locator('.bubble:has-text("Você · simulação")').count(),
          0,
        );
        await p.waitForSelector(".hintbar", { state: "hidden" });
      }
      if (width < 850) {
        await p.setViewportSize({ width, height: 460 });
        await p.focus("#draft");
        await p.waitForTimeout(150);
        assert(
          await p.evaluate(
            () =>
              document.querySelector("#draft").getBoundingClientRect().bottom <=
              460,
          ),
        );
      }
      assert.deepEqual(errors, []);
      await p.unrouteAll({ behavior: "wait" });
      await p.close();
    }
    const reader = await browser.newPage();
    await reader.goto(url + "#reader");
    await reader.waitForSelector(".bubble");
    assert.match(await reader.innerText("#channel"), /Somente leitura/);
    assert(await reader.isHidden("#draft"));
    assert(await reader.isHidden("#send"));
    console.log(
      "Leitura, reconexão, cursor, foco, permissão e sugestão revalidada OK",
    );
  } finally {
    await browser.close();
  }
})();
