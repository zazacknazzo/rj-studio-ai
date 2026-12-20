const integrated = document.body.hasAttribute("data-integrated");
const api = integrated ? await import("./integrated.js") : null;
const demo = integrated ? null : await import("./model.js");
const pending = integrated ? (chat) => chat.pending : demo.pending;
const queue = integrated
  ? (list) => list.filter(pending).sort((a, b) => a.issue.since - b.issue.since)
  : demo.queue;
const safe = integrated ? api.escapeText : (text) => text;
let snapshot;
let sending = false;
let lastControl = -Infinity;
let sequence = 0;
let reviewedRevision;
let warning = "";
const drafts = { customer: "", manual: "" };

if (integrated) {
  const badge = document.querySelector(".demo");
  badge.outerHTML = '<span class="demo local">Teste local · IA simulada</span>';
}

const paths = {
  inicio: "M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z",
  conversas:
    "M4 17a8 8 0 0 1-1-4V10a7 7 0 0 1 7-7h4a7 7 0 0 1 7 7v3a7 7 0 0 1-7 7H9l-6 2Z M8 10h8M8 14h5",
  pendencias:
    "M9 5H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-4M9 3h6v4H9zM8 14l3 3 5-6",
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
function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
}
const pages = {
  inicio: "Início",
  conversas: "Conversas",
  pendencias: "Pendências",
  conhecimento: "Conhecimento",
  personalidade: "Personalidade",
  conexoes: "Conexões",
  mais: "Mais",
};
const secondary = ["conhecimento", "personalidade", "conexoes"];
const main = document.querySelector("main");
const nav = document.querySelector("nav");
const dialog = document.querySelector("dialog");
let chats = integrated ? [] : demo.example();
let updated = Date.now();
let mode = integrated ? "loading" : "normal";
let current;
const clock = (at) =>
  new Date(at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
const active = () =>
  integrated ? snapshot.counts.active : chats.filter((c) => c.control === "auto").length;
const count = (n) => `<span class="count">${n}</span>`;
const link = (
  key,
  selected,
) => `<a href="#${key}" class="${secondary.includes(key) ? "secondary" : key}"
  ${selected ? 'aria-current="page"' : ""}>${icon(key)}${pages[key]}${key === "pendencias" ? count(snapshot?.counts.pending ?? queue(chats).length) : ""}</a>`;

function wait(at) {
  const min = Math.max(0, Math.floor(((integrated ? updated : Date.now()) - at) / 60000));
  return `<span class="wait" data-since="${at}">${icon("time")}${min < 60 ? min + " min" : Math.floor(min / 60) + " h " + (min % 60) + " min"}</span>`;
}
function avatar(chat) {
  const initials = chat.name
    .split(" ")
    .filter((word) => word !== "de")
    .map((word) => word[0].toUpperCase())
    .join("");
  return `<span class="avatar ${chat.id}" aria-hidden="true">${initials}</span>`;
}
function label(chat) {
  return { auto: "Com Lívia", waiting: "Aguardando", human: "Com você", blocked: "Bloqueada" }[
    chat.control
  ];
}
function row(chat, inQueue = false) {
  const last = chat.messages.at(-1);
  return `<a class="row" href="#${inQueue ? "pendencias" : "conversas"}/${chat.id}">
    ${avatar(chat)}
    <span class="summary"><strong>${chat.name}</strong>
      <span class="excerpt">${inQueue ? safe(chat.issue.reason) : safe(last.text)}</span>
    </span>
    <span class="end">${inQueue ? wait(chat.issue.since) : `<time>${clock(last.at)}</time><small class="${chat.control}">${label(chat)}</small>`}</span>
    ${icon("right")}
  </a>`;
}
function empty(title, text) {
  return `<div class="empty">${icon("check")}<h2>${title}</h2><p>${text}</p></div>`;
}
function list(inQueue, short = false) {
  let items = inQueue
    ? queue(chats)
    : [...chats].sort((a, b) => b.messages.at(-1).at - a.messages.at(-1).at);
  if (!items.length)
    return inQueue
      ? empty(
          "Tudo em dia",
          "Nenhuma pendência aberta. Confira em Conversas se há atendimentos pausados.",
        )
      : empty("Sem conversas", "Quando houver mensagens, elas aparecerão aqui.");
  if (short) items = items.slice(0, 3);
  return items.map((c) => row(c, inQueue)).join("");
}
function section(inQueue) {
  const key = inQueue ? "pendencias" : "conversas";
  return `<section><div class="section-title"><h2>${inQueue ? "Precisam de você" : "Conversas recentes"}</h2>
    <a href="#${key}">Ver todas ${icon("right")}</a></div>
    <div class="panel">${list(inQueue, true)}</div></section>`;
}

function status() {
  const paused = snapshot?.counts.paused ?? chats.length - active();
  return `<aside class="status ${mode === "offline" || snapshot?.ready === false ? "inactive" : ""}">
    <div class="voice">${Array.from(
      { length: 12 },
      (_, i) =>
        `<svg viewBox="0 0 300 72" preserveAspectRatio="none" aria-hidden="true">
        <path d="M-1 ${55 - i * 2} C80 ${60 - i * 6} 94 ${-45 + i * 7} 160 ${34 + i * 2} S246 ${75 - i * 7} 301 ${19 + i * 2}"/></svg>`,
    ).join("")}</div>
    <h2><i></i>${mode === "offline" ? "Sem conexão" : (snapshot?.status ?? "Lívia ativa")}</h2>
    <p>${mode === "offline" ? "Exibindo o último estado conhecido." : integrated ? "Modelo simulado · sem WhatsApp real." : "Atendimento automático no WhatsApp simulado."}</p>
    <dl><div><dt>Com a Lívia</dt><dd>${active()}</dd></div>
    <div><dt>IA pausada</dt><dd>${paused}</dd></div></dl>
    <a href="#conexoes">Ver conexão ${icon("right")}</a>
  </aside>`;
}

const reviews = {
  conhecimento: [
    ["Horário de atendimento", "De segunda a sexta, das 9h às 18h."],
    ["Exceções", "Em feriados ou horários especiais, confirmar com a equipe."],
    ["Canais", "A conversa pode continuar pelo WhatsApp."],
  ],
  personalidade: [
    ["Tom de voz", "Cordial, direto e acolhedor."],
    [
      "Como responder",
      "Use frases curtas e faça uma pergunta por vez. Se faltar uma confirmação, peça ajuda à equipe.",
    ],
    [
      "Exemplo de resposta",
      "Posso verificar isso com a equipe. Qual horário seria melhor para você?",
    ],
  ],
  conexoes: [
    ["WhatsApp", "Canal simulado. Nenhuma conta vinculada."],
    [
      "Automação",
      "As ações desta prévia só mudam o estado na tela. Nenhuma mensagem será enviada.",
    ],
    [
      "Se perder a conexão",
      "Verifique sua rede e tente novamente. Confira as conversas pausadas antes de retomar o atendimento.",
    ],
  ],
};
function companyTools() {
  if (!snapshot?.company) return "";
  if (!snapshot.writable) return '<p class="intro">Acesso somente para leitura.</p>';
  return `<section class="panel compose">
    <h2>Atendimento automático</h2>
    <p>Ao pausar, a Lívia deixa de responder nesta empresa. Ao retomar, apenas novas mensagens serão atendidas. Conversas assumidas continuam com você.</p>
    <button class="primary" data-action="automation">${snapshot.paused ? "Retomar atendimento" : "Pausar atendimento"}</button>
    ${snapshot.summary ? '<button data-action="summary">Ver resumo de mensagens</button>' : ""}
  </section>`;
}
function review(key) {
  if (integrated && key === "conexoes" && mode === "offline")
    return empty("Estado indisponível", "Aguardando reconexão local. WhatsApp real indisponível.");
  return `<p class="intro">${snapshot?.company && key === "conexoes" && snapshot.writable ? "Teste local" : "Prévia de leitura"} · ${key === "conexoes" ? "Conexão real indisponível" : "Edição e publicação indisponíveis"}</p>
    <section class="panel review">${(integrated ? snapshot.reviews : reviews)[key].map(([title, text]) => `<div><h2>${safe(title)}</h2><p>${safe(text)}</p></div>`).join("")}</section>${key === "conexoes" ? companyTools() : ""}`;
}

const actions = {
  take: "Assumir conversa",
  resolve: "Resolver pendência",
  release: "Devolver à Lívia",
};
function composer(action) {
  if (snapshot?.writable === false) return "";
  const customer = action === "customer";
  return `<div class="compose">
    <label for="${action}">${customer ? (snapshot.company && !current ? "Novo cliente de teste" : "Cliente de teste") : "Sua resposta manual"}</label>
    <textarea autocomplete="off" rows="2" maxlength="1000" id="${action}" placeholder="${customer ? "Ex. Qual o horário de atendimento?" : "Escreva como operador…"}">${safe(drafts[action])}</textarea>
    <div><small>Somente local · use dados fictícios</small>
      <button class="primary" data-action="${action}">${customer ? "Simular mensagem" : "Responder"}</button></div>
  </div>`;
}
function starter() {
  return integrated &&
    snapshot.writable !== false &&
    (!chats.length || (snapshot.canStart && location.hash === "#conversas"))
    ? `<section class="panel">${composer("customer")}</section>`
    : "";
}
function thread(chat, from) {
  const step =
    snapshot?.writable === false ? null : integrated ? chat.action : demo.nextAction(chat);
  const paused = chat.control !== "auto";
  const issue = chat.issue;
  return `<a class="back" href="#${from}">${icon("back")}${pages[from]}</a>
    <div class="person">${avatar(chat)}<div><h1>${chat.name}</h1>
      <small class="${chat.control}">${integrated && mode === "offline" ? "Estado indisponível" : label(chat) + " · " + (paused ? "IA pausada" : "IA ativa")}</small></div></div>
    <div class="split">
      <section class="panel control">
        ${
          issue
            ? `<div class="reason"><small>${pending(chat) ? "Pendência aberta" : "Pendência resolvida"}</small>
          <h2>${safe(issue.reason)}</h2>${pending(chat) ? `<p>Desde ${clock(issue.since)} · ${wait(issue.since)}</p>` : ""}</div>`
            : ""
        }
        <h3>Próxima ação</h3>
        <p>${
          snapshot?.writable === false
            ? "Acesso somente para leitura."
            : !step
              ? "Ação bloqueada. Confira a conexão e o estado da conversa."
              : step === "take"
                ? paused
                  ? "Assuma para cuidar desta pendência."
                  : "Ao assumir, você pausa a Lívia nesta conversa."
                : step === "resolve"
                  ? issue.next + " Resolver mantém a IA pausada."
                  : "A IA continua pausada. Ao devolver, a Lívia só atenderá novas mensagens."
        }</p>
        ${step ? `<button class="primary" data-action="${step}" ${mode === "offline" ? "disabled" : ""}>${actions[step]}</button>` : ""}
      </section>
      <section class="panel history"><h2>Histórico</h2>${chat.messages
        .map(
          (m) =>
            `<div class="bubble ${m.author === "Lívia" ? "reply" : m.author === "Você" ? "reply manual" : ""}"><strong>${m.author}</strong><p>${safe(m.text)}</p><time>${clock(m.at)}</time></div>`,
        )
        .join("")}
        ${
          integrated
            ? `
          ${chat.processing ? '<small role="status">Processando mensagem…</small>' : ""}
          ${chat.manual ? composer("manual") : ""}
          ${composer("customer")}`
            : "<small>Somente leitura · envio indisponível</small>"
        }</section>
    </div>`;
}

function page(key) {
  if (key === "inicio")
    return `<div class="split">${status()}<div class="feed">${starter()}${section(true)}${section(false)}</div></div>`;
  if (key === "mais")
    return `<div class="panel more">${secondary.map((k) => link(k, false)).join("")}</div>`;
  if (reviews[key]) return review(key);
  const isQueue = key === "pendencias";
  return `<p class="intro">${
    isQueue
      ? "Mais antigas primeiro · a Lívia está pausada nestas conversas."
      : "Mais recentes primeiro · abra uma conversa para ver o histórico."
  }</p>
    ${isQueue ? "" : starter()}<section class="panel">${list(isQueue)}</section>`;
}
function clearSession() {
  sequence++;
  sessionStorage.removeItem("livia.operator");
  snapshot = current = reviewedRevision = undefined;
  chats = [];
  warning = drafts.customer = drafts.manual = "";
  sending = false;
  dialog.close();
  dialog.replaceChildren();
  document.getElementById("notice").textContent = "";
  mode = "login";
}
function leave() {
  clearSession();
  history.replaceState(null, "", "#inicio");
  render();
}
function render() {
  if (integrated) {
    if (mode === "login") clearSession();
    const badge = document.querySelector(".demo");
    if (snapshot?.company)
      badge.outerHTML = `<button class="demo local" data-action="logout">${safe(snapshot.company)} · Sair</button>`;
    else badge.outerHTML = '<span class="demo local">Teste local · IA simulada</span>';
  }
  const focus = document.activeElement;
  const editing = focus instanceof HTMLTextAreaElement;
  const [route, id] = location.hash.slice(1).split("/");
  const key = Object.hasOwn(pages, route) ? route : "inicio";
  current = ["pendencias", "conversas"].includes(key) && chats.find((c) => c.id === id);
  const unavailable = ["error", "loading", "login"].includes(mode);
  nav.innerHTML = Object.keys(pages)
    .map((k) => link(k, k === key || (k === "mais" && secondary.includes(key))))
    .join("");
  if (unavailable) nav.querySelector(".count").remove();
  document.title =
    (current?.name || pages[key]) +
    " · Lívia · Simulação" +
    (snapshot?.company ? " · " + snapshot.company : "");
  const intro = `<div class="heading"><h1>${pages[key]}</h1>
    ${key === "inicio" && !unavailable ? `<small>Atualizado às ${clock(updated)}</small>` : ""}</div>`;
  const offline =
    mode === "offline"
      ? `<div class="alert" role="alert">Sem conexão · ações pausadas${integrated ? " · últimos dados conhecidos" : ""}
    <button data-action="normal">Reconectar</button></div>`
      : "";
  if (mode === "login") {
    sessionStorage.removeItem("livia.operator");
    main.innerHTML =
      intro +
      empty(
        "Entre como operador",
        "Abra o arquivo privado de entrada desta execução. Após reiniciar, use o novo arquivo. Se a sessão de oito horas expirou, encerre e reabra a aplicação.",
      );
  } else if (unavailable) {
    main.innerHTML =
      intro +
      `<div class="panel empty" role="status"><h2>${
        mode === "error" ? "Não foi possível carregar os dados" : "Carregando conversas…"
      }</h2>
      ${integrated && mode === "loading" ? "" : `<button data-action="normal">${mode === "error" ? "Tentar novamente" : "Concluir simulação"}</button>`}</div>`;
  } else {
    const message = warning
      ? `<div role="alert" class="alert">${warning} <button data-action="dismiss">Entendi</button></div>`
      : "";
    main.innerHTML = offline + message + (current ? thread(current, key) : intro + page(key));
    if (integrated) {
      main.querySelectorAll(".control button, .compose button, textarea").forEach((node) => {
        node.disabled = mode !== "normal" || sending;
      });
      const input = editing && document.getElementById(focus.id);
      if (input) {
        input.focus({ preventScroll: true });
        input.setSelectionRange(focus.selectionStart, focus.selectionEnd);
      }
    }
  }
}
function openDialog(release) {
  reviewedRevision = current?.review;
  dialog.innerHTML = `<div class="section-title"><h2 id="dialog-title">${release ? "Devolver à Lívia?" : "Simulação local"}</h2>
    <button aria-label="Fechar" data-action="close">${icon("close")}</button></div>
    ${
      release
        ? `<p>Somente novas mensagens de ${current.name} serão atendidas. O histórico não será reprocessado.</p>
      <button class="primary" data-action="confirm">Confirmar devolução</button>
      <button data-action="close">Manter pausada</button>`
        : `<p>Todos os dados são fictícios. Recarregar a página reinicia o exemplo.</p>
      ${Object.entries({
        normal: "Estado normal",
        loading: "Carregamento",
        empty: "Sem conversas",
        error: "Erro de leitura",
        offline: "Sem conexão",
        reset: "Reiniciar exemplo",
      })
        .map(
          ([action, text]) =>
            `<button data-action="${action}">${text} ${action === mode ? icon("check") : ""}</button>`,
        )
        .join("")}`
    }`;
  dialog.showModal();
}

// A second press at the same position may land on the newly rendered page.
// Suppress its default focus change as well as the duplicate command.
let lastPress;
document.addEventListener("mousedown", (e) => {
  if (!integrated) return;
  if (
    lastPress &&
    performance.now() - lastPress.at < 450 &&
    Math.hypot(e.clientX - lastPress.x, e.clientY - lastPress.y) < 6
  ) {
    e.preventDefault();
    return;
  }
  lastPress = e.target.closest(".control button, [data-action=automation]")
    ? { at: performance.now(), x: e.clientX, y: e.clientY }
    : undefined;
});

document.addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  const action = button.dataset.action;
  if (integrated && action === "logout") return leave();
  if (action === "skip") return main.focus();
  if (integrated && action === "normal") return refresh();
  if (integrated && action === "dismiss") {
    warning = "";
    return render();
  }
  if (integrated && (sending || e.detail > 1)) return;
  // A double tap can hit a different action after the first DOM replacement.
  if (
    integrated &&
    (button.closest(".control") || action === "automation") &&
    e.detail &&
    performance.now() - lastControl < 450
  )
    return;
  if (action === "demo") return openDialog(false);
  if (action === "close") return dialog.close();
  if (action === "release") return openDialog(true);
  const confirmed = action === "confirm" && dialog.open;
  if (dialog.open) dialog.close();
  if (integrated) return submit(confirmed ? "release" : action);
  if (["take", "resolve"].includes(action) || confirmed) {
    if (mode !== "normal" || !current) return;
    const next = demo.change(current, confirmed ? "release" : action);
    chats = chats.map((c) => (c === current ? next : c));
    document.querySelector("#notice").textContent = {
      take: "Você assumiu. IA pausada.",
      resolve: "Pendência resolvida. IA continua pausada.",
      confirm: "Devolvida à Lívia para novas mensagens.",
    }[action];
  } else {
    if (action === "reset" || mode === "empty") chats = demo.example();
    if (action === "empty") chats = [];
    mode = action === "reset" ? "normal" : action;
    if (action === "reset") location.hash = "inicio";
    if (action === "empty") location.hash = "conversas";
  }
  if (mode === "normal") updated = Date.now();
  render();
  (main.querySelector(".control button") || main).focus({ preventScroll: true });
});
window.addEventListener("hashchange", () => {
  if (integrated && location.hash.startsWith("#operador=")) {
    clearSession();
    render();
    return location.reload();
  }
  dialog.close();
  if (integrated) {
    if (snapshot?.company) drafts.customer = drafts.manual = warning = "";
    document.activeElement.blur();
  }
  render();
  main.focus();
  window.scrollTo(0, 0);
});
setInterval(() => {
  if (mode !== "offline")
    document.querySelectorAll("[data-since]").forEach((node) => {
      node.outerHTML = wait(Number(node.dataset.since));
    });
}, 30000);
render();

document.addEventListener("input", (event) => {
  if (event.target instanceof HTMLTextAreaElement) drafts[event.target.id] = event.target.value;
});

async function submit(action) {
  if (mode !== "normal" || sending) return;
  const command = { action, operation: crypto.randomUUID().replaceAll("-", "") };
  const tool = action === "automation" || action === "summary";
  if (action === "customer") {
    command.admission = snapshot.admission;
    if (snapshot.company && current) command.id = current.id;
  } else if (tool) {
    if (!snapshot.writable || (action === "summary" && !snapshot.summary)) return;
  } else {
    if (!current) return;
    command.id = current.id;
    command.review = action === "release" ? reviewedRevision : current.review;
    command.confirmed = action === "release";
  }
  if (Object.hasOwn(drafts, action)) {
    const input = document.getElementById(action);
    if (!input.value.trim()) return input.focus();
    command.text = input.value.trim();
  }
  const route = location.hash;
  sending = true;
  const generation = ++sequence;
  warning = "";
  render();
  try {
    if (action === "summary") {
      const data = await api.request(null, "/api/summary");
      if (generation === sequence && location.hash === route)
        warning = `Recebidas de clientes · ${data.received}. Respostas capturadas da Lívia · ${data.captured}.`;
      return;
    }
    const result =
      action === "automation"
        ? await api.request(
            { paused: !snapshot.paused, admission: snapshot.admission },
            "/api/automation",
          )
        : await api.request(command);
    if (sequence !== generation) return;
    const created = result.chats.find((chat) => !chats.some((old) => old.id === chat.id));
    adopt(result);
    if (["take", "resolve", "automation"].includes(action)) lastControl = performance.now();
    if (command.text && location.hash === route) drafts[action] = "";
    document.getElementById("notice").textContent = {
      automation: snapshot.paused ? "Atendimento pausado." : "Atendimento retomado.",
      customer: "Mensagem registrada no teste.",
      manual: "Resposta manual capturada.",
      take: "Você assumiu. IA pausada.",
      resolve: "Pendência resolvida. IA continua pausada.",
      release: "Devolvida à Lívia para novas mensagens.",
    }[action];
    if (route === location.hash && !current && action === "customer")
      location.hash = "conversas/" + (created || chats[0]).id;
  } catch (error) {
    if (sequence !== generation) return;
    if (error.message === "401") mode = "login";
    else if (error.message === "409")
      warning = "A conversa mudou. Revise o histórico antes de agir.";
    else {
      warning =
        "Sem confirmação. Confira o histórico antes de repetir. Nada será reenviado automaticamente.";
      if (command.text && location.hash === route) drafts[action] = "";
    }
  } finally {
    if (sequence !== generation) return;
    sending = false;
    render();
    if (warning) main.querySelector(".alert")?.scrollIntoView();
    else if (route === location.hash && action === "take" && document.getElementById("manual")) {
      const manual = document.getElementById("manual");
      manual.focus({ preventScroll: true });
      manual.scrollIntoView({ block: "center" });
    } else if (route === location.hash && action === "manual") {
      main.querySelector(".control button")?.focus();
    } else if (route === location.hash)
      (
        document.getElementById(action) ||
        main.querySelector(`[data-action="${action}"]`) ||
        main.querySelector(".control button") ||
        main
      ).focus({
        preventScroll: true,
      });
  }
  if (warning) refresh();
}

function adopt({ observedAt, ...data }) {
  updated = observedAt;
  snapshot = data;
  chats = data.chats;
}
let fetching = false;
async function refresh() {
  if (sending || fetching || mode === "login") return;
  const generation = sequence;
  fetching = true;
  try {
    const { observedAt, ...next } = await api.request();
    if (generation !== sequence) return;
    updated = observedAt;
    if (mode !== "normal" || JSON.stringify(next) !== JSON.stringify(snapshot)) {
      if (
        dialog.open &&
        next.chats.find((chat) => chat.id === current?.id)?.review !== reviewedRevision
      ) {
        dialog.close();
        warning = "A conversa mudou. Revise o histórico antes de devolver.";
      }
      adopt({ observedAt, ...next });
      mode = "normal";
      render();
    } else {
      const stamp = main.querySelector(".heading small");
      if (stamp) stamp.textContent = "Atualizado às " + clock(updated);
    }
  } catch (error) {
    if (generation !== sequence) return;
    const next = error.message === "401" ? "login" : snapshot ? "offline" : "error";
    if (mode !== next) {
      mode = next;
      dialog.close();
      render();
    }
  } finally {
    fetching = false;
  }
}
if (integrated) {
  window.addEventListener("pagehide", () => {
    sequence++;
    main.replaceChildren();
    nav.replaceChildren();
    dialog.replaceChildren();
    document.getElementById("notice").textContent = "";
    document.querySelector(".demo").textContent = "";
    document.title = "Lívia";
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });
  refresh();
  setInterval(refresh, 1200);
}
