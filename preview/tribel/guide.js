import { setupLines } from "./setup-lines.js";
import { serviceLines } from "./service-sheet.js";
import { main, request, logout, refresh, explain, mark, uid } from "./ui.js";
export async function guide(company, live) {
  document.body.className = "guest onboarding";
  main.innerHTML = '<div id="guided"></div>';
  const root = main.firstChild.attachShadow({ mode: "open" });
  const $ = (selector) => root.querySelector(selector);
  root.innerHTML = '<link rel="stylesheet"><div id="app" hidden></div><dialog id="modal"></dialog>';
  const app = $("#app"),
    modal = $("#modal");
  const style = $("link");
  await new Promise((resolve, reject) => {
    style.onload = resolve;
    style.onerror = reject;
    style.href = new URL("./guide.css", import.meta.url).href;
  });
  if (!live()) return;
  app.hidden = false;
  let sheet,
    editing = false,
    draft,
    busy = false,
    last = [],
    proof,
    s = { v: Array(6).fill(false), log: [], pending: {} };
  const alive = () => live() && app.isConnected;
  const paths = {
    up: "M12 20V4M5 11l7-7 7 7",
    next: "M4 12h16m-7-7 7 7-7 7",
    plus: "M12 5v14M5 12h14",
    mic: "M9 5a3 3 0 016 0v6a3 3 0 01-6 0z M5 10v1a7 7 0 0014 0v-1M12 18v4",
    x: "M6 6l12 12M6 18L18 6",
    down: "M6 9l6 6 6-6",
    check: "M5 12l5 5 9-10",
    back: "M20 12H4m7-7-7 7 7 7",
    pencil: "M4 16L16 4a2.8 2.8 0 014 4L8 20l-5 1zM14 6l4 4",
    refresh: "M3 11a9 9 0 111 6M3 4v7h7",
    cloud: "M7 18H6a5 5 0 01-1-10 7 7 0 0113 1 5 5 0 010 10h-1M9 15l2 2 4-5",
    doc: "M6 2h8l5 5v15H5V2zM14 2v6h5M8 12h8M8 16h5",
    mail: "M2 5h20v14H2zM2 6l10 7 10-7",
    spark: "M10 3q0 9 8 10-8 1-8 9-1-8-8-9 8-1 8-10M19 2v6M16 5h6",
    photo: "M3 4h18v16H3zM3 16l6-6 5 5 3-3 4 4M16 8h.1",
    more: "M5 12h.2M12 12h.2M19 12h.2",
  };
  const icon = (n) =>
      `<svg aria-hidden="true" class="ic" viewBox="0 0 24 24"><path d="${paths[n]}"/></svg>`,
    esc = (v) =>
      String(v ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;"),
    br = (n) => String(n).padStart(2, "0"),
    btn = (a, t, c = "suggest") =>
      `<button type="button" class="${c}" data-act="${a}">${t}</button>`,
    tool = (a, i, t) =>
      `<button class="tool" type="button" aria-label="${t}" title="${t}" data-act="${a}">${icon(i)}</button>`,
    logo = `<div class="logo">${mark}Lívia</div>`;
  const orb = `<div class="orb" aria-hidden="true"><svg viewBox="-60 -60 120 120"><defs><linearGradient id="leaf" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#96d49c"/><stop offset=".55" stop-color="#0c7855"/><stop offset="1" stop-color="#d5e982"/></linearGradient></defs>${Array.from({ length: 42 }, (_, i) => `<ellipse rx="49" ry="33" cx="3" cy="1" stroke="url(#leaf)" stroke-width=".8" opacity=".59" fill="none" transform="rotate(${i * 8.57})"/>`).join("")}</svg>${mark}</div>`;
  function pop(title, html) {
    modal.innerHTML = `<div class="row between"><h2 id="title">${title}</h2>${tool("close", "x", "Fechar")}</div>${html}`;
    modal.setAttribute("aria-labelledby", "title");
    if (!modal.open) modal.showModal();
    modal.scrollTop = 0;
  }
  const names = ["Sobre o salão", "Equipe", "Horários", "Serviços", "Atendimento", "Simulação"];
  const current = () => s.v.findIndex((v) => !v);
  function dot(i) {
    const ok = s.v[i];
    return `<span class="dot" aria-hidden="true">${ok ? icon("check") : s.pending[i] ? "!" : ""}</span>`;
  }
  function states(i) {
    return s.v[i]
      ? "done " + (!last[i] ? "fresh" : "")
      : s.pending[i]
        ? "partial"
        : i === current()
          ? "current"
          : "";
  }
  function steps() {
    return `<div class="steps">${names.map((n, i) => `<button type="button" class="step ${states(i)}" data-act="edit:${i}" aria-label="${n}, ${s.v[i] ? "concluído" : s.pending[i] ? "revisar" : i === current() ? "em andamento" : "pendente"}">${dot(i)}${n}${icon(s.v[i] ? "pencil" : "next")}</button>`).join("")}</div>`;
  }
  const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  function welcome() {
    const ribbons = `<svg class="ribbons" aria-hidden="true" viewBox="0 0 1440 600" preserveAspectRatio="none">${Array.from({ length: 31 }, (_, k) => `<path d="M-10 ${260 + k * 8} C300 ${640 - k * 14} 405 ${90 + k * 13} 720 340 S1190 ${460 - k * 12} 1450 ${150 + k * 10}"/>`).join("")}</svg>`;
    app.innerHTML = `<div class="welcomeFlow">${ribbons}<header class="ghead">${logo}${btn("skip", "Pular " + icon("next"), "quiet")}</header>
<section class="stage"><div class="breath">${orb}</div><div class="lines" aria-live="polite"></div><div class="go"></div></section></div>`;
    const lines = $(".lines"),
      go = $(".go"),
      stage = $(".stage");
    const scenes = [
      ["Oi, eu sou a <em>Lívia.</em>", "Vou ajudar você a atender suas clientes."],
      [
        "Você me conta <em>do seu jeito.</em>",
        '<span class="quote">“Abro de terça a sábado, das 9h às 18h.”</span>',
      ],
      [
        "Eu organizo <em>a agenda.</em>",
        `<span class="proof"><i>${icon("check")}</i> Terça a sábado <b>9h – 18h</b></span>`,
      ],
      ["Vamos <em>começar?</em>", "Pode falar do seu jeito. Eu vou anotando aqui."],
    ];
    function show(n) {
      if (!lines.isConnected || stage.closest(".leaving")) return;
      stage.dataset.scene = n;
      const previous = lines.firstElementChild;
      if (previous) {
        previous.setAttribute("aria-hidden", "true");
        previous.classList.add("exit");
        setTimeout(() => previous.remove(), 540);
      }
      lines.insertAdjacentHTML(
        "beforeend",
        `<div class="caption"><h1>${scenes[n][0]}</h1><div class="sub">${scenes[n][1]}</div></div>`,
      );
      if (n === 3) {
        go.innerHTML = btn("begin", "Conversar com a Lívia " + icon("next"), "primary");
        $(".welcomeFlow [data-act=skip]").hidden = true;
        return;
      }
      const dwell = [2600, 3050, 2600][n];
      setTimeout(() => show(n + 1), dwell);
    }
    if (reduced())
      scenes[3] = [
        "Oi, eu sou a <em>Lívia.</em>",
        "Me conte sua rotina e eu preparo a agenda do salão.",
      ];
    show(reduced() ? 3 : 0);
  }
  function logView() {
    pop(
      "Nossa conversa",
      '<div class="archive">' +
        s.log
          .map((r) => `<div><b>${r.me ? "Você" : "Lívia"}</b><p>${esc(r.text)}</p></div>`)
          .join("") +
        "</div>",
    );
  }
  let finishWriting = () => {};
  function writeReply(first) {
    const root = $(".ask");
    if (!root || reduced() || document.hidden) return;
    const parts = [...root.querySelectorAll(".said,#prompt,.detail,.greet")];
    const original = [],
      timeline = [];
    const segmenter =
      typeof Intl.Segmenter === "function"
        ? new Intl.Segmenter("pt-BR", { granularity: "grapheme" })
        : null;
    let elapsed = 0;
    for (const part of parts) {
      const walker = document.createTreeWalker(part, NodeFilter.SHOW_TEXT);
      const nodes = [];
      while (walker.nextNode()) nodes.push(walker.currentNode);
      for (const node of nodes) {
        const run = document.createElement("span");
        run.className = "run";
        const letters = segmenter
          ? [...segmenter.segment(node.data)].map((x) => x.segment)
          : Array.from(node.data);
        for (const glyph of letters) {
          if (/\s/u.test(glyph)) {
            run.append(glyph);
            elapsed += 8;
            continue;
          }
          const c = document.createElement("span");
          c.textContent = glyph;
          run.append(c);
          timeline.push([elapsed, c]);
          elapsed += first && part.id === "prompt" ? 24 : 12;
          if (/[!?.,]/.test(glyph)) elapsed += glyph === "," ? 28 : 55;
        }
        original.push([run, node]);
        node.replaceWith(run);
      }
      elapsed += 75;
    }
    if (!timeline.length) return;
    const scale = Math.min(1, 2650 / elapsed);
    let cursor = 0,
      raf,
      done = false;
    root.classList.add("writing");
    const start = performance.now() + (first ? 530 : 0);
    const options = root.querySelector(".answers");
    options.inert = true;
    const cleanup = () => {
      if (done) return;
      done = true;
      cancelAnimationFrame(raf);
      for (const [run, node] of original) run.replaceWith(node);
      root.classList.remove("writing");
      options.inert = false;
      document.removeEventListener("visibilitychange", cleanup);
      document.removeEventListener("keydown", cleanup, true);
      document.removeEventListener("pointerdown", cleanup, true);
      finishWriting = () => {};
    };
    finishWriting = cleanup;
    document.addEventListener("visibilitychange", cleanup);
    document.addEventListener("keydown", cleanup, true);
    document.addEventListener("pointerdown", cleanup, true);
    function next(now) {
      if (!root.isConnected || reduced()) return cleanup();
      while (cursor < timeline.length && now - start >= timeline[cursor][0] * scale) {
        timeline[cursor++][1].className = "lit";
      }
      if (now - start >= elapsed * scale + 55) return cleanup();
      raf = requestAnimationFrame(next);
    }
    raf = requestAnimationFrame(next);
  }

  function begin() {
    const intro = $(".welcomeFlow");
    if (!intro || intro.inert) return;
    const r = $(".breath .orb").getBoundingClientRect();
    if (reduced()) return render();
    intro.inert = true;
    intro.classList.add("leaving");
    root.append(intro);
    render();
    const duration = 920,
      easing = "cubic-bezier(.4,0,.14,1)";
    const dest = $(".guide .signature"),
      to = dest.getBoundingClientRect();
    const dx = r.left + r.width / 2 - to.left - to.width / 2,
      dy = r.top + r.height / 2 - to.top - to.height / 2;
    const fade = intro.animate([{ opacity: 1 }, { opacity: 0 }], {
      duration: 590,
      easing: "ease-in-out",
      fill: "forwards",
    });
    fade.onfinish = () => intro.remove();
    dest.animate(
      [
        { opacity: 0, transform: `translate(${dx}px,${dy}px) scale(${r.width / to.width})` },
        { opacity: 1, offset: 0.62 },
        { opacity: 1, transform: "none" },
      ],
      { duration, easing },
    );
    for (const el of root.querySelectorAll(".board,.ask,.composer,.dock small,.speaker strong")) {
      el.animate(
        [
          { opacity: 0, transform: "translateY(9px)" },
          { opacity: 1, transform: "none" },
        ],
        {
          duration: 620,
          delay: el.matches(".board") ? 240 : 390,
          easing: "cubic-bezier(.16,.7,.2,1)",
          fill: "backwards",
        },
      );
    }
    writeReply(true);
  }
  function chat() {
    const i = current(),
      count = s.v.filter(Boolean).length,
      mobile = names.map((_, k) => `<span class="${states(k)}">${dot(k)}</span>`).join("");

    const starting = !s.log.length,
      actions = options(i);
    const history = s.log
      .slice(0, -1)
      .map(
        (r) =>
          `<div class="past ${r.me ? "you" : ""}">${r.me ? "" : mark}<p>${esc(r.text)}</p></div>`,
      )
      .join("");
    const ask = s.log.at(-1)?.text || "";
    app.innerHTML = `<div class="guide">
 <header class="ghead">${logo}<div class="row desktop saved">${icon("cloud")} Salvo ${btn("exit", "Sair", "quiet")}</div>${btn("progress", mobile + icon("down"), "dots mobile")}</header>
 <div class="layout"><aside class="board"><div class="board-title">Primeiros passos <span>${count}/6</span></div>${steps()}</aside>
 <section class="flow">
 <div class="scroll">${history ? `<div class="thread">${history}</div>` : ""}</div>
 <div class="dock">
 <div class="speaker"><span class="signature" aria-hidden="true">${mark}<svg class="ink" viewBox="0 0 60 54"><path pathLength="1" d="M5 41 C30 33 54 2.5 39 2.5 C25 2.5 13 40 25 48 C34 55 49 42 54 30"/></svg></span><strong>Lívia</strong>${history ? tool("logView", "more", "Ver conversa completa") : ""}</div>
 <div class="ask ${starting ? "first" : "respond"}" aria-live="polite">

 <div id="prompt">${starting ? "Me conta um pouco<br>do <em>seu salão?</em>" : esc(ask)}</div>
 ${starting ? '<p class="detail">Pode começar pelo nome ou me contar como é um dia por aí.</p>' : ""}
 <div class="answers">${actions}</div>
<form class="composer"><textarea id="say" aria-labelledby="prompt" aria-label="Mensagem para Lívia" rows="1" maxlength="1800" placeholder="Mensagem para a Lívia…"></textarea><div class="tools">${i === 5 ? "<span></span>" : btn("review", "Ver resumo", "quiet")}<div class="row"><button class="send" aria-label="Enviar mensagem" disabled>${icon("up")}</button></div></div></form><small>Homologação · IA da OpenAI · Use apenas dados fictícios</small></div></section></div></div>`;
    attachSheet();
    let delay = 0;
    for (const el of root.querySelectorAll(".board .fresh .dot")) {
      el.style.animationDelay = delay + "ms";
      el.firstElementChild.style.animationDelay = delay + "ms";
      delay += 145;
    }
    last = s.v.slice();
    $(".dots").setAttribute(
      "aria-label",
      "Primeiros passos, " + s.v.filter(Boolean).length + " de 6",
    );
    let box = $("#say");
    if (!busy && draft.action === "times") {
      const n = draft.facts.services.filter((o) => !o.minutes).length;
      if (n >= 2 && n <= 4)
        box.placeholder = ["", "", "Ex.: 45 e 30", "Ex.: 40, 90 e 30", "Ex.: 30, 45, 60 e 90"][n];
    }
    box.oninput = () => {
      box.style.height = "auto";
      box.style.height = Math.min(box.scrollHeight, 116) + "px";
      $(".send").disabled = !box.value.trim();
    };
    box.onkeydown = (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        if (box.value.trim()) box.form.requestSubmit();
      }
    };
    box.form.onsubmit = (e) => {
      e.preventDefault();
      let t = box.value.trim();
      if (t) talk(t);
    };
    let sc = $(".scroll");
    if (s.log.length) {
      sc.scrollTop = sc.scrollHeight;
      if (innerWidth > 850 && !busy) box.focus({ preventScroll: true });
    }
  }
  function options(i) {
    if (i === 4) return "";
    if (s.log.at(-1)?.text && ([1, 2, 3].includes(i) || editing))
      return '<div class="linesForm"></div>';
    if (i === 5) return btn("review", "Conferir e criar meu salão " + icon("next"), "primary");

    if (s.log.length) return "";
    return btn("example", "Usar um exemplo") + btn("help", "Por onde começo?");
  }
  function loadDraft(d) {
    draft = d;
    s.v = d.checks;
    s.log = d.history;
    s.pending = {};
    if (!s.v[0] && (d.facts.salon || d.facts.city)) s.pending[0] = true;
  }
  function render() {
    if (alive()) chat();
  }
  const rules = {
    confirm: "Agendar após confirmação da cliente",
    answer: "Conversar sem agendar",
    draft: "Preparar rascunhos para revisão",
  };
  function suggestTone() {
    const box = $("#say");
    box.placeholder = "Descreva do seu jeito…";
    const words = ["Prestativa", "Profissional", "Acolhedora", "Direta"];
    const hints = document.createElement("div");
    hints.className = "toneHints";
    hints.role = "group";
    hints.setAttribute("aria-label", "Ideias de tom para acrescentar à mensagem");
    for (const word of words) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.innerHTML = icon("plus") + word;
      chip.onclick = () => {
        const value = box.value.trimEnd();
        const join = !value
          ? ""
          : /(?:[,:;]|\b(?:e|ou|seja|bem|muito|mais|menos|tom|ser))$/i.test(value)
            ? " "
            : ", ";
        const next = value + join + (value ? word.toLowerCase() : word);
        if (next.length <= box.maxLength) {
          box.value = next;
          box.dispatchEvent(new Event("input"));
        }
        box.focus();
        box.setSelectionRange(box.value.length, box.value.length);
      };
      hints.append(chip);
    }
    const updateHints = () => {
      const tokens = box.value.toLowerCase().split(/[^a-zá-ú]+/);
      for (const chip of hints.children)
        chip.disabled = tokens.includes(chip.textContent.toLowerCase());
    };
    box.addEventListener("input", updateHints);
    box.after(hints);
    updateHints();
  }
  function review(index) {
    const { salon, city, team, hours: h, services, profile, proposed } = draft.facts;
    const a = profile || proposed;
    const clock = (m) => br(Math.floor(m / 60)) + ":" + br(m % 60);
    const span = (xs) => xs.map(clock).join(" – ");
    const days = [...(h?.days || [])]
      .sort((x, y) => x - y)
      .map((d) => "Seg Ter Qua Qui Sex Sáb Dom".split(" ")[d - 1]);
    const contiguous =
      days.length > 2 && Math.max(...h.days) - Math.min(...h.days) === days.length - 1;
    const dayText = contiguous ? days[0] + " a " + days.at(-1) : days.join(", ");
    const time = (m) =>
      !m ? "—" : m < 60 ? m + " min" : Math.floor(m / 60) + "h" + (m % 60 ? br(m % 60) : "");
    const price = (c) =>
      c == null
        ? "A definir"
        : (c / 100).toLocaleString("pt-BR", {
            style: "currency",
            currency: "BRL",
            minimumFractionDigits: c % 100 ? 2 : 0,
          });
    const detail = (title, sub) =>
      `<div><strong>${esc(title)}</strong><small>${esc(sub)}</small></div>`;
    const rows = [
      detail(salon || "Nome a definir", city || "Cidade a definir"),
      team?.map((p) => detail(p.name, p.job)).join(""),
      h &&
        detail(
          dayText + " · " + span([h.start, h.end]),
          (h.pause.length ? "Pausa " + span(h.pause) + " · " : "") + "Horário de Brasília",
        ),
      services?.length
        ? `<div class="catalog">${services.map((o) => `<div class="item">${detail(o.name, o.people.join(", ") || "Profissional a definir")}<span>${time(o.minutes)}</span><b>${price(o.cents)}</b></div>`).join("")}</div>`
        : "",
      a &&
        detail(a.assistant + (profile ? "" : " · Sugestão"), a.note || a.tone) +
          `<div class="permission">${profile ? rules[a.rule] : "Permissão a definir"}</div>`,
    ];
    const done = current() === 5;
    pop(
      "Ficha do salão",
      `<div class="review">${rows.map((v, k) => `<section><div class="key">${k === 0 ? "Salão" : names[k]}</div><div class="value">${v || "<small>A definir</small>"}</div>${tool("correct:" + k, "pencil", "Ajustar " + names[k])}</section>`).join("")}</div>
    <footer class="reviewFoot">${done ? "<small>A simulação não envia mensagens nem faz reservas.</small>" : ""}<div>${btn("close", "Voltar", "quiet")}${done ? btn("confirm", "Criar salão e simular", "primary") : ""}</div></footer>`,
    );
    if (index != null)
      modal.querySelectorAll("section")[index]?.scrollIntoView({ block: "nearest" });
  }
  function attachSheet() {
    $(".toneHints")?.remove();
    if ((editing || current()) === 4 && s.log.at(-1)?.text && (editing || !draft.facts.proposed))
      suggestTone();
    else $("#say").placeholder = "Mensagem para a Lívia…";
    const step = editing || current();
    const build = step === 3 ? serviceLines : setupLines;
    sheet = $(".linesForm")
      ? build($(".linesForm"), draft, esc, icon, () => saveLines(false), step)
      : null;
  }
  async function saveLines(quiet) {
    if (!sheet || busy) return false;
    finishWriting();
    busy = true;
    const text = $("#say").value;
    $(".guide").inert = true;
    try {
      const result = await sheet.save();
      if (!result || !alive()) return false;
      editing = false;
      loadDraft(result);
      chat();
      $("#say").value = text;
      $("#say").oninput();
      if (!quiet) writeReply(false);
      return true;
    } finally {
      busy = false;
      if (alive()) $(".guide").inert = false;
    }
  }
  async function talk(message) {
    if (busy || !alive()) return;
    if (sheet?.changed() && !(await saveLines(true))) return;
    editing = false;
    finishWriting();
    busy = true;
    const original = $("#say").value;
    const pending = { me: true, text: message };
    s.log = [...draft.history, pending, { text: "" }];
    chat();
    $(".dock").classList.add("busy");
    $(".speaker strong").textContent = "Pensando";
    $(".speaker strong").classList.add("thinking");
    $(".composer").inert = true;
    $(".board").inert = true;
    try {
      const result = await request("guide", { message, revision: draft.revision });
      if (!alive()) return;
      loadDraft(result);
      chat();
      writeReply(false);
      if (innerWidth > 850) $("#say").focus({ preventScroll: true });
    } catch (e) {
      if (!alive()) return;
      loadDraft(draft);
      chat();
      $("#say").value = original || message;
      $("#say").oninput();
      if (e.message === "402") {
        pop(
          "Limite de IA da homologação",
          `<p>${esc(explain(e))}</p>${btn("close", "Voltar à conversa", "primary")}`,
        );
        return;
      }
      pop(
        "Vamos tentar de novo?",
        `<p>${esc(explain(e))}</p>${btn("close", "Voltar", "quiet")}${btn("refresh", "Retomar conversa", "primary")}`,
      );
    } finally {
      busy = false;
    }
  }
  function panel(html) {
    app.innerHTML = `<header class="ghead">${logo}${btn("exit", "Sair", "quiet")}</header><section class="transcript">${html}</section>`;
  }
  async function confirm() {
    if (busy || current() !== 5) return;
    busy = true;
    modal.close();
    panel(
      "<h1>Preparando sua agenda…</h1><p>Vou organizar a equipe e os serviços que você conferiu.</p>",
    );
    try {
      await request("guide/confirm", { operation: uid(), revision: draft.revision });
      if (alive()) refresh();
    } catch (e) {
      if (alive()) panel(`<p>${esc(explain(e))}</p>${btn("refresh", "Retomar", "primary")}`);
    } finally {
      busy = false;
    }
  }
  async function rehearsal() {
    panel("<h1>Preparando a simulação…</h1>");
    await request("guide/apply", {});
    if (!alive()) return;
    const b = await request("business");
    if (!alive()) return;
    if (b.simulated) return finish();
    proof = await request("simulation", {
      revision: b.revision,
      scenario: "standard",
      operation: uid(),
    });
    if (!alive()) return;
    panel(`<div class="tiny">Primeiros passos · 6 de 6</div><h1>${esc(b.name)} em ação</h1>
 <p>Confira como ${esc(proof.assistant)} usaria a agenda. Este ensaio usa exemplos automáticos, sem mensagens externas ou reservas reais.</p>
 ${proof.steps.map((step) => `<div class="past you"><p>${esc(step.customer)}</p></div><div class="past">${mark}<p>${esc(step.body || "Encaminhar para a equipe")}</p></div>`).join("")}
 ${proof.canReview ? btn("approve", "Aprovar e abrir meu painel " + icon("next"), "primary") : ""}${btn("adjust", "Revisar configurações", "quiet")}`);
  }
  async function finish() {
    await request("guide/finish", {});
    if (alive()) {
      history.replaceState(null, "", "#inicio");
      refresh();
    }
  }
  async function approve() {
    if (busy || !proof?.canReview) return;
    busy = true;
    try {
      const { id, revision, fingerprint } = proof;
      await request("simulation/approve", {
        id,
        revision,
        fingerprint,
        operation: uid(),
        reviewed: true,
      });
      if (alive()) await finish();
    } catch (e) {
      if (alive()) panel(esc(explain(e)) + btn("refresh", "Retomar", "primary"));
    } finally {
      busy = false;
    }
  }
  root.addEventListener("click", async (event) => {
    const b = event.target.closest("[data-act]");
    if (!b) return;
    const [k, n] = b.dataset.act.split(":");
    if (busy && k !== "close") return;
    if (k === "exit") {
      if (sheet?.changed() && !(await saveLines(true))) return;
      return logout();
    }
    if (k === "close") return modal.close();
    if (k === "review" && sheet?.changed()) {
      if (!(await saveLines(true))) return;
      return review();
    }
    if (
      ["edit", "correct"].includes(k) &&
      ["1", "2", "3", "4"].includes(n) &&
      s.v.slice(0, +n).every(Boolean)
    ) {
      finishWriting();
      modal.close();
      if (!$(".linesForm") || (editing || current()) !== +n) {
        if (sheet?.changed() && !(await saveLines(true))) return;
        editing = +n;
        $("#prompt").textContent = [
          "",
          "Quem faz parte da equipe?",
          "Quais são os horários do salão?",
          "Quais serviços vocês oferecem?",
          "Como você prefere que eu atenda?",
        ][editing];
        $(".answers").innerHTML = options(editing);
        attachSheet();
      }
      $(editing === 4 ? "#say" : ".linesForm input")?.focus();
      return;
    }
    if (k === "correct") {
      modal.close();
      const box = $("#say");
      const starts = [
        "Sobre o salão, ",
        "Sobre a equipe, ",
        "Sobre os horários, ",
        "Sobre os serviços, ",
        "Sobre o atendimento, ",
      ];
      if (!box.value.trim()) box.value = starts[Number(n)];
      box.oninput();
      box.focus();
      box.setSelectionRange(box.value.length, box.value.length);
      return;
    }
    if (k === "edit") return review(Number(n));
    const actions = {
      begin,
      skip: begin,
      logView,
      review,
      approve,
      refresh,
      confirm,
      adjust: () => {
        location.hash = "assistente";
        refresh();
      },
      progress: () => pop("Primeiros passos", steps() + btn("exit", "Sair", "quiet")),
      help: () => talk("Por onde começo?"),
      example: () => talk("Oi! Tenho o Studio Aurora em Recife."),
    };
    if (Object.hasOwn(actions, k)) actions[k]();
  });
  if (company) {
    try {
      await rehearsal();
    } catch (e) {
      if (alive())
        panel(
          esc(explain(e)) +
            btn("refresh", "Tentar novamente", "primary") +
            btn("adjust", "Revisar configurações", "quiet"),
        );
    }
  } else {
    loadDraft(await request("guide"));
    if (!alive()) return;
    last = s.v.slice();
    if (s.log.length) chat();
    else welcome();
  }
  return () => {
    finishWriting();
    modal.close();
  };
}
