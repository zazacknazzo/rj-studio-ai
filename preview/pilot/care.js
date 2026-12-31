import {
  main,
  sessionFingerprint,
  skeleton,
  request,
  safe as s,
  icon as i,
  dialog,
  announce,
  explain,
  feedback,
  modal,
} from "./ui.js";
import { editProfile, editField, editLead, linkProfile } from "./crm-forms.js";
import { customerDetail, memoryAction } from "./care-profile.js";
import { status as visitStatus, time as visitTime } from "./agenda-grid.js";
import { contactPhone as phone } from "./agenda-review.js";

const small = matchMedia("(max-width:759px)");
const uid = () => crypto.randomUUID().replaceAll("-", "");
const tidy = (text) =>
  String(text ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
const day = (iso) =>
  iso.slice(0, 10).split("-").reverse().slice(0, 2).join("/");
const opt = (v, text, value) =>
  `<option value="${s(v)}" ${v === value ? "selected" : ""}>${s(text)}</option>`;
const name = (p) => p.name || "Contato sem nome";
const titles = {
  inicio: "Início",
  clientes: "Clientes",
  pendencias: "Pendências",
  conversas: "Conversas",
};
const labels = {
  customer: "Cliente",
  personal: "Pessoal",
  supplier: "Fornecedor",
  spam: "Spam",
};
const modes = {
  other: "Outra pessoa assumiu a conversa.",
  optout: "A cliente pediu para não receber mensagens.",
  window: "Prazo para resposta encerrado.",
  blocked: "Resposta bloqueada. Confira o atendimento e as entregas antes de continuar.",
  offline: "A Lívia só pode responder durante um teste ativo.",
};
const personal = (chat) =>
  chat?.reply_mode === "personal" || chat?.reply_mode === "personal_waiting";
const blank = (title, note = "") =>
  `<div class="care-blank">${i("check")}<h2>${s(title)}</h2><p>${s(note)}</p></div>`;
const badge = (p, big = "") => {
  const pieces = name(p).trim().split(/\s+/);
  const initials = pieces[0]
    ? (pieces[0][0] + (pieces.length > 1 ? pieces.at(-1)[0] : "")).toUpperCase()
    : "?";
  return `<span aria-hidden="true" class="care-face ${big} hue${name(p).charCodeAt(0) % 5}">${s(initials)}</span>`;
};
const byStatus = {
  auto: "Com a Lívia",
  waiting: "Aguardando",
  human: "Com a equipe",
  blocked: "Em revisão",
};
const launch = (type, id = "") =>
  `#${type}${id ? "/" + encodeURIComponent(id) : ""}`;
const act = (cmd, text, img = "", extra = "") =>
  `<button type="button" data-care="${cmd}" ${extra}>${img ? i(img) : ""}${text}</button>`;
const link = (href, text, img = "", cls = "") =>
  `<a class="care-link ${cls}" href="${s(href)}">${img ? i(img) : ""}${text}</a>`;
const sign = `<svg class="care-sign" viewBox="0 0 60 54" aria-hidden="true">
  <path d="M5 42C31 34 55 1 39 1 24 1 9 40 22 50 32 58 49 44 55 29 44 45 33 51 27 47 17 40 29 4 39 4 49 4 29 32 4 40Z"/>
  <circle cx="53" cy="19" r="3.6"/></svg>`;
const batch = 60;
const workspace = "livia.care.d52";
const defaultFilter = (section) => section === "pendencias" ? "today" : "all";
const freshList = (section) => ({ query: "", filter: defaultFilter(section), limit: batch });
const selectHint = () => blank("Selecione uma pessoa", "Escolha um resultado para ver os detalhes.");

export function desk(refresh) {
  const drafts = new Map(),
    states = {},
    profileTabs = new Map(),
    positions = new Map();
  let data,
    q,
    page,
    target,
    selected,
    active = false,
    offline = false,
    busy = false,
    notice = "",
    focusBack,
    returnLink,
    reviewTask;
  let people,
    byChat,
    chats,
    taskGroups,
    searchTimer,
    available = [],
    filtered = [],
    navigate = false,
    epoch = 0;
  const $ = (sel) => main.querySelector(sel);
  // Session data carries no permissions. Reconcile against the authorized
  // snapshot before restoring any draft, including after a reload.
  const session = sessionStorage.getItem("livia.pilot");
  let fingerprint, latest, restoring = true;
  function save() {
    if (!main.isConnected || !fingerprint || sessionStorage.getItem("livia.pilot") !== session) return;
    try {
      const notes = [...drafts].filter(([, d]) => d.text || d.dismiss || d.uncertain);
      sessionStorage.setItem(workspace, JSON.stringify({
        fingerprint, states, notes,
        positions: [...positions].slice(-150),
        tabs: [...profileTabs].slice(-100),
      }));
    } catch {
      // Storage may be full. Keep edits in memory, never restore an older copy.
      sessionStorage.removeItem(workspace);
      fingerprint = null;
      announce("Sem espaço nesta aba. Copie o rascunho antes de recarregar.");
    }
  }
  function sync(snapshot) {
    latest = snapshot;
    if (restoring) return;
    const visible = new Map((snapshot?.queue ? snapshot.chats : []).map((c) => [c.id, c]));
    for (const [id, d] of drafts) {
      const c = visible.get(id);
      if (!c || c.customer !== d.customer || ["other", "optout"].includes(c.reply_mode))
        drafts.delete(id);
    }
    if (!snapshot?.queue) {
      positions.clear();
      profileTabs.clear();
      for (const section of Object.keys(states)) delete states[section];
    }
    save();
  }
  sessionFingerprint().then((key) => {
    fingerprint = key;
    const old = JSON.parse(sessionStorage.getItem(workspace) || "null");
    if (!old || old.fingerprint !== key) return;
    for (const section of Object.keys(titles)) {
      const st = old.states?.[section];
      if (typeof st?.query === "string" && typeof st.filter === "string")
        states[section] = { ...freshList(section), ...st };
    }
    for (const [id, d] of old.notes)
      if (typeof d.text === "string")
        drafts.set(id, { ...d, own: true, text: d.uncertain?.text || d.text });
    for (const [key, pos] of old.positions) positions.set(key, pos);
    for (const [id, tab] of old.tabs)
      if (["Resumo", "Visitas", "Oportunidades", "Memórias"].includes(tab)) profileTabs.set(id, tab);
  }).catch(() => {
    sessionStorage.removeItem(workspace);
  }).finally(() => {
    restoring = false;
    if (latest) sync(latest);
    if (active) render();
  });
  window.addEventListener("pagehide", () => {
    // A revoked grant clears the workspace before forcing a reload.
    if (!sessionStorage.getItem(workspace)) return;
    capture();
    save();
  }, { capture: true });
  const now = (at) =>
    new Date(at).toLocaleTimeString("pt-BR", {
      timeZone: q.zone,
      hour: "2-digit",
      minute: "2-digit",
    });
  const when = (at) => {
    const delta = Math.max(0, Math.floor((Date.now() - at) / 60000));
    return delta < 1
      ? "Agora"
      : delta < 60
        ? delta + " min"
        : delta < 1440
          ? Math.floor(delta / 60) + " h"
          : Math.floor(delta / 1440) + " d";
  };
  function person(chat) {
    return (
      people.get(chat.customer) || { name: chat.name, conversation: chat.id }
    );
  }
  const linked = () => data.team && data.connectedCare;
  const waiting = chat => linked() && (chat.manual || chat.pending) &&
    chat.action === "take" && chat.reply_mode === "take" && !chat.recover;
  function ownership(chat) {
    if (chat.reply_mode === "offline") return ["idle", "Teste inativo"];
    if (chat.reply_mode === "other") return ["human", "Com a equipe"];
    if (chat.reply_mode === "blocked") return ["waiting", "Em revisão"];
    if (waiting(chat)) return ["waiting", "Com a recepção"];
    if (chat.control === "human")
      return ["human", chat.action === "resolve" || chat.action === "release" || chat.reply_mode === "ready" ? "Com você" : "Com a equipe"];
    if (chat.pending) return ["waiting", "Precisa de atenção"];
    if (data.real?.assisted) return ["human", "Com a equipe"];
    return [chat.control, byStatus[chat.control]];
  }
  function ownerLabel(chat) {
    const [mode, label] = ownership(chat);
    return `<span class="care-owner ${s(mode)}">${s(label)}</span>`;
  }
  function replyOffer(chat) {
    if (chat.suggestion) return chat.suggestion;
    // A reception template is local, never a model result or a send permit.
    // The server confirms the reply window only after assigning the chat.
    if (!linked() || !data.writable || offline || data.frozen || !chat.pending ||
        chat.suggestible || chat.preparing_suggestion || chat.recover || chat.processing ||
        chat.action !== "resolve" || !chat.can_reply || chat.reply_mode !== "ready") return;
    const last = chat.messages.at(-1);
    const reason = chat.issue?.reason;
    const calendar = ["Agendamento a confirmar", "Alteração de agendamento", "Revisão de agendamento"].includes(reason);
    if (!calendar && !["Consulta à equipe", "Informação sem confirmação", "Falha ao gerar resposta",
      "Resposta indisponível"].includes(reason)) return;
    const tasks = taskGroups.get(chat.customer) || [];
    if (last?.author !== "Cliente" || !last.text?.trim() || last.incident ||
        person(chat).identityReview || person(chat).kind !== "customer" ||
        !tasks.some(t => t.kind === "chat" && t.source === `chat:${chat.id}:${chat.issue.since}` &&
          t.action === "Responder à cliente") ||
        tasks.some(t => ["technical", "identity", "photo"].includes(t.kind))) return;
    return {
      quick: true,
      revision: `quick:${chat.issue.since}:${last.id}`,
      text: calendar ? "Vou conferir os horários com a equipe."
        : "Recebi sua mensagem. Vou conferir com a equipe.",
    };
  }
  function draft(chat) {
    const old = drafts.get(chat.id);
    if (
      old &&
      !old.text &&
      !old.uncertain &&
      old.base !== chat.review &&
      (!old.dismiss || old.dismiss !== replyOffer(chat)?.revision)
    )
      drafts.delete(chat.id);
    if (!drafts.has(chat.id))
      drafts.set(chat.id, { customer: chat.customer, text: "", own: false, base: chat.review });
    return drafts.get(chat.id);
  }
  function context() {
    return {
      crm: q.crm,
      query: page === "clientes" ? states[page].query.trim() : "",
      async reload(id) {
        const here = location.hash;
        await refresh();
        if (id && page === "clientes" && location.hash === here && id !== selected)
          location.hash = launch("clientes", id);
      },
    };
  }
  function groupTasks() {
    const groups = new Map();
    for (const t of q.items) {
      if (t.status !== "open") continue;
      if (!groups.has(t.customer)) groups.set(t.customer, []);
      groups.get(t.customer).push(t);
    }
    for (const tasks of groups.values()) tasks.sort(sortTasks);
    return groups;
  }
  const priority = (t) => t.kind === "lead" ? 2 : t.due < q.today ? 0 : 1;
  const sortTasks = (a, b) =>
    priority(a) - priority(b) ||
    Number(b.urgent) - Number(a.urgent) ||
    a.due.localeCompare(b.due);
  function taskRows(filter) {
    const items = new Map();
    for (const t of q.items) {
      if (
        filter === "history"
          ? t.status === "open"
          : t.status !== "open" ||
            (filter === "mine"
              ? t.owner !== q.me
              : (filter === "later") !== t.due > q.today)
      )
        continue;
      if (!items.has(t.customer)) items.set(t.customer, []);
      items.get(t.customer).push(t);
    }
    const rows = [...items].map(([id, tasks]) => ({
      id,
      p: people.get(id),
      tasks: tasks.sort(sortTasks),
    }));
    const waitStart = (r) =>
      byChat.get(r.id)?.issue?.since || Number.MAX_SAFE_INTEGER;
    return rows.sort(
      (a, b) =>
        sortTasks(a.tasks[0], b.tasks[0]) || waitStart(a) - waitStart(b),
    );
  }
  function listItems(type, filter) {
    if (type === "pendencias") return taskRows(filter);
    if (type === "conversas")
      return [...chats.values()]
        .filter(
          (c) =>
            filter === "all" ||
            (filter === "waiting" ? c.pending
              : filter === "blocked" ? c.control === "blocked" || c.reply_mode === "blocked"
              : ownership(c)[0] === filter),
        )
        .sort((a, b) => b.messages.at(-1)?.at - a.messages.at(-1)?.at)
        .map((chat) => ({ id: chat.id, p: person(chat), chat }));
    return [...people.values()]
      .filter(
        (p) =>
          filter === "all" ||
          (filter === "new"
            ? p.provisional
            : filter === "other"
              ? p.kind !== "customer"
              : filter === "customer"
                ? p.kind === "customer"
                : p.leads.some((l) => l.stage === filter)),
      )
      .sort((a, b) => name(a).localeCompare(name(b), "pt-BR"))
      .map((p) => ({ id: p.id, p }));
  }
  function matches(entry, query) {
    if (!query) return true;
    const { p, tasks } = entry;
    // Search named fields only. A different client mentioning the searched
    // name in a WhatsApp message must never keep that conversation selected.
    entry.search ??= tidy([
      name(p),
      p.phone,
      ...(tasks?.map((t) => t.reason) || []),
      ...(page === "clientes" ? p.leads.map((l) => l.name) : []),
    ].join(" "));
    if (entry.search.includes(query)) return true;
    const digits = query.replace(/\D/g, "");
    return !!digits && /^[+\d\s()-]+$/.test(query) &&
      phone(p.phone).replace(/\D/g, "").includes(digits);
  }
  function laterUrgency() {
    const urgent = q.items.filter((t) => t.status === "open" && t.urgent && t.due > q.today).length;
    return urgent ? urgent + (urgent === 1 ? " urgente" : " urgentes") : "";
  }
  function row({ id, p, tasks, chat }, type, chosen) {
    const t = tasks?.[0],
      c = chat || byChat.get(p.id),
      last = c?.messages.at(-1);
    const lead =
      p.leads?.find((l) => l.action) ||
      p.leads?.find((l) => !l.visit && l.stage !== "lost");
    const late = t?.due < q.today,
      closed = t && t.status !== "open";
    const date = t
      ? closed
        ? t.status === "done"
          ? "Resolvida"
          : "Encerrada"
        : late
          ? "Em atraso"
          : t.due > q.today
            ? day(t.due)
            : c?.issue
              ? when(c.issue.since)
              : "Hoje"
      : chat && last
        ? now(last.at)
        : "";
    const since = t && !closed && t.due === q.today && c?.issue?.since;
    const reason = t ? t.reason : chat ? last?.text : phone(p.phone) || "Sem telefone";
    const next = t
      ? closed
        ? "Ver histórico"
        : t.action
      : chat
        ? ownership(chat)[1]
        : p.kind !== "customer"
          ? labels[p.kind]
          : p.provisional
            ? "Completar cadastro"
            : lead
              ? lead.name + " · " + lead.priority
              : taskGroups.has(id)
                ? "Pendência aberta"
                : "";
    if (type === "pendencias" || type === "conversas") {
      const assigned = t?.owner === q.me ? "Você" : t?.owner || "Equipe";
      const clock = t && !closed && !late && t.due === q.today && last ? now(last.at) : date;
      const status = closed ? next : c && (!t || t.source?.startsWith("chat:"))
        ? ownerLabel(c) : s(assigned);
      return `<a data-cell="${s(id)}" class="care-row ${chosen === id ? "is-current" : ""}" href="${launch(type, id)}" ${chosen === id ? 'aria-current="true"' : ""}>
        ${badge(p)}<span class="care-copy">
        <span class="care-line"><strong>${s(name(p))}</strong><time class="${late && !closed ? "late" : ""}">${s(clock)}</time></span>
        <span class="care-brief">${s(reason)}${tasks?.length > 1 ? ` · +${tasks.length - 1}` : ""}</span>
        <span class="care-row-meta">${!closed && tasks?.some(x => x.urgent) ? '<b class="care-urgent">Urgente</b>' : ""}${status}</span>
        </span></a>`;
    }
    return `<a data-cell="${s(id)}" class="care-row ${chosen === id ? "is-current" : ""}" href="${launch(type, id)}" ${chosen === id ? 'aria-current="true"' : ""}>
    ${badge(p)}<span class="care-copy">
    <span class="care-line"><strong>${s(name(p))}</strong>${date ? `<time ${since ? `data-wait="${Number(since)}"` : ""} class="${late && !closed ? "late" : ""}">${s(date)}</time>` : ""}</span>
    <span class="care-brief">${!closed && tasks?.some((x) => x.urgent) ? '<b class="care-urgent">Urgente</b> ' : ""}${s(reason)}${tasks?.length > 1 ? ` · +${tasks.length - 1}` : ""}</span>
    ${chat && !t ? ownerLabel(chat) : next ? `<span class="care-next">${s(next)}${t && !closed ? `<span>${s(t.owner === q.me ? "Você" : t.owner || "Equipe")}</span>` : ""}</span>` : ""}</span></a>`;
  }
  function filters(type, st) {
    const urgency = type === "pendencias" && laterUrgency();
    const choices =
      type === "pendencias"
        ? [
            ["today", "Hoje"],
            ...(q.items.some((t) => t.status === "open" && t.owner === q.me) ||
            st.filter === "mine"
              ? [["mine", "Minhas"]]
              : []),
            ["later", "Próximas" + (urgency ? ` <span class="care-urgent">${urgency}</span>` : "")],
            ["history", "Histórico"],
          ]
        : type === "conversas"
          ? [
              ["all", "Todas as conversas"],
              ["waiting", "Precisam de atenção"],
              ["human", "Com a equipe"],
              ["auto", "Com a Lívia"],
              ["blocked", "Em revisão"],
            ]
          : [
              ["all", "Todas as fichas"],
              ["customer", "Clientes"],
              ["new", "Cadastro incompleto"],
              ["quoted", "Orçamento sem agendamento"],
              ["requested", "Pediu retorno"],
              ["maintenance", "Manutenção a avaliar"],
              ["other", "Outros contatos"],
            ];
    const search = `<label class="care-find">${i("search")}<input aria-label="Buscar em ${titles[type]}" type="search" id="care-search" maxlength="220" autocomplete="off" value="${s(st.query)}" placeholder="${type === "clientes" ? "Nome, telefone ou serviço" : type === "pendencias" ? "Cliente ou tarefa" : "Nome ou telefone"}"></label>`;
    return type === "pendencias"
      ? `<div class="care-segment">${choices.map(([k, v]) => act("filter", v, "", `data-key="${k}" aria-pressed="${k === st.filter}"`)).join("")}</div>${search}`
      : `${search}<select aria-label="Filtrar ${titles[type]}" id="care-filter">${choices.map(([k, v]) => opt(k, v, st.filter)).join("")}</select>`;
  }
  function channelOff() {
    return data.team && !data.capture && !data.connectedCare;
  }
  function emptyList(type) {
    if (type === "conversas")
      return channelOff()
        ? blank("Sem histórico", "As conversas anteriores ficam disponíveis para consulta.")
        : blank("Nenhuma conversa nova", data.connectedCare
            ? "As mensagens das clientes aparecerão aqui."
            : "As conversas de teste aparecerão aqui.");
    if (type === "clientes")
      return blank("Nenhuma ficha ainda", "Use Nova cliente para cadastrar o primeiro contato.");
    return blank("Nada para hoje", "As tarefas em atraso também aparecem aqui.");
  }
  function grouped(rows, st) {
    if (!rows.length) {
      if (st.query || st.filter !== defaultFilter(page))
        return blank(st.query ? "Nenhum resultado" : "Nenhum registro neste filtro",
          st.query ? "Confira a busca ou tente outro nome." : "Experimente outro filtro.") +
          act("clear", st.query ? "Limpar busca" : "Limpar filtro", "", 'class="care-clear care-outline"');
      return emptyList(page);
    }
    const visible = rows.slice(0, st.limit);
    const more = visible.length < rows.length
      ? act("more", "Mostrar mais · " + visible.length + " de " + rows.length, "", 'class="care-clear care-outline"')
      : "";
    const cells = (part) => part.map((x) => row(x, page, selected)).join("");
    if (page !== "pendencias" || st.filter !== "today") return cells(visible) + more;
    const sections = ["Em atraso", "Hoje", "Oportunidades"];
    return sections.map((label, n) => {
      const belongs = ({ tasks }) => priority(tasks[0]) === n;
      const part = visible.filter(belongs);
      if (n === 1) return cells(part);
      return part.length
        ? `<h3 class="care-band">${label} · ${rows.filter(belongs).length}</h3>${cells(part)}`
        : "";
    }).join("") + more;
  }
  function startConversation() {
    if (data.team)
      return data.manager && data.capture
        ? link("/laboratorio.html", "Teste privado", "conversas", "care-primary")
        : "";
    return data.connectedCare
      ? ""
      : act("newChat", "Simular mensagem", "add", 'class="care-primary"');
  }
  function home() {
    const today = taskRows("today"),
      urgency = laterUrgency(),
      recent = listItems("conversas", "all");
    const panel = (
      type,
      label,
      rows,
    ) => `<section><div class="care-between"><h2>${label}</h2>${link("#" + type, "Ver todas", "right")}</div>
     <div class="care-paper">${
       rows
         .slice(0, 5)
         .map((x) => row(x, type))
         .join("") || emptyList(type)
     }</div></section>`;
    const status = data.connectedCare && data.team
      ? data.paused ? "WhatsApp · Lívia pausada" : "WhatsApp · agenda integrada"
      : data.team
      ? data.capture
        ? "Agenda da equipe · conversas de teste, sem envio externo"
        : "Agenda da equipe · WhatsApp e IA desligados"
      : data.connectedCare
        ? data.externalAgenda
          ? "WhatsApp · confirme horários na agenda oficial"
          : "WhatsApp · agenda integrada"
        : data.paused ? "Simulação pausada" : "Demonstração · mensagens fictícias, sem envio externo";
    return `<div class="care-heading"><h1>Início</h1>${startConversation()}</div>
    <div class="care-home" data-scroll="inicio"><p class="care-status">${i("time")} ${status} ${data.team || data.reception ? "" : link("#conexoes", "Ver conexão", "right")}</p>
    <div>${panel("pendencias", "Hoje · " + q.count + (urgency ? ` <small class="care-urgent">Próximas · ${urgency}</small>` : ""), today)}${panel("conversas", "Conversas recentes", recent)}</div></div>`;
  }
  function taskPill(t) {
    const open = t.status === "open", manual = open && t.kind === "manual";
    const urgency = open && t.urgent ? '<span class="care-urgent">Urgente</span> ' : "";
    const action = manual ? "" : (open ? s(t.action) : t.status === "done" ? "Resolvida" : "Encerrada") + " · ";
    return `<div class="care-obligation">
      <button class="care-task" data-care="task" data-key="${s(t.id)}">
        ${i(t.kind === "photo" ? "photo" : "pendencias")}<span><b>${urgency}${s(t.reason)}</b>
        <small${t.kind === "chat" && linked() ? ' class="sr"' : ""}>${action}${s(t.owner === q.me ? "Você" : t.owner || "Equipe")} · ${t.due === q.today ? "Hoje" : day(t.due)}</small></span>${i("right")}
      </button>
      ${manual ? act("finish", "Resolver", "check", `data-key="${s(t.id)}" class="care-outline" aria-label="Resolver tarefa · ${s(t.reason)}"`) : ""}
    </div>`;
  }
  function controls(chat) {
    if (data.frozen || !chat.action || channelOff() ||
        (linked() && (!data.writable || chat.reply_mode === "blocked"))) return "";
    if (chat.recover)
      return act("recover", "Recuperar conversa", "", 'class="care-outline"');
    if (linked() && (waiting(chat) || chat.action === "resolve" || chat.action === "release")) {
      const transfer = chat.transferable && q.operators?.some(o => o !== q.me)
        ? act("transfer", "Transferir", "", 'class="care-outline"') : "";
      return transfer + act("release", sign + "Devolver à Lívia", "", 'class="care-primary"');
    }
    if (chat.action === "take")
      return act("take", "Assumir", "hand", 'class="care-outline"');
    const transfer =
      chat.transferable && q.operators?.some((o) => o !== q.me)
        ? act("transfer", "Transferir", "", 'class="care-outline"')
        : "";
    return (
      transfer +
      (chat.action === "resolve"
        ? act("resolve", "Resolver", "check", 'class="care-outline"')
        : chat.action === "release"
          ? act("release", "Devolver à Lívia", "conversas", 'class="care-primary"')
          : "")
    );
  }
  function personalControls(chat) {
    const auto = chat.control === "auto" && !chat.pending;
    const copy = chat.reply_mode === "personal_waiting"
      ? ["Lívia pausada", "O campo de resposta aparece quando a cliente escrever neste teste."]
      : auto
        ? ["Lívia ativa", "Atendimento automático pelo WhatsApp."]
        : chat.action === "resolve"
          ? ["Lívia pausada", "Resolva a pendência antes de devolver a conversa."]
          : chat.action === "release"
            ? ["Lívia pausada", "Você assumiu esta conversa."]
            : ["Aguardando atendimento", "Assuma a conversa para revisar a pendência."];
    return `<div class="care-compose care-pilot">
      <div class="care-pilot-copy" role="status">${auto ? '<img src="livia.svg" alt="" width="36" height="36">' : i("hand")}
       <div><strong>${copy[0]}</strong><small>${copy[1]}</small></div>
      </div>${controls(chat)}</div>`;
  }
  function replyHint(chat, suggestion = false) {
    if (chat.reply_mode === "take") return "Assuma a conversa para responder.";
    if (chat.preparing_suggestion && !chat.can_reply)
      return "Pode escrever agora. Aguarde a Lívia concluir para enviar.";
    if (data.connectedCare && chat.reply_mode === "ready" && !chat.action && chat.can_reply)
      return "Limite da Lívia atingido. Você ainda pode responder.";
    if (suggestion) return "Toque no texto para editar.";
    return data.connectedCare ? "Resposta pelo WhatsApp" : "Somente nesta demonstração.";
  }
  function composer(chat) {
    if (data.frozen) {
      const text = drafts.get(chat.id)?.text;
      return `<div class="care-compose"><p>Envios da equipe em pausa.</p>${text ? `<label>Seu rascunho<textarea readonly>${s(text)}</textarea></label>` : ""}</div>`;
    }
    if (channelOff())
      return '<div class="care-compose"><p>Histórico para consulta. O canal de atendimento está desligado.</p></div>';
    if (personal(chat)) return personalControls(chat);
    const d = draft(chat),
      blocked = modes[chat.reply_mode];
    const check = d.uncertain && !busy
      ? `<p class="care-warning" role="alert">Envio sem confirmação. Confira o histórico. ${act("check", "Conferir envio")}</p>`
      : "";
    if (chat.reply_mode === "offline")
      return `<div class="care-compose care-pilot">
        <div class="care-pilot-copy">${i("time")}<div><strong>Teste inativo</strong><small>${s(blocked)}</small></div></div>
        <button class="care-outline" type="button" disabled>${i("conversas")}${chat.manual ? "Devolver à Lívia" : "Ativar Lívia"}</button></div>`;
    if (blocked)
      return `<div class="care-compose">${check || `<p class="care-warning">${s(blocked)}</p>`}${d.text ? `<label>Seu rascunho<textarea readonly>${s(d.text)}</textarea></label>` : ""}</div>`;
    if (linked() && chat.action === "take" && !waiting(chat) && !d.text && !check)
      return `<div class="care-compose care-automatic">${sign}<p>${data.paused
        ? "A Lívia está pausada." : "A Lívia atende as próximas mensagens."}</p></div>`;
    const stale = !d.uncertain && d.own && d.text && d.base !== chat.review;
    const cancelled = !data.externalAgenda && person(chat)?.cancelledVisit;
    const change = cancelled
      ? `A visita de ${s(day(cancelled.day))} às ${visitTime(cancelled.start)} foi cancelada.`
      : "A conversa mudou.";
    const task = preparingDrafts.get(chat.id);
    const preparing = !d.own && !chat.suggestion &&
      (chat.preparing_suggestion || (task && task.source === chat.messages.at(-1)?.id));
    const suggest =
      !d.own && chat.suggestion && d.dismiss !== chat.suggestion.revision;
    if (linked()) {
      const offer = !d.uncertain && replyOffer(chat);
      const label = offer?.quick ? "resposta" : "sugestão";
      const suggestion = !offer || d.used === offer.revision ? "" : d.dismiss === offer.revision
        ? act("reopen", offer.quick ? "Mostrar resposta rápida" : sign + "Mostrar sugestão")
        : `<section class="care-offer">
            <div class="care-caption"><b>${offer.quick ? i("edit") + "Resposta rápida" : sign + "Sugestão da Lívia"}</b>
            ${act("dismiss", "", "close", `aria-label="Ocultar ${label}"`)}</div>
            <p tabindex="0" dir="auto">${s(offer.text)}</p>
            ${act("edit", (d.text.trim() ? "Revisar " : "Usar ") + label)}
            <small>Você revisa antes de enviar</small></section>`;
      return `<div class="care-compose">
        ${stale ? `<div class="care-warning" role="alert">${change} Seu rascunho foi mantido. ${act("review", "Revisei a conversa")}</div>` : ""}
        ${check}${preparing ? '<div class="care-caption" role="status">A Lívia está preparando uma sugestão…</div>' : suggestion}
        <div class="care-editor"><div class="care-input">
          <textarea id="care-text" rows="1" maxlength="4000" aria-label="Mensagem para ${s(chat.name)}" placeholder="Escreva uma mensagem" aria-describedby="care-recipient" ${busy || d.uncertain ? "readonly" : ""}>${s(d.text)}</textarea>
          ${act("send", '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20V4m-7 7 7-7 7 7"/></svg>', "", `class="care-send" aria-label="Enviar resposta" ${!chat.can_reply || busy || stale || d.uncertain || !d.text.trim() ? "disabled" : ""}`)}
        </div></div>
        <div class="care-hint"><span id="care-recipient">${waiting(chat) ? "Para enviar, atenda esta conversa." : "WhatsApp · " + s(chat.name)}</span>
          ${waiting(chat) && !d.uncertain ? act("take", "Atender", "", 'class="care-outline"') : ""}
          ${d.before !== undefined && !d.uncertain ? act("undo", "Desfazer") : ""}
          <small data-length>${d.text.length}/4000</small></div></div>`;
    }
    const content = suggest ? chat.suggestion.text : d.text;
    return `<div class="care-compose">
    ${stale ? `<div class="care-warning" role="alert">${change} Seu rascunho foi mantido. ${act("review", "Revisei a conversa")}</div>` : ""}
    ${check}
    <div class="care-editor ${suggest ? "suggested" : ""}">
    ${preparing ? `<div class="care-caption" role="status"><b>${i("time")}Lívia está preparando uma sugestão…</b></div>` : ""}
    ${suggest ? `<div class="care-caption"><b role="status">${i("edit")}Sugestão da Lívia</b>${act("edit", "Editar")}${act("dismiss", "Escrever do zero")}</div>` : ""}
    <div class="care-input"><textarea id="care-text" rows="1" maxlength="1000" aria-label="Mensagem para ${s(chat.name)}" placeholder="Escreva uma mensagem" ${busy || d.uncertain ? "readonly" : ""}>${s(content)}</textarea>
    ${act("send", "", "send", `class="care-send" aria-label="Enviar resposta" aria-describedby="care-recipient" ${!chat.can_reply || busy || stale || d.uncertain || !content.trim() ? "disabled" : ""}`)}</div></div>
    <div class="care-hint"><span>${replyHint(chat, suggest)}</span><span id="care-recipient">Para ${s(chat.name)}</span>
    ${data.team || data.connectedCare ? "" : act("simulate", "Simular mensagem")}</div></div>`;
  }
  function thread(p, c, tasks) {
    const story = c?.messages || [];
    const visit = !data.externalAgenda && p?.conversation === c?.id && p?.nextVisit;
    const canBook = !data.frozen && p?.id && !p.provisional && data.canBook !== false &&
      q.crm.canBook !== false && !data.externalAgenda;
    const calendar = visit
      ? `<a class="care-link care-booked" href="${launch("agenda/visita", visit.id)}"
          aria-label="Ver visita de ${s(name(p))}, ${s(day(visit.day))} às ${visitTime(visit.start)}">
          ${i("agenda")}<span><b>${s(day(visit.day))} · ${visitTime(visit.start)}</b>
          <small>${visit.partial ? "Etapa visível" : s(visitStatus[visit.status])}</small></span>${i("right")}</a>`
      : link(canBook ? launch("agenda/marcar", p.id) : "#agenda", canBook ? "Agendar" : "Agenda", "agenda");
    const links = (p?.id ? link(launch("clientes", p.id), "Ficha", "clientes") : "") + calendar;
    const title = `<div class="care-id">${badge(p, "big")}<div><h2>${s(name(p))}</h2><small>${c ? ownerLabel(c) : s(phone(p.phone))}</small></div></div>`;
    const back = returnLink?.to === location.hash ? returnLink : { href: "#" + page, title: titles[page] };
    const nav = `<div class="care-mobile"><a class="care-link" href="${s(back.href)}" aria-label="Voltar a ${s(back.title)}">${i("back")}</a></div>`;
    const since = linked() && c?.pending && c.reply_mode !== "blocked" && c.issue?.since;
    const boundary = since ? story.findLastIndex(m => m.at <= since) : -1;
    return `<div class="care-person care-chat">${nav}${title}<div class="care-tools">${links}${c && !personal(c) ? controls(c) : ""}</div></div>
    ${tasks.length ? `<div class="care-tasks">${tasks.map(taskPill).join("")}</div>` : ""}
    ${
      !c
        ? `<div class="care-history care-internal"><p>${s(p.summary || p.preferences || "Esta ficha ainda não tem conversa vinculada.")}</p></div>`
        : `
    <div class="care-history" tabindex="0" aria-label="Histórico da conversa">
    ${story
      .map((m, idx) => {
        const mine = m.author !== "Cliente",
          date = new Date(m.at).toLocaleDateString("pt-BR", {
            timeZone: q.zone,
          });
        const diff =
          !idx ||
          date !==
            new Date(story[idx - 1].at).toLocaleDateString("pt-BR", {
              timeZone: q.zone,
            });
        return `${diff ? `<div class="care-day">${date === q.today.split("-").reverse().join("/") ? "Hoje" : date}</div>` : ""}
       <div class="care-msg ${mine ? "mine" : ""} ${m.author === "Lívia" ? "care-livia" : ""}">${mine ? `<b>${m.author === "Lívia" ? sign : ""}${s(m.author)}</b>` : ""}<span>${s(m.text)}</span><time>${now(m.at)}</time>
       ${m.diagnosis ? act("diagnosis", "Ver análise", "", `data-key="${idx}"`) : ""}</div>
       ${idx === boundary ? `<div class="care-system">Encaminhada à recepção · ${now(since)}</div>` : ""}`;
      })
      .join("")}
    ${c.processing ? '<p role="status">Lívia está respondendo…</p>' : ""}</div>
    ${composer(c)}`
    }`;
  }

  function capture() {
    if (!active) return;
    for (const node of main.querySelectorAll("[data-scroll],.care-history")) {
      if (!node.clientHeight) continue;
      const id = node.dataset.scroll || "thread:" + selected;
      positions.set(id, {
        top: node.scrollTop,
        end:
          node.classList.contains("care-history") &&
          node.scrollHeight - node.scrollTop - node.clientHeight < 30,
      });
    }
    const focus = document.activeElement;
    if (!main.contains(focus) || focus === main) return;
    const path = focus.id
      ? "#" + CSS.escape(focus.id)
      : focus.dataset.cell
        ? '[data-cell="' + CSS.escape(focus.dataset.cell) + '"]'
        : focus.dataset.care
          ? '[data-care="' +
            focus.dataset.care +
            '"]' +
            (focus.dataset.key
              ? '[data-key="' + CSS.escape(focus.dataset.key) + '"]'
              : "")
          : null;
    if (path)
      return { path, start: focus.selectionStart, end: focus.selectionEnd };
  }
  function autosize() {
    const el = $("#care-text");
    if (!el) return;
    el.style.height = "1px";
    el.style.height = Math.min(136, el.scrollHeight + 2) + "px";
  }
  const requested = new Map(), preparingDrafts = new Map();
  async function suggest(chat) {
    if (data.frozen || !data.connectedCare || !chat?.suggestible || chat.preparing_suggestion || offline || busy ||
        draft(chat).own) return;
    const key = chat.suggestible;
    // A stale, rejected request may be retried only with a new server cursor.
    if (requested.get(key) === true || requested.get(key) === chat.review) return;
    requested.set(key, true);
    preparingDrafts.set(chat.id, { key, source: chat.messages.at(-1)?.id });
    // Only refresh server state. A late result must never fill the DOM of another chat.
    let unavailable = false;
    try {
      const result = await request("real/inbox/suggest", { conversation: chat.id, cursor: chat.review });
      unavailable = !result?.ready;
    } catch (error) {
      unavailable = error.message !== "409";
      if (!unavailable) requested.set(key, chat.review);
    } finally {
      if (preparingDrafts.get(chat.id)?.key === key) {
        preparingDrafts.delete(chat.id);
        if (unavailable && active && currentChat()?.id === chat.id &&
            currentChat().review === chat.review && !drafts.get(chat.id)?.own)
          announce("Sugestão indisponível. Você pode escrever a resposta.");
      }
      try {
        await refresh();
      } catch {
        offline = true;
        render();
      }
    }
  }
  function clearSelection(st) {
    st.selected = selected = null;
    st.awaitChoice = true;
    if (target) history.replaceState(history.state, "", "#" + page);
    target = undefined;
    document.title = titles[page] + " · Lívia · " + data.company;
  }
  function directory(st) {
    available = listItems(page, st.filter);
    const find = (rows) => rows.find((r) => r.id === target);
    // A genuine link or the browser's Back button can open a record outside
    // a previous filter. A live refresh must never silently discard a search.
    if (navigate && target) {
      if (!find(available)) {
        const filters = page === "pendencias" ? ["today", "later", "history"] : ["all"];
        for (const filter of filters) {
          const options = listItems(page, filter);
          if (!find(options)) continue;
          st.filter = filter;
          available = options;
          break;
        }
      }
      const linked = find(available);
      if (linked && !matches(linked, tidy(st.query.trim()))) st.query = "";
    }
    navigate = false;
    const term = tidy(st.query.trim());
    filtered = available.filter((r) => matches(r, term));
    const explicit = target || st.selected;
    if (explicit && !filtered.some((r) => r.id === explicit)) clearSelection(st);
    selected = target || st.selected || (!small.matches && !st.awaitChoice && filtered[0]?.id);
    const index = filtered.findIndex((r) => r.id === selected);
    if (index !== -1) {
      st.selected = selected;
      st.awaitChoice = false;
      st.limit = Math.max(st.limit, index + 1);
    }
    return filtered[index];
  }
  function render() {
    if (!active) return;
    clearTimeout(searchTimer);
    if (restoring) {
      main.innerHTML = skeleton("Recuperando sua sessão…");
      return;
    }
    const focus = capture(),
      st = states[page],
      version = ++epoch;
    main.classList.add("care");
    main.classList.toggle("care-desk", page === "pendencias" || page === "conversas");
    const alert = offline
      ? `<div class="care-warning" role="alert">Sem conexão. Dados da última consulta. ${act("retry", "Tentar novamente")}</div>`
      : data.frozen
        ? '<div class="care-warning" role="status">Somente consulta. Alterações e envios pela equipe estão em pausa.</div>'
      : notice
        ? `<div class="care-warning" role="alert">${s(notice)}${act("closeNotice", "Entendi")}</div>`
        : "";
    document.body.classList.remove("care-focused");
    if (page === "inicio") {
      selected = undefined;
      main.innerHTML = alert + home();
      $(".care-home").scrollTop = positions.get("inicio")?.top || 0;
      return;
    }
    const pending = page === "pendencias",
      clients = page === "clientes";
    const record = directory(st);
    const rows = filtered;
    const c = record?.chat || (record && byChat.get(record.id));
    const p = record?.p;
    const profileTab = profileTabs.get(p?.id) || "Resumo";
    const off = page === "conversas" && channelOff();
    const ts = record?.tasks || taskGroups.get(p?.id) || [];
    const detail = Boolean(selected && (!small.matches || target));
    if (detail && !clients && !returning) suggest(c);
    const action = clients
      ? (data.reception
          ? ""
          : act("fields", "Campos", "tune", 'class="care-outline"')) +
        act("newProfile", "Nova cliente", "add", 'class="care-primary"')
      : pending
        ? act("create", "Nova tarefa", "add", 'class="care-primary"')
        : startConversation();
    const title = pending
      ? st.filter === "today"
        ? "Atenção necessária hoje"
        : st.filter === "mine"
          ? "Atribuídas a mim"
          : st.filter === "later"
            ? "Próximas tarefas"
            : "Histórico de tarefas"
      : clients
        ? "Fichas"
        : "Atendimentos";
    main.innerHTML =
      alert +
      `<div class="care-heading"><h1>${titles[page]}</h1>${!clients ? `<span class="care-total" role="status">${rows.length}</span>` : ""}${action}</div>
    <div class="care-stage ${detail ? "opened" : ""} ${page === "conversas" ? "care-inbox" : clients ? "care-clients" : "care-inbox care-queue"}">
      <section class="care-list" aria-label="${titles[page]}">
        <div class="care-filters"><div class="care-line ${clients ? "" : "sr"}"><h2>${title}</h2>${clients ? `<span class="care-total" role="status">${rows.length}</span>` : ""}</div>
        ${off ? '<p class="care-off">WhatsApp desligado · histórico para consulta</p>' : ""}
        ${filters(page, st)}</div>
        <div class="care-items" data-scroll="${page}-${st.filter}">${grouped(rows, st)}</div>
      </section>
      <section class="care-detail" aria-label="${p ? s(name(p)) : "Seleção"}">
        ${detail && clients ? `<div class="care-mobile">${returnLink?.to === location.hash ? link(returnLink.href, returnLink.title, "back") : link("#" + page, titles[page], "back")}</div>` : ""}
        ${detail && p ? (clients ? customerDetail({ p, badge, q, tab: profileTab, act, link, chat: c, owner: c && ownerLabel(c), tasks: ts, canBook: !data.frozen && data.canBook !== false && !data.externalAgenda, version, current: () => version === epoch && active,
          restore: (el, initial) => {
            const pos = positions.get(el.dataset.scroll);
            if (pos && el.scrollTop === initial) el.scrollTop = pos.top;
          } }) : thread(p, c, ts)) : off && !chats.size ? blank("Canal desligado", "O WhatsApp está desativado para a equipe.") : selectHint()}
      </section>
    </div>`;
    save();
    document.body.classList.toggle("care-focused", detail && small.matches);
    if (offline || busy)
      main
        .querySelectorAll('button:not([data-care="retry"]),textarea')
        .forEach((b) => (b.disabled = true));
    if (data.frozen)
      for (const b of main.querySelectorAll("button[data-care]"))
        if (!["filter", "tab", "more", "clear", "retry"].includes(b.dataset.care))
          b.disabled = true;
    autosize();
    for (const node of main.querySelectorAll("[data-scroll],.care-history")) {
      const id = node.dataset.scroll || "thread:" + selected,
        pos = positions.get(id);
      node.scrollTop =
        pos?.end || (!pos && node.classList.contains("care-history"))
          ? node.scrollHeight
          : pos?.top || 0;
    }
    if (focus && !dialog.open) {
      const el = $(focus.path);
      el?.focus({ preventScroll: true });
      if (el && typeof focus.start === "number")
        el.setSelectionRange(focus.start, focus.end);
    }
  }
  function open(key, id, snapshot, mode) {
    const move = page !== key || target !== id;
    if (move) {
      capture();
      navigate = true;
      if (returnLink?.to !== location.hash) returnLink = null;

      active = false;
      notice = "";
    }
    page = key;
    target = id;
    data = snapshot;
    if (latest !== snapshot) sync(snapshot);
    q = data.queue;
    offline = mode !== "normal";
    states[page] ??= freshList(page);
    people = new Map(q.crm.customers.map((p) => [p.id, p]));
    chats = new Map(data.chats.map((c) => [c.id, c]));
    byChat = new Map(
      data.chats.filter((c) => c.customer).map((c) => [c.customer, c]),
    );
    taskGroups = groupTasks();
    if (dialog.open) {
      for (const button of dialog.querySelectorAll('#care-task-form button:not([data-action="close"])'))
        button.disabled = offline || Boolean(data.frozen);
    }
    // A transport failure is not a change in the original decision. Preserve
    // the edit until a fresh snapshot can verify the grant and the source.
    if (!offline && reviewTask && dialog.open) {
      const task = q.items.find((t) => t.id === reviewTask.id);
      const chat = decisionChat(task, people.get(task?.customer));
      if (
        !chat ||
        task.version !== reviewTask.version ||
        chat.id !== reviewTask.chat ||
        chat.customer !== reviewTask.customer ||
        chat.customerVersion !== reviewTask.customerVersion ||
        chat.review !== reviewTask.review
      ) {
        dialog.close();
        announce("A conversa ou a tarefa mudou. Confira a versão atual.");
      }
    }
    if (!id && small.matches) states[page].selected = null;
    active = true;
    render();
    if (move && id && selected && !small.matches) {
      const chosen = main.querySelector(".care-items .is-current");
      const list = main.querySelector(".care-items");
      if (chosen && list) {
        const cell = chosen.getBoundingClientRect(),
          box = list.getBoundingClientRect();
        if (cell.top < box.top || cell.bottom > box.bottom)
          chosen.scrollIntoView({ block: "nearest" });
      }
    }
    if (move && !id && focusBack) {
      const el = $('[data-cell="' + CSS.escape(focusBack) + '"]');
      el?.focus({ preventScroll: true });
      focusBack = null;
    }
  }
  function leave() {
    if (!active) return;
    if (reviewTask && dialog.open) dialog.close();
    capture();
    clearTimeout(searchTimer);
    save();
    active = false;
    epoch++;
    page = null;
    document.body.classList.remove("care-focused");
    main.classList.remove("care", "care-desk");
  }
  function useOffer(chat, d) {
    const suggestion = replyOffer(chat);
    if (!suggestion || d.uncertain) return;
    const insert = () => {
      const current = currentChat();
      if (!active || busy || offline || data.frozen || current?.id !== chat.id ||
          current.review !== chat.review || replyOffer(current)?.revision !== suggestion.revision ||
          drafts.get(chat.id) !== d || d.uncertain || !$("#care-text"))
        return announce("A conversa mudou. Confira a sugestão atual.");
      d.before = { text: d.text, base: d.base, own: d.own, used: d.used };
      Object.assign(d, { text: suggestion.text, used: suggestion.revision, base: chat.review, own: true });
      render();
      $("#care-text")?.focus();
      $("#care-text")?.setSelectionRange(d.text.length, d.text.length);
    };
    if (!d.text.trim()) return insert();
    modal(suggestion.quick ? "Usar a resposta rápida?" : "Usar a sugestão?", `<blockquote class="care-unanswered">${s(suggestion.text)}</blockquote>
      <p>Ela substituirá seu rascunho. Você pode desfazer a troca antes de enviar.</p>
      <div class="decision"><button data-action="close" autofocus>Cancelar</button>
      <button class="primary" id="care-use">Usar ${suggestion.quick ? "resposta" : "sugestão"}</button></div>`);
    dialog.querySelector("#care-use").onclick = () => {
      dialog.close();
      insert();
    };
  }
  function own(chat, useSuggestion) {
    const d = draft(chat);
    Object.assign(d, {
      own: true,
      base: chat.review,
      text: useSuggestion ? chat.suggestion?.text || "" : "",
      dismiss: chat.suggestion?.revision,
    });
    const el = $("#care-text");
    el.value = d.text;
    el.setSelectionRange(d.text.length, d.text.length);
    save();
    $(".care-caption")?.remove();
    $(".care-editor")?.classList.remove("suggested");
    $(".care-hint span").textContent = replyHint(chat);
    $(".care-send").disabled = !chat.can_reply || !d.text;
    autosize();
  }
  function currentChat() {
    if (!selected) return;
    return page === "conversas" ? chats.get(selected) : byChat.get(selected);
  }
  function decisionChat(task, p) {
    // Only use the conversation visible in this same authorized snapshot.
    if (
      offline ||
      task?.kind !== "technical" ||
      task.status !== "open" ||
      !task.canManage ||
      !task.canAnswer ||
      !q.me ||
      task.owner !== q.me ||
      p?.kind !== "customer" ||
      p.identityReview !== false ||
      !p.id ||
      task.customer !== p.id ||
      !p.conversation ||
      !Number.isInteger(p.version)
    ) return;
    const chat = chats.get(p.conversation);
    if (
      chat?.customer === p.id &&
      chat.customerVersion === p.version &&
      chat.review &&
      chat.messages.some((m) => m.author === "Cliente")
    ) return chat;
  }
  function decisionContext(chat) {
    if (!chat)
      return "<p>Confira o pedido na conversa antes de liberar a decisão.</p>";
    // Keep adjacent customer fragments together. Never copy this into the decision.
    const messages = chat.messages;
    let first = messages.findLastIndex((m) => m.author === "Cliente");
    while (first > 0 && messages[first - 1].author === "Cliente") first--;
    const start = Math.max(0, Math.min(first, messages.length - 6));
    const recent = messages.slice(start);
    return `<section class="care-review-context" aria-label="Conversa do pedido" tabindex="0">
      <h3>Últimas mensagens</h3>
      ${recent.map((m, index) => `<div class="care-review-message${m.author === "Cliente" ? " from-client" : ""}"${index + start === first ? " data-request" : ""}>
        <b>${s(m.author)}</b> <time>${now(m.at)}</time>
        <span dir="auto">${s(m.text)}</span></div>`).join("")}
    </section>`;
  }
  function canFinish(task) {
    return task?.status === "open" && task.kind !== "identity" &&
      (task.kind !== "technical" || task.canManage) && !task.source.startsWith("chat:");
  }
  function finishTask(task, p) {
    if (!canFinish(task)) return;
    modal("Resolver tarefa?",
      `<p><b>${s(name(p))}</b></p><p>${s(task.reason)}</p>
      <p>A tarefa vai para o histórico. Não será possível reabri-la.</p>
      <div class="decision"><button data-action="close" autofocus>Cancelar</button>
      <button class="primary" data-finish>Resolver tarefa</button></div>`);
    const button = dialog.querySelector("[data-finish]");
    const cmd = { op: "done", id: task.id, version: task.version, key: uid() };
    button.onclick = async () => {
      if (busy || offline || !button.isConnected) return;
      busy = button.disabled = true;
      try {
        await request("tasks", cmd);
        if (button.isConnected) dialog.close();
        announce("Tarefa resolvida.");
        await refresh();
      } catch (err) {
        if (button.isConnected) feedback(err.detail || explain(err), dialog);
        else offline = true;
      } finally {
        busy = button.disabled = false;
        render();
      }
    };
  }
  function showTask(task, p) {
    const peopleList = [...people.values()].filter(
      (x) => x.kind === "customer",
    );
    const create = !task;
    if (create && !peopleList.length) {
      modal("Nova tarefa", `<p>Cadastre uma cliente para poder atribuir a tarefa à ficha dela.</p>
        <div class="decision"><button data-action="close">Fechar</button>
        <a class="care-link" href="#clientes">Abrir Clientes</a></div>`);
      return;
    }
    const technical = task?.kind === "technical";
    const canEdit = task?.status === "open" && (!technical || task.canManage);
    const owners = technical ? q.operators : ["", ...q.owners];
    const chat = decisionChat(task, p);
    const decisionSummary = (d) => {
      const amount = d.cents
        ? (d.cents / 100).toLocaleString("pt-BR", {
            style: "currency",
            currency: "BRL",
          })
        : "";
      return [d.answer, amount].filter(Boolean).map(s).join(" · ");
    };
    modal(
      create ? "Nova tarefa" : task.reason,
      `<form id="care-task-form" class="stack">
     ${
       create
         ? `<label>Cliente<select name="customer" required autofocus>${opt("", "Escolha uma cliente")}${peopleList.map((x) => opt(x.id, name(x) + " · " + phone(x.phone), p?.id)).join("")}</select></label>
      <label>O que precisa ser feito?<textarea name="reason" required maxlength="240" rows="2"></textarea></label>`
         : `<p>${s(name(p))} · ${s(task.action)}</p>
         ${technical && task.status === "open" && !task.canAnswer ? `<p>A decisão está com ${s(task.owner)}.</p>` : ""}
         ${canEdit && technical && task.canAnswer ? decisionContext(chat) : ""}
         ${canEdit && technical && task.canAnswer ? '<label>Decisão para a cliente<textarea rows="3" name="answer" maxlength="360" placeholder="Somente orientações que a Lívia pode repassar"></textarea></label><label>Orçamento autorizado (R$)<input type="number" min="0.01" max="1000000" step="0.01" name="amount" placeholder="Opcional"></label><p>A orientação fica disponível apenas para a próxima mensagem da cliente. Esta ação não envia nada.</p><button value="answer" type="submit">Liberar decisão</button>' : ""}
         ${task.decision ? `<p>Decisão liberada · ${decisionSummary(task.decision)}</p>` : ""}
         ${canEdit && task.kind === "photo" ? '<p>Foto simulada. Registre a avaliação nas anotações internas da ficha.</p><button type="button" data-evaluate>Registrar avaliação na ficha</button>' : ""}`
     }
     ${
       create || canEdit
         ? `<div class="care-form"><label>Responsável<select name="owner">${owners.map((n) => opt(n, n || "Equipe", task?.owner)).join("")}</select></label>
      <label>Prazo<input type="date" name="due" ${task?.due < q.today ? "" : `min="${s(q.today)}"`} value="${s(task?.due || q.today)}" required></label></div>
      ${task?.due > q.today ? '<button type="button" data-today>Trazer para hoje</button>' : ""}
      ${create ? '<label class="ag-check"><input type="checkbox" name="urgent">Urgente</label>' : ""}`
         : ""
     }
     ${!create ? `<section class="care-timeline"><h3>Histórico</h3>${task.history.map((h) => `<p>${day(h.at)} · ${now(h.at)} · ${s(h.event)} · ${s(h.actor === "Lívia" ? "Lívia" : h.actor.split("@")[0])}${h.decision ? `<br>${s(h.decision.question)}<br>${decisionSummary(h.decision)}` : ""}</p>`).join("")}</section>` : ""}
     <div class="decision">
      ${canFinish(task) ? '<button value="done" type="button">Resolver tarefa</button>' : ""}
      <button type="button" data-action="close">${canEdit || create ? "Cancelar" : "Fechar"}</button>
      ${canEdit || create ? `<button value="save" class="primary" type="submit">${create ? "Criar tarefa" : "Salvar alterações"}</button>` : ""}</div>
     </form>`,
    );
    const form = dialog.querySelector("form"),
      key = uid();
    if (chat) {
      reviewTask = {
        id: task.id,
        version: task.version,
        chat: chat.id,
        customer: chat.customer,
        customerVersion: chat.customerVersion,
        review: chat.review,
      };
      dialog.addEventListener("close", () => {
        reviewTask = null;
      }, { once: true });
      const box = form.querySelector(".care-review-context");
      const first = box.querySelector("[data-request]");
      if (first && box.scrollHeight > box.clientHeight)
        box.scrollTop = first.offsetTop - 8;
    }
    form.querySelector('[value="done"]')?.addEventListener("click", () => {
      if (dialog.hasAttribute("data-unsaved")) {
        feedback("Salve suas alterações antes de resolver a tarefa.", dialog);
        return;
      }
      finishTask(task, p);
    });
    form.querySelector("[data-today]")?.addEventListener("click", () => {
      form.elements.due.value = q.today;
      form.elements.due.dispatchEvent(new Event("input", { bubbles: true }));
      form.elements.due.focus();
    });
    form.querySelector("[data-evaluate]")?.addEventListener("click", () => {
      if (dialog.hasAttribute("data-unsaved")) {
        feedback("Salve o prazo ou a troca de responsável antes de abrir a ficha.", dialog);
        return;
      }
      dialog.close();
      editProfile(context(), p);
      dialog.querySelector('[name="note"]')?.focus();
    });
    form.onsubmit = async (e) => {
      e.preventDefault();
      if (busy || offline) return;
      const values = Object.fromEntries(new FormData(form));
      const later = !create && values.due !== task.due;
      const answer = e.submitter?.value === "answer";
      const changed = !create && (later || values.owner !== task.owner);
      if (answer && changed) {
        feedback("Para liberar a decisão, mantenha o prazo e o responsável originais.", dialog);
        return;
      }
      if (!answer && (values.answer || values.amount)) {
        feedback(changed
          ? "A decisão e a tarefa são salvas separadamente. Para alterar o prazo ou o responsável, deixe a decisão e o valor em branco."
          : "Use Liberar decisão para registrar a orientação e o valor.", dialog);
        return;
      }
      const args = create
        ? { ...values, op: "create", urgent: !!values.urgent, key }
        : {
            id: task.id,
            version: task.version,
            op: later ? "later" : "assign",
            owner: values.owner,
            due: values.due,
            key,
          };
      if (args.op === "later" && values.due < q.today) {
        feedback("Escolha hoje ou uma data futura.", dialog);
        return;
      }
      if (!create && !answer && !changed) {
        feedback("Escolha outro prazo ou responsável antes de salvar.", dialog);
        return;
      }
      busy = form.inert = true;
      try {
        if (answer) {
          args.op = "answer";
          args.answer = values.answer;
          args.cents = values.amount ? Math.round(Number(values.amount) * 100) : null;
        }
        await request("tasks", args);
        dialog.close();
        announce(create ? "Tarefa criada." : "Tarefa atualizada.");
        const move = (create || args.op === "later") && page === "pendencias";
        const here = location.hash;
        if (move) {
          delete states[page].resume;
          states[page].filter = values.due > q.today ? "later" : "today";
          states[page].query = "";
        }
        await refresh();
        if (move && page === "pendencias" && location.hash === here)
          location.hash = launch("pendencias", create ? values.customer : task.customer);
      } catch (err) {
        if (dialog.open) feedback(err.detail || explain(err), dialog);
        else offline = true;
      } finally {
        busy = form.inert = false;
        render();
      }
    };
  }
  function simulate(chat) {
    modal(
      chat ? "Mensagem de " + chat.name : "Nova conversa de teste",
      `<p>Somente nesta demonstração. Use informações fictícias.</p><form class="stack"><label>Mensagem da cliente<textarea required maxlength="1000" autofocus rows="3"></textarea></label>
    ${!chat && data.draftRevision ? '<label class="ag-check"><input type="checkbox" id="draft-test">Testar rascunho</label>' : ""}
    <div class="decision"><button type="button" data-action="close">Cancelar</button><button class="primary">Simular mensagem</button></div></form>`,
    );
    const form = dialog.querySelector("form");
    form.onsubmit = (e) => {
      e.preventDefault();
      const text = form.querySelector("textarea").value.trim();
      if (!text) return;
      const version = form.querySelector("input")?.checked
        ? data.draftRevision
        : undefined;
      dialog.close();
      sendAction("customer", chat, {
        text,
        draft_revision: version,
        admission: data.admission,
      });
    };
  }
  function sameThread(a, b) {
    return a && b && a.id === b.id && a.customer === b.customer &&
      a.customerVersion === b.customerVersion && JSON.stringify(a.messages) === JSON.stringify(b.messages);
  }

  async function sendAction(action, chat, extra = {}) {
    if (busy || offline || data.frozen) return;
    const previous = location.hash,
      revision = chat?.review;
    const d = chat && draft(chat);
    const op = { action, id: chat?.id, operation: uid(), ...extra };
    if (action !== "customer") op.review = revision;
    let success = false, newConversation;
    busy = true;
    notice = "";
    if (action === "manual") d.uncertain = op;
    render();
    try {
      let result;
      if (data.connectedCare) {
        const wire = { conversation: chat.id, cursor: revision, operation: op.operation, confirmed: true };
        if (action === "manual") {
          wire.text = op.text;
          if (chat.suggestion && (!d.own || (d.used === chat.suggestion.revision &&
              wire.text === chat.suggestion.text))) wire.suggestion_revision = chat.suggestion.revision;
        } else {
          wire.action = action === "release" ? "return" : action;
          if (action === "release" && chat.resume_pending) wire.resume_pending = true;
        }
        const path = action === "manual" ? "real/inbox/reply" : "real/inbox/action";
        const receipt = await request(path, wire);
        if (
          (linked() || action === "manual" || wire.resume_pending) &&
          (!receipt?.applied || receipt.operation !== wire.operation)
        )
          throw new Error("unknown");
      } else result = await request("action", op);
      success = true;
      if (action === "manual") {
        drafts.delete(chat.id);
        save();
      }
      if (location.hash === previous && page === "pendencias" && action === "resolve") {
        // Keep the now-closed task visible while the operator hands back the chat.
        const st = states[page];
        if (!linked() && st.filter !== "history") st.resume = { id: selected, filter: st.filter };
        st.filter = "history";
        st.query = "";
      } else if (!linked() && location.hash === previous && page === "pendencias" && action === "release") {
        const st = states[page];
        if (st.resume?.id === selected) {
          st.filter = st.resume.filter;
          delete st.resume;
          clearSelection(st);
        }
      }
      if (result && action === "take" && d.own && d.base === revision && !d.uncertain)
        d.base = result.chats.find((x) => x.id === chat.id)?.review;
      if (action === "customer" && !chat && location.hash === previous) {
        const fresh = result.chats.find((x) => x.id === result.opened);
        if (fresh) newConversation = fresh.id;
      }
      // The personal control reports its own state inline, including on small screens.
      if (!returning && (!personal(chat) || chat.resume_pending)) announce(
        {
          take: "Conversa assumida.",
          resolve: "Resolvida. A Lívia segue pausada.",
          release: chat?.resume_pending
            ? "Conversa devolvida. A Lívia vai preparar uma resposta."
            : "A Lívia responderá só às próximas mensagens.",
          manual: data.connectedCare ? "Resposta aceita pelo canal." : "Resposta capturada na demonstração.",
          customer: "Mensagem simulada.",
        }[action],
      );
    } catch (error) {
      if (action === "manual") d.uncertain = null;
      if (error.detail === "authority_unavailable")
        notice = "Envio indisponível. Confira a conexão e os limites do canal.";
      else if (action === "manual" && ["413", "422"].includes(error.message))
        notice = "Revise o tamanho e o conteúdo da mensagem antes de enviar.";
      else if (error.message === "409")
        notice = action === "manual"
          ? "Mensagem não enviada. Confira a conversa e revise sua resposta."
          : "A conversa mudou. Confira o histórico antes de continuar.";
      else if (action === "manual") {
        d.uncertain = op;
        d.own = true;
        d.text = extra.text;
      } else notice = explain(error);
    } finally {
      try {
        await refresh();
      } catch {
        offline = true;
      }
      const current = active && currentChat();
      if (success && linked() && action === "take" && d.own && d.base === revision &&
          !d.uncertain && sameThread(chat, current) && current.can_reply &&
          current.suggestion?.revision === chat.suggestion?.revision &&
          JSON.stringify(current.issue) === JSON.stringify(chat.issue))
        d.base = current.review;
      busy = false;
      render();
      if (success && location.hash === previous && newConversation)
        location.hash = launch("conversas", newConversation);
      if (success && location.hash === previous && action === "manual") {
        const log = $(".care-history");
        if (log) log.scrollTop = log.scrollHeight;
      }
    }
    return success && !offline;
  }
  function transfer(chat) {
    const operators = q.operators.filter((addr) => addr !== q.me);
    modal(
      "Transferir conversa",
      `<form class="stack"><label>Quem assume o atendimento de ${s(chat.name)}?
       <select name="owner" required>${opt("", "Escolha uma pessoa")}${operators.map((addr) => opt(addr, addr)).join("")}</select></label>
       <p>A conversa continua pausada. Seu rascunho será descartado ao transferir.</p>
       <div class="decision"><button type="button" data-action="close">Cancelar</button><button class="primary">Transferir</button></div></form>`,
    );
    const form = dialog.querySelector("form");
    const op = uid();
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (busy) return;
      busy = form.inert = true;
      try {
        await request("tasks/transfer", {
          conversation: chat.id,
          review: chat.review,
          owner: form.elements.owner.value,
          operation: op,
        });
        dialog.close();
        announce("Conversa transferida.");
        await refresh();
      } catch (err) {
        if (dialog.open) feedback(err.detail || explain(err), dialog);
        else notice = explain(err);
      } finally {
        busy = form.inert = false;
        render();
      }
    };
  }
  function recover(chat) {
    modal(
      "Recuperar conversa?",
      `<p>Outra pessoa assumiu o atendimento de ${s(chat.name)}. Se você assumir agora, só você poderá responder.</p>
      <div class="decision"><button data-action="close" autofocus>Cancelar</button><button class="primary" id="care-recover">Assumir agora</button></div>`,
    );
    dialog.querySelector("#care-recover").onclick = () => {
      dialog.close();
      sendAction("take", chat, { confirmed: true });
    };
  }
  // An assignment and an outstanding handoff are distinct server decisions.
  // Each mutation requires its own receipt and a fresh, authorized cursor.
  let returning = false;
  async function handBack(original) {
    const route = location.hash;
    let chat = original;
    returning = true;
    try {
      for (const action of ["take", "resolve"]) {
        if (chat.action !== action) continue;
        if (action === "take" && !waiting(chat)) break;
        if (action === "resolve" && (!chat.pending || !chat.issue)) break;
        if (!await sendAction(action, chat)) return;
        const next = active && currentChat();
        if (location.hash !== route || !linked() || data.frozen || offline ||
            !sameThread(original, next) || next.review === chat.review || next.recover ||
            next.reply_mode !== "ready" || !next.can_reply || draft(next).uncertain ||
            (action === "take" && JSON.stringify(next.issue) !== JSON.stringify(original.issue)) ||
            (action === "resolve" && next.pending))
          return announce("Confira o estado da conversa antes de continuar.");
        chat = next;
      }
    } finally {
      returning = false;
    }
    if (chat.action !== "release" || chat.pending)
      return announce("Revise o atendimento antes de devolver a conversa.");
    // Only after resolution can the server reveal whether one suppressed
    // message is eligible. Never authorize that reply without showing it.
    if (chat.resume_pending) return release(chat);
    return sendAction("release", chat, { confirmed: true });
  }
  function release(chat) {
    const d = draft(chat);
    if (d.uncertain) {
      announce("Confira o envio antes de devolver a conversa.");
      return;
    }
    const prepare = linked() && (waiting(chat) || chat.action === "resolve");
    const human = chat.issue?.reason?.startsWith("Atendimento humano prioritário") ||
      chat.issue?.reason?.startsWith("Pediu atendimento humano");
    if (prepare && human && !chat.messages.some(m => m.author === "Equipe" &&
        m.at >= chat.issue.since && !m.incident && ["accepted", "sent", "delivered", "read"].includes(m.delivery))) {
      modal("A cliente precisa da recepção",
        `<p>Responda pessoalmente antes de devolver a conversa à Lívia.</p>
        <div class="decision"><button id="care-write" class="primary">Escrever resposta</button></div>`);
      dialog.querySelector("#care-write").onclick = () => {
        dialog.close();
        if (currentChat()?.id === chat.id) $("#care-text")?.focus();
      };
      return;
    }
    const pending = data.connectedCare && chat.resume_pending;
    const last = chat.messages.at(-1);
    const customer = s(name(person(chat)));
    modal(
      "Devolver à Lívia?",
      `${prepare
        ? `<p>A Lívia voltará a atender ${customer}. Se a última mensagem puder receber uma resposta agora, você ainda vai confirmá-la.</p>
           ${chat.pending ? `<p class="care-resolution">${i("pendencias")}A pendência desta conversa será encerrada.</p>` : ""}`
        : pending
        ? `<p>A Lívia vai preparar agora uma resposta para a última mensagem de ${customer}.</p>
           ${last?.author === "Cliente" ? `<blockquote class="care-unanswered" tabindex="0" dir="auto">${s(last.text)}</blockquote>` : ""}`
        : `<p>A Lívia vai responder a partir da próxima mensagem de ${customer}. Nada será enviado agora.</p>`}
    ${d.text.trim() ? "<p>Seu rascunho fica nesta aba e não será enviado.</p>" : ""}
    <div class="decision"><button data-action="close" autofocus>Manter pausada</button><button class="primary" id="care-release">Devolver à Lívia</button></div>`,
    );
    dialog.querySelector("#care-release").onclick = () => {
      dialog.close();
      const current = currentChat();
      if (!active || busy || offline || data.frozen || current?.id !== chat.id ||
          current.review !== chat.review || current.action !== chat.action ||
          current.resume_pending !== chat.resume_pending || draft(current).uncertain)
        return announce("A conversa mudou. Confira o histórico antes de devolver.");
      if (prepare) return handBack(current);
      if (current.action === "release") sendAction("release", current, { confirmed: true });
    };
  }
  function changeFilter(value) {
    const st = states[page];
    if (st.filter === value) return;
    delete st.resume;
    const matchesCurrent = listItems(page, value).some((r) =>
      r.id === selected && matches(r, tidy(st.query.trim())));
    if (!matchesCurrent) {
      capture();
      clearSelection(st);
    }
    st.filter = value;
    st.limit = batch;
    render();
  }
  function search(value) {
    const st = states[page], term = tidy(value.trim()), list = $(".care-items");
    st.query = value;
    st.limit = batch;
    // Remove the old actions synchronously, before debouncing a large directory.
    const row = available.find((r) => r.id === selected);
    if (!row || !matches(row, term)) {
      capture();
      clearSelection(st);
      epoch++;
      $(".care-stage").classList.remove("opened");
      $(".care-detail").setAttribute("aria-label", "Seleção");
      $(".care-detail").innerHTML = selectHint();
      document.body.classList.remove("care-focused");
    }
    clearTimeout(searchTimer);
    const update = () => {
      filtered = available.filter((r) => matches(r, term));
      st.limit = Math.max(batch, filtered.findIndex((r) => r.id === selected) + 1);
      list.innerHTML = grouped(filtered, st);
      list.scrollTop = 0;
      list.removeAttribute("aria-busy");
      $(".care-total").textContent = filtered.length;
      save();
    };
    if (available.length <= batch) return update();
    list.setAttribute("aria-busy", "true");
    list.innerHTML = skeleton("Buscando…");
    $(".care-total").textContent = "…";
    searchTimer = setTimeout(update, 130);
  }
  main.addEventListener("change", (e) => {
    if (e.target.id === "care-filter") changeFilter(e.target.value);
  });
  main.addEventListener("keydown", (e) => {
    if (e.target.id !== "care-text") return;
    if (!e.isComposing && e.key === "Enter" && ($(".suggested") || !e.target.value.trim()))
      e.preventDefault();
  });
  main.addEventListener("input", (e) => {
    if (e.target.id === "care-search") search(e.target.value);
    if (e.target.id === "care-text") {
      const c = currentChat();
      if (!c || busy || e.target.readOnly) return;
      const d = draft(c);
      if (!d.text) d.base = c.review;
      d.text = e.target.value;
      d.own = true;
      if (linked()) {
        $("[data-length]").textContent = d.text.length + "/4000";
        const use = $('.care-offer [data-care="edit"]');
        if (use) use.textContent = (d.text.trim() ? "Revisar " : "Usar ") + (c.suggestion ? "sugestão" : "resposta");
      } else {
        d.dismiss = c.suggestion?.revision;
        $(".care-caption")?.remove();
        $(".care-editor")?.classList.remove("suggested");
        $(".care-hint span").textContent = replyHint(c);
      }
      save();
      autosize();
      $(".care-send").disabled =
        !c.can_reply ||
        !d.text.trim() ||
        d.base !== c.review ||
        busy ||
        !!d.uncertain;
    }
  });
  main.addEventListener("click", async (e) => {
    if (!active) return;
    const cross = e.target.closest(".care-detail a.care-link");
    if (
      cross &&
      !cross.closest(".care-mobile") &&
      selected &&
      small.matches &&
      /^#(clientes|conversas|pendencias)\//.test(cross.hash)
    ) {
      returnLink = {
        to: cross.hash,
        href: launch(page, selected),
        title: titles[page],
      };
    }
    const cell = e.target.closest("[data-cell]");
    if ((page === "inicio" || page === "clientes") &&
        e.target.closest('a[href^="#pendencias"]') && !e.target.closest(".care-mobile") &&
        !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) {
      // The home panel and the customer card link to open obligations,
      // even if the same person has a previously selected historical task.
      states.pendencias = freshList("pendencias");
    }
    if (cell) {
      focusBack = cell.dataset.cell;
      // The default split-pane selection is already on screen. A delayed
      // hashchange would replace the composer underneath the first keystrokes.
      if (
        !small.matches &&
        cell.classList.contains("is-current") &&
        !e.metaKey &&
        !e.ctrlKey &&
        !e.shiftKey &&
        !e.altKey
      ) {
        e.preventDefault();
        history.replaceState(null, "", cell.hash);
        target = selected;
      }
      return;
    }
    const b = e.target.closest("button[data-care]");
    if (!b || busy || b.disabled || e.detail > 1 || !b.isConnected) return;
    const cmd = b.dataset.care,
      k = b.dataset.key;
    const chat = currentChat(),
      p = people.get(selected) || (chat && person(chat));
    const d = chat && draft(chat);
    const task = q.items.find((x) => x.id === k && x.customer === p?.id);
    switch (cmd) {
      case "filter":
        return changeFilter(k);
      case "newProfile":
        return editProfile(context());
      case "profile":
        return editProfile(context(), p);
      case "fields":
        return editField(context());
      case "link":
        return linkProfile(context(), p);
      case "lead":
        return editLead(
          context(),
          p,
          p.leads.find((x) => x.id === k),
        );
      case "tab":
        profileTabs.set(selected, k);
        return render();
      case "more": {
        const st = states[page], old = st.limit;
        st.limit += batch;
        $(".care-items").innerHTML = grouped(filtered, st);
        $(".care-items").querySelectorAll("[data-cell]")[old]?.focus();
        save();
        return;
      }
      case "clear": {
        const field = $("#care-search");
        if (field.value) {
          field.value = "";
          field.dispatchEvent(new Event("input", { bubbles: true }));
          field.focus();
        } else changeFilter(defaultFilter(page));
        return;
      }
      case "memory":
        return memoryAction(p, k, refresh);
      case "finish":
        if (task?.kind === "manual") return finishTask(task, p);
        break;
      case "task":
        if (task) return showTask(task, people.get(task.customer));
        break;
      case "create":
        return showTask(null, page === "clientes" ? p : null);
      case "send": {
        const text = !linked() && data.connectedCare && !d.own && chat.suggestion ? chat.suggestion.text : $("#care-text")?.value.trim();
        if (
          !text ||
          !chat.can_reply ||
          d.uncertain ||
          (d.own && d.base !== chat.review)
        )
          return;
        return sendAction("manual", chat, { text });
      }
      case "undo":
        if (d.before === undefined || d.uncertain) return;
        Object.assign(d, d.before);
        delete d.before;
        render();
        ($('.care-offer [data-care="edit"]') || $("#care-text"))?.focus();
        return;
      case "reopen":
        delete d.dismiss;
        return render();
      case "edit":
        if (linked()) return useOffer(chat, d);
        own(chat, true);
        $("#care-text").focus();
        return;
      case "dismiss":
        if (linked()) {
          d.dismiss = replyOffer(chat)?.revision;
          return render();
        }
        own(chat, false);
        $("#care-text").focus();
        return;
      case "review":
        d.base = chat.review;
        return render();
      case "check": {
        const pending = d.uncertain;
        if (!pending) return;
        busy = true;
        render();
        try {
          const receipt = data.connectedCare
            ? await request("real/inbox/receipt", { conversation: pending.id, operation: pending.operation, cursor: pending.review, text: pending.text, confirmed: true })
            : await request("action/check", pending);
          if (receipt.captured) {
            drafts.delete(chat.id);
            announce("Resposta confirmada no histórico.");
          } else if (data.connectedCare && receipt.uncertain) {
            notice = "Entrega ainda incerta. Confira o canal com a gerência. Não reenvie.";
          } else {
            d.uncertain = null;
            notice =
              "Não há confirmação desta resposta. Confira o histórico antes de enviar.";
          }
          await refresh();
        } catch {
          offline = true;
        } finally {
          busy = false;
          render();
        }
        return;
      }
      case "recover":
        return recover(chat);
      case "transfer":
        return transfer(chat);
      case "take":
      case "resolve":
        return sendAction(cmd, chat);
      case "release":
        return release(chat);
      case "newChat":
        return simulate(null);
      case "simulate":
        return simulate(chat);
      case "diagnosis":
        return window.liviaDiagnosis(chat.messages[Number(k)].diagnosis);
      case "closeNotice":
        notice = "";
        return render();
      case "retry":
        try {
          await refresh();
        } catch {
          offline = true;
          render();
        }
    }
  });
  small.addEventListener("change", () => render());
  const resize = () => {
    const history = $(".care-history");
    const atEnd =
      history &&
      history.scrollTop + history.clientHeight >= history.scrollHeight - 40;
    main.style.setProperty(
      "--usable",
      Math.round(visualViewport.height) + "px",
    );
    if (history && (atEnd || document.activeElement?.id === "care-text"))
      requestAnimationFrame(() => (history.scrollTop = history.scrollHeight));
  };
  if (window.visualViewport) {
    visualViewport.addEventListener("resize", resize);
    resize();
  }
  function updateWait() {
    if (!active) return;
    for (const node of main.querySelectorAll("time[data-wait]")) {
      const text = when(Number(node.dataset.wait));
      if (node.textContent !== text) node.textContent = text;
    }
  }
  return { open, leave, sync, updateWait };
}
