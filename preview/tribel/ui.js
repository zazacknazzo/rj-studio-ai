const paths = {
  sidebar: "M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM9 4v16",
  expand: "m8 9 4-4 4 4m-8 6 4 4 4-4",
  funnel: "M3 5h18l-7 8v6l-4 2v-8z",
  chat: "M5 17a9 9 0 1 1 4 3l-6 1 2-4ZM9 8q1 5 7 7",
  sun: "M8 12a4 4 0 1 0 8 0 4 4 0 0 0-8 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  copy: "M9 9h12v12H9ZM14 6V3H3v11h3",
  repeat: "M20 8a9 9 0 1 0 .4 7M20 3v5h-5M12 7v5l3 2",
  history: "M4 8a9 9 0 1 1-.4 7M4 3v5h5M12 7v5l-3 2",
  hand: "M8 12V5a1.5 1.5 0 0 1 3 0v5-7a1.5 1.5 0 0 1 3 0v7-5a1.5 1.5 0 0 1 3 0v6-3a1.5 1.5 0 0 1 3 0v6a8 8 0 0 1-14 5l-4-6a1.7 1.7 0 0 1 3-1l3 3z",
  clientes:
    "M14 20H3v-1a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5v1ZM9 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8ZM16 6h5m-5 4h5m-3 4h3",
  send: "M12 20V4M5 11l7-7 7 7",
  edit: "M4 16 16 4a2.8 2.8 0 0 1 4 4L8 20H4ZM14 6l4 4",
  photo: "M3 5h18v14H3ZM3 16l6-6 5 5 3-3 4 4M16 9h.01",
  tune: "M3 6h6m4 0h8M3 17h9m4 0h5M9 6a2 2 0 1 0 4 0 2 2 0 0 0-4 0M12 17a2 2 0 1 0 4 0 2 2 0 0 0-4 0",
  running: "M12 3a9 9 0 1 0 9 9M12 7v5l4 2M17 3h4v4",
  finished: "M2 12l5 5L18 6m-7 9 2 2 9-9",
  agenda:
    "M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM8 3v4m8-4v4M3 10h18M8 14h1m4 0h1M8 17h1",
  empresas: "M4 21V4h10v17M14 10h6v11H2M8 9h2m-2 4h2m-2 4h2",
  usuarios:
    "M4 21v-2a6 6 0 0 1 12 0v2M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M17 5a3 3 0 0 1 0 6M18 14q4 1 4 7",
  add: "M12 4v16M4 12h16",
  search: "M17 17l5 5M18 10a8 8 0 1 0-16 0 8 8 0 1 0 16 0",
  inicio: "M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z",
  conversas:
    "M4 17a8 8 0 0 1-1-4V10a7 7 0 0 1 7-7h4a7 7 0 0 1 7 7v3a7 7 0 0 1-7 7H9l-6 2Z M8 10h8M8 14h5",
  pendencias:
    "M9 5H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-4M9 3h6v4H9zM8 14l3 3 5-6",
  servicos: "M3 4h9l9 9-8 8-10-10ZM8 8a1 1 0 1 0 0.01 0",
  conhecimento: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14",
  personalidade: "M3 8h4m4 0h10M3 16h10m4 0h4M7 5h4v6H7zM13 13h4v6h-4z",
  conexoes:
    "M10 13a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-2 2M14 11a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l2-2",
  mais: "M4 12h1m6 0h1m6 0h1",
  right: "M9 5l7 7-7 7",
  back: "M15 5l-7 7 7 7",
  time: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
  check: "M5 12l4 4L19 6",
  close: "M6 6l12 12M6 18 18 6",
};

Object.assign(paths, {
  download: "M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4",
  exit: "M10 4H4v16h6M8 12h13m-5-5 5 5-5 5",
  chart: "M4 3v17h17M8 15v-4m5 4V5m5 10V8",
  cards: "M3 6h7l2 2h9v12H3zM3 10h18",
  wallet: "M4 6h16v14H4zM4 6l13-3v3m4 5h-6v4h6",
  arrow: "M3 12h17m-6-6 6 6-6 6",
  arrowup: "M5 19 19 5M6 5h13v13",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 4v3",
  clinic: "M9 3h6v6h6v6h-6v6H9v-6H3V9h6z",
  beauty: "M12 2c0 6 4 10 10 10-6 0-10 4-10 10 0-6-4-10-10-10 6 0 10-4 10-10zM4 2v4M2 4h4",
  law: "M3 7l9-5 9 5H3Zm3 3v8m6-8v8m6-8v8M3 21h18",
  agency: "M12 3l9 5v9l-9 5-9-5V8l9-5ZM3 8l9 5 9-5m-9 5v9M8 5l9 5",
  alert: "M12 3 2 20h20ZM12 10v4m0 3h.01",
  menu: "M4 6h16M4 12h16M4 18h16",
  sim: "M15 3h-6m1 0v7L4 20q-1 1 1 1h14q2 0 1-1l-6-10V3M8 14h8",
  delete: "M4 7h16M6 7l1 14h10l1-14M9 7V4h6v3m-5 4v6m4-6v6",
});
export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
export const main = $("#main"),
  nav = $("#rail"),
  dialog = $("#modal");
export const safe = (text) =>
  String(text ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
export function icon(name) {
  return `<svg viewBox="0 0 24 24" aria-hidden="true" class="ico"><path d="${Object.hasOwn(paths, name) ? paths[name] : paths.right}"/></svg>`;
}
export const mark = `<svg class="livia-sign" viewBox="0 0 60 54" aria-hidden="true"><path d="M5 42C31 34 55 1 39 1 24 1 9 40 22 50 32 58 49 44 55 29 44 45 33 51 27 47 17 40 29 4 39 4 49 4 29 32 4 40Z"/><circle cx="53" cy="19" r="3.6"/></svg>`;
export const brand = `<span class="tribel-brand"><svg viewBox="0 0 25 29" aria-hidden="true"><path d="M0 9A9 9 0 019 0h16a9 9 0 01-9 9zm12 3h10v7a10 10 0 01-10 10zM0 12h9v8a9 9 0 01-9-8z"/></svg>Tribel</span>`;
export const uid = () => crypto.randomUUID().replaceAll("-", "");
export function elapsed(ms) {
  if (ms == null || !Number.isFinite(ms)) return "—";
  const n = Math.max(0, Math.floor(ms / 1000));
  if (n < 1) return "< 1 s";
  if (n < 60) return n + " s";
  const m = Math.floor(n / 60),
    h = Math.floor(m / 60);
  if (h) return h + " h" + (m % 60 ? " " + (m % 60) + " min" : "");
  return m + " min" + (n % 60 ? " " + (n % 60) + " s" : "");
}

export function queueBanner(q, button = "") {
  if (!q?.waiting_threads) return "";
  const title =
    q.waiting_threads === 1
      ? "1 conversa na fila"
      : q.waiting_threads.toLocaleString("pt-BR") + " conversas na fila";
  const detail = q.waiting === 1 ? "1 mensagem" : q.waiting.toLocaleString("pt-BR") + " mensagens";
  const flag = q.late ? "late" : q.pressure ? "busy" : "";
  return `<div class="queue-strip ${flag}">
     <span aria-hidden="true">${icon(flag ? "alert" : "history")}</span>
     <div><strong>${safe(title)}</strong><small>${safe(detail)} · Maior espera de ${safe(elapsed(q.oldest_ms))}</small></div>
     ${button}
    </div>`;
}
export const money = (value, scale = 100) =>
  value === null || value === undefined
    ? "—"
    : (value / scale).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const date = (value, stamp = false) =>
  !value
    ? "—"
    : new Date(value.length === 10 ? value + "T12:00:00" : value).toLocaleString("pt-BR", {
        dateStyle: "short",
        ...(stamp ? { timeStyle: "short" } : {}),
      });
export const role = { owner: "Titular", manager: "Gerência", agenda: "Somente Agenda" };
export const state = {
  active: "Ativa",
  trial: "Demonstração",
  suspended: "Suspensa",
  pending: "Em preparação",
};
export const go = (route) => {
  if (location.hash === "#" + route) refresh();
  else location.hash = route;
};
export const refresh = () => window.dispatchEvent(new Event("tribel:reload"));
export const skeleton = (m = "Carregando…") => `<div class="wait" role="status">${safe(m)}</div>`;
export function announce(message) {
  clearTimeout(announce.timer);
  $("#notice").textContent = message;
  announce.timer = setTimeout(() => ($("#notice").textContent = ""), 4200);
}
dialog.addEventListener("close", () => {
  if (!dialog.open) dialog.replaceChildren();
});
dialog.addEventListener("cancel", (e) => {
  if (dialog.inert) e.preventDefault();
});
export function modal(title, html, wide = false) {
  dialog.className = wide || html.includes('class="care-form"') ? "wide" : "";
  dialog.innerHTML = `<div class="modal-head"><h2 id="modal-title">${safe(title)}</h2><button type="button" class="icon-btn" data-dismiss aria-label="Fechar">${icon("close")}</button></div><section class="modal-content">${html}</section>`;
  for (const el of $$('[data-dismiss],[data-action="close"]', dialog))
    el.onclick = () => dialog.close();
  const legacy = $(".care-form", dialog);
  if (legacy) {
    legacy.classList.add("fields");
    legacy.insertAdjacentHTML("beforeend", '<p class="error wide" role="alert"></p>');
  }
  dialog.scrollTop = 0;
  if (!dialog.open) dialog.showModal();
  else $("input:not([type=hidden]),textarea,select,button", dialog)?.focus();
  return dialog;
}
export function errorBox(target, error) {
  const label = $("[role=alert]", target);
  if (!label) return announce(explain(error));
  label.textContent = explain(error);
  label.scrollIntoView({ block: "nearest" });
}
const SESSION = "tribel.tab.v7";
let ended = false,
  session;
try {
  session = JSON.parse(sessionStorage.getItem(SESSION));
} catch {
  session = null;
}
export const scope = session?.scope;
function clean() {
  for (const k of Object.keys(sessionStorage)) {
    if (k === SESSION || k === "livia.agenda.d52" || k.startsWith("tribel.v7."))
      sessionStorage.removeItem(k);
  }
  document.querySelectorAll("dialog").forEach((d) => d.close());
  nav.replaceChildren();
  main.innerHTML = skeleton("Um instante…");
}
export function move(data, route = "") {
  if (ended) return;
  ended = true;
  clean();
  if (data?.token) sessionStorage.setItem(SESSION, JSON.stringify(data));
  history.replaceState(null, "", route ? "#" + route : "/");
  location.reload();
}
export async function logout() {
  try {
    await request("logout", {});
  } finally {
    move(null);
  }
}
if (scope) {
  const delay = Date.parse(session.expires) - Date.now();
  if (delay > 0) setTimeout(() => move(null), delay);
  else move(null);
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });
  window.addEventListener("pagehide", () => {
    document.body.hidden = true;
    main.replaceChildren();
    nav.replaceChildren();
    document.querySelectorAll("dialog").forEach((d) => d.replaceChildren());
  });
}
export function explain(error) {
  if (error instanceof Error && error.detail) return error.detail;
  return (
    {
      401: "O acesso expirou. Entre novamente.",
      403: "Você não tem permissão para esta ação.",
      409: "Os dados mudaram. Confira antes de salvar.",
      413: "Tente enviar menos informações.",
      422: "Confira os campos e tente de novo.",
      429: "Muitas tentativas. Aguarde um pouco.",
    }[error?.message] ||
    "Não foi possível confirmar a ação. Verifique sua conexão e confira o resultado antes de repetir."
  );
}
export async function request(path, body, poll) {
  if (!/^[a-z0-9/-]+$/.test(path) || ended) throw new Error();
  const headers = { "Content-Type": "application/json" };
  if (session?.token) headers.Authorization = "Bearer " + session.token;
  const schedule = path === "agenda" && body === undefined && poll;
  if (schedule) headers["X-Tribel-Clock"] = "header";
  if (poll?.tag) headers["If-None-Match"] = poll.tag;
  const response = await fetch("/api/" + path, {
    headers,
    method: body === undefined ? "GET" : "POST",
    credentials: ["account", "account/tribel", "tribel/forget"].includes(path)
      ? "same-origin"
      : "omit",
    cache: "no-store",
    redirect: "error",
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(path === "guide" ? 90000 : 20000),
  });
  const rawClock = schedule ? response.headers.get("X-Tribel-Minute") : null;
  if (rawClock !== null && (!/^\d{1,4}$/.test(rawClock) || Number(rawClock) >= 1440))
    throw new Error();
  const minute = rawClock === null ? undefined : Number(rawClock);
  if (response.status === 304 && poll?.tag && response.headers.get("ETag") === poll.tag) {
    // Legacy servers put the minute in the body and use a strong tag.
    if (schedule && minute === undefined && poll.tag.startsWith("W/")) throw new Error();
    return { unchanged: true, tag: poll.tag, minute };
  }
  if (path === "cases/export" && response.ok) return response.blob();
  const data = await response.json().catch(() => null);
  if (ended) throw new Error();
  if (!response.ok) {
    if (
      session &&
      (response.status === 401 ||
        (response.status === 403 &&
          (["context", "tribel", "tribel/access"].includes(path) || (path === "agenda" && poll))))
    )
      move(null);
    const e = new Error(String(response.status));
    if (typeof data?.detail === "string") e.detail = data.detail;
    if (data?.detail?.message) e.detail = data.detail.message;
    if (path === "agenda") e.conflict = data?.detail;
    throw e;
  }
  if (data === null) throw new Error();
  if (schedule) {
    if (minute !== undefined) data.now = minute;
    if (!Number.isInteger(data.now)) throw new Error();
  }
  return poll ? { data, tag: response.headers.get("etag") } : data;
}
export async function pending(target, work) {
  if (!target?.isConnected || target.inert) return;
  const container = target.closest("dialog") || target;
  if (container.inert) return;
  const alert = $("[role=alert]", target);
  if (alert) alert.textContent = "";
  container.inert = true;
  container.setAttribute("aria-busy", "true");
  try {
    return await work();
  } catch (err) {
    if (target.isConnected) errorBox(target, err);
  } finally {
    container.inert = false;
    container.removeAttribute("aria-busy");
  }
}
export function submit(form, work) {
  form.onsubmit = (e) => {
    e.preventDefault();
    const data = new FormData(form);
    const values = Object.fromEntries(data);
    pending(form, () => work(values, data));
  };
}
export function action(sel, work, root = document) {
  for (const button of $$(sel, root)) {
    button.onclick = () => pending(button, () => work(button));
  }
}
export const empty = (title, copy, html = "") =>
  `<div class="empty"><strong>${safe(title)}</strong><p>${safe(copy)}</p>${html}</div>`;
export const footer = (label, extra = "") =>
  `<p class="error" role="alert"></p><div class="actions">${extra}<button class="primary" type="submit">${safe(label)}${icon("arrow")}</button></div>`;
export const header = (kicker, title, cta = "") =>
  `<div class="page-head"><div><div class="eyebrow">${safe(kicker)}</div><h1 tabindex="-1">${safe(title)}</h1></div><div class="actions">${cta}</div></div>`;
export const options = (map, now) =>
  Object.entries(map)
    .map(
      ([k, v]) =>
        `<option value="${safe(k)}" ${String(now) === k ? "selected" : ""}>${safe(v)}</option>`,
    )
    .join("");
export const invalid = (detail) => {
  throw Object.assign(new Error("422"), { detail });
};
export function modalForm(title, html, button, work, wide = false) {
  modal(title, `<form class="fields">${html}${footer(button)}</form>`, wide);
  const form = $("form", dialog);
  submit(form, async (values, data) => {
    await work(values, data);
    if (form.isConnected) dialog.close();
  });
  return form;
}

export const link = (id, text, glyph = "arrow", cls = "secondary") =>
  `<a href="#${safelink(id)}" class="${cls}">${safe(text)}${icon(glyph)}</a>`;
const safelink = (value) => safe(String(value).split("/").map(encodeURIComponent).join("/"));
export const add = (text, selector = "add") =>
  `<button type="button" class="primary" data-${selector}>${icon("add")}${safe(text)}</button>`;
export const field = (name, label, value = "", attr = "") =>
  `<label>${safe(label)}<input name="${safe(name)}" value="${safe(value)}" ${attr}></label>`;
export const area = (name, label, value = "", attr = "") =>
  `<label>${safe(label)}<textarea name="${safe(name)}" ${attr}>${safe(value)}</textarea></label>`;
export const select = (name, label, map, value) =>
  `<label>${safe(label)}<select name="${safe(name)}">${options(map, value)}</select></label>`;
export const pill = (label, mood = "") => `<span class="pill ${mood}">${safe(label)}</span>`;
export const notice = (text, glyph = "lock") =>
  `<div class="note">${icon(glyph)}<span>${safe(text)}</span></div>`;
export function cents(input) {
  const v = String(input ?? "").trim();
  if (!/^\d{1,7}(?:[,.]\d{1,2})?$/.test(v) || Number(v.replace(",", ".")) <= 0)
    invalid("Use um valor positivo com até duas casas decimais. Exemplo de formato 89,90.");
  return Math.round(Number(v.replace(",", ".")) * 100);
}
export const priceValue = (v) =>
  v === null || v === undefined ? "" : (v / 100).toFixed(2).replace(".", ",");
export const rows = (obj) =>
  `<dl class="pairs">${Object.entries(obj)
    .map(([k, v]) => `<div><dt>${safe(k)}</dt><dd>${safe(v)}</dd></div>`)
    .join("")}</dl>`;
export const stat = (name, value, iconName, sub = "") =>
  `<div class="stat"><div>${icon(iconName)}${safe(name)}</div><strong>${safe(value ?? "—")}</strong>${sub ? `<small>${safe(sub)}</small>` : ""}</div>`;
export const match = (s, q) =>
  String(s)
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLocaleLowerCase("pt-BR")
    .includes(q.normalize("NFD").replace(/\p{M}/gu, "").trim().toLocaleLowerCase("pt-BR"));
export function confirm(title, message, button, work) {
  modalForm(title, `<p>${safe(message)}</p>`, button, work);
}
export function update(message) {
  if (dialog.open) dialog.close();
  announce(message);
  refresh();
}

export function feedback(message, target = main) {
  const out = $(".error", target);
  if (!out) return announce(message);
  out.textContent = message;
  out.scrollIntoView({ block: "nearest" });
}
export const back = (path, title) =>
  `<a href="#${safelink(path)}" class="text-link">${icon("back")}${safe(title)}</a>`;
export const inputSearch = (text = "Buscar") =>
  `<label class="search-field">${icon("search")}<input type="search" placeholder="${safe(text)}" aria-label="${safe(text)}" spellcheck="false" autocomplete="off"></label>`;
export const cmd = (action, label, glyph = "edit", cls = "secondary") =>
  `<button type="button" class="${cls}" data-command="${action}">${icon(glyph)}${safe(label)}</button>`;
export function bind(map, root = main) {
  for (const [name, run] of Object.entries(map))
    action('[data-command="' + CSS.escape(name) + '"]', run, root);
}
export const avatar = (name) =>
  `<span class="avatar" aria-hidden="true">${safe(
    String(name || "?")
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((w) => w[0] || "")
      .join("")
      .toLocaleUpperCase("pt-BR"),
  )}</span>`;
export const listing = (id, caption) =>
  `<section class="panel index-list"><div class="section-title"><h2>${safe(caption)}</h2><small role="status" data-count></small></div><div class="row-list" id="${id}"></div><div data-more class="actions"></div></section>`;
export function pageList(target, data, build, none, after, limit = 40) {
  const box = target.closest(".index-list");
  let count = limit;
  const more = $("[data-more]", box),
    total = $("[data-count]", box);
  function page() {
    const part = data.slice(0, count);
    target.innerHTML = part.map(build).join("") || none;
    total.textContent = data.length ? `${part.length} de ${data.length}` : "";
    more.innerHTML = data.length > count ? cmd("more", "Mostrar mais", "add") : "";
    bind(
      {
        more: () => {
          count += limit;
          page();
        },
      },
      more,
    );
    after?.();
  }
  page();
}
export const clock = (minutes) =>
  String(Math.trunc(minutes / 60)).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0");
