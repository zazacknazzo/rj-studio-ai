import { main, request, safe, leave, signedIn, announce } from "./ui.js";

const $ = (s) => document.querySelector(s);
const small = matchMedia("(max-width:850px)");
const narrow = matchMedia("(max-width:1150px)");
const filters = {
  all: "Todas",
  auto: "Com a Lívia",
  pending: "Precisam de atenção",
  paused: "Pausadas pela equipe",
  queue: "Todas",
  clients: "Clientes",
  technical: "Incidentes técnicos",
};
const statuses = {
  conflict: "Entrega em revisão",
  accepted: "Aceita pelo provedor",
  accepted_legacy: "Aceita pelo provedor",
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
const time = (at) =>
  new Date(at).toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });
const day = (at) => new Date(at).toLocaleDateString("pt-BR");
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
      ? "Revisão técnica"
      : c.paused
        ? "Pausada pela equipe"
        : c.pending
          ? "Aguardando equipe"
          : c.automatic
            ? "Com a Lívia"
            : "Automação indisponível";
const panel = () => ({
  search: "",
  view: "all",
  list: null,
  selected: null,
  anchor: null,
});
const panels = [panel(), { ...panel(), view: "queue" }];
let queue = location.hash === "#pendencias",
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
  $("article").inert = show && details && narrow.matches;
  $("#all").classList.toggle("on", !queue);
  $("#queue").classList.toggle("on", queue);
  $("section").classList.toggle("queue", queue);
  $("h1").textContent = queue ? "Pendências" : "Conversas";
}
function listView() {
  const p = panelNow(),
    data = p.list;
  layout();
  if (!data) {
    rows.innerHTML = '<p class="pad">Carregando…</p>';
    return;
  }
  lab = !!data.lab;
  $("#company").textContent = data.company;
  $("#home").hidden = lab;
  $("#count").textContent = data.pending ?? "–";
  $("#source").textContent =
    (lab ? "Homologação · dados sintéticos" : "WhatsApp · " + data.company) +
    (queue ? " · Maior espera primeiro" : "") +
    (data.total != null ? " · " + data.total : "");
  if (!data.connected) {
    rows.innerHTML =
      '<p class="pad">Canal indisponível. Confira Conexões no painel.</p>';
    return;
  }
  const focus =
    rows.contains(document.activeElement) && document.activeElement.dataset.id;
  rows.innerHTML =
    data.items
      .map(
        (
          c,
          i,
        ) => `<button class="row ${opened && selected === c.id ? "on" : ""}" data-id="${safe(c.id)}">
 ${queue ? "" : `<span class="avatar v${Number(c.name.slice(-1)) % 4}" aria-hidden="true">${safe(c.name.slice(-2))}</span>`}
 <span class="grow"><span class="line"><b class="grow">${safe(c.name)}</b>
 ${queue ? "" : `<time>${day(c.at) === day(Date.now()) ? time(c.at) : day(c.at).slice(0, 5)}</time>`}</span>
 <span class="clip">${c.delivery ? safe(statuses[c.delivery] || "Saída") + " · " : ""}${safe(c.preview)}</span>
 <small>${safe(state(c))}${!queue && c.reason ? " · " + safe(c.reason) : ""}</small></span>
 ${queue ? `<time>${wait(c.since)}</time><span class="tag">${safe(c.reason)}</span><span>Abrir ›</span>` : ""}</button>`,
      )
      .join("") ||
    '<p class="pad">Nenhum resultado. Confira os filtros e a busca.</p>';
  if (data.next)
    rows.insertAdjacentHTML(
      "beforeend",
      '<button class="more">Mais contatos</button>',
    );
  restore(rows, p.anchor);
  if (focus)
    [...rows.children]
      .find((n) => n.dataset.id === focus)
      ?.focus({ preventScroll: true });
}
function startThread(id) {
  if ($("dialog").open) $("dialog").close();
  seenLatest = null;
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
  const last = [...feed.querySelectorAll("[data-id]")].at(-1);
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
  $("#act").hidden = !action;
  if ((action || data?.example_assigned) && !reviewed()) {
    $("#act").textContent = "Ver última";
    $("#act").disabled = changing || sending;
    $("#guidance").textContent =
      "Confira a mensagem mais recente antes de agir.";
    return;
  }
  $("#act").textContent = changing ? "Aguarde…" : labels[action] || "";
  $("#act").disabled =
    !connected || changing || sending || !!pending || cooldown;
  $("#guidance").textContent = pending
    ? "Conferindo o recibo da ação…"
    : data?.blocked
      ? "Revisão técnica necessária. Resolução e devolução bloqueadas."
      : guidance[action] ||
        "Atendimento com " + (data?.chat.owner || "a equipe") + ".";
}
feed.addEventListener("scroll", () => {
  markVisible();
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
        conversation: form.conversation,
        operation: form.operation,
      });
      if (!verifyReceipt(result, form)) throw new Error("409");
      announce(
        {
          take: "Atendimento assumido. A Lívia está pausada.",
          resolve: "Pendência resolvida. A conversa permanece pausada.",
          return: "Conversa devolvida para novas mensagens.",
        }[form.action],
      );
    } catch (e) {
      if (main.isConnected)
        announce(
          e.message === "409"
            ? "A conversa mudou. Confira o histórico."
            : "Sem confirmação. Confira o estado antes de agir novamente.",
        );
    } finally {
      changing = false;
      connected = false;
      cooldown = true;
      setTimeout(() => {
        cooldown = false;
        controls();
      }, 900);
      compose();
      schedule();
    }
    return;
  }
  const key = receiptKey(data.scope);
  try {
    sessionStorage.setItem(key, JSON.stringify(form));
  } catch {
    return announce("Não foi possível guardar a chave. Ação cancelada.");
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
        : "Sem confirmação. Conferindo o recibo…",
    );
  } finally {
    connected = false;
    changing = false;
    cooldown = true;
    setTimeout(() => {
      cooldown = false;
      controls();
    }, 750);
    compose();
    schedule();
  }
}
$("#act").onclick = (e) => {
  if (e.detail > 1) return;
  if (!reviewed()) {
    [...feed.querySelectorAll("[data-id]")]
      .at(-1)
      ?.scrollIntoView({ block: "end" });
    markVisible();
    compose();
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
      "A pendência será encerrada. A conversa continuará pausada.",
      "Resolver",
    ],
    return: [
      "Devolver à Lívia?",
      "A Lívia atenderá apenas mensagens novas. As anteriores não serão reenviadas.",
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
    if (data.cursor !== thread?.cursor)
      return announce("A conversa mudou. Confira o histórico.");
    change(data);
  };
  modal.showModal();
};
function offered() {
  const s = thread?.suggestion;
  return thread?.operator &&
    !draft.dataset.review &&
    s &&
    !draft.value &&
    !dismissed.has(s.revision)
    ? s
    : null;
}
function canSend() {
  return (
    connected &&
    (lab || (thread?.live_control && thread.can_reply)) &&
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
  $(".composer").hidden = !op;
  const editing = !!draft.dataset.review;
  $(".hintbar").hidden = !s && !editing;
  $(".hintbar span").textContent = editing
    ? "Editando sugestão"
    : "✧ Sugestão da Lívia";
  $("#edit").hidden = editing;
  const title = editing ? "Descartar edição" : "Dispensar sugestão";
  $("#dismiss").title = title;
  $("#dismiss").setAttribute("aria-label", title);
  draft.placeholder =
    s?.text ||
    (lab
      ? "Mensagem"
      : data?.can_reply
        ? "Escreva uma resposta…"
        : "Escrever rascunho…");
  if (!lab && !find.value) draft.readOnly = sending;
  if (!lab && op) {
    $("#channel").textContent = sending
      ? "Enviando pelo WhatsApp…"
      : !data.active && data.reply_mode
        ? "Canal indisponível para envio"
        : {
            take: "Assuma a conversa para responder por aqui.",
            other: "Outro operador assumiu esta conversa.",
            blocked: "Entrega em revisão. Não reenvie a mensagem.",
            window:
              "Janela de 24 h fechada. Aguarde uma nova mensagem do cliente.",
            ready:
              "WhatsApp real · Enter para revisar · Shift + Enter para nova linha",
          }[data.reply_mode] || "Rascunho local nesta aba";
  }
  check.hidden = !data?.chat.pending;
  if (data?.chat.pending) {
    const detail =
      data.suggestion?.verify ||
      (data.chat.technical
        ? "Revise o registro antes de agir."
        : "Confira a solicitação com a equipe.");
    check.textContent = data.chat.reason + " · " + detail;
  }
  if (
    draft.dataset.review &&
    draft.dataset.review !== data?.suggestion?.revision
  ) {
    check.hidden = false;
    check.textContent =
      "Sugestão desatualizada. Use × para descartar a edição e começar de novo.";
  }
  $("#send").hidden = !(op && (lab ? data.example_assigned : data?.can_reply));
  $("#send").disabled = !reviewed() || !canSend();
  $("#send").title = !lab
    ? "Revisar e enviar pelo WhatsApp"
    : s
      ? "Enviar sugestão na simulação"
      : "Enviar na simulação";
  $("#send").setAttribute("aria-label", $("#send").title);
  if (!CSS.supports("field-sizing", "content")) {
    draft.style.height = "auto";
    draft.style.height = draft.scrollHeight + "px";
  }
}
function showThread(position) {
  const c = thread.chat;
  $("#name").textContent = c.name;
  const mine = thread.operator && (lab ? c.mine : thread.can_reply);
  $("#state").textContent = mine ? "Com você · Lívia pausada" : state(c);
  $("#channel").textContent =
    (lab ? "Homologação · dados sintéticos · " : "") +
    (thread.operator
      ? lab
        ? thread.example_assigned
          ? "Envio simulado nesta aba"
          : "Rascunho local"
        : "Rascunho local nesta aba"
      : "Somente leitura");
  draft.hidden = !thread.operator;
  draft.readOnly = false;
  if (thread.operator && draft.dataset.id !== selected) {
    draft.dataset.id = selected;
    const saved = drafts.get(selected);
    draft.value = saved?.text || "";
    draft.dataset.review = saved?.review || "";
  }
  compose();
  $("#context").innerHTML = `<strong>Automação</strong><p>${safe(state(c))}</p>
 <strong>Última atividade</strong><p>${day(c.at)} às ${time(c.at)}</p>
 <strong>Motivo da pausa</strong><p>${safe(c.reason || (c.paused ? "Controle manual" : "Sem pendência registrada"))}</p>
 ${c.since ? `<strong>Em espera</strong><p id="waiting">${wait(c.since)}</p>` : ""}
 <strong>Responsável</strong><p>${c.owner ? safe(c.owner) + (mine ? " (você)" : "") : mine ? "Você" : c.automatic ? "Lívia" : "Sem atribuição individual registrada"}</p>`;
  let date = "";
  feed.innerHTML =
    (thread.next ? '<button class="more">Mensagens anteriores</button>' : "") +
    ([...thread.items]
      .reverse()
      .map((m) => {
        const d = day(m.at),
          sep = date === d ? "" : `<div class="day">${d}</div>`;
        date = d;
        return (
          sep +
          `<div data-id="${safe(m.id)}" class="bubble ${m.author === "Cliente" ? "" : m.author === "Equipe" ? "out team" : "out"}"><b>${safe(m.author)}</b>${safe(m.text)}<time>${m.delivery ? safe(statuses[m.delivery] || "Sem confirmação") + " · " : ""}${time(m.at)}</time></div>`
        );
      })
      .join("") || "<p>Nenhuma mensagem encontrada.</p>") +
    (lab
      ? (examples.get(selected) || [])
          .filter((x) =>
            x.body.toLowerCase().includes(find.value.toLowerCase()),
          )
          .map(
            (x) =>
              '<div class="bubble out team"><b>Você · simulação</b>' +
              safe(x.body) +
              "<time>" +
              time(x.at) +
              "</time></div>",
          )
          .join("")
      : "");
  restore(feed, position, true);
  markVisible();
}
function banner(text = "") {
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
      purge();
      p.list = list;
      listView();
      banner();
      return;
    }
    if (!queue && !small.matches && !selected && list.items.length) {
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
    const result = reuse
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
    if (result && !result.connected) {
      purge();
      banner("Canal indisponível");
      return;
    }
    if (result && list.snapshot !== result.snapshot) throw new Error("409");
    remember();
    const position = thread
      ? anchor(feed)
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
    const repaint = list !== p.list || queue;
    p.list = list;
    thread = result;
    if (repaint) listView();
    if (result && changed) showThread(position);
    if (result && !changed && result.chat.since && $("#waiting"))
      $("#waiting").textContent = wait(result.chat.since);
    if (result) {
      markVisible();
      compose();
    }
  } catch (e) {
    if (run !== epoch || !main.isConnected) return;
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
        ? "Sem confirmação. Atualize para consultar o recibo."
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
  queue = location.hash === "#pendencias";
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
$("#queue").onclick = () => (location.hash = "pendencias");
$("#all").onclick = () => (location.hash = "conversas");
window.addEventListener("hashchange", navigate);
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
  $("#search").focus();
};
$("#details").onclick = () => {
  details = !details;
  layout();
  if (details) $("#close").focus();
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
  if (!find.hidden) find.focus();
  else find.oninput();
};
find.oninput = () => {
  draft.readOnly = true;
  thread = null;
  $("#controls").hidden = true;
  $("#send").disabled = true;
  $(".hintbar").hidden = true;
  draft.placeholder = "Mensagem";
  feed.textContent = "Buscando…";
  schedule(180);
};
draft.oninput = () => {
  // Keep provenance even when clearing with the keyboard. Undo must not
  // promote an expired suggestion to an independent draft.
  const follow =
    anchor(feed).end ||
    (reviewed() &&
      feed.scrollHeight - feed.scrollTop - feed.clientHeight < 100);
  compose();
  if (follow) feed.scrollTop = feed.scrollHeight;
  if (selected && thread?.operator && sessionKey) {
    drafts.set(selected, { text: draft.value, review: draft.dataset.review });
    try {
      sessionStorage.setItem(
        "livia.drafts",
        JSON.stringify({ sessionKey, items: [...drafts] }),
      );
    } catch {
      announce("Rascunho mantido na memória desta página.");
    }
  }
};
feed.onclick = (e) => {
  if (e.target.closest(".more")) schedule(0, "feed");
};
$("#edit").onclick = () => {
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
  const form = {
    conversation: selected,
    cursor: thread.cursor,
    text: draft.value,
    confirmed: true,
    operation: crypto.randomUUID().replaceAll("-", ""),
  };
  if (
    new TextEncoder().encode(form.text).length > 6500 ||
    new TextEncoder().encode(JSON.stringify(form)).length > 8192
  )
    return announce("Texto muito extenso. Reduza a mensagem.");
  modal.innerHTML = `<h2 id="return-title">Enviar pelo WhatsApp?</h2>
    <p>Para <strong>${safe(thread.chat.name)}</strong> · ${safe(thread.company)}</p>
    <div class="reply-preview" tabindex="0" dir="auto"></div>
    <p>A Lívia continuará pausada nesta conversa.</p>
    <div class="line"><button autofocus>Cancelar</button><button class="primary">Enviar agora</button></div>`;
  modal.querySelector(".reply-preview").textContent = form.text;
  modal.querySelector("button").onclick = () => modal.close();
  modal.querySelector(".primary").onclick = async () => {
    modal.close();
    if (
      !main.isConnected ||
      lab ||
      document.hidden ||
      !reviewed() ||
      !canSend() ||
      form.conversation !== selected ||
      form.cursor !== thread?.cursor ||
      form.text !== draft.value
    )
      return announce("A conversa mudou. Confira o histórico.");
    sending = true;
    compose();
    try {
      const result = await request("real/inbox/reply", form);
      if (!verifyReceipt(result, form)) throw new Error("unknown");
      if (selected === form.conversation && draft.value === form.text) {
        clearEditor();
        draft.oninput();
      } else if (drafts.get(form.conversation)?.text === form.text) {
        drafts.delete(form.conversation);
        if (sessionKey)
          sessionStorage.setItem(
            "livia.drafts",
            JSON.stringify({ sessionKey, items: [...drafts] }),
          );
      }
      announce(
        "Resposta aceita pelo provedor. Acompanhe a entrega no histórico.",
      );
    } catch (e) {
      if (main.isConnected)
        announce(
          e.detail === "authority_unavailable"
            ? "Envio indisponível. Confira a conexão e os limites do canal."
            : e.message === "409"
              ? "A conversa mudou. Revise o histórico antes de enviar."
              : e.message === "422"
                ? "Revise o texto da mensagem."
                : "Sem confirmação. Confira o histórico antes de enviar novamente.",
        );
    } finally {
      sending = false;
      connected = false;
      if (main.isConnected) {
        compose();
        schedule();
      }
    }
  };
  modal.showModal();
}
$("#send").onclick = async () => {
  if (!lab) return confirmReply();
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
};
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
  if (details && opened) $("#close").click();
  else if (!find.hidden) $("#lookup").click();
  else if (opened && (small.matches || queue)) $("#back").click();
});
async function initialize() {
  const token = sessionStorage.getItem("livia.pilot");
  if (!signedIn || !token) return location.replace("/");
  const hash = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(token),
  );
  sessionKey = Array.from(new Uint8Array(hash)).join("-");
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
