const { chromium } = require("playwright");
const assert = require("node:assert/strict");
// Run against checks/livia/inbox_server.py. Intercept every operator command.
const port = process.env.LAB_PORT || "59633";
assert(["59633", "59644"].includes(port));
const origin = "http://127.0.0.1:" + port;
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM });
  try {
    for (const width of [1366, 390, 320]) {
      const p = await b.newPage({ viewport: { width, height: 800 } });
      let action = "take",
        posts = [],
        errors = [],
        replies = [];
      p.on("pageerror", (e) => errors.push(e.message));
      p.setDefaultTimeout(16000);
      await p.route("**/*", (r) => {
        const url = new URL(r.request().url());
        if (url.origin !== origin || url.pathname.startsWith("/api/real/"))
          return r.abort();
        return r.continue();
      });
      await p.route("**/inbox.css", (r) =>
        r.fulfill({ path: "preview/pilot/inbox.css", contentType: "text/css" }),
      );
      await p.route("**/inbox.js", (r) =>
        r.fulfill({
          path: "preview/pilot/inbox.js",
          contentType: "application/javascript",
        }),
      );
      await p.route("**/api/inbox", async (r) => {
        const res = await r.fetch({
          postData: { ...r.request().postDataJSON(), cursor: null },
        });
        const data = await res.json();
        delete data.lab;
        delete data.scope;
        delete data.suggestion;
        delete data.example_assigned;
        const x = { take: "a", resolve: "b", return: "c" }[action].repeat(64);
        data.cursor = x;
        if (data.chat) {
          data.can_reply = action !== "take";
          data.reply_mode = data.can_reply ? "ready" : "take";
          data.active = true;
          data.action = action;
          data.live_control = true;
          data.control = { last: data.latest, revision: posts.length };
        }
        await r.fulfill({ response: res, json: data });
      });
      await p.route("**/api/real/inbox/action", async (r) => {
        let f = r.request().postDataJSON();
        assert(f.confirmed && f.action === action && f.cursor.length === 64);
        posts.push(action);
        action = { take: "resolve", resolve: "return", return: "take" }[action];
        await r.fulfill({ json: { applied: true, operation: f.operation } });
      });
      await p.route("**/api/real/inbox/reply", async (r) => {
        const f = r.request().postDataJSON();
        assert(
          f.confirmed &&
            action === "resolve" &&
            f.cursor.length === 64 &&
            f.text.includes("teste"),
        );
        assert.deepEqual(Object.keys(f).sort(), [
          "confirmed",
          "conversation",
          "cursor",
          "operation",
          "text",
        ]);
        replies.push(f.operation);
        return r.fulfill({ json: { applied: true, operation: f.operation } });
      });
      await p.goto(origin);
      if (width < 850) await p.locator(".row").first().click();
      for (const label of ["Assumir", "Resolver", "Devolver"]) {
        let target = p.locator('#act:enabled:has-text("' + label + '")');
        if (label === "Resolver") {
          await p.waitForSelector("#send:visible");
          await p.fill("#draft", "teste <img src=x onerror=alert(1)> 🌼");
          await p.press("#draft", "Shift+Enter");
          assert(!(await p.isVisible("dialog")));
          await p.press("#draft", "Enter");
          await p.waitForSelector(".reply-preview");
          assert((await p.locator("dialog img").count()) === 0);
          assert((await p.innerText("dialog")).includes("teste <img"));
          assert.equal(replies.length, 0);
          assert(
            await p.evaluate(
              () =>
                document.querySelector("dialog").scrollWidth <=
                document.querySelector("dialog").clientWidth,
            ),
          );
          await p.keyboard.press("Escape");
          assert((await p.inputValue("#draft")).includes("teste"));
          await p.click("#send");
          await p.click("dialog .primary");
          await p.waitForFunction(
            () => document.querySelector("#draft").value === "",
          );
          assert.equal(replies.length, 1);
        }
        await target.click();
        await p.click("dialog button:first-child");
        await target.click();
        await p.click("dialog .primary");
      }
      await p.waitForSelector('#act:enabled:has-text("Assumir")');
      assert(await p.isHidden("#send"));
      assert.deepEqual(posts, ["take", "resolve", "return"]);
      assert.deepEqual(errors, []);
      if (width < 850) await p.click("#back");
      assert(await p.isVisible("#home"));
      console.log(
        width,
        "OK, three guarded actions, cancel, refresh, one synthetic reply, escape, preview, no external traffic",
      );
      await p.unrouteAll({ behavior: "wait" });
      await p.close();
    }
  } finally {
    await b.close();
  }
})();
