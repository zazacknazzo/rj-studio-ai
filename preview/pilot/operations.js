// The pilot keeps the S3 command, admission and reviewed-thread contracts.
import {
  announce,
  request,
  main,
  nav,
  dialog,
  icon,
  modal,
  safe,
  route,
} from "./ui.js";
import { studio } from "./studio.js";
const pending = (chat) => chat.pending;
const queue = (list) =>
  list.filter(pending).sort((a, b) => a.issue.since - b.issue.since);

export function operate() {
  let snapshot;
  let sending = false;
  let lastControl = -Infinity;
  let sequence = 0;
  let reviewedRevision;
  let warning = "";
  const drafts = { customer: "", manual: "" };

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
  let chats = [];
  let mode = "loading";
  let updated = Date.now();
  let current;
  const clock = (at) =>
    new Date(at).toLocaleTimeString("pt-BR", {
      hour: "2-digit",
      minute: "2-digit",
    });
  const active = () => snapshot.counts.active;
  const count = (n) => `<span class="count">${n}</span>`;
  const destination = key => (snapshot?.operational && ["conversas","pendencias"].includes(key) ? "/inbox.html" : "") + "#" + key;
  const link = (
    key,
    selected,
  ) => `<a href="${destination(key)}" class="${secondary.includes(key) ? "secondary" : key}"
  ${selected ? 'aria-current="page"' : ""}>${icon(key)}${pages[key]}${key === "pendencias" && !snapshot?.operational ? count( snapshot?.counts.pending ?? queue(chats).length) : ""}</a>`;

  function wait(at) {
    const min = Math.max(0, Math.floor((updated - at) / 60000));
    return `<span class="wait" data-since="${at}">${icon("time")}${min < 60 ? min + " min" : Math.floor(min / 60) + " h " + (min % 60) + " min"}</span>`;
  }
  function avatar(chat) {
    const initials = chat.name
      .split(" ")
      .filter((word) => word !== "de")
      .map((word) => word[0]?.toUpperCase())
      .join("");
    return `<span class="avatar ${chat.id}" aria-hidden="true">${safe(initials)}</span>`;
  }
  function label(chat) {
    return {
      auto: "Com Lívia",
      waiting: "Aguardando",
      human: "Com você",
      blocked: "Bloqueada",
    }[chat.control];
  }
  function row(chat, inQueue = false) {
    const last = chat.messages.at(-1);
    return `<a class="row" href="#${inQueue ? "pendencias" : "conversas"}/${chat.id}">
    ${avatar(chat)}
    <span class="summary"><strong>${safe(chat.name)}</strong>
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
        : empty(
            "Sem conversas",
            "Quando houver mensagens, elas aparecerão aqui.",
          );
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
    if(snapshot?.operational && (!snapshot.real || mode!=="normal"))
      return '<aside class="status inactive"><h2>Canal indisponível</h2><p>Confira a conexão do WhatsApp.</p></aside>';
    if (snapshot?.real && mode === "normal") {
      const r = snapshot.real;
      const human = r.participant?.paused || r.participant?.handoff_active;
      const title = !r.active ? "WhatsApp pausado" : human ? "Atendimento humano" : "WhatsApp ativo";
      return `<aside class="status ${!r.active || human ? "inactive" : ""}">
        <h2><i></i>${title}</h2>
        <p>Canal real · texto restrito ao contato autorizado</p>
        <dl><div><dt>Sob controle humano</dt><dd>${r.pending}</dd></div><div><dt>Envios incertos</dt><dd>${r.uncertain}</dd></div></dl>
        <a href="#conexoes">Ver conexão ${icon("right")}</a>
      </aside>`;
    }
    const paused = snapshot?.counts.paused ?? chats.length - active();
    return `<aside class="status ${mode === "offline" || snapshot?.ready === false ? "inactive" : ""}">
    <div class="voice">${Array.from(
      { length: 12 },
      (_, i) =>
        `<svg viewBox="0 0 300 72" preserveAspectRatio="none" aria-hidden="true">
        <path d="M-1 ${55 - i * 2} C80 ${60 - i * 6} 94 ${-45 + i * 7} 160 ${34 + i * 2} S246 ${75 - i * 7} 301 ${19 + i * 2}"/></svg>`,
    ).join("")}</div>
    <h2><i></i>${mode === "offline" ? "Sem conexão" : safe(snapshot?.status ?? "Lívia ativa")}</h2>
    <p>${mode === "offline" ? "Exibindo o último estado conhecido." : "Modelo simulado · sem WhatsApp real."}</p>
    <dl><div><dt>Com a Lívia</dt><dd>${active()}</dd></div>
    <div><dt>IA pausada</dt><dd>${paused}</dd></div></dl>
    <a href="#conexoes">Ver conexão ${icon("right")}</a>
  </aside>`;
  }

  function companyTools() {
    if (!snapshot?.company || snapshot.operational || snapshot.real) return "";
    if (!snapshot.writable)
      return '<p class="intro">Acesso somente para leitura.</p>';
    return `<section class="panel compose">
    <h2>Atendimento automático</h2>
    <p>Ao pausar, a Lívia deixa de responder nesta empresa. Ao retomar, apenas novas mensagens serão atendidas. Conversas assumidas continuam com você.</p>
    <button class="primary" data-action="automation">${snapshot.paused ? "Retomar atendimento" : "Pausar atendimento"}</button>
    ${snapshot.summary ? '<button data-action="summary">Ver resumo de mensagens</button>' : ""}
  </section>`;
  }

  const modules = {
    whatsapp: "WhatsApp",
    model: "Modelo de conversa",
    audio: "Transcrição de áudio",
  };
    const details = (rows) =>
      rows
        .map(
          ([name, description]) =>
            `<div><h3>${safe(name)}</h3><p>${safe(description)}</p></div>`,
        )
        .join("");
  function realPanel() {
    if (mode !== "normal") return "";
    return snapshot.real ? `<section class="panel services"><h2>WhatsApp real · controles</h2>
          <p>Publicação ${safe(snapshot.real.publication)} · ${snapshot.real.facts} fatos · somente texto</p>
          <p>${snapshot.real.response_mode === "llm" ? "Resposta redigida pela IA" : "Resposta por blocos"} · ${snapshot.real.price_style === "conversational" ? "Preço em conversa" : "Preço de catálogo"}</p>
          <p>${snapshot.real.pending} conversas sob controle humano · ${snapshot.real.uncertain} envios incertos</p>
          ${snapshot.real.locked ? "<p>Ativação bloqueada até a validação da instalação.</p>" : snapshot.writable ? `<button data-action="real">${snapshot.real.paused ? "Retomar" : "Pausar"} WhatsApp real</button>` : ""}
          ${snapshot.real.participant && snapshot.writable ? `
            <button data-action="participant" data-module="${snapshot.real.participant.paused ? "return" : "take"}">${snapshot.real.participant.paused ? "Devolver à Lívia" : "Assumir atendimento"}</button>
            ${snapshot.real.participant.handoff_active ? '<button data-action="participant" data-module="resolve">Resolver pendência humana</button>' : ""}` : ""}
        </section>` : "";
  }

  function connections() {
    if (mode === "offline")
      return empty("Estado indisponível", "Aguardando reconexão local.");
    const rows = snapshot.reviews.conexoes;
    const local = ([name]) =>
      /^(Simulação|Modelo simulado|Gerações|Consumo|Custo)/.test(name);
    const selection = snapshot.integrations;
    return `<div class="section-title">
       <p>Dados locais às <time id="stamp">${clock(updated)}</time></p>
       <button data-action="recheck">Atualizar estado</button>
    </div>
    <div class="split">
      <div class="feed">
        <section class="panel services">
          <h2>Integrações externas</h2>
          ${snapshot.budget ? `<h3>Orçamento mensal de IA</h3>
            <p>${snapshot.budget.brl ? "R$ " + snapshot.budget.brl : "Não definido"} · mês de São Paulo. Definir um limite não autoriza gastos.</p>
            ${snapshot.writable && !snapshot.operational && !snapshot.real ? '<button data-action="budget">Definir limite</button>' : ""}` : ""}
          ${
            selection
              ? `<p>${snapshot.real ? "Módulos publicados para esta empresa." : "Escolha os módulos desta empresa. A seleção por si só não autoriza envios."}</p>
          <div class="modules">${Object.entries(modules)
            .map(
              ([id, name]) =>
                `<div><strong>${name}</strong>
            ${
              snapshot.writable && !snapshot.operational && !snapshot.real
                ? `<button data-action="integration" data-module="${id}" aria-label="${selection[id] ? "Selecionado" : "Selecionar"} · ${name}" aria-pressed="${selection[id]}">${selection[id] ? icon("check") + "Selecionado" : "Selecionar"}</button>`
                : `<small>${selection[id] ? "Selecionado" : "Desmarcado"}</small>`
            }</div>`,
            )
            .join("")}</div>`
              : ""
          }
          ${details(rows.filter((row) => !local(row)))}
        </section>
        ${realPanel()}
        <section class="panel services">
          <h2>Simulação e custos</h2>
          ${details(rows.filter(local))}
        </section>
      </div>
      ${companyTools()}
    </div>`;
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
    return snapshot.writable !== false &&
      (!chats.length || (snapshot.canStart && location.hash === "#conversas"))
      ? `<section class="panel">${composer("customer")}</section>`
      : "";
  }
  function thread(chat, from) {
    const step = snapshot?.writable === false ? null : chat.action;
    const paused = chat.control !== "auto";
    const issue = chat.issue;
    return `<a class="back" href="#${from}">${icon("back")}${pages[from]}</a>
    <div class="person">${avatar(chat)}<div><h1>${safe(chat.name)}</h1>
      <small class="${chat.control}">${mode === "offline" ? "Estado indisponível" : label(chat) + " · " + (paused ? "IA pausada" : "IA ativa")}</small></div></div>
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
                  ? safe(issue.next) + " Resolver mantém a IA pausada."
                  : "A IA continua pausada. Ao devolver, a Lívia só atenderá novas mensagens."
        }</p>
        ${step ? `<button class="primary" data-action="${step}" ${mode === "offline" ? "disabled" : ""}>${actions[step]}</button>` : ""}
      </section>
      <section class="panel history"><h2>Histórico</h2>${chat.messages
        .map(
          (m) =>
            `<div class="bubble ${m.author === "Lívia" ? "reply" : m.author === "Você" ? "reply manual" : ""}"><strong>${safe(m.author)}</strong><p>${safe(m.text)}</p><time>${clock(m.at)}</time></div>`,
        )
        .join("")}
          ${chat.processing ? '<small role="status">Processando mensagem…</small>' : ""}
          ${chat.manual ? composer("manual") : ""}
          ${composer("customer")}</section>
    </div>`;
  }

  function page(key) {
    if (key==="inicio" && snapshot.operational)
      return `<div class="split">${status()}<div class="panel services"><h2>Recepção</h2>
        <a href="/inbox.html#conversas">Abrir conversas</a>
        <a href="/inbox.html#pendencias">Abrir pendências</a>
        <p>Abra Conversas e assuma o atendimento para responder.</p></div></div>`;
    if (key === "inicio")
      return `<div class="split">${status()}<div class="feed">${realPanel()}${snapshot.real ? "<h2>Simulação local</h2>" : ""}${starter()}${section(true)}${section(false)}</div></div>`;
    if (key === "mais")
      return `<div class="panel more">${secondary.map((k) => link(k, false)).join("")}</div>`;
    if (key === "conexoes") return connections();
    const isQueue = key === "pendencias";
    return `${snapshot.real ? realPanel() + "<h2>Simulação local</h2>" : ""}<p class="intro">${
      isQueue
        ? "Mais antigas primeiro · a Lívia está pausada nestas conversas."
        : "Mais recentes primeiro · abra uma conversa para ver o histórico."
    }</p>
    ${isQueue ? "" : starter()}<section class="panel">${list(isQueue)}</section>`;
  }

  function render() {
    if (!main.isConnected) return;
    const focus = document.activeElement;
    const editing = focus instanceof HTMLTextAreaElement;
    const [path, id] = location.hash.slice(1).split("/");
    const key = Object.hasOwn(pages, path) ? path : "inicio";
    if(snapshot?.operational && ["conversas","pendencias"].includes(key)){
      location.replace(destination(key));
      return;
    }
    current =
      ["pendencias", "conversas"].includes(key) &&
      chats.find((c) => c.id === id);
    nav.innerHTML = Object.keys(pages)
      .map((k) =>
        link(k, k === key || (k === "mais" && secondary.includes(key))),
      )
      .join("");
    if (!snapshot) {
      main.innerHTML =
        mode === "loading"
          ? '<p role="status">Carregando conversas…</p>'
          : '<div role="alert">Não foi possível carregar os dados. <button data-action="normal">Tentar novamente</button></div>';
      return;
    }
    document.querySelector(".demo").innerHTML =
      `<b>${safe(snapshot.company)}</b>${icon("usuarios")}`;
    document.title =
      (current?.name || pages[key]) + " · Lívia · " + snapshot.company;
    const intro = `<div class="heading"><h1>${pages[key]}</h1>
    ${key === "inicio" ? `<small>Atualizado às ${clock(updated)}</small>` : ""}</div>`;
    if (key === "conhecimento" || key === "personalidade") {
      studio(key, snapshot.writable, snapshot.configRevision);
      return;
    }
    const offline =
      mode === "offline"
        ? `<div class="alert" role="alert">Sem conexão · ações pausadas · últimos dados conhecidos
    <button data-action="normal">Reconectar</button></div>`
        : "";
    const message = warning
      ? `<div role="alert" class="alert">${safe(warning)} <button data-action="dismiss">Entendi</button></div>`
      : "";
    main.innerHTML =
      offline + message + (current ? thread(current, key) : intro + page(key));
    main
      .querySelectorAll(
        ".control button, .compose button, .modules button, textarea",
      )
      .forEach((node) => {
        node.disabled = mode !== "normal" || sending;
      });
    const input = editing && document.getElementById(focus.id);
    if (input) {
      input.focus({ preventScroll: true });
      input.setSelectionRange(focus.selectionStart, focus.selectionEnd);
    }
  }
  let lastPress;
  document.addEventListener("mousedown", (e) => {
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

    if (
      ![
        "take",
        "release",
        "confirm",
        "resolve",
        "manual",
        "customer",
        "automation",
        "normal",
        "dismiss",
        "summary",
        "integration",
        "recheck",
        "real",
        "participant",
        "budget",
      ].includes(action)
    )
      return;
    if (action === "normal") return refresh();
    if (action === "recheck") return refresh(true);
    if (action === "dismiss") {
      warning = "";
      return render();
    }
    if (sending || e.detail > 1) return;
    // A double tap can hit a different action after the first DOM replacement.
    if (
      (button.closest(".control") ||
        action === "automation" ||
        action === "integration") &&
      e.detail &&
      performance.now() - lastControl < 450
    )
      return;

    if (action === "release") {
      reviewedRevision = current.review;
      modal(
        "Devolver à Lívia?",
        `<p>Somente novas mensagens de ${safe(current.name)} serão atendidas. O histórico não será reprocessado.</p>
      <button class="primary" data-action="confirm">Confirmar devolução</button>
      <button data-action="close">Manter pausada</button>`,
      );
      return;
    }
    const confirmed = action === "confirm" && dialog.open;
    if (dialog.open) dialog.close();
    submit(confirmed ? "release" : action, button.dataset.module);
  });
  window.addEventListener("hashchange", () => {
    dialog.close();
    drafts.customer = drafts.manual = warning = "";
    document.activeElement.blur();
    render();
    main.focus();
    window.scrollTo(0, 0);
  });
  window.addEventListener("input", (event) => {
    if (Object.hasOwn(drafts, event.target.id))
      drafts[event.target.id] = event.target.value;
  });
  async function submit(action, moduleId) {
    if (mode !== "normal" || sending) return;
    const command = {
      action,
      operation: crypto.randomUUID().replaceAll("-", ""),
    };
    const tool = ["automation", "summary", "integration", "real", "participant", "budget"].includes(action);
    if (
      action === "integration" &&
      (!snapshot.integrations || !Object.hasOwn(modules, moduleId))
    )
      return;
    if (action === "customer") {
      command.admission = snapshot.admission;
      if (snapshot.company && current) command.id = current.id;
    } else if (tool) {
      if (!snapshot.writable || (action === "summary" && !snapshot.summary))
        return;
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
        const data = await request("summary");
        if (generation === sequence && location.hash === route)
          warning = `Recebidas de clientes · ${data.received}. Respostas capturadas da Lívia · ${data.captured}.`;
        return;
      }
      if (action === "budget") {
        const value = prompt("Limite mensal em reais inteiros (1 a 50). Pause o canal real antes de alterar.", snapshot.budget.brl || "");
        if (value === null) return;
        if (!/^([1-9]|[1-4][0-9]|50)$/.test(value)) {
          warning = "Informe um valor inteiro de 1 a 50.";
          return;
        }
        const next = await request("budget", {revision: snapshot.budget.revision, brl: Number(value)});
        if (sequence === generation && main.isConnected) adopt(next);
        return;
      }
      if (action === "participant") {
        const p = snapshot.real.participant;
        if (!p || !["take", "return", "resolve"].includes(moduleId)) return;
        if (moduleId !== "take" && !confirm("Revisou a conversa e deseja liberar apenas mensagens futuras?")) return;
        const next = await request("real/" + moduleId, {
          conversation_id:p.conversation_id, revision:p.revision, episode:p.handoff_episode,
          confirmed:moduleId === "resolve", operation:command.operation
        });
        if (sequence === generation && main.isConnected) adopt(next);
        return;
      }
      if (action === "real") {
        const op = snapshot.real.paused ? "resume" : "pause";
        if (op === "resume" && !confirm("Retomar respostas reais ao contato autorizado?")) return;
        const next = await request("real/" + op, {revision: snapshot.real.revision});
        if (sequence === generation && main.isConnected) adopt(next);
        return;
      }
      const result =
        action === "integration"
          ? await request("integrations", {
              ...snapshot.integrations,
              [moduleId]: !snapshot.integrations[moduleId],
            })
          : action === "automation"
            ? await request("automation", {
                paused: !snapshot.paused,
                admission: snapshot.admission,
              })
            : await request("action", command);
      if (sequence !== generation || !main.isConnected) return;
      const created = result.chats.find(
        (chat) => !chats.some((old) => old.id === chat.id),
      );
      adopt(result);
      if (["take", "resolve", "automation"].includes(action))
        lastControl = performance.now();
      if (command.text && location.hash === route) drafts[action] = "";
      announce(
        {
          automation: snapshot.paused
            ? "Atendimento pausado."
            : "Atendimento retomado.",
          integration: "Seleção salva. Confira o estado da conexão real.",
          customer: "Mensagem registrada no teste.",
          manual: "Resposta manual capturada.",
          take: "Você assumiu. IA pausada.",
          resolve: "Pendência resolvida. IA continua pausada.",
          release: "Devolvida à Lívia para novas mensagens.",
        }[action],
      );
      if (route === location.hash && !current && action === "customer")
        location.hash = "conversas/" + (created || chats[0]).id;
    } catch (error) {
      if (sequence !== generation || !main.isConnected) return;
      if (error.message === "401") return;
      else if (error.message === "409")
        warning = tool
          ? "As configurações mudaram. Confira o estado atualizado."
          : "A conversa mudou. Revise o histórico antes de agir.";
      else {
        warning =
          "Sem confirmação. Confira o histórico antes de repetir. Nada será reenviado automaticamente.";
        if (command.text && location.hash === route) drafts[action] = "";
      }
    } finally {
      if (sequence !== generation || !main.isConnected) return;
      sending = false;
      render();
      if (warning) main.querySelector(".alert")?.scrollIntoView();
      else if (
        route === location.hash &&
        action === "take" &&
        document.getElementById("manual")
      ) {
        const manual = document.getElementById("manual");
        manual.focus({ preventScroll: true });
        manual.scrollIntoView({ block: "center" });
      } else if (route === location.hash && action === "manual") {
        main.querySelector(".control button")?.focus();
      } else if (route === location.hash)
        (
          (action === "integration" &&
            main.querySelector(`[data-module="${moduleId}"]`)) ||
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
  async function refresh(manual = false) {
    if (sending || fetching || !main.isConnected) return;
    const generation = sequence;
    fetching = true;
    try {
      const { observedAt, ...next } = await request("state");
      if (generation !== sequence || !main.isConnected) return;
      updated = observedAt;
      if (
        mode !== "normal" ||
        JSON.stringify(next) !== JSON.stringify(snapshot)
      ) {
        if (
          dialog.open &&
          current &&
          next.chats.find((chat) => chat.id === current?.id)?.review !==
            reviewedRevision
        ) {
          dialog.close();
          warning = "A conversa mudou. Revise o histórico antes de devolver.";
        }
        adopt({ observedAt, ...next });
        mode = "normal";
        render();
      } else {
        for (const node of main.querySelectorAll("[data-since]"))
          node.outerHTML = wait(Number(node.dataset.since));
        const stamp =
          route() === "inicio" && main.querySelector(".heading small");
        const checked = main.querySelector("#stamp");
        if (checked) checked.textContent = clock(updated);
        if (stamp) stamp.textContent = "Atualizado às " + clock(updated);
      }
      if (manual && route() === "conexoes")
        announce("Estado local atualizado.");
    } catch (error) {
      if (
        !main.isConnected ||
        generation !== sequence ||
        error.message === "401"
      )
        return;
      const next = snapshot ? "offline" : "error";
      if (mode !== next) {
        mode = next;
        if (current) dialog.close();
        render();
      }
    } finally {
      fetching = false;
    }
  }

  refresh();
  setInterval(() => {
    if (!document.hidden) refresh();
  }, 1200);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh();
  });
}
