import {
  main,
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
import { phone } from "./visit-summary.js";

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
const sortTasks = (a, b) =>
  Number(a.kind === "lead") - Number(b.kind === "lead") ||
  Number(b.urgent) - Number(a.urgent) ||
  a.due.localeCompare(b.due);

export function desk(refresh) {
  const drafts = new Map(),
    states = {},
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
    profileTab = "Resumo",
    epoch = 0;
  const $ = (sel) => main.querySelector(sel);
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
  function ownership(chat) {
    if (chat.reply_mode === "offline") return ["idle", "Teste inativo"];
    if (chat.reply_mode === "other") return ["human", "Com a equipe"];
    if (chat.reply_mode === "blocked") return ["waiting", "Em revisão"];
    if (chat.control === "human")
      return ["human", chat.action || chat.reply_mode === "ready" ? "Com você" : "Com a equipe"];
    if (chat.pending) return ["waiting", "Precisa de atenção"];
    if (data.real?.assisted) return ["human", "Com a equipe"];
    return [chat.control, byStatus[chat.control]];
  }
  function ownerLabel(chat) {
    const [mode, label] = ownership(chat);
    return `<span class="care-owner ${s(mode)}">${s(label)}</span>`;
  }
  function draft(chat) {
    const old = drafts.get(chat.id);
    if (
      old &&
      !old.text &&
      !old.uncertain &&
      old.base !== chat.review &&
      (!old.dismiss || old.dismiss !== chat.suggestion?.revision)
    )
      drafts.delete(chat.id);
    if (!drafts.has(chat.id))
      drafts.set(chat.id, { text: "", own: false, base: chat.review });
    return drafts.get(chat.id);
  }
  function context() {
    return {
      crm: q.crm,
      async reload(id) {
        if (id && page === "clientes" && id !== selected)
          location.hash = launch("clientes", id);
        await refresh();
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
    return groups;
  }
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
  function matches({ p, chat, tasks }, query) {
    return (
      !query ||
      tidy(
        [
          name(p),
          p.phone,
          chat?.messages.at(-1)?.text,
          p.origin,
          tasks?.map((t) => t.reason),
          p.leads?.map((l) => l.name),
        ]
          .flat()
          .join(" "),
      ).includes(tidy(query)) ||
      (/^\d[\d\s()-]+$/.test(query) &&
        p.phone?.replace(/\D/g, "").includes(query.replace(/\D/g, "")))
    );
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
    return `<a data-cell="${s(id)}" class="care-row ${chosen === id ? "is-current" : ""}" href="${launch(type, id)}" ${chosen === id ? 'aria-current="true"' : ""}>
    ${badge(p)}<span class="care-copy">
    <span class="care-line"><strong>${s(name(p))}</strong>${date ? `<time ${since ? `data-wait="${Number(since)}"` : ""} class="${late && !closed ? "late" : ""}">${s(date)}</time>` : ""}</span>
    <span class="care-brief">${t?.urgent && !closed ? '<span class="care-dot" aria-label="Urgente"></span>' : ""}${s(reason)}${tasks?.length > 1 ? ` · +${tasks.length - 1}` : ""}</span>
    ${chat && !t ? ownerLabel(chat) : next ? `<span class="care-next">${s(next)}${t && !closed ? `<span>${s(t.owner === q.me ? "Você" : t.owner || "Equipe")}</span>` : ""}</span>` : ""}</span></a>`;
  }
  function filters(type, st) {
    const choices =
      type === "pendencias"
        ? [
            ["today", "Hoje"],
            ...(q.items.some((t) => t.status === "open" && t.owner === q.me) ||
            st.filter === "mine"
              ? [["mine", "Minhas"]]
              : []),
            ["later", "Próximas"],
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
    const search = `<label class="care-find">${i("search")}<input aria-label="Buscar em ${titles[type]}" type="search" id="care-search" value="${s(st.query)}" placeholder="${type === "clientes" ? "Nome, telefone ou serviço" : "Buscar cliente"}"></label>`;
    return type === "pendencias"
      ? `<div class="care-segment">${choices.map(([k, v]) => act("filter", v, "", `data-key="${k}" aria-pressed="${k === st.filter}"`)).join("")}</div>${search}`
      : `${search}<select aria-label="Filtrar ${titles[type]}" id="care-filter">${choices.map(([k, v]) => opt(k, v, st.filter)).join("")}</select>`;
  }
  function grouped(rows, st) {
    if (!rows.length)
      return blank(
        st.query ? "Nenhum resultado" : "Tudo em dia",
        st.query
          ? "Confira o nome ou telefone."
          : page === "pendencias"
            ? "Nenhuma tarefa nesta lista."
            : "Nenhum registro neste filtro.",
      );
    if (page !== "pendencias" || st.filter !== "today")
      return rows.map((x) => row(x, page, selected)).join("");
    const sections = ["Em atraso", "Hoje", "Oportunidades"];
    return sections
      .map((label, n) => {
        const part = rows.filter(
          ({ tasks: [t] }) =>
            (t.kind === "lead" ? 2 : t.due < q.today ? 0 : 1) === n,
        );
        return part.length
          ? `<h3 class="care-band">${label} · ${part.length}</h3>${part.map((x) => row(x, page, selected)).join("")}`
          : "";
      })
      .join("");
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
         .join("") || blank("Tudo em dia")
     }</div></section>`;
    const status = data.team
      ? data.capture
        ? "Agenda da equipe · conversas de teste, sem envio externo"
        : "Agenda da equipe · WhatsApp e IA desligados"
      : data.connectedCare
        ? data.externalAgenda
          ? "WhatsApp · confirme horários na agenda oficial"
          : "WhatsApp · agenda integrada"
        : data.paused ? "Simulação pausada" : "Demonstração · mensagens fictícias, sem envio externo";
    return `<div class="care-heading"><h1>Início</h1>${startConversation()}</div>
    <div class="care-home"><p class="care-status">${i("time")} ${status} ${data.team || data.reception ? "" : link("#conexoes", "Ver conexão", "right")}</p>
    <div>${panel("pendencias", "Atenção necessária hoje · " + q.count, today)}${panel("conversas", "Conversas recentes", recent)}</div></div>`;
  }
  function taskPill(t) {
    return `<button class="care-task" data-care="task" data-key="${t.id}">
    ${i(t.kind === "photo" ? "photo" : "pendencias")}<span><b>${s(t.reason)}</b><small>${t.status === "open" ? s(t.action) : t.status === "done" ? "Resolvida" : "Encerrada"} · ${s(t.owner === q.me ? "Você" : t.owner || "Equipe")} · ${t.due === q.today ? "Hoje" : day(t.due)}</small></span>${i("mais")}</button>`;
  }
  function controls(chat) {
    if (!chat.action || (data.team && !data.capture)) return "";
    if (chat.recover)
      return act("recover", "Recuperar conversa", "", 'class="care-outline"');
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
    if (suggestion) return "Digite para começar outra mensagem.";
    return data.connectedCare ? "Resposta pelo WhatsApp" : "Somente nesta demonstração.";
  }
  function composer(chat) {
    if (data.team && !data.capture)
      return '<div class="care-compose"><p>Histórico para consulta. O canal de atendimento está desligado.</p></div>';
    if (personal(chat)) return personalControls(chat);
    const d = draft(chat),
      blocked = modes[chat.reply_mode];
    const check = d.uncertain
      ? `<p class="care-warning" role="alert">Envio sem confirmação. Confira o histórico. ${act("check", "Conferir envio")}</p>`
      : "";
    if (chat.reply_mode === "offline")
      return `<div class="care-compose care-pilot">
        <div class="care-pilot-copy">${i("time")}<div><strong>Teste inativo</strong><small>${s(blocked)}</small></div></div>
        <button class="care-outline" type="button" disabled>${i("conversas")}${chat.manual ? "Devolver à Lívia" : "Ativar Lívia"}</button></div>`;
    if (blocked)
      return `<div class="care-compose">${check || `<p class="care-warning">${s(blocked)}</p>`}${d.text ? `<label>Seu rascunho<textarea readonly>${s(d.text)}</textarea></label>` : ""}</div>`;
    const stale = !d.uncertain && d.own && d.text && d.base !== chat.review;
    const task = preparingDrafts.get(chat.id);
    const preparing = !d.own && !chat.suggestion &&
      (chat.preparing_suggestion || (task && task.source === chat.messages.at(-1)?.id));
    const suggest =
      !d.own && chat.suggestion && d.dismiss !== chat.suggestion.revision;
    const content = suggest ? chat.suggestion.text : d.text;
    return `<div class="care-compose">
    ${stale ? `<div class="care-warning" role="alert">A conversa mudou. Seu rascunho foi mantido. ${act("review", "Revisei a conversa")}</div>` : ""}
    ${check}
    <div class="care-editor ${suggest ? "suggested" : ""}">
    ${preparing ? `<div class="care-caption" role="status"><b>${i("time")}Lívia está preparando uma sugestão…</b></div>` : ""}
    ${suggest ? `<div class="care-caption"><b role="status">${i("edit")}Sugestão da Lívia</b>${act("edit", "Editar")}${act("dismiss", "", "close", 'aria-label="Dispensar sugestão"')}</div>` : ""}
    <div class="care-input"><textarea id="care-text" rows="1" maxlength="1000" aria-label="Mensagem para ${s(chat.name)}" placeholder="Escreva uma mensagem" ${busy || d.uncertain ? "readonly" : ""}>${s(content)}</textarea>
    ${act("send", "", "send", `class="care-send" aria-label="Enviar resposta" ${!chat.can_reply || busy || stale || d.uncertain || !content.trim() ? "disabled" : ""}`)}</div></div>
    <div class="care-hint"><span>${replyHint(chat, suggest)}</span>
    ${data.team || data.connectedCare ? "" : act("simulate", "Simular mensagem")}</div></div>`;
  }
  function thread(p, c, tasks) {
    const story = c?.messages || [];
    const links = `${p?.id ? link(launch("clientes", p.id), "Ficha", "clientes") : ""}${link(p?.id && !p.provisional && data.canBook !== false && !data.externalAgenda ? launch("agenda/marcar", p.id) : "#agenda", "Agenda", "agenda")}`;
    const title = `<div class="care-id">${badge(p, "big")}<div><h2>${s(name(p))}</h2><small>${c ? ownerLabel(c) : s(phone(p.phone))}</small></div></div>`;
    return `<div class="care-person care-chat">${title}<div class="care-tools">${links}${c && !personal(c) ? controls(c) : ""}</div></div>
    ${tasks.length ? `<div class="care-tasks">${tasks.map(taskPill).join("")}</div>` : ""}
    ${
      !c
        ? `<div class="care-history care-internal"><h2>${s(tasks[0] && tasks[0].status !== "open" ? "Histórico da tarefa" : tasks[0]?.action || "Tarefa interna")}</h2><p>${s(p.summary || p.preferences || "Esta ficha ainda não tem conversa vinculada.")}</p>${tasks[0] ? act("task", "Ver tarefa", "pendencias", `data-key="${tasks[0].id}" class="care-primary"`) : ""}</div>`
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
       <div class="care-msg ${mine ? "mine" : ""} ${m.author === "Lívia" ? "care-livia" : ""}">${mine ? `<b>${s(m.author)}</b>` : ""}<span>${s(m.text)}</span><time>${now(m.at)}</time>
       ${m.diagnosis ? act("diagnosis", "Ver análise", "", `data-key="${idx}"`) : ""}</div>`;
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
    if (!data.connectedCare || !chat?.suggestible || chat.preparing_suggestion || offline || busy ||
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
  function render() {
    if (!active) return;
    const focus = capture(),
      st = states[page],
      version = ++epoch;
    main.classList.add("care");
    const alert = offline
      ? `<div class="care-warning" role="alert">Sem conexão. Dados da última consulta. ${act("retry", "Tentar novamente")}</div>`
      : notice
        ? `<div class="care-warning" role="alert">${s(notice)}${act("closeNotice", "Entendi")}</div>`
        : "";
    document.body.classList.remove("care-focused");
    if (page === "inicio") {
      main.innerHTML = alert + home();
      return;
    }
    const all = listItems(page, st.filter),
      rows = all.filter((x) => matches(x, st.query));
    const pending = page === "pendencias",
      clients = page === "clientes";
    const explicit = target || st.selected;
    const suggested =
      pending &&
      st.filter === "today" &&
      rows.find((r) => byChat.get(r.id)?.suggestion);
    selected = explicit || (!small.matches && (suggested?.id || rows[0]?.id));
    if (selected) st.selected = selected;
    const record = rows.find((r) => r.id === selected);
    const c = page === "conversas" ? chats.get(selected) : byChat.get(selected);
    const p = people.get(selected) || (c && person(c));
    const ts = record?.tasks || taskGroups.get(p?.id) || [];
    const detail = Boolean(selected && (!small.matches || target));
    if (detail && !clients) suggest(c);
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
      `<div class="care-heading"><h1>${titles[page]}</h1>${action}</div>
    <div class="care-stage ${detail ? "opened" : ""} ${page === "conversas" ? "care-inbox" : clients ? "care-clients" : ""}">
      <section class="care-list" aria-label="${titles[page]}">
        <div class="care-filters"><div class="care-line"><h2>${title}</h2><span class="care-total">${rows.length}</span></div>${filters(page, st)}</div>
        <div class="care-items" data-scroll="${page}-${st.filter}">${grouped(rows, st)}</div>
      </section>
      <section class="care-detail" aria-label="${p ? s(name(p)) : "Seleção"}">
        ${detail ? `<div class="care-mobile">${returnLink?.to === location.hash ? link(returnLink.href, returnLink.title, "back") : link("#" + page, titles[page], "back")}</div>` : ""}
        ${detail && p ? (clients ? customerDetail({ p, badge, q, tab: profileTab, act, link, chat: c, owner: c && ownerLabel(c), tasks: ts, canBook: data.canBook !== false && !data.externalAgenda, version, current: () => version === epoch && active }) : thread(p, c, ts)) : blank(selected ? "Este registro mudou" : "Selecione uma pessoa", selected ? "Volte à lista para conferir." : "O histórico aparecerá aqui.")}
      </section>
    </div>`;
    document.body.classList.toggle("care-focused", detail && small.matches);
    if (offline || busy)
      main
        .querySelectorAll('button:not([data-care="retry"]),textarea')
        .forEach((b) => (b.disabled = true));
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
      if (key === "clientes" && id && states.clientes?.selected !== id)
        profileTab = "Resumo";
      if (returnLink?.to !== location.hash) returnLink = null;

      active = false;
      notice = "";
    }
    page = key;
    target = id;
    data = snapshot;
    q = data.queue;
    offline = mode !== "normal";
    states[page] ??= {
      query: "",
      filter: page === "pendencias" ? "today" : "all",
    };
    people = new Map(q.crm.customers.map((p) => [p.id, p]));
    chats = new Map(data.chats.map((c) => [c.id, c]));
    byChat = new Map(
      data.chats.filter((c) => c.customer).map((c) => [c.customer, c]),
    );
    taskGroups = groupTasks();
    if (reviewTask && dialog.open) {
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
    if (move && selected && !small.matches) {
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
    active = false;
    epoch++;
    page = null;
    document.body.classList.remove("care-focused");
    main.classList.remove("care");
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
    $(".care-caption")?.remove();
    $(".care-editor")?.classList.remove("suggested");
    $(".care-hint span").textContent = replyHint(chat);
    $(".care-send").disabled = !chat.can_reply || !d.text;
    autosize();
  }
  function currentChat() {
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
  function showTask(task, p) {
    const peopleList = [...people.values()].filter(
      (x) => x.kind === "customer",
    );
    const create = !task;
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
         ? `<label>Cliente<select name="customer" required autofocus>${opt("", "Escolha uma cliente")}${peopleList.map((x) => opt(x.id, name(x) + " · " + x.phone, p?.id)).join("")}</select></label>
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
      <label>Prazo<input type="date" name="due" value="${s(task?.due || q.today)}" required></label></div>
      ${create ? '<label class="ag-check"><input type="checkbox" name="urgent">Urgente</label>' : ""}`
         : ""
     }
     ${!create ? `<section class="care-timeline"><h3>Histórico</h3>${task.history.map((h) => `<p>${day(h.at)} · ${now(h.at)} · ${s(h.event)} · ${s(h.actor === "Lívia" ? "Lívia" : h.actor.split("@")[0])}${h.decision ? `<br>${s(h.decision.question)}<br>${decisionSummary(h.decision)}` : ""}</p>`).join("")}</section>` : ""}
     <div class="decision">
      ${canEdit && task.kind !== "identity" && !task.source.startsWith("chat:") ? '<button value="done" type="submit">Resolver tarefa</button>' : ""}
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
    form.querySelector("[data-evaluate]")?.addEventListener("click", () => {
      dialog.close();
      editProfile(context(), p);
      dialog.querySelector('[name="note"]')?.focus();
    });
    form.onsubmit = async (e) => {
      e.preventDefault();
      if (busy) return;
      const values = Object.fromEntries(new FormData(form));
      const later = !create && values.due !== task.due;
      const args = create
        ? { ...values, op: "create", urgent: !!values.urgent, key }
        : {
            id: task.id,
            version: task.version,
            op:
              e.submitter?.value === "done"
                ? "done"
                : later
                  ? "later"
                  : "assign",
            owner: values.owner,
            due: values.due,
            key,
          };
      busy = true;
      try {
        if (e.submitter?.value === "answer") {
          if (values.owner !== task.owner) {
            feedback("Salve a troca de responsável antes de liberar a decisão.", dialog);
            return;
          }
          args.op = "answer";
          args.answer = values.answer;
          args.cents = values.amount ? Math.round(Number(values.amount) * 100) : null;
        }
        await request("tasks", args);
        dialog.close();
        announce(create ? "Tarefa criada." : "Tarefa atualizada.");
        if (create && page === "pendencias") {
          states[page].filter = values.due > q.today ? "later" : "today";
          states[page].query = "";
          location.hash = launch("pendencias", values.customer);
        }
        await refresh();
      } catch (err) {
        feedback(err.detail || explain(err), dialog);
      } finally {
        busy = false;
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
  async function sendAction(action, chat, extra = {}) {
    if (busy || offline) return;
    const previous = location.hash,
      revision = chat?.review;
    const d = chat && draft(chat);
    const op = { action, id: chat?.id, operation: uid(), ...extra };
    if (action !== "customer") op.review = revision;
    let success = false;
    busy = true;
    notice = "";
    render();
    try {
      let result;
      if (data.connectedCare) {
        const wire = { conversation: chat.id, cursor: revision, operation: op.operation, confirmed: true };
        if (action === "manual") {
          wire.text = op.text;
          if (!d.own && chat.suggestion) wire.suggestion_revision = chat.suggestion.revision;
        } else {
          wire.action = action === "release" ? "return" : action;
          if (action === "release" && chat.resume_pending) wire.resume_pending = true;
        }
        const path = action === "manual" ? "real/inbox/reply" : "real/inbox/action";
        const receipt = await request(path, wire);
        if (
          (action === "manual" || wire.resume_pending) &&
          (!receipt?.applied || receipt.operation !== wire.operation)
        )
          throw new Error("unknown");
      } else result = await request("action", op);
      success = true;
      if (action === "manual") drafts.delete(chat.id);
      if (result && action === "take" && d.own && d.base === revision && !d.uncertain)
        d.base = result.chats.find((x) => x.id === chat.id)?.review;
      if (action === "customer" && !chat && location.hash === previous) {
        const fresh = result.chats.find((x) => x.id === result.opened);
        if (fresh) location.hash = launch("conversas", fresh.id);
      }
      // The personal control reports its own state inline, including on small screens.
      if (!personal(chat) || chat.resume_pending) announce(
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
      busy = false;
      render();
      if (success && location.hash === previous && action === "manual") {
        const log = $(".care-history");
        if (log) log.scrollTop = log.scrollHeight;
      }
    }
  }
  function transfer(chat) {
    const operators = q.operators.filter((addr) => addr !== q.me);
    modal(
      "Transferir conversa",
      `<form class="stack"><label>Quem assume o atendimento de ${s(chat.name)}?
       <select name="owner" required>${opt("", "Escolha uma pessoa")}${operators.map((addr) => opt(addr, addr)).join("")}</select></label>
       <p>A conversa continua pausada. Seu rascunho permanece nesta janela.</p>
       <div class="decision"><button type="button" data-action="close">Cancelar</button><button class="primary">Transferir</button></div></form>`,
    );
    const form = dialog.querySelector("form");
    const op = uid();
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (busy) return;
      busy = true;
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
        busy = false;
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
  function release(chat) {
    const d = draft(chat);
    if (d.uncertain) {
      announce("Confira o envio antes de devolver a conversa.");
      return;
    }
    const pending = data.connectedCare && chat.resume_pending;
    const last = chat.messages.at(-1);
    const customer = s(name(person(chat)));
    modal(
      "Devolver à Lívia?",
      `${pending
        ? `<p>A Lívia vai preparar agora uma resposta para a última mensagem de ${customer}.</p>
           ${last?.author === "Cliente" ? `<blockquote class="care-unanswered" tabindex="0" dir="auto">${s(last.text)}</blockquote>` : ""}`
        : `<p>A Lívia vai responder a partir da próxima mensagem de ${customer}. Nada será enviado agora.</p>`}
    ${d.text.trim() ? "<p>Seu rascunho fica nesta aba e não será enviado.</p>" : ""}
    <div class="decision"><button data-action="close" autofocus>Manter pausada</button><button class="primary" id="care-release">Confirmar devolução</button></div>`,
    );
    dialog.querySelector("#care-release").onclick = () => {
      dialog.close();
      const current = currentChat();
      if (current?.id !== chat.id || current.review !== chat.review ||
          current.action !== "release" || current.resume_pending !== chat.resume_pending)
        return announce("A conversa mudou. Confira o histórico antes de devolver.");
      sendAction("release", chat, { confirmed: true });
    };
  }
  function changeFilter(value) {
    states[page].filter = value;
    states[page].selected = null;
    target = null;
    history.replaceState(null, "", "#" + page);
    render();
  }
  main.addEventListener("change", (e) => {
    if (e.target.id === "care-filter") changeFilter(e.target.value);
  });
  main.addEventListener("beforeinput", (e) => {
    if (e.target.id !== "care-text" || busy) return;
    const c = currentChat();
    if (c && !draft(c).own && $(".suggested")) {
      if (
        e.cancelable &&
        !e.isComposing &&
        e.inputType.startsWith("insert") &&
        e.data != null
      ) {
        e.preventDefault();
        own(c, false);
        e.target.value = e.data.slice(0, 1000);
        e.target.dispatchEvent(new Event("input", { bubbles: true }));
      } else own(c, false);
    }
  });
  main.addEventListener("keydown", (e) => {
    if (e.target.id !== "care-text") return;
    if (e.key === "Enter" && ($(".suggested") || !e.target.value.trim()))
      e.preventDefault();
  });
  main.addEventListener("input", (e) => {
    if (e.target.id === "care-search") {
      const st = states[page];
      st.query = e.target.value;
      const list = $(".care-items"),
        items = listItems(page, st.filter).filter((r) => matches(r, st.query));
      list.innerHTML = grouped(items, st);
      list.scrollTop = 0;
      $(".care-total").textContent = items.length;
    }
    if (e.target.id === "care-text") {
      const c = currentChat(),
        d = draft(c);
      if (!d.text) d.base = c.review;
      d.text = e.target.value;
      d.own = true;
      $(".care-caption")?.remove();
      autosize();
      $(".care-send").disabled =
        !c.can_reply ||
        !d.text.trim() ||
        d.base !== c.review ||
        busy ||
        !!d.uncertain;
    }
  });
  main.addEventListener("focusin", (e) => {
    if (e.target.id === "care-text" && $(".suggested")) e.target.select();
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
    if (!b || busy || b.disabled || e.detail > 1) return;
    const cmd = b.dataset.care,
      k = b.dataset.key;
    const chat = currentChat(),
      p = people.get(selected) || (chat && person(chat));
    const d = chat && draft(chat);
    const task = q.items.find((x) => x.id === k);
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
        profileTab = k;
        return render();
      case "memory":
        return memoryAction(p, k, refresh);
      case "task":
        if (task) return showTask(task, people.get(task.customer));
        break;
      case "create":
        return showTask(null, page === "clientes" ? p : null);
      case "send": {
        const text = data.connectedCare && !d.own && chat.suggestion ? chat.suggestion.text : $("#care-text")?.value.trim();
        if (
          !text ||
          !chat.can_reply ||
          d.uncertain ||
          (d.own && d.base !== chat.review)
        )
          return;
        return sendAction("manual", chat, { text });
      }
      case "edit":
        own(chat, true);
        $("#care-text").focus();
        return;
      case "dismiss":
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
  return { open, leave, updateWait };
}
