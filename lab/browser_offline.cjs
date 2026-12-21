// Requires Node, Playwright/Chromium and the Python dev environment.
// PYTHON=.venv/bin/python node lab/browser_offline.cjs
// For an installed Chrome: LAB_BROWSER=chrome. No persistent browser profile.
"use strict";
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { resolve, join, delimiter } = require("node:path");
const { chromium } = require("playwright");
const port = 58768;
const origin = "http://127.0.0.1:" + port;
const python = process.env.PYTHON?.includes("/")
  ? resolve(process.env.PYTHON)
  : process.env.PYTHON || "python3";
const runServer = String.raw`
import sys
from pathlib import Path

def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("outbound network forbidden during this test")

sys.addaudithook(offline)
import uvicorn
import server
from test_experiment import Double, setup

root = Path(sys.argv[1]).resolve()
assert root.is_dir() and root.name.startswith("livia51-browser-")
server.ROOT = root
assert server.resources() == root
server.HOST = "127.0.0.1:" + sys.argv[2]
server.PRICE_CHECKED_AT, server.PRICE_VALID_UNTIL = 0, 10**15
double = Double()
setup(root)
original_send = server.send

def send(*a, **kw):
    assert server.resources() == root and a[4] == "synthetic"
    return original_send(*a, client_factory=double.client, **kw)

server.send = send
app = server.app

@app.get("/__offline")
def offline_check():
    return dict(
        instance=root.name,
        models=[call["model"] for call in double.calls],
        leaked=any(token in str(double.calls) for token in ("ANOTACAO", "MOTIVO_PRIVADO")),
    )

uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[2]), log_level="warning", access_log=False)
`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const offline = async () => {
  const r = await fetch(origin + "/__offline");
  assert.equal(r.status, 200);
  return r.json();
};

async function verify(browser, width, height) {
  const scratch = mkdtempSync(join(tmpdir(), "livia51-browser-"));
  const child = spawn(python, ["-B", "-u", "-c", runServer, scratch, String(port)], {
    cwd: __dirname,
    env: {
      PATH: process.env.PATH,
      PYTHONPATH: [__dirname, process.env.LAB_SRC || resolve(__dirname, "../src")].join(delimiter),
      PYTHONNOUSERSITE: "1",
      PYTHONUTF8: "1",
    },
    stdio: ["ignore", "inherit", "inherit"],
  });
  const exited = once(child, "exit");
  let context;
  try {
    for (let i = 0; i < 160; i++) {
      if (child.exitCode !== null) throw Error("Sandbox exited before startup");
      try {
        const probe = await offline();
        if (probe.instance === require("node:path").basename(scratch)) break;
      } catch {}
      if (i === 159) throw Error("Offline sandbox failed to start");
      await sleep(100);
    }
    const errors = [];
    context = await browser.newContext({ viewport: { width, height }, serviceWorkers: "block" });
    await context.route("**/*", (route) => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      errors.push("outbound " + route.request().resourceType());
      return route.abort();
    });
    const p = await context.newPage();
    p.setDefaultTimeout(6500);
    p.on("pageerror", (error) => errors.push(error.message));
    p.on("response", (r) => {
      if (!r.ok()) errors.push("HTTP " + r.status());
    });
    const loc = (s) => p.locator(s);
    const button = (name) => p.getByRole("button", { name, exact: true });
    const click = (s) => () => loc(s).click();
    const btn = (name) => () => button(name).first().click();
    const api = async (op, action) => {
      const response = p.waitForResponse(
        (r) => r.url() === origin + "/api" && r.request().postDataJSON().op === op,
      );
      const [r] = await Promise.all([response, action()]);
      const data = await r.json();
      assert.equal(r.status(), 200, JSON.stringify(data));
      await p.waitForFunction(() => !document.querySelector("main").inert);
      return data;
    };
    const reload = () => api("state", () => p.reload());
    const select = (id, value) => api(id, () => p.selectOption("#" + id, value));
    const send = async (body) => {
      await p.fill("#draft", body);
      return api("send", click("#send"));
    };
    const view = async (id) => {
      await click("#" + id + "Nav")();
    };
    const one = await api("new", () => p.goto(origin + "/#nova"));
    assert.equal(one.turns.length, 0);
    assert.equal(await loc("html").getAttribute("data-lab"), "livia-5.1");
    assert.equal(await p.inputValue("#version"), "V5.1");
    assert.deepEqual(await loc("#version option").allTextContents(), ["V5.1", "V5", "V4.2"]);
    assert.equal(await p.inputValue("#model"), "gpt-6-luna");
    assert(await loc("#draft").evaluate((n) => n === document.activeElement));
    const first = await send("Oi\nqueria mudar meu corte");
    assert.equal(first.turns.length, 1);
    assert.equal(first.turns[0].version, "V5.1");
    assert.equal(first.turns[0].calls, 1);
    assert.equal(first.turns[0].answer, "Como você quer que fique?");
    await api("feedback", btn("Boa"));
    await btn("Melhorar")();
    await loc("#fields textarea").first().fill("ANOTACAO de teste");
    await loc("#fields textarea").last().fill("MOTIVO_PRIVADO");
    const note = await api("feedback", btn("Salvar correção"));
    assert.equal(note.turns[0].feedback.vote, -1);
    await view("reviews");
    await api("approve", btn("Aprovar como exemplo"));
    const restored = await reload();
    assert(restored.reviews[0].feedback.approved);
    assert.equal(restored.reviews[0].feedback.reason, "MOTIVO_PRIVADO");
    await view("reviews");
    await btn("Editar")();
    await loc("#fields textarea").first().fill("ANOTACAO editada");
    const edited = await api("feedback", btn("Salvar correção"));
    assert(!edited.reviews[0].feedback.approved);
    assert.equal(edited.reviews[0].feedback.edit, "ANOTACAO editada");
    await view("chat");
    const second = await send("Só as pontas");
    assert.equal(second.turns[1].trace.history, 2);
    assert.equal((await offline()).models.length, 2);
    await view("compare");
    await api("pairs", btn("Proprietário"));
    await p.fill("#sheet textarea", "E se eu mudar de ideia?");
    const pair = await api("pair", btn("Gerar par · 2 chamadas pagas"));
    assert.equal(pair.pairs[0].history.length, 2);
    assert.equal(pair.pairs[0].versions, null);
    assert(!/V[45]/.test(await loc(".cards").innerText()));
    assert.equal((await offline()).models.length, 4);
    assert.equal(await loc(".cards .pairBody").count(), 2);
    assert.equal(await loc(".cards input:checked").count(), 0);
    const vote = async (index, winner) => {
      const scales = await loc(".scale").all();
      assert.equal(scales.length, 12);
      for (const scale of scales) await scale.locator("label").nth(index).click();
      await loc(".choice label").nth(winner).click();
      const voted = await api("judge", btn("Votar e revelar versões"));
      const v = voted.pairs[0];
      assert.deepEqual(v.versions.slice().sort(), ["V5", "V5.1"]);
      assert.equal(v.winner, ["A", "empate", "B"][winner]);
      assert.deepEqual(v.scores.flat(), Array(12).fill(index + 1));
      return v;
    };
    const owner = await vote(3, 1);
    const partner = await api("pairs", btn("Fundadora"));
    assert.equal(partner.pairs[0].versions, null);
    assert.equal(partner.pairs[0].winner, null);
    await vote(4, 0);
    assert.equal((await offline()).models.length, 4);
    await reload();
    await view("compare");
    const persisted = await api("pairs", btn("Proprietário"));
    assert.deepEqual(persisted.pairs[0], owner);
    await api("pairs", () => view("results"));
    assert((await loc("#sheet").innerText()).includes("4,00/5"));
    assert.deepEqual(await loc("#sheet .cards h3").allTextContents(), ["V5.1", "V5"]);
    await view("chat");
    await select("version", "V5");
    assert.equal((await reload()).chats[0].version, "V5");
    await select("version", "V4.2");
    assert.equal((await reload()).turns.length, 2);
    await p.selectOption("#model", "gpt-6.1-sol");
    await api("model", btn("Usar Sol"));
    assert.equal((await reload()).chats[0].model, "gpt-6.1-sol");
    const branch = await api("retry", () => button("Ramificar daqui").last().click());
    assert.notEqual(branch.cid, first.cid);
    assert.equal(branch.turns.length, 1);
    assert.equal(branch.turns[0].version, "Contexto");
    await p.waitForFunction(() => document.querySelector("#draft").value === "Só as pontas");
    const v4 = await api("send", click("#send"));
    assert.equal(v4.turns[1].version, "V4.2");
    assert.equal(v4.turns[1].metric.model, "gpt-6.1-sol");
    assert.equal(v4.turns[1].trace.history, 2);
    assert.equal(v4.turns[1].original.version, "V5.1");
    const deep = await api("retry", btn("Ramificar daqui"));
    assert.equal(deep.turns.length, 0);
    const reset = await api("new", click("#reset"));
    assert.notEqual(reset.cid, deep.cid);
    assert.equal(reset.turns.length, 0);
    assert.equal(await p.inputValue("#version"), "V4.2");
    await select("version", "V5.1");
    await select("model", "gpt-6-luna");
    await view("reviews");
    await btn("Excluir")();
    await api("erase", btn("Excluir avaliação"));
    const deleted = await reload();
    assert.equal(deleted.reviews.length, 0);
    assert.equal(deleted.cid, reset.cid);
    const stopped = await send("olá\nPARE!");
    assert(stopped.stopped);
    await reload();
    assert(await loc("#send").isDisabled());
    assert(await button("Ramificar daqui").isDisabled());
    if (width <= 920) await click("#mobile")();
    await click("#new")();
    const clean = await api("new", btn("Criar conversa"));
    assert.equal(clean.chats[0].version, "V5.1");
    assert.equal(clean.chats[0].model, "gpt-6-luna");
    assert.equal(clean.turns.length, 0);
    assert.equal(await loc("#send").isDisabled(), false);
    const checks = await offline();
    assert.deepEqual(checks.models, [...Array(4).fill("gpt-6-luna"), "gpt-6.1-sol"]);
    assert(!checks.leaked);
    assert.deepEqual(errors, []);
    const layout = await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
    assert(layout);
    console.log(
      JSON.stringify({
        width,
        height,
        calls: checks.models.length,
        networkErrors: errors.length,
        passed: true,
      }),
    );
  } finally {
    try {
      if (context) await context.close();
    } finally {
      if (child.exitCode === null) child.kill("SIGTERM");
      try {
        await exited;
      } finally {
        rmSync(scratch, { recursive: true, force: true });
      }
    }
  }
}
(async () => {
  const b = await chromium.launch({
    channel: process.env.LAB_BROWSER || undefined,
    headless: true,
  });
  try {
    await verify(b, 1280, 800);
    await verify(b, 375, 812);
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
