// Private, tab-scoped sessions. Never move the token into a URL or a cookie.
const key = "livia.pilot";
const ticket = sessionStorage.getItem(key);
let ended = false;
export const main = document.querySelector("main");
export const nav = document.querySelector("nav");
export const dialog = document.querySelector("dialog");
export const signedIn = Boolean(ticket);
dialog.addEventListener("close", () => {
  // Forget any sensitive form fields in closed modals.
  if (!dialog.open) dialog.replaceChildren();
});
export const safe = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (char) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        char
      ],
  );
export const route = () => location.hash.slice(1).split("/")[0] || "inicio";

export function skeleton(message = "Carregando…") {
  return `<section class="lv-loading" aria-busy="true"><p role="status">${safe(message)}</p><div aria-hidden="true"></div></section>`;
}

export function clearWorkspace() {
  // Drafts belong to one authenticated tab. Display preferences contain no identities.
  for (const name of Object.keys(sessionStorage)) {
    if (/^livia\.(care\.|guide\.|agenda\.d52$|open$|drafts$)/.test(name))
      sessionStorage.removeItem(name);
  }
}

export function startSession(token) {
  if (!token || ended) return;
  clearWorkspace();
  sessionStorage.setItem(key, token);
  location.replace("/");
}

function scrub() {
  ended = true;
  dialog.close();
  document.title = "Lívia";
  document.body.replaceChildren();
}
window.addEventListener("pagehide", scrub);
window.addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});

export async function leave(revoke = false) {
  if (ended) return;
  scrub();
  clearWorkspace();
  sessionStorage.removeItem(key);
  let result = "expired";
  if (revoke && ticket) {
    result = "uncertain";
    try {
      const response = await fetch("/api/logout", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + ticket,
          "Content-Type": "application/json",
        },
        body: "{}",
        cache: "no-store",
        redirect: "error",
        keepalive: true,
        signal: AbortSignal.timeout(3500),
      });
      if (response.ok || response.status === 401) result = "";
    } catch {
      /* cleared locally even if the server is offline */
    }
  }
  history.replaceState(null, "", "/" + (result ? "#" + result : ""));
  location.reload();
}

function verify() {
  if (ended || sessionStorage.getItem(key) !== ticket) {
    leave();
    throw new Error("401");
  }
}

// Do not retry writes. A late response can represent a completed operation.
export async function request(path, body, poll) {
  if (!body || path === "inbox" || path === "real/inbox/suggest") {
    return send(path, body, poll);
  }
  const root = document.querySelector("dialog[open]") || document.body;
  const status = document.createElement("div");
  status.className = "lv-progress";
  status.setAttribute("role", "status");
  const delay = setTimeout(() => {
    if (ended || !root.isConnected || root.tagName === "DIALOG" && !root.open) return;
    root.append(status);
    status.textContent = path === "login" ? "Verificando acesso…" : "Processando…";
  }, 700);
  try {
    return await send(path, body, poll);
  } finally {
    clearTimeout(delay);
    status.remove();
  }
}

async function send(path, body, poll) {
  verify();
  const headers = { "Content-Type": "application/json" };
  if (poll?.tag) headers["If-None-Match"] = poll.tag;
  if (ticket) headers.Authorization = "Bearer " + ticket;
  const response = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers,
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(path === "real/inbox/suggest" ? 30000 : 12000),
  });
  if (poll?.tag && response.status === 304 && response.headers.get("ETag") === poll.tag) {
    verify();
    return { unchanged: true };
  }
  const data = await response.json().catch(() => null);
  verify();
  if (!response.ok) {
    if (ticket && response.status === 401) leave();
    const error = new Error(String(response.status));
    if (typeof data?.detail === "string") error.detail = data.detail;
    if (data?.detail?.message) error.detail = data.detail.message;
    if (path === "agenda") error.conflict = data?.detail;
    throw error;
  }
  return poll ? { data, tag: response.headers.get("ETag") } : data;
}

export function explain(error) {
  return (
    {
      401: "Confira seu e-mail e sua senha.",
      403: "Você não tem permissão para esta ação.",
      409: "Houve uma alteração. Confira a versão mais recente antes de salvar.",
      413: "O conteúdo ficou muito extenso. Reduza o texto e tente de novo.",
      422: "Revise os campos e tente novamente.",
      423: "Alterações em pausa. Procure a gerência.",
      429: "Muitas tentativas. Aguarde alguns minutos.",
    }[error.message] ||
    "Não foi possível confirmar a ação. Verifique sua conexão e confira os dados antes de tentar de novo."
  );
}

export function modal(title, content) {
  dialog.innerHTML = `<div class="section-title"><h2 id="dialog-title">${safe(title)}</h2>
    <button data-action="close" aria-label="Fechar">${icon("close")}</button></div>
    ${content}<p class="error" role="alert"></p>`;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  dialog.querySelector("[autofocus]")?.focus();
}

export function feedback(message, target = main) {
  const el = target.querySelector(".error");
  if (!el) return;
  el.textContent = message;
  el.scrollIntoView({ block: "nearest" });
}

export function announce(message) {
  const notice = document.getElementById("notice");
  if (!notice) return;
  notice.textContent = message;
  clearTimeout(announce.timer);
  announce.timer = setTimeout(() => {
    notice.textContent = "";
  }, 2700);
}

const paths = {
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
  agenda: "M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h2m4 0h2m-8 3h2",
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
export function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
}

export async function sessionFingerprint() {
  verify();
  const hash = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(ticket),
  );
  verify();
  return Array.from(new Uint8Array(hash)).join("-");
}
