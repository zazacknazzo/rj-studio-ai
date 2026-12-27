import {
  sessionFingerprint,
  main,
  request,
  safe,
  leave,
  signedIn,
  announce,
  icon,
} from "./ui.js";

const $ = (s) => document.querySelector(s);
const small = matchMedia("(max-width:850px)");
const narrow = matchMedia("(max-width:1150px)");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
function reveal(node, duration, offset = 0) {
  if (reduced.matches || !node.animate) return;
  node.getAnimations().forEach((a) => a.cancel());
  node.animate(
    [
      { opacity: 0.4, transform: "translateX(" + offset + "px)" },
      { opacity: 1, transform: "none" },
    ],
    { duration, easing: "ease-out" },
  );
}
for (const node of document.querySelectorAll("[data-icon]"))
  node.insertAdjacentHTML("afterbegin", icon(node.dataset.icon));
function write(el, value) {
  if (el.textContent !== value) el.textContent = value;
}
function reason(c) {
  return (c.reason || "")
    .replace("Motivo desconhecido", "Confira a conversa")
    .replace("Falha ao gerar resposta", "A Lívia não conseguiu responder");
}
const filters = {
  all: "Todas",
  auto: "Com a Lívia",
  pending: "Precisam de atenção",
  paused: "Pausadas pela equipe",
  queue: "Todas",
  clients: "Clientes",
  technical: "Problemas no atendimento",
};
const statuses = {
  conflict: "Entrega em revisão",
  accepted: "Aceita para envio",
  accepted_legacy: "Aceita para envio",
  sent: "Enviada",
  delivered: "Entregue",
  read: "Lida",
  failed: "Falhou",
  cancelled: "Cancelada",
  unknown: "Entrega incerta",
  pending: "Aguardando envio",
  sending: "Em envio",
  retryable: "Aguardando nova tentativa",
};
const clock = new Intl.DateTimeFormat("pt-BR", {
  hour: "2-digit",
  minute: "2-digit",
});
const calendar = new Intl.DateTimeFormat("pt-BR");
const time = (at) => clock.format(new Date(at));
const day = (at) => calendar.format(new Date(at));
const wait = (at) => {
  const m = Math.max(0, Math.floor((Date.now() - Date.parse(at)) / 60000));
  return m < 60 ? m + " min" : Math.floor(m / 60) + " h " + (m % 60) + " min";
};
const state = (c) =>
  c.owner
    ? c.mine
      ? "Com você"
      : "Com " + c.owner
    : c.technical
      ? "Precisa de revisão"
      : c.paused
        ? "Pausada pela equipe"
        : c.automatic
          ? c.pending
            ? "Com a Lívia · Horário a confirmar"
            : "Com a Lívia"
          : c.pending
            ? "Aguardando equipe"
            : c.manual
              ? "Atendimento manual"
              : "Lívia indisponível";
const panel = () => ({
  search: "",
  view: "all",
  list: null,
  selected: null,
  anchor: null,
});
const panels = [panel(), { ...panel(), view: "queue" }];
let entry = location.hash,
  autoSelect = true;
let requested;
try {
  requested = JSON.parse(sessionStorage.getItem("livia.open"));
} catch {
  // Older shortcuts held only a conversation id.
}
sessionStorage.removeItem("livia.open");
function matchesShortcut(item, data) {
  return (
    requested?.hash === entry &&
    requested.session === sessionKey &&
    requested.until > Date.now() &&
    requested.company === data.company &&
    !!data.navigation_scope &&
    requested.scope === data.navigation_scope &&
    !!item.id &&
    item.id === requested.open &&
    (!queue ||
      (item.pending &&
        !!item.navigation &&
        item.navigation === requested.episode))
  );
}
function shortcut() {
  return ["#abrir", "#mais-antiga"].includes(entry) && location.hash === entry;
}
function finishShortcut(valid) {
  autoSelect = false;
  if (!valid) {
    panelNow().selected = null;
    startThread(null);
    announce(
      "Não foi possível confirmar a conversa. Escolha novamente na lista.",
    );
  }
  entry = "";
  history.replaceState(null, "", queue ? "#pendencias" : "#conversas");
}
let queue = false,
  opened = false,
  details = !narrow.matches;
let thread = null,
  selected = null,
  epoch = 0,
  timer,
  failures = 0,
  connected = false,
  lab = false;
const anchors = new Map(),
  drafts = new Map(),
  dismissed = new Set();
const panelNow = () => panels[+queue];
const feed = $("#feed"),
  rows = $("#rows"),
  find = $("#find");
let draft = $("#draft");
let newest = null,
  arrivals = 0,
  suggestionShown = null,
  atEnd = true;
const nearEnd = () =>
  feed.scrollHeight - feed.scrollTop - feed.clientHeight < 18;
// Keep a conversation pinned to the end across keyboard, panel and viewport
// changes, except when the operator deliberately scrolls back to read.
new ResizeObserver(() => {
  if (thread && atEnd && feed.clientHeight && !arrivals && !find.value)
    feed.scrollTop = feed.scrollHeight;
}).observe(feed);
function newMessages(count) {
  if (count === arrivals) return;
  arrivals = count;
  const button = $("#latest");
  button.hidden = count === 0;
  write(
    button,
    count === 1 ? "1 nova mensagem" : count ? count + " novas mensagens" : "",
  );
}
function problem(message = "") {
  const el = $("#problem");
  el.hidden = !message;
  write(el, message);
}
function latest() {
  atEnd = true;
  feed.scrollTop = feed.scrollHeight;
  newMessages(0);
  markVisible();
  compose();
  // Showing the action for the latest message can resize the footer.
  feed.scrollTop = feed.scrollHeight;
}
$("#latest").onclick = () => {
  latest();
  feed.focus({ preventScroll: true });
};

function clearEditor() {
  // A fresh editing context cannot undo into a different contact or discarded hint.
  const node = draft.cloneNode(false);
  node.value = "";
  delete node.dataset.review;
  node.oninput = draft.oninput;
  node.onkeydown = draft.onkeydown;
  draft.replaceWith(node);
  draft = node;
}
function anchor(el) {
  const y = el.getBoundingClientRect().top;
  const first = [...el.querySelectorAll("[data-id]")].find(
    (node) => node.getBoundingClientRect().bottom > y,
  );
  return {
    id: first?.dataset.id,
    offset: first?.getBoundingClientRect().top - y,
    top: el.scrollTop,
    end: el.scrollHeight - el.scrollTop - el.clientHeight < 18,
  };
}
function restore(el, a, follow = false) {
  if (follow && (!a || a.end)) {
    el.scrollTop = el.scrollHeight;
    return;
  }
  const row = [...el.querySelectorAll("[data-id]")].find(
    (n) => n.dataset.id === a?.id,
  );
  if (row && (a.top > 0 || follow))
    el.scrollTop +=
      row.getBoundingClientRect().top -
      el.getBoundingClientRect().top -
      a.offset;
  else el.scrollTop = a?.top || 0;
}
function remember() {
  if (rows.clientHeight) panelNow().anchor = anchor(rows);
  if (selected && thread && feed.clientHeight && !find.value)
    anchors.set(selected, anchor(feed));
}
function layout() {
  if (!main.isConnected) return;
  const show = !!selected && opened;
  main.classList.toggle("open", show);
  main.classList.toggle("fromQueue", queue);
  $("article").hidden = !show;
  $("section").hidden = show && queue;
  $("#name").setAttribute("aria-level", queue || small.matches ? "1" : "2");
  $("aside").hidden = !show || !details;
  const overlay = show && details && narrow.matches;
  $("article").inert = overlay;
  $("section").inert = overlay;
  $("nav").inert = overlay;
  $("#details").setAttribute("aria-expanded", String(show && details));
  $("#lookup").setAttribute("aria-expanded", String(!find.hidden));
  $("#back").setAttribute(
    "aria-label",
    queue ? "Voltar às pendências" : "Voltar às conversas",
  );
  $(queue ? "#all" : "#queue").removeAttribute("aria-current");
  $(queue ? "#queue" : "#all").setAttribute("aria-current", "page");
  $("#all").classList.toggle("on", !queue);
  $("#queue").classList.toggle("on", queue);
  $("section").classList.toggle("queue", queue);
  write($("h1"), queue ? "Pendências" : "Conversas");
  document.title = $("h1").textContent + " · Lívia";
}
function listView() {
  const p = panelNow(),
    data = p.list;
  layout();
  if (!data) {
    rows.innerHTML = '<p class="pad" role="status">Carregando…</p>';
    return;
  }
  lab = data.lab === true;
  $(".topbar").hidden = lab && !data.panel;
  for (const account of document.querySelectorAll(".account")) {
    write(account.querySelector("b"), data.company);
    account.setAttribute("aria-label", "Minha conta · " + data.company);
  }
  for (const link of document.querySelectorAll("nav a"))
    link.hidden = lab && !data.panel;
  write($("#count"), String(data.pending ?? "–"));
  const count = data.total === 1 ? "1 resultado" : data.total + " resultados";
  write(
    $("#source"),
    [
      lab ? "Demonstração" : "WhatsApp",
      data.company,
      queue ? "Maior espera primeiro" : "",
      data.total != null && (p.search || p.view !== (queue ? "queue" : "all"))
        ? count
        : "",
    ]
      .filter(Boolean)
      .join(" · "),
  );
  if (!data.connected) {
    rows.innerHTML =
      '<div class="empty" role="status"><h2>Canal indisponível</h2><p>Confira o WhatsApp em Conexões.</p><button id="retry">Tentar novamente</button></div>';
    $("#retry").onclick = () => schedule();
    return;
  }
  const filtered = p.search || p.view !== (queue ? "queue" : "all");
  const [title, message] = filtered
    ? ["Nenhum resultado", "Tente outra palavra ou mude o filtro."]
    : queue
      ? [
          "Tudo em dia",
          "Não há pendências abertas. Confira em Conversas se há atendimentos pausados.",
        ]
      : ["Sem conversas", "Quando chegar uma mensagem, ela aparecerá aqui."];
  const focused =
    rows.contains(document.activeElement) && document.activeElement;
  const focus = focused?.dataset?.id;
  const oldSize = rows.querySelectorAll(".row").length;
  rows.innerHTML =
    data.items
      .map(
        (
          c,
        ) => `<button class="row ${opened && selected === c.id ? "on" : ""}" data-id="${safe(c.id)}" ${opened && selected === c.id ? 'aria-current="true"' : ""}>
 ${queue ? "" : `<span class="avatar v${Number(c.name.slice(-1)) % 4}" aria-hidden="true">${safe(c.name.slice(-2))}</span>`}
 <span class="grow"><span class="line"><b class="grow">${safe(c.name)}</b>
 ${queue ? "" : `<time>${day(c.at) === day(Date.now()) ? time(c.at) : day(c.at).slice(0, 5)}</time>`}</span>
 <span class="clip">${c.delivery ? safe(statuses[c.delivery] || "Saída") + " · " : ""}${safe(c.preview)}</span>
 <small>${safe(state(c))}${!queue && c.reason ? " · " + safe(reason(c)) : ""}</small></span>
 ${queue ? `<time>Há ${wait(c.since)}</time><span class="tag">${safe(reason(c))}</span><span class="open-row">Abrir ${icon("right")}</span>` : ""}</button>`,
      )
      .join("") ||
    `<div class="empty" role="status"><h2>${title}</h2><p>${message}</p></div>`;
  if (data.next)
    rows.insertAdjacentHTML(
      "beforeend",
      '<button class="more">Mais contatos</button>',
    );
  restore(rows, p.anchor);
  if (focus)
    (
      [...rows.children].find((n) => n.dataset.id === focus) || $("#search")
    ).focus({ preventScroll: true });
  else if (focused && focused.classList.contains("more"))
    (rows.children[oldSize] || rows.lastElementChild)?.focus();
}
function startThread(id) {
  if ($("dialog").open) $("dialog").close();
  seenLatest = null;
  newest = null;
  suggestionShown = null;
  newMessages(0);
  problem();
  selected = id;
  opened = !!id;
  thread = null;
  $("#controls").hidden = true;
  find.hidden = true;
  find.value = "";
  details = !narrow.matches;
  $(".composer").hidden = true;
  $("#check").hidden = true;
  clearEditor();
  delete draft.dataset.id;
  $("#name").textContent = "Carregando…";
  $("#state").textContent =
    $("#channel").textContent =
    $("#context").textContent =
    feed.textContent =
      "";
  layout();
}
// Lab replies are visibly marked and stay in this tab. There is no transport command.
const examples = new Map();
let sending = false,
  changing = false;
let pending = null,
  cooldown = false,
  sessionKey;
const receiptKey = (scope) => "livia.control." + scope;
let seenLatest = null;
const reviewed = () => !!thread?.control && seenLatest === thread.control.last;
function markVisible() {
  if (
    !thread?.control ||
    document.hidden ||
    !feed.clientHeight ||
    $("article").inert
  )
    return;
  const last = newest;
  if (
    last?.dataset.id === thread.control.last &&
    last.getBoundingClientRect().bottom > feed.getBoundingClientRect().top &&
    last.getBoundingClientRect().bottom <=
      feed.getBoundingClientRect().bottom + 1
  ) {
    seenLatest = thread.control.last;
  }
}
function verifyReceipt(receipt, form) {
  if (
    receipt?.operation !== form.operation ||
    typeof receipt.applied !== "boolean"
  )
    throw new Error("unknown");
  return receipt.applied;
}
async function reconcile(list) {
  if (changing || !list.lab || !list.operator || !list.scope) return false;
  const key = receiptKey(list.scope);
  pending = JSON.parse(sessionStorage.getItem(key) || "null");
  if (!pending) return false;
  const form = pending;
  const applied = verifyReceipt(await request("inbox/receipt", form), form);
  // A previous sync can finish after navigation and a newer operation.
  if (
    pending?.operation !== form.operation ||
    JSON.parse(sessionStorage.getItem(key) || "null")?.operation !==
      form.operation
  )
    return true;
  sessionStorage.removeItem(key);
  pending = null;
  announce(
    applied
      ? "Ação confirmada. Histórico atualizado."
      : "Ação não aplicada. Revise a conversa.",
  );
  return true;
}
const labels = {
  take: "Assumir",
  resolve: "Resolver",
  return: "Devolver à Lívia",
};
const guidance = {
  take: "Pausa a Lívia só nesta conversa.",
  resolve: "Encerra a pendência e mantém a pausa.",
  return: "Atendimento pausado. Só novas mensagens serão atendidas.",
};
function controls() {
  if (!main.isConnected) return;
  const data = thread,
    action = data?.action;
  $("#controls").hidden = !(
    (lab || data?.live_control) &&
    data?.operator &&
    data?.control &&
    !find.value
  );
  $("#act").hidden = !action || (arrivals > 0 && !reviewed());
  if ((action || data?.example_assigned) && !reviewed()) {
    write($("#act"), "Ver última");
    $("#act").disabled = changing || sending;
    write($("#guidance"), "Confira a mensagem mais recente antes de agir.");
    return;
  }
  write($("#act"), changing ? "Aguarde…" : labels[action] || "");
  $("#act").disabled =
    !connected || changing || sending || !!pending || cooldown;
  write(
    $("#guidance"),
    pending
      ? "Verificando se a ação foi concluída…"
      : data?.blocked
        ? "Confira o histórico com a equipe antes de resolver ou devolver."
        : data?.chat.automatic && data.chat.pending && action === "take"
          ? "A Lívia continua respondendo até você assumir."
          : offered() && action === "take"
            ? reason(data.chat) || "Conversa com a equipe"
            : action === "return" && data.resume_pending
              ? "Ao devolver, a Lívia vai preparar uma resposta para a última mensagem."
              : guidance[action] ||
                "Atendimento com " + (data?.chat.owner || "a equipe") + ".",
  );
}
feed.addEventListener("scroll", () => {
  atEnd = nearEnd();
  if (arrivals && atEnd) return latest();
  if (reviewed() || !thread?.control) return;
  markVisible();
  if (!reviewed()) return;
  controls();
  if (thread) $("#send").disabled = !reviewed() || !canSend();
});
async function change(data) {
  if (
    changing ||
    pending ||
    cooldown ||
    !reviewed() ||
    sending ||
    !connected ||
    (!lab && !data?.live_control) ||
    !data?.action ||
    data.cursor !== thread?.cursor ||
    find.value ||
    document.hidden
  )
    return;
  function enableActions() {
    cooldown = false;
    if (!main.isConnected) return;
    controls();
    if (selected === data.chat.id && document.activeElement === document.body)
      ($("#act").hidden || $("#act").disabled ? feed : $("#act")).focus({
        preventScroll: true,
      });
  }
  const form = {
    ...data.control,
    action: data.action,
    confirmed: data.action === "return",
    conversation: data.chat.id,
    operation: crypto.randomUUID().replaceAll("-", ""),
  };
  if (!lab) {
    // Never retry a real mutation to find out whether the first request arrived.
    changing = true;
    compose();
    try {
      const result = await request("real/inbox/action", {
        action: form.action,
        cursor: data.cursor,
        confirmed: true,
        ...(form.action === "return" && data.resume_pending ? { resume_pending: true } : {}),
        conversation: form.conversation,
        operation: form.operation,
      });
      if (!verifyReceipt(result, form)) throw new Error("409");
      if (selected === form.conversation)
        problem(drafts.get(selected)?.uncertain ? uncertainText : "");
      announce(
        {
          take: "Atendimento assumido. A Lívia está pausada.",
          resolve: "Pendência resolvida. A conversa permanece pausada.",
          return: data.resume_pending
            ? "Conversa devolvida. A Lívia vai preparar uma resposta."
            : "Conversa devolvida para novas mensagens.",
        }[form.action],
      );
    } catch (e) {
      if (main.isConnected) {
        const notify = selected === form.conversation ? problem : announce;
        notify(
          e.message === "409"
            ? "A conversa mudou. Confira o histórico antes de agir."
            : "Não conseguimos confirmar a ação. Confira quem está atendendo antes de tentar novamente.",
        );
      }
    } finally {
      changing = false;
      connected = false;
      cooldown = true;
      setTimeout(enableActions, 900);
      compose();
      schedule();
    }
    return;
  }
  const key = receiptKey(data.scope);
  try {
    sessionStorage.setItem(key, JSON.stringify(form));
  } catch {
    return announce("Não foi possível registrar a ação. Tente de novo.");
  }
  pending = form;
  changing = true;
  compose();
  try {
    if (!verifyReceipt(await request("inbox/control", form), form))
      throw new Error("409");
    sessionStorage.removeItem(key);
    pending = null;
    announce(
      {
        take: "Você assumiu a conversa.",
        resolve: "Pendência resolvida. A Lívia continua pausada.",
        return: "Lívia liberada para novas mensagens.",
      }[form.action],
    );
  } catch (e) {
    if (!main.isConnected) return;
    if (["409", "422", "404"].includes(e.message)) {
      pending = null;
      sessionStorage.removeItem(key);
    }
    announce(
      e.message === "409"
        ? "A conversa mudou. Confira o histórico."
        : "Sem confirmação. Verificando a ação…",
    );
  } finally {
    connected = false;
    changing = false;
    cooldown = true;
    setTimeout(enableActions, 750);
    compose();
    schedule();
  }
}
$("#act").onclick = (e) => {
  if (e.detail > 1) return;
  if (!reviewed()) {
    latest();
    return;
  }
  const data = thread;
  if (!data?.action) return;
  if (lab && data.action !== "return") return change(data);
  const modal = $("dialog");
  const [title, description, label] = {
    take: [
      "Assumir atendimento?",
      "A Lívia ficará pausada nesta conversa até a devolução.",
      "Assumir",
    ],
    resolve: [
      "Resolver pendência?",
      data.appointment_only
        ? "Isso encerra o pedido no painel. Não reserva horário nem envia mensagem. A conversa continuará pausada."
        : "A pendência será encerrada. A conversa continuará pausada.",
      "Resolver",
    ],
    return: [
      "Devolver à Lívia?",
      data.resume_pending
        ? "A Lívia vai preparar agora uma resposta para a última mensagem da cliente."
        : "A Lívia atenderá apenas mensagens novas. Nada será enviado agora.",
      "Devolver",
    ],
  }[data.action];
  modal.innerHTML =
    "<h2 id='return-title'>" +
    title +
    "</h2><p>" +
    safe(data.chat.name) +
    " · " +
    description +
    '</p><div class="line"><button autofocus>Cancelar</button><button class="primary">' +
    label +
    "</button></div>";
  modal.querySelector("button").onclick = () => modal.close();
  modal.querySelector(".primary").onclick = () => {
    modal.close();
    if (data.cursor !== thread?.cursor || data.resume_pending !== thread?.resume_pending)
      return announce("A conversa mudou. Confira o histórico.");
    change(data);
  };
  modal.showModal();
};
const requestedSuggestions = new Map();
let preparing = null;
async function suggest() {
  const key = thread?.suggestible;
  if (
    lab ||
    !key ||
    !thread.operator ||
    !thread.live_control ||
    !thread.active ||
    document.hidden ||
    find.value ||
    draft.value ||
    draft.dataset.review ||
    sending ||
    changing ||
    pending ||
    requestedSuggestions.get(key) === thread.cursor
  )
    return;
  requestedSuggestions.set(key, thread.cursor);
  preparing = key;
  compose();
  try {
    const result = await request("real/inbox/suggest", {
      conversation: selected,
      cursor: thread.cursor,
    });
    if (!result.ready && key === thread?.suggestible)
      announce("Sem sugestão segura para esta mensagem. Responda manualmente.");
  } catch (e) {
    if (e.message === "409") {
      // Another tab or a changed conversation can invalidate this cursor.
      if (thread?.suggestible === key) announce("Atualizando a conversa…");
    } else if (thread?.suggestible === key)
      announce("Sugestão indisponível. Você pode escrever a resposta.");
  } finally {
    if (preparing === key) preparing = null;
    if (main.isConnected) schedule();
  }
}
function offered() {
  const s = thread?.suggestion;
  return (lab ? thread?.lab : thread?.live_control && !thread.blocked) &&
    thread?.operator &&
    !draft.dataset.review &&
    s &&
    !draft.value &&
    !dismissed.has(s.revision)
    ? s
    : null;
}
// Only the sealed live projection exposes both capabilities. A missing
// or incomplete mode must never expose the real send action.
function replyAvailable() {
  return (
    !!thread?.operator &&
    (lab
      ? thread.lab === true && thread.example_assigned === true
      : thread.lab !== true &&
        thread.live_control === true &&
        thread.can_reply === true &&
        thread.active === true &&
        thread.reply_mode === "ready" &&
        !thread.blocked)
  );
}
const uncertainText =
  "Ainda não conseguimos confirmar a entrega. Confira a conversa no WhatsApp antes de responder novamente.";
function canSend() {
  return (
    connected &&
    replyAvailable() &&
    drafts.get(selected)?.uncertain !==
      (offered()?.text || draft.value).trim() &&
    !sending &&
    !changing &&
    !pending &&
    !find.value &&
    (!draft.dataset.review ||
      draft.dataset.review === thread?.suggestion?.revision) &&
    (offered() || draft.value.trim())
  );
}
function compose() {
  if (!main.isConnected) return;
  controls();
  const data = thread;
  const op = !!data?.operator;
  const s = offered();
  const check = $("#check");
  $(".composer").hidden = !op || !!find.value;
  const editing = !!draft.dataset.review;
  $(".hintbar").hidden = !s && !editing;
  write(
    $(".hintbar span"),
    editing ? "Editando sugestão" : "Sugestão da Lívia",
  );
  if (s && suggestionShown !== s.revision) {
    if (suggestionShown !== null) reveal($(".hintbar span"), 110);
    suggestionShown = s.revision;
  } else if (!s && suggestionShown === null) suggestionShown = "";
  $("#edit").hidden = editing;
  draft.setAttribute(
    "aria-label",
    s
      ? "Sugestão da Lívia. Digite para começar outra resposta."
      : "Escrever uma resposta",
  );
  const title = editing ? "Descartar edição" : "Dispensar sugestão";
  $("#dismiss").title = title;
  $("#dismiss").setAttribute("aria-label", title);
  draft.placeholder =
    s?.text ||
    (preparing && preparing === data?.suggestible
      ? "Lívia está preparando uma sugestão…"
      : "") ||
    (lab
      ? "Mensagem"
      : data?.can_reply
        ? "Escreva uma resposta…"
        : "Escrever rascunho…");
  if (!find.value) draft.readOnly = sending;
  if (!lab && op) {
    write(
      $("#channel"),
      sending
        ? "Enviando pelo WhatsApp…"
        : data.blocked || data.reply_mode === "blocked"
          ? "Entrega em revisão. Confira o WhatsApp e não reenvie a mensagem."
          : !data.active && data.reply_mode
            ? "Não é possível enviar agora. Confira Conexões."
            : {
                take: "Assuma a conversa para responder por aqui.",
                personal_waiting: "Aguarde uma mensagem da cliente neste teste para responder.",
                other: "Outra pessoa assumiu esta conversa.",
                window:
                  "Já se passaram 24 horas. Aguarde uma nova mensagem do cliente.",
                ready: s
                  ? "A seta envia a sugestão. Digite para escrever do zero."
                  : "Enter para revisar · Shift + Enter para nova linha",
              }[data.reply_mode] || "Rascunho nesta aba",
    );
  }
  if (find.value) write($("#channel"), "Feche a busca para voltar à conversa.");
  check.hidden = !data?.chat.pending || !!find.value || !!s;
  if (data?.chat.pending) {
    const detail =
      data.suggestion?.verify ||
      (data.chat.technical
        ? "Confira o histórico com a equipe."
        : data.chat.appointment?.follow_up
          ? "A cliente escreveu depois do pedido. Confira a última mensagem."
          : data.chat.appointment
            ? "Veja as preferências em Detalhes e confira a agenda."
            : "Confira a solicitação com a equipe.");
    write(
      check,
      data.chat.reason === "Motivo desconhecido"
        ? "Leia a conversa para entender o que o cliente precisa."
        : [reason(data.chat), detail].filter(Boolean).join(" · "),
    );
  }
  if (
    !find.value &&
    draft.dataset.review &&
    draft.dataset.review !== data?.suggestion?.revision
  ) {
    check.hidden = false;
    check.textContent =
      "A conversa mudou. Mantivemos seu texto. Confira a última mensagem antes de continuar.";
    write($(".hintbar span"), "Texto a revisar");
    $("#edit").hidden = false;
    write($("#edit"), "Revisei");
  } else {
    write($("#edit"), "Editar");
  }
  $("#send").hidden = !replyAvailable() || !!find.value;
  $("#send").disabled = !reviewed() || !canSend();
  $("#send").title = !lab
    ? s
      ? "Enviar sugestão pelo WhatsApp"
      : "Revisar e enviar pelo WhatsApp"
    : s
      ? "Revisar sugestão na simulação"
      : "Revisar resposta na simulação";
  $("#send").setAttribute("aria-label", $("#send").title);
  if (op && !find.value && !CSS.supports("field-sizing", "content")) {
    draft.style.height = "auto";
    draft.style.height = draft.scrollHeight + "px";
  }
}
function appointmentDetails(order) {
  if (!order) return "";
  const fields = [
    ["Serviços", order.desired_service],
    ["Dia", order.preferred_day],
    ["Horário ou período", order.preferred_time],
    ["Profissional", order.professional_preference],
  ];
  return `<div class="appointment">
    <strong>Pedido a confirmar</strong>
    <small>Encaminhado em ${day(order.forwarded_at)} às ${time(order.forwarded_at)}</small>
    <dl>${fields
      .filter(([, value]) => value)
      .map(
        ([label, value]) =>
          `<dt>${label}</dt><dd><bdi>${safe(value)}</bdi></dd>`,
      )
      .join("")}</dl>
    <small>${
      order.follow_up
        ? "Há mensagens da cliente depois do pedido. Confira se algo mudou."
        : "Confira a agenda antes de confirmar com a cliente."
    }</small>
  </div>`;
}
function showThread(position, added = 0) {
  const c = thread.chat;
  $("#name").textContent = c.name;
  const mine =
    thread.operator &&
    (lab ? c.mine : thread.can_reply || thread.reply_mode === "window");
  $("#state").textContent = mine ? "Com você · Lívia pausada" : state(c);
  $("#channel").textContent =
    (lab ? "Demonstração · " : "") +
    (thread.operator
      ? lab
        ? thread.example_assigned
          ? "Sem envio pelo WhatsApp"
          : "Rascunho nesta aba"
        : "Rascunho salvo nesta aba"
      : "Somente leitura");
  draft.hidden = !thread.operator;
  draft.readOnly = !!find.value || sending;
  if (thread.operator && draft.dataset.id !== selected) {
    draft.dataset.id = selected;
    const saved = drafts.get(selected);
    draft.value = saved?.text || "";
    draft.dataset.review = saved?.review || "";
    if (saved?.uncertain) problem(uncertainText);
  }
  compose();
  const owner = c.owner
    ? c.owner + (mine ? " (você)" : "")
    : mine
      ? "Você"
      : c.automatic
        ? "Lívia"
        : thread.reply_mode === "other"
          ? "Outra pessoa da equipe"
          : "Responsável não informado";
  $("#context").innerHTML = `
    ${thread.operator && c.pending ? appointmentDetails(c.appointment) : ""}
    <strong>Responsável</strong><p>${safe(owner)}</p>
    <strong>Última atividade</strong><p>${day(c.at)} às ${time(c.at)}</p>
    ${c.reason ? `<strong>Motivo da pendência</strong><p>${safe(reason(c))}</p>` : ""}
    ${c.since ? `<strong>Em espera</strong><p id="waiting">${wait(c.since)}</p>` : ""}
    <strong>Atendimento da Lívia</strong><p>${c.paused || mine ? "Pausado nesta conversa" : c.automatic ? "Ativo" : c.pending ? "Aguardando a equipe" : c.manual ? "Modo manual" : "Indisponível"}</p>`;
  renderHistory(position, added);
}

// Keep the existing message nodes in place. Replacing the whole feed would
// clear browser selections on delivery updates and replay old animations.
function renderHistory(position, added) {
  const previous = feed.querySelector(".more");
  const focusHistory = previous && previous === document.activeElement;
  if (!thread.next) previous?.remove();
  const nodes = new Map([...feed.children].map((n) => [n.dataset.key, n]));
  let next = feed.firstElementChild;
  function place(key, tag, cls) {
    const node = nodes.get(key) || document.createElement(tag);
    nodes.delete(key);
    node.dataset.key = key;
    node.className = cls;
    if (node !== next) feed.insertBefore(node, next);
    next = node.nextElementSibling;
    return node;
  }
  if (thread.next)
    write(place("more", "button", "more"), "Mensagens anteriores");
  let date = "";
  newest = null;
  const follow =
    position?.end &&
    !document.hidden &&
    !$("article").inert &&
    !$("dialog").open;
  const messages = thread.items;
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i],
      d = day(m.at);
    if (date !== d) write(place("day:" + d, "div", "day"), d);
    date = d;
    const cls =
      m.author === "Cliente"
        ? ""
        : m.author === "Equipe"
          ? " out team"
          : " out";
    const node = place(m.id, "div", "bubble" + cls);
    if (!node.dataset.id) {
      node.dataset.id = m.id;
      node.append(
        document.createElement("b"),
        document.createTextNode(""),
        document.createElement("time"),
      );
      if (i < added && follow && m.author === "Cliente") reveal(node, 150);
    }
    write(node.firstChild, m.author);
    if (node.childNodes[1].data !== m.text) node.childNodes[1].data = m.text;
    write(
      node.lastChild,
      (m.delivery ? (statuses[m.delivery] || "Sem confirmação") + " · " : "") +
        time(m.at),
    );
    newest = node;
  }
  if (lab)
    (examples.get(selected) || []).forEach((x, index) => {
      if (!x.body.toLowerCase().includes(find.value.toLowerCase())) return;
      const node = place("example:" + index, "div", "bubble out team");
      if (!node.childNodes.length)
        node.innerHTML = `<b>Você · simulação</b>${safe(x.body)}<time>${time(x.at)}</time>`;
    });
  if (!newest && next === feed.firstElementChild)
    write(place("empty", "p", "empty"), "Nenhuma mensagem encontrada.");
  for (const node of nodes.values()) node.remove();
  if (added && !follow) newMessages(arrivals + added);
  restore(
    feed,
    added && !follow ? { ...position, end: false } : position,
    true,
  );
  atEnd = nearEnd();
  if (focusHistory) feed.focus({ preventScroll: true });
  markVisible();
}
function banner(text = "") {
  if ($("#alert").dataset.message === text) return;
  $("#alert").dataset.message = text;
  $("#alert").hidden = !text;
  $("#alert").innerHTML = text
    ? safe(text) + " <button>Atualizar</button>"
    : "";
}
function purge(expired = false) {
  if (expired) {
    drafts.clear();
    sessionStorage.removeItem("livia.drafts");
  }
  anchors.clear();
  dismissed.clear();
  for (const p of panels) {
    p.list = null;
    p.selected = null;
  }
  startThread(null);
  rows.replaceChildren();
  $("#count").textContent = "–";
}
const read = (query) => request("inbox", query);
async function page(query, old, more, run) {
  if (more && old?.next) {
    const next = await read({ ...query, cursor: old.cursor, after: old.next });
    return { ...old, items: old.items.concat(next.items), next: next.next };
  }
  const head =
    query.conversation && old?.fingerprint
      ? { head: old.items[0]?.id, fingerprint: old.fingerprint }
      : {};
  const data = await read({ ...query, ...head, cursor: old?.cursor });
  if (data.unchanged) return old;
  if (data.delta && old)
    return { ...data, items: data.items.concat(old.items), next: old.next };
  const target =
    query.conversation && !query.search
      ? anchors.get(query.conversation)?.id
      : null;
  while (
    data.next &&
    (data.items.length < (old?.items.length || 0) ||
      (target && !data.items.some((x) => x.id === target))) &&
    run === epoch
  ) {
    const next = await read({
      ...query,
      cursor: data.cursor,
      after: data.next,
    });
    data.items.push(...next.items);
    data.next = next.next;
  }
  return data;
}
function schedule(delay = 0, more = "") {
  if (!main.isConnected) return;
  const run = ++epoch;
  clearTimeout(timer);
  if (!document.hidden) timer = setTimeout(() => sync(run, more), delay);
}
async function sync(run, more) {
  const p = panelNow();
  try {
    const list = await page(
      { view: p.view, search: p.search },
      p.list,
      more === "list",
      run,
    );
    if (run !== epoch || !main.isConnected) return;
    if (await reconcile(list)) {
      if (run === epoch) schedule();
      return;
    }
    if (run !== epoch || !main.isConnected) return;
    if (!list.connected) {
      if (shortcut()) finishShortcut(false);
      purge();
      p.list = list;
      listView();
      banner();
      return;
    }
    if (
      (entry === "#mais-antiga" || entry === "#abrir") &&
      location.hash === entry
    ) {
      const item = list.items.find((c) => matchesShortcut(c, list));
      if (item) {
        p.list = list;
        listView();
        p.selected = item.id;
        startThread(item.id);
      } else finishShortcut(false);
    } else if (
      autoSelect &&
      !queue &&
      !small.matches &&
      !selected &&
      list.items.length
    ) {
      p.selected = list.items[0].id;
      startThread(p.selected);
    }
    // An unchanged list cursor certifies the full company seal and membership.
    // Only reuse the matching, already displayed history on an idle refresh.
    const reuse =
      connected &&
      !changing &&
      !pending &&
      !sending &&
      !more &&
      !find.value &&
      list === p.list &&
      list.snapshot &&
      thread?.cursor &&
      thread.chat.id === selected &&
      thread.snapshot === list.snapshot;
    let result = reuse
      ? thread
      : opened
        ? await page(
            { conversation: selected, search: find.value },
            thread,
            more === "feed",
            run,
          )
        : null;
    if (run !== epoch || !main.isConnected) return;
    if (
      result &&
      result.connected &&
      (result.chat.id !== selected ||
        result.company !== list.company ||
        result.lab !== list.lab)
    ) {
      purge();
      throw new Error("409");
    }
    if (result && !result.connected) {
      if (shortcut()) finishShortcut(false);
      purge();
      banner("Canal indisponível");
      return;
    }
    if (result && shortcut()) {
      const valid =
        matchesShortcut(result.chat, result) &&
        list.snapshot === result.snapshot;
      finishShortcut(valid);
      if (!valid) result = null;
    }
    if (result && list.snapshot !== result.snapshot) throw new Error("409");
    if (result !== thread || list !== p.list) remember();
    const position = thread
      ? find.value
        ? anchor(feed)
        : anchors.get(selected)
      : find.value
        ? null
        : anchors.get(selected);
    const changed =
      result !== thread &&
      (!thread ||
        result.cursor !== thread.cursor ||
        more === "feed" ||
        JSON.stringify(result.suggestion) !==
          JSON.stringify(thread.suggestion));
    connected = true;
    failures = 0;
    banner();
    const repaint = list !== p.list;
    const sameChat = thread && result && thread.chat.id === result.chat.id;
    const added =
      sameChat && changed && !more && !find.value && thread.items.length
        ? Math.max(
            0,
            result.items.findIndex((m) => m.id === thread.items[0].id),
          )
        : 0;
    if (sameChat && thread.cursor !== result.cursor && $("dialog").open) {
      $("dialog").close();
      problem("A conversa mudou. Confira o histórico e revise sua resposta.");
    }
    p.list = list;
    thread = result;
    if (repaint) listView();
    else if (queue && !opened) {
      const times = rows.querySelectorAll("time");
      times.forEach((el, i) => write(el, "Há " + wait(list.items[i].since)));
    }
    if (result && changed) showThread(position, added);
    if (result && !changed && result.chat.since && $("#waiting"))
      write($("#waiting"), wait(result.chat.since));
    if (result) {
      markVisible();
      compose();
      suggest();
    }
  } catch (e) {
    if (run !== epoch || !main.isConnected) return;
    if (shortcut()) {
      finishShortcut(false);
      listView();
    }
    connected = false;
    controls();
    $("#send").disabled = true;
    if (["401", "403"].includes(e.message)) {
      purge(true);
      return leave();
    }
    if (e.message === "404") {
      purge();
      banner("Conversa indisponível.");
      return;
    }
    if (e.message === "409") {
      banner("Histórico atualizado. Revendo a posição…");
      schedule(Math.min(5000, 350 * ++failures));
      return;
    }
    failures++;
    banner(
      pending
        ? "Ação ainda sem confirmação. Atualize para conferir."
        : "Sem conexão · últimos dados conhecidos",
    );
  } finally {
    if (run === epoch && main.isConnected)
      schedule(
        failures
          ? Math.min(30000, 5000 * 2 ** failures)
          : 5000 + Math.random() * 1000,
      );
  }
}
function navigate() {
  if (!main.isConnected) return;
  remember();
  queue = ["#pendencias", "#mais-antiga"].includes(location.hash);
  const p = panelNow();
  $("#search").value = p.search;
  $("#filter").innerHTML = (
    queue
      ? ["queue", "clients", "technical"]
      : ["all", "auto", "pending", "paused"]
  )
    .map((v) => `<option value="${v}">${filters[v]}</option>`)
    .join("");
  $("#filter").value = p.view;
  startThread(!queue && !small.matches ? p.selected : null);
  listView();
  schedule();
}
$("#queue").onclick = () => {
  if (queue && opened) $("#back").click();
  else location.hash = "pendencias";
};
$("#all").onclick = () => (location.hash = "conversas");
window.addEventListener("hashchange", () => {
  requested = null;
  entry = location.hash;
  if (shortcut()) {
    autoSelect = false;
    panels.forEach((p) => {
      p.selected = null;
    });
  }
  navigate();
});
$("#alert").onclick = () => schedule();
$("#filter").onchange = $("#search").oninput = () => {
  const p = panelNow();
  p.search = $("#search").value;
  p.view = $("#filter").value;
  p.anchor = null;
  p.list = null;
  listView();
  schedule(200);
};
rows.onclick = (e) => {
  const id = e.target.closest(".row")?.dataset.id;
  if (!id) {
    if (e.target.closest(".more")) schedule(0, "list");
    return;
  }
  remember();
  panelNow().selected = id;
  startThread(id);
  listView();
  schedule();
  $("#lookup").focus();
};
$("#back").onclick = () => {
  remember();
  startThread(null);
  listView();
  schedule();
  const row = [...rows.children].find(
    (n) => n.dataset.id === panelNow().selected,
  );
  (row || $("#search")).focus({ preventScroll: true });
};
$("#details").onclick = () => {
  details = !details;
  layout();
  if (details) {
    reveal($("aside"), 180, 4);
    $("#close").focus();
  }
};
$("#close").onclick = () => {
  details = false;
  layout();
  markVisible();
  compose();
  $("#details").focus();
};
$("#lookup").onclick = () => {
  remember();
  find.hidden = !find.hidden;
  find.value = "";
  $("#lookup").setAttribute("aria-expanded", String(!find.hidden));
  if (!find.hidden) find.focus();
  else {
    $("#lookup").focus();
    find.oninput();
  }
};
find.oninput = () => {
  newMessages(0);
  newest = null;
  draft.readOnly = true;
  thread = null;
  $("#controls").hidden = true;
  $("#send").disabled = true;
  $("#send").hidden = true;
  $(".hintbar").hidden = true;
  draft.placeholder = "Mensagem";
  feed.innerHTML = '<p role="status">Buscando…</p>';
  schedule(180);
};
draft.oninput = () => {
  // Keep provenance even when clearing with the keyboard. Undo must not
  // promote an expired suggestion to an independent draft.
  const follow = atEnd || nearEnd();
  compose();
  if (follow) feed.scrollTop = feed.scrollHeight;
  if (selected && thread?.operator && sessionKey) {
    const previous = drafts.get(selected);
    drafts.set(selected, {
      text: draft.value,
      review: draft.dataset.review,
      uncertain: previous?.uncertain,
    });
    persistDrafts();
  }
};
function persistDrafts() {
  try {
    sessionStorage.setItem(
      "livia.drafts",
      JSON.stringify({ sessionKey, items: [...drafts] }),
    );
  } catch {
    announce("Rascunho mantido na memória desta página.");
  }
}
feed.onclick = (e) => {
  if (e.target.closest(".more")) schedule(0, "feed");
};
$("#edit").onclick = () => {
  if (
    draft.dataset.review &&
    draft.dataset.review !== thread?.suggestion?.revision
  ) {
    if (!connected || !reviewed()) return latest();
    // The operator has reviewed the changes and now owns this text.
    dismissed.add(draft.dataset.review);
    delete draft.dataset.review;
    draft.oninput();
    draft.focus();
    return;
  }
  const s = offered();
  if (!s || !connected) return;
  draft.dataset.review = s.revision;
  draft.value = s.text;
  draft.oninput();
  draft.focus();
  draft.setSelectionRange(draft.value.length, draft.value.length);
};
$("#dismiss").onclick = () => {
  const s = offered();
  if (draft.dataset.review) {
    dismissed.add(draft.dataset.review);
    clearEditor();
    draft.oninput();
  } else if (s) dismissed.add(s.revision);
  else return;
  compose();
  draft.focus();
};
draft.onkeydown = (e) => {
  if (
    e.key === "Enter" &&
    !e.shiftKey &&
    !e.isComposing &&
    !$("#send").hidden
  ) {
    e.preventDefault();
    if (draft.value.trim()) $("#send").click();
  }
};
function confirmReply() {
  if (!thread?.operator || !reviewed() || !canSend() || document.hidden) return;
  const modal = $("dialog");
  if (modal.open) return;
  const simulation = lab;
  const offer = offered();
  const form = {
    conversation: selected,
    cursor: thread.cursor,
    text: offer?.text || draft.value,
    confirmed: true,
    operation: crypto.randomUUID().replaceAll("-", ""),
    ...(offer && !simulation ? { suggestion_revision: offer.revision } : {}),
  };
  if (
    new TextEncoder().encode(form.text).length > 6500 ||
    new TextEncoder().encode(JSON.stringify(form)).length > 8192
  )
    return announce("Texto muito extenso. Reduza a mensagem.");
  const submit = async () => {
    if (modal.open) modal.close();
    if (
      !main.isConnected ||
      simulation !== lab ||
      document.hidden ||
      !reviewed() ||
      !canSend() ||
      form.conversation !== selected ||
      form.cursor !== thread?.cursor ||
      form.text !== (offered()?.text || draft.value) ||
      offer?.revision !== offered()?.revision
    )
      return announce("A conversa mudou. Confira o histórico.");
    if (simulation) return simulateReply();
    sending = true;
    compose();
    try {
      const result = await request("real/inbox/reply", form);
      if (!verifyReceipt(result, form)) throw new Error("unknown");
      if (offer) dismissed.add(offer.revision);
      if (selected === form.conversation && draft.value === form.text) {
        drafts.delete(form.conversation);
        problem();
        clearEditor();
        draft.oninput();
      } else if (drafts.get(form.conversation)?.text === form.text) {
        drafts.delete(form.conversation);
        if (sessionKey) persistDrafts();
      }
      announce("Resposta aceita para envio. Acompanhe a entrega no histórico.");
    } catch (e) {
      if (main.isConnected) {
        const uncertain =
          !["409", "422"].includes(e.message) &&
          e.detail !== "authority_unavailable";
        if (uncertain) {
          const current = drafts.get(form.conversation);
          if (offer) {
            dismissed.add(offer.revision);
            drafts.set(form.conversation, {
              ...current,
              text: current?.text || "",
              uncertain: form.text.trim(),
            });
            persistDrafts();
          } else if (current?.text === form.text) {
            current.uncertain = form.text.trim();
            persistDrafts();
          }
        }
        const notice = selected === form.conversation ? problem : announce;
        notice(
          e.detail === "authority_unavailable"
            ? "Envio indisponível. Confira a conexão e os limites do canal."
            : e.message === "409"
              ? "A conversa mudou. Revise o histórico antes de enviar."
              : e.message === "422"
                ? "Revise o texto da mensagem."
                : uncertainText,
        );
      }
    } finally {
      sending = false;
      connected = false;
      if (main.isConnected) {
        compose();
        schedule();
      }
    }
  };
  // The green arrow accepts an unchanged, reviewed suggestion in one click.
  // Hand-written and edited messages keep the existing confirmation.
  if (offer && !simulation) return submit();
  modal.innerHTML = `<h2 id="return-title">${simulation ? "Revisar simulação" : "Enviar pelo WhatsApp?"}</h2>
    <p>Para <strong>${safe(thread.chat.name)}</strong> · ${safe(thread.company)}</p>
    <div class="reply-preview" tabindex="0" dir="auto"></div>
    <p>${simulation ? "Só você verá esta resposta nesta aba. Nada será enviado ao WhatsApp." : "A Lívia continuará pausada nesta conversa."}</p>
    <div class="line"><button autofocus>Cancelar</button><button class="primary">${simulation ? "Simular envio" : "Enviar agora"}</button></div>`;
  modal.querySelector(".reply-preview").textContent = form.text;
  modal.querySelector("button").onclick = () => modal.close();
  modal.querySelector(".primary").onclick = submit;
  modal.showModal();
}
$("#send").onclick = confirmReply;
async function simulateReply() {
  const s = offered(),
    id = selected,
    original = draft.value,
    token = thread?.cursor;
  if (
    !lab ||
    !thread?.example_assigned ||
    !reviewed() ||
    !canSend() ||
    !connected ||
    !thread?.operator ||
    sending ||
    changing ||
    find.value
  )
    return;
  const body = s?.text || original;
  if (!body.trim()) return;
  sending = true;
  compose();
  try {
    const fresh = await read({ conversation: id });
    if (
      selected !== id ||
      !reviewed() ||
      (draft.dataset.review &&
        draft.dataset.review !== fresh.suggestion?.revision) ||
      !fresh.operator ||
      !fresh.lab ||
      !fresh.example_assigned ||
      fresh.cursor !== token ||
      !connected ||
      document.hidden ||
      draft.value !== original ||
      thread?.cursor !== token ||
      (s &&
        (s.revision !== fresh.suggestion?.revision ||
          s.text !== fresh.suggestion?.text ||
          s.verify !== fresh.suggestion?.verify ||
          s.revision !== offered()?.revision))
    ) {
      if (thread?.chat.id === id) {
        thread = {
          ...thread,
          cursor: undefined,
          suggestion: null,
          example_assigned: false,
        };
        connected = false;
      }
      announce("A conversa mudou. Confira o histórico.");
      return;
    }
    if (thread.suggestion) dismissed.add(thread.suggestion.revision);
    if (!examples.has(id)) examples.set(id, []);
    examples.get(id).push({ at: Date.now(), body });
    clearEditor();
    draft.oninput();
    showThread(null);
    draft.focus();
  } catch {
    if (main.isConnected) announce("Sem confirmação. Revise a conversa.");
  } finally {
    sending = false;
    compose();
    schedule();
  }
}
document.addEventListener("visibilitychange", () => {
  if (!main.isConnected) return;
  connected = false;
  controls();
  $("#send").disabled = true;
  schedule();
});
window.addEventListener("pagehide", () => {
  clearTimeout(timer);
  epoch++;
  drafts.clear();
});
window.visualViewport?.addEventListener(
  "resize",
  () => (document.body.style.height = visualViewport.height + "px"),
);
narrow.onchange = () => {
  details = !narrow.matches;
  layout();
};
small.onchange = () => {
  layout();
  schedule();
};
document.addEventListener("keydown", (e) => {
  if (!main.isConnected) return;
  if ($("dialog").open || e.key !== "Escape") return;
  if (!find.hidden && document.activeElement === find) $("#lookup").click();
  else if (details && opened) $("#close").click();
  else if (!find.hidden) $("#lookup").click();
  else if (opened && (small.matches || queue)) $("#back").click();
});
async function initialize() {
  const token = sessionStorage.getItem("livia.pilot");
  if (!signedIn || !token) return location.replace("/");
  sessionKey = await sessionFingerprint();
  try {
    const saved = JSON.parse(sessionStorage.getItem("livia.drafts") || "null");
    if (saved?.sessionKey === sessionKey) {
      for (const [id, text] of saved.items) drafts.set(id, text);
    } else sessionStorage.removeItem("livia.drafts");
  } catch {
    sessionStorage.removeItem("livia.drafts");
  }
  navigate();
}
initialize();
