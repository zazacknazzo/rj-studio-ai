// The pilot keeps the S3 command, admission and reviewed-thread contracts.
import {
  announce,
  sessionFingerprint,
  clearWorkspace,
  skeleton,
  request,
  main,
  nav,
  dialog,
  icon,
  modal,
  safe,
  route,
} from "./ui.js";
import "./diagnosis.js";
import { setGuideContext } from "./onboarding.js";
import { desk } from "./care.js";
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

  let agenda, calendarModule, screenKey;
  // This month picker only navigates. The schedule continues to own its date,
  // time zone, access checks, unsaved edits and all reads.
  const month = document.createElement("section");
  month.className = "lv-month";
  month.setAttribute("aria-label", "Calendário da agenda");
  let chosenDay, monthStart;
  function drawMonth() {
    const title = monthStart.toLocaleDateString("pt-BR", {month:"long",year:"numeric",timeZone:"UTC"});
    const start = new Date(monthStart);
    start.setUTCDate(1 - (start.getUTCDay() + 6) % 7);
    let days = "";
    for (let n = 0; n < 42; n++) {
      if (n >= 35 && start.getUTCMonth() !== monthStart.getUTCMonth()) break;
      const date = start.toISOString().slice(0, 10);
      const label = start.toLocaleDateString("pt-BR", {dateStyle:"full",timeZone:"UTC"});
      days += `<button type="button" data-date="${date}" aria-label="${label}"
        class="${start.getUTCMonth() === monthStart.getUTCMonth() ? "" : "outside"}"
        aria-pressed="${date === chosenDay}">${start.getUTCDate()}</button>`;
      start.setUTCDate(start.getUTCDate() + 1);
    }
    month.innerHTML = `<div class="lv-month-title"><b aria-live="polite">${title.replace(" de ", " ")}</b>
      <button type="button" data-step="-1" aria-label="Mês anterior">${icon("back")}</button>
      <button type="button" data-step="1" aria-label="Próximo mês">${icon("right")}</button></div>
      <div class="lv-days">${Array.from("STQQSSD", letter => `<small aria-hidden="true">${letter}</small>`).join("")}${days}</div>`;
  }
  document.addEventListener("livia:agenda-day", ({detail}) => {
    if (!snapshot?.team || screenKey !== "agenda" || !/^\d{4}-\d{2}-\d{2}$/.test(detail?.day)) return;
    if (!month.isConnected) nav.append(month);
    if (chosenDay === detail.day) return;
    chosenDay = detail.day;
    monthStart = new Date(chosenDay.slice(0, 7) + "-01T12:00:00Z");
    drawMonth();
  });
  month.onclick = e => {
    const button = e.target.closest("button");
    if (!button || screenKey !== "agenda") return;
    const {date, step} = button.dataset;
    if (step) {
      monthStart.setUTCMonth(monthStart.getUTCMonth() + Number(step));
      drawMonth();
      month.querySelector(`[data-step="${step}"]`).focus({preventScroll:true});
    } else if (date) {
      document.dispatchEvent(new CustomEvent("livia:agenda-select", {detail:{day:date}}));
    }
  };
  // Warm only the JS module, never fetch a record or generate a suggestion.
  function loadCalendar() {
    calendarModule ??= import("./agenda.js").catch(error => {
      calendarModule = null;
      throw error;
    });
    return calendarModule;
  }
  function warmCalendar(event) {
    if (snapshot?.agenda && !calendarModule && !navigator.connection?.saveData &&
        event.target.closest?.('a[href^="#agenda"]')) loadCalendar().catch(() => {});
  }
  document.addEventListener("pointerover", warmCalendar);
  document.addEventListener("focusin", warmCalendar);
  const positions = new Map();
  function changeScreen(key) {
    if (key === screenKey) return;
    if (screenKey) positions.set(screenKey, window.scrollY);
    screenKey = key;
    // Section motion only on navigation, never on a background refresh.
    main.classList.remove("lv-page");
    requestAnimationFrame(() => {
      if (!main.isConnected || key !== screenKey) return;
      main.classList.add("lv-page");
      if (!["agenda", "clientes", "conversas", "pendencias"].includes(key))
        window.scrollTo(0, positions.get(key) || 0);
    });
  }
  main.addEventListener("animationend", e => {
    if (e.target === main) main.classList.remove("lv-page");
  });
  const care = desk(async () => {
    const generation = ++sequence;
    const next = await request("state");
    if (generation !== sequence) return;
    if (!adopt(next)) return;
    recover();
    mode = "normal";
    render();
  });
  const standardPages = {
    inicio: "Início",
    conversas: "Conversas",
    pendencias: "Pendências",
    servicos: "Serviços",
    conhecimento: "Conhecimento",
    personalidade: "Personalidade",
    conexoes: "Conexões",
    mais: "Mais",
  };
  let pages = standardPages;
  const secondary = ["servicos", "conhecimento", "personalidade", "conexoes"];
  let chats = [];
  let mode = "loading";
  let updated = Date.now();
  let current, lastMenu, draftTest;
  const clock = (at) =>
    new Date(at).toLocaleTimeString("pt-BR", {
      hour: "2-digit",
      minute: "2-digit",
    });
  const active = () => snapshot.counts.active;
  const count = (n, today = false) => today
    ? `<span class="count" title="Pendências de hoje e atrasadas" aria-label="${n} para hoje ou em atraso">${n}</span>`
    : `<span class="count">${n}</span>`;
  const destination = (key) =>
    (integrated() && ["conversas", "pendencias"].includes(key)
      ? "/inbox.html"
      : "") +
    "#" +
    key;
  const link = (
    key,
    selected,
  ) => `<a href="${destination(key)}" class="${secondary.includes(key) ? "secondary" : key}"
  ${selected ? 'aria-current="page"' : ""}>${icon(key)}${pages[key]}${key === "pendencias" && snapshot ? (integrated() ? (known() ? count(priority.pending) : "") : snapshot.queue ? count(snapshot.queue.count, true) : count(snapshot.counts.pending)) : ""}</a>`;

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

  const integrated = () =>
    !snapshot?.connectedCare && (snapshot?.operational === true || snapshot?.rehearsal === true);
  let priority,
    recent,
    pendingRead = false;
  const known = () => mode === "normal" && priority?.connected;
  const brl = (n) =>
    n.toLocaleString("pt-BR", {
      style: "currency",
      currency: "BRL",
      maximumFractionDigits: 4,
    });
  const reason = (item) =>
    item.reason
      .replace("Motivo desconhecido", "Confira a conversa")
      .replace("Falha ao gerar resposta", "A Lívia não conseguiu responder");

  function availability() {
    const r = snapshot.real;
    if (snapshot.rehearsal)
      return [
        "Demonstração",
        "Conversas fictícias. Nenhuma resposta sai deste ambiente.",
      ];
    if (mode !== "normal")
      return ["Dados desatualizados", "Confira sua conexão e tente atualizar."];
    if (!r)
      return [
        "Canal indisponível",
        "Não foi possível verificar o WhatsApp. Confira a conexão antes de responder.",
      ];
    if (r.uncertain || r.participant?.unresolved_delivery)
      return [
        "Entrega incerta",
        "Confira a conversa no WhatsApp antes de responder novamente.",
      ];
    if (r.locked)
      return [
        "Envio bloqueado",
        "Peça à pessoa responsável pela conta que confira a ativação do canal.",
      ];
    if (r.monthly && !r.monthly.available)
      return [
        r.monthly.reserved >= r.monthly.limit
          ? "Limite mensal atingido"
          : "Orçamento indisponível",
        "As respostas automáticas estão bloqueadas. Confira o limite mensal.",
      ];
    if (r.paused)
      return [
        "Lívia pausada",
        "As mensagens continuam chegando em Conversas. As respostas automáticas estão pausadas.",
      ];
    if (!known())
      return ["Atendimento não confirmado", "Atualize a fila antes de agir."];
    if (!r.active || !priority.active)
      return [
        "Atendimento limitado",
        "Não foi possível confirmar a disponibilidade da Lívia. Confira o canal e os limites.",
      ];
    if (r.participant?.paused || r.participant?.handoff_active)
      return [
        "Com a equipe",
        "A Lívia está pausada nesta conversa. A equipe pode acompanhar pelo painel.",
      ];
    return [
      "Lívia disponível",
      "Respostas automáticas por texto para o contato autorizado.",
    ];
  }
  function channelStatus() {
    const [title, description] = availability();
    return `<aside class="status summary-state ${title === "Lívia disponível" ? "" : "inactive"}">
      <h2><i></i>${title}</h2><p>${description}</p>
      ${!snapshot.rehearsal && snapshot.real ? `<small>WhatsApp · somente texto · acesso restrito</small>` : ""}
      ${route() !== "conexoes" ? `<a href="#conexoes">Ver conexão ${icon("right")}</a>` : ""}
    </aside>`;
  }
  function status() {
    if (integrated()) return channelStatus();
    const paused = snapshot.counts.paused;
    return `<aside class="status summary-state ${mode === "offline" || !snapshot.ready ? "inactive" : ""}">
    <h2><i></i>${mode === "offline" ? "Sem conexão" : snapshot.paused ? "Simulação pausada" : snapshot.interactive ? "GPT-6 Luna" : "Demonstração"}</h2>
    <p>${snapshot.interactive ? "Teste privado com autorização de custo antes da primeira mensagem. WhatsApp desconectado." : "Mensagens fictícias, sem envio pelo WhatsApp."}</p>
    <dl><div><dt>Com a Lívia</dt><dd>${active()}</dd></div>
    <div><dt>Pausadas</dt><dd>${paused}</dd></div></dl>
    <a href="#conexoes">Ver conexão ${icon("right")}</a></aside>`;
  }
  function home() {
    const first = known() && priority.items[0];
    const top = first
      ? `<a class="first-task" data-open="${safe(first.id)}" data-episode="${safe(first.navigation)}" data-company="${safe(priority.company)}" data-scope="${safe(priority.navigation_scope)}" href="/inbox.html#mais-antiga">
      <span class="task-label">Maior espera ${wait(Date.parse(first.since))}</span>
      <strong>${safe(first.name)}</strong>
      <span>${safe(first.reason === "Motivo desconhecido" ? first.preview : reason(first))}</span>
      <span class="cta">Abrir pendência ${icon("right")}</span>
      </a>`
      : known()
        ? empty(
            "Tudo em dia",
            "Não há pendências abertas. Conversas assumidas podem continuar pausadas.",
          )
        : pendingRead
          ? '<p class="blank" role="status">Consultando pendências…</p>'
          : '<div class="blank" role="alert">Não foi possível atualizar a fila. <button data-action="recheck">Tentar novamente</button></div>';
    const rows =
      known() && recent?.connected
        ? recent.items
            .slice(0, 4)
            .map(
              (item) =>
                `<a class="row" data-open="${safe(item.id)}" data-company="${safe(recent.company)}" data-scope="${safe(recent.navigation_scope)}" href="/inbox.html#abrir">
        <span class="avatar" aria-hidden="true">${safe(item.name.slice(-2))}</span>
        <span class="summary"><strong>${safe(item.name)}</strong>
        <span class="excerpt">${safe(item.preview)}</span></span>
        <time>${clock(item.at)}</time>${icon("right")}
      </a>`,
            )
            .join("") || empty("Sem conversas", "As mensagens aparecerão aqui.")
        : `<p class="blank">${pendingRead ? "Buscando conversas…" : "Abra Conversas para consultar o histórico."}</p>`;
    return `<div class="split home">${status()}<div class="feed">
      <section><div class="section-title"><h2>Pendências${known() ? ` · ${priority.pending}` : ""}</h2>
        <a href="/inbox.html#pendencias">Ver todas ${icon("right")}</a></div><div class="panel">${top}</div></section>
      <section><div class="section-title"><h2>Conversas recentes</h2>
        <a href="/inbox.html#conversas">Ver todas ${icon("right")}</a></div>
        <div class="panel">${rows}</div></section>
      </div></div>`;
  }

  function companyTools() {
    if (!snapshot.writable)
      return '<p class="intro">Acesso somente para leitura.</p>';
    const real = snapshot.real;
    if (snapshot.rehearsal || (snapshot.operational && (!real || real.locked)))
      return "";
    const paused = real ? real.paused : snapshot.paused;
    return `<section class="panel services"><h2>${real ? "Atendimento da empresa" : "Simulação da empresa"}</h2>
      <p>${paused ? "Ao retomar, a Lívia só responde a mensagens novas. As conversas assumidas continuam pausadas." : "A pausa interrompe as respostas automáticas em toda a empresa."}</p>
      <button class="tint" data-action="${real ? "real" : "automation"}">${paused ? "Retomar" : "Pausar"} ${real ? "na empresa" : "simulação"}</button>
      ${
        real?.assisted
          ? `
        <button data-service="${real.offline ? "manual" : "pause"}">${real.offline ? "Atender manualmente" : "Desligar envios e IA"}</button>
        <p>${real.offline ? "Somente recepção. Envios e IA desligados." : real.paused ? "Modo manual. Assuma a conversa para responder." : "Respostas automáticas ligadas."}</p>`
          : ""
      }
      ${
        (real?.suggestions_supported ?? real?.assisted)
          ? `
        <h3>Sugestões da Lívia · ${real.suggestions ? "ativadas" : "desativadas"}</h3>
        <p>Ao abrir uma conversa elegível, a Lívia pode preparar uma resposta para a última mensagem recebida. Usa o limite mensal e exige revisão antes do envio.</p>
        <button data-service="suggestions-${real.suggestions ? "off" : "on"}">${real.suggestions ? "Desativar" : "Ativar"} sugestões</button>`
          : ""
      }
      ${snapshot.summary && !real ? '<button data-action="summary">Ver resumo de mensagens</button>' : ""}
    </section>`;
  }

  const modules = {
    whatsapp: "WhatsApp",
    model: "Respostas automáticas",
    audio: "Transcrição de áudio",
  };
  function connections() {
    if (mode !== "normal") return "";
    const { budget, integrations: selection, real } = snapshot;
    const month = real?.monthly;
    const limit = month?.limit ?? budget?.brl;
    const period = month?.period?.replace(/^(\d{4})-(\d\d)$/, "$2/$1");
    return `<div class="section-title">
       <p>Atualizado às <time id="stamp">${clock(updated)}</time></p>
       <button data-action="recheck">Atualizar estado</button>
    </div>
    <div class="split connections">${status()}
      <div class="feed">
        <section class="panel services">
          <h2>WhatsApp</h2>
          ${real?.assisted && snapshot.writable ? '<button class="tint" data-action="live-diagnosis">Diagnóstico da Lívia</button>' : ""}
          ${
            snapshot.operational
              ? `<p>${real ? "O atendimento é restrito ao contato autorizado. Mensagens de áudio não são atendidas." : "Não conseguimos confirmar o canal. Atualize o estado ou peça ajuda à pessoa responsável."}</p>
          ${
            real
              ? `<div><strong>Com a equipe · ${real.pending}</strong><p>Inclui conversas pausadas mesmo após a resolução.</p></div>
          <div><strong>Entregas sem confirmação · ${real.uncertain}</strong><p>${real.uncertain ? "Confira o WhatsApp antes de responder novamente." : "Veja o estado de cada mensagem na conversa."}</p></div>`
              : ""
          }`
              : "<p>Desconectado nesta demonstração.</p>"
          }
          <a class="back" href="${destination("conversas")}">Abrir conversas ${icon("right")}</a>
        </section>
        ${companyTools()}
        ${
          snapshot.interactive
            ? `<section class="panel services">
                <h2>Teste privado com Luna</h2>
                <p>${snapshot.interactive.approved ? "Autorizado nesta sessão" : "Aguardando autorização"} · ${snapshot.interactive.remaining} chamadas restantes.</p>
                <p>O teto de ${brl(snapshot.interactive.limit_brl)} inclui falhas e continua valendo após reiniciar. O consumo real depende dos tokens usados.</p>
              </section>`
            : budget || month
              ? `<section class="panel services">
          <h2>Orçamento mensal</h2>
          <p>${period ? safe(period) + " · " : ""}Horário de São Paulo</p>
          <div class="amount"><strong>${limit ? brl(limit) + " de limite" : "Limite não definido"}</strong>
          ${
            month
              ? `<p>${brl(month.reserved)} em reservas. O valor reservado pode ser diferente do gasto final.</p>
          ${month.valid_until && month.valid_until - Date.now() <= 7 * 86400000 ? `<p class="error" role="alert">Revise tarifas e franquia. Validade até ${safe(new Date(month.valid_until).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" }))} (Brasília).</p>` : ""}
          ${month.alert || !month.available ? `<p class="error">${!month.available ? "Orçamento bloqueado. Confira o limite e as reservas." : safe(month.alert) + "% do limite reservado."}</p>` : ""}`
              : `<p>${snapshot.operational ? "Reservas e gastos ainda não confirmados." : "Sem cobrança nesta demonstração. Definir um limite não autoriza gastos."}</p>`
          }
          ${snapshot.writable && !snapshot.operational ? '<button class="tint" data-action="budget">Definir limite</button>' : ""}</div>
        </section>`
              : ""
        }
        ${
          selection && !snapshot.interactive
            ? `<section class="panel services"><h2>Recursos da empresa</h2>
          <p>Selecionar um recurso não ativa a conexão nem autoriza envios.</p>
          <div class="modules">${Object.entries(modules)
            .map(
              ([id, name]) => `<div><strong>${name}</strong>
          ${
            snapshot.writable && !snapshot.operational
              ? `<button data-action="integration" data-module="${id}" aria-label="${selection[id] ? "Selecionado" : "Selecionar"} · ${name}" aria-pressed="${selection[id]}">${selection[id] ? icon("check") + "Selecionado" : "Selecionar"}</button>`
              : `<small>${selection[id] ? "Selecionado" : "Desmarcado"}</small>`
          }</div>`,
            )
            .join("")}</div></section>`
            : ""
        }
      </div>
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
    if (
      customer &&
      current?.draft_revision &&
      current.draft_revision !== snapshot.draftRevision
    )
      return '<p>O rascunho mudou. <a href="#conversas">Comece outro teste</a> com a nova revisão.</p>';
    return `<div class="compose">
    ${customer && current?.draft_revision ? `<small>Teste do rascunho · revisão ${current.draft_revision}</small>` : ""}
    ${customer && !current && snapshot.draftRevision ? `<label class="check"><input id="draft-test" type="checkbox" ${draftTest === snapshot.draftRevision ? "checked" : ""}> Testar rascunho salvo · revisão ${snapshot.draftRevision}</label>` : ""}
    <label for="${action}">${customer ? (snapshot.company && !current ? "Novo cliente de teste" : "Cliente de teste") : "Sua resposta manual"}</label>
    <textarea autocomplete="off" rows="2" maxlength="1000" id="${action}" placeholder="${customer ? "Ex. Qual o horário de atendimento?" : "Escreva sua resposta…"}">${safe(drafts[action])}</textarea>
    <div><small>${snapshot.interactive ? "GPT-6 Luna · " + snapshot.interactive.remaining + " chamadas restantes · teto " + brl(snapshot.interactive.limit_brl) : "Simulação sem API · falas ilustrativas"} · sem WhatsApp</small>
      <button class="primary" data-action="${action}">${customer ? (snapshot.interactive ? "Conversar com Luna" : "Simular mensagem") : "Responder"}</button></div>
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
      <small class="${chat.control}">${mode === "offline" ? "Estado indisponível" : label(chat) + " · " + (paused ? "Lívia pausada" : "Lívia disponível")}</small></div></div>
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
                  ? safe(issue.next) + " Resolver mantém a Lívia pausada."
                  : "A Lívia continua pausada. Ao devolver, a Lívia só atenderá novas mensagens."
        }</p>
        ${step ? `<button class="primary" data-action="${step}" ${mode === "offline" ? "disabled" : ""}>${actions[step]}</button>` : ""}
      </section>
      <section class="panel history"><h2>Histórico</h2>${chat.messages
        .map(
          (m, index) =>
            `<div class="bubble ${m.author === "Lívia" ? "reply" : m.author === "Você" ? "reply manual" : ""}"><strong>${safe(m.author)}</strong><p>${safe(m.text)}</p><time>${clock(m.at)}</time>${m.diagnosis ? `<button data-diagnosis="${index}">Diagnóstico</button>` : ""}</div>`,
        )
        .join("")}
          ${chat.processing ? '<small role="status">Processando mensagem…</small>' : ""}
          ${chat.manual ? composer("manual") : ""}
          ${composer("customer")}</section>
    </div>`;
  }

  function page(key) {
    if (key === "inicio" && integrated()) return home();
    if (key === "inicio")
      return `<div class="split">${status()}<div class="feed">${starter()}${section(true)}${section(false)}</div></div>`;
    if (key === "mais")
      return `<div class="panel more">${secondary.filter((k) => pages[k]).map((k) => link(k, false)).join("")}</div>`;
    if (key === "conexoes") return connections();
    const isQueue = key === "pendencias";
    return `<p class="intro">${
      isQueue
        ? "Mais antigas primeiro · a Lívia está pausada nestas conversas."
        : "Mais recentes primeiro · abra uma conversa para ver o histórico."
    }</p>
    ${isQueue ? "" : starter()}<section class="panel">${list(isQueue)}</section>`;
  }

  function render() {
    if (!main.isConnected) return;
    if (!snapshot) {
      nav.replaceChildren();
      lastMenu = "";
      main.innerHTML = mode === "waiting"
        ? `<section class="panel stack" role="status">
             <h1>Primeiro acesso concluído</h1>
             <p>Avise a administração para definir a gerência da agenda. Sua tela será atualizada automaticamente.</p>
             <button data-action="normal">Atualizar agora</button>
           </section>`
        : mode === "loading"
          ? skeleton("Carregando sua equipe…")
          : '<div role="alert">Não foi possível carregar os dados. <button data-action="normal">Tentar novamente</button></div>';
      return;
    }
    const focus = document.activeElement;
    const editing = focus instanceof HTMLTextAreaElement;
    const [path, id] = location.hash.slice(1).split("/");
    const key = snapshot?.restricted
      ? "agenda"
      : Object.hasOwn(pages, path)
        ? path
        : "inicio";
    changeScreen(key);
    if (key !== "agenda") agenda?.leave();
    const reception =
      snapshot?.queue &&
      ["inicio", "pendencias", "conversas", "clientes"].includes(key);
    if (!reception) care.leave();
    if (integrated() && ["conversas", "pendencias"].includes(key)) {
      location.replace(destination(key));
      return;
    }
    current =
      ["pendencias", "conversas"].includes(key) &&
      chats.find((c) => c.id === id);
    const menu = Object.keys(pages)
      .map((k) =>
        link(k, k === key || (k === "mais" && secondary.includes(key))),
      )
      .join("");
    if (menu !== lastMenu) {
      const returnToNav =
        nav.contains(document.activeElement) &&
        document.activeElement.getAttribute("href");
      nav.innerHTML = menu;
      if (key === "agenda" && chosenDay && snapshot.team) nav.append(month);
      lastMenu = menu;
      if (returnToNav)
        [...nav.children]
          .find((a) => a.getAttribute("href") === returnToNav)
          ?.focus({ preventScroll: true });
    }
    document
      .querySelector(".demo")
      .setAttribute("aria-label", "Minha conta · " + snapshot.company);
    document.querySelector(".demo").dataset.company = snapshot.company;
    const account = document.querySelector(".demo");
    account.dataset.access = snapshot.team
      ? snapshot.manager
        ? "Gerência"
        : snapshot.reception
          ? "Recepção"
          : snapshot.role === "reader"
            ? "Somente leitura"
            : "Profissional"
      : snapshot.reception ? "Recepção" : "";
    if (snapshot.team && snapshot.agenda) {
      const initials = snapshot.company.trim().split(/\s+/).slice(0,2).map(s => s[0]).join("").toLocaleUpperCase("pt-BR");
      account.innerHTML = `<span class="lv-initials" aria-hidden="true">${safe(initials)}</span>
        <span class="lv-identity"><b>${safe(snapshot.company)}</b><small>${safe(account.dataset.access)}</small></span>
        ${icon("mais")}`;
      account.append(document.querySelector(".brand svg").cloneNode(true));
    } else {
      account.innerHTML = `<b>${safe(account.dataset.access || snapshot.company)}</b>${icon("usuarios")}`;
    }
    document.title =
      (current?.name || pages[key]) + " · Lívia · " + snapshot.company;
    if (reception) {
      care.open(key, id, snapshot, mode);
      return;
    }
    if (key === "agenda") {
      if (!agenda) {
        main.innerHTML = skeleton("Abrindo agenda…");
        loadCalendar()
          .then((module) => {
            agenda ??= module.calendar(() => chats, () => snapshot);
            if (route() === "agenda" || snapshot.restricted) agenda.open();
          })
          .catch(() => {
            if (!main.isConnected || screenKey !== "agenda") return;
            main.innerHTML = '<div class="ag-loading" role="alert">Não foi possível abrir a agenda. <button type="button">Tentar novamente</button></div>';
            main.querySelector("button").onclick = render;
          });
      } else agenda.open();
      return;
    }
    if (route() === "conta") {
      history.replaceState(null, "", "/#inicio");
      document.querySelector(".demo").click();
    }
    const intro = `<div class="heading"><h1>${pages[key]}</h1>
    ${key === "inicio" ? `<small>Atualizado às ${clock(updated)}</small>` : ""}</div>`;
    if (["servicos", "conhecimento", "personalidade"].includes(key)) {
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
  function confirmChange(action) {
    const budget = action === "budget";
    const real = action === "real";
    const paused = real ? snapshot.real?.paused : snapshot.paused;
    const title = budget
      ? "Limite mensal"
      : (paused ? "Retomar" : "Pausar") +
        (real ? " o atendimento?" : " a simulação?");
    const captured = real
      ? snapshot.real.revision
      : budget
        ? snapshot.budget.revision
        : snapshot.admission;
    const detail = budget
      ? "Defina um valor de R$ 1 a R$ 50. Não haverá cobrança nesta demonstração."
      : paused
        ? "A Lívia só responderá a novas mensagens. As conversas assumidas continuam pausadas."
        : "A Lívia deixará de responder automaticamente em toda a empresa. As conversas assumidas continuam com a equipe.";
    modal(
      title,
      `<p><strong>${safe(snapshot.company)}</strong> · ${real ? "WhatsApp restrito" : "Demonstração"}</p>
      <p>${detail}</p>
      ${budget ? `<label>Valor em reais<input id="limit" type="number" min="1" max="50" step="1" required inputmode="numeric" value="${snapshot.budget.brl ?? ""}" autofocus></label>` : ""}
      <div class="decision"><button data-action="close" ${budget ? "" : "autofocus"}>Cancelar</button>
      <button class="primary" id="proceed">${budget ? "Salvar limite" : paused ? "Confirmar retomada" : "Confirmar pausa"}</button></div>`,
    );
    dialog.querySelector("#proceed").onclick = () => {
      const input = dialog.querySelector("#limit");
      if (input && !input.reportValidity()) return;
      dialog.close();
      const fresh = real
        ? snapshot.real?.revision
        : budget
          ? snapshot.budget?.revision
          : snapshot.admission;
      if (
        mode !== "normal" ||
        captured !== fresh ||
        (real && snapshot.real.locked)
      ) {
        warning =
          "O estado mudou. Atualize a página e confira antes de confirmar.";
        return render();
      }
      submit(action, input?.value);
    };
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
    const link = e.target.closest("a[data-open]");
    if (
      link &&
      !e.defaultPrevented &&
      !e.ctrlKey &&
      !e.metaKey &&
      !e.shiftKey &&
      !e.altKey
    ) {
      e.preventDefault();
      const target = {
        ...link.dataset,
        hash: link.hash,
        until: Date.now() + 30000,
      };
      sessionFingerprint()
        .then((session) => {
          if (!link.isConnected) return;
          sessionStorage.setItem(
            "livia.open",
            JSON.stringify({ ...target, session }),
          );
          location.assign(link.href);
        })
        .catch(() => announce("Não foi possível verificar a sessão."));
      return;
    }
    const button = e.target.closest("button");
    if (!button) return;
    const action = button.dataset.action;
    if (action === "live-diagnosis") return window.liveDiagnosis();
    if (button.dataset.diagnosis !== undefined) {
      const info =
        current?.messages[Number(button.dataset.diagnosis)]?.diagnosis;
      if (info) window.liviaDiagnosis(info);
      return;
    }
    const service = button.dataset.service;
    if (
      service &&
      (snapshot.real?.assisted ||
        (service.startsWith("suggestions-") &&
          snapshot.real?.suggestions_supported)) &&
      !snapshot.real.locked
    ) {
      if (sending || mode !== "normal" || e.detail > 1) return;
      const detail = {
        manual: "Permitir respostas da equipe e manter a Lívia pausada?",
        pause: "Desligar os envios e a IA? As mensagens continuarão chegando.",
        "suggestions-on":
          "Ativar sugestões com a IA paga dentro do limite mensal?",
        "suggestions-off": "Desativar as sugestões da Lívia?",
      }[service];
      if (detail && window.confirm(detail)) return submit("real", service);
      return;
    }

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

    if (["real", "automation", "budget"].includes(action))
      return confirmChange(action);
    if (action === "release") {
      reviewedRevision = current.review;
      modal(
        "Devolver à Lívia?",
        `<p>A Lívia só responderá às próximas mensagens de ${safe(current.name)}.</p>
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
    main.focus();
    render();
    if (integrated() && ["inicio", "conexoes"].includes(route())) refresh();
  });
  window.addEventListener("input", (event) => {
    if (event.target.id === "draft-test")
      draftTest = event.target.checked ? snapshot.draftRevision : null;
    if (Object.hasOwn(drafts, event.target.id))
      drafts[event.target.id] = event.target.value;
  });
  async function submit(action, moduleId) {
    if (mode !== "normal" || sending) return;
    const command = {
      action,
      operation: crypto.randomUUID().replaceAll("-", ""),
    };
    const tool = [
      "automation",
      "summary",
      "integration",
      "real",
      "budget",
    ].includes(action);
    if (
      action === "integration" &&
      (!snapshot.integrations || !Object.hasOwn(modules, moduleId))
    )
      return;
    if (action === "customer") {
      command.admission = snapshot.admission;
      if (!current && document.getElementById("draft-test")?.checked)
        command.draft_revision = draftTest;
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
    if (action === "customer" && snapshot.interactive) {
      if (!snapshot.interactive.remaining) {
        announce("Limite de teste atingido.");
        return;
      }
      if (!snapshot.interactive.approved) {
        if (
          !window.confirm(
            `Autorizar o teste privado com GPT-6 Luna nesta sessão? O histórico de teste e o perfil selecionado serão enviados à OpenAI com a chave de testes do Mac. Cada turno da versão C faz até 4 chamadas, com reserva máxima de R$ 0,42 por turno. Até ${brl(snapshot.interactive.limit_brl)} no total nesta instância, incluindo falhas. Sem envio pelo WhatsApp. Use só dados fictícios.`,
          )
        )
          return;
        command.confirmed = true;
      }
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
        const value = moduleId;
        const next = await request("budget", {
          revision: snapshot.budget.revision,
          brl: Number(value),
        });
        if (sequence === generation && main.isConnected) {
          if (!adopt(next)) return;
          announce(
            action === "budget"
              ? "Limite salvo."
              : next.real?.paused
                ? "Atendimento pausado na empresa."
                : "Confira o estado atualizado do atendimento.",
          );
        }
        return;
      }
      if (action === "real") {
        const op =
          moduleId ||
          (snapshot.real.paused
            ? "resume"
            : snapshot.real.assisted
              ? "manual"
              : "pause");
        const next = await request("real/" + op, {
          revision: snapshot.real.revision,
        });
        if (sequence === generation && main.isConnected) {
          if (!adopt(next)) return;
          announce(
            moduleId
              ? "Configuração atualizada."
              : next.real?.paused
                ? "Respostas automáticas pausadas."
                : "Confira o estado atualizado do atendimento.",
          );
        }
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
      if (!adopt(result)) return;
      if (["take", "resolve", "automation"].includes(action))
        lastControl = performance.now();
      if (command.text && location.hash === route) drafts[action] = "";
      announce(
        {
          automation: snapshot.paused
            ? "Atendimento pausado."
            : "Atendimento retomado.",
          integration: "Preferência salva. A conexão não mudou.",
          customer: "Mensagem registrada no teste.",
          manual: "Resposta manual capturada.",
          take: "Você assumiu. Lívia pausada.",
          resolve: "Pendência resolvida. A Lívia continua pausada.",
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
        if (command.text && location.hash === route)
          drafts[action] = command.text;
      }
    } finally {
      if (sequence !== generation || !main.isConnected) return;
      sending = false;
      render();
      if (action === "real") refresh();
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

  function accessChanged() {
    // Stop old callbacks before the new grant is loaded. Leave handlers may
    // remember positions, so remove workspace data only after they have run.
    sequence++;
    care.leave();
    agenda?.leave();
    dialog.close();
    snapshot = current = null;
    chats = [];
    document.body.replaceChildren();
    document.title = "Lívia";
    clearWorkspace();
    location.reload();
    return false;
  }
  function adopt({ observedAt, ...data }) {
    if (!main.isConnected) return false;
    if (snapshot && (data.pendingAccess || (snapshot.queue && !data.queue)))
      return accessChanged();
    updated = observedAt;
    if (data.agenda) {
      pages = data.restricted
        ? { agenda: "Agenda" }
        : {
            inicio: "Início",
            agenda: "Agenda",
            conversas: "Conversas",
            pendencias: "Pendências",
            clientes: "Clientes",
            ...(data.reception || (data.team && data.connectedCare) ? {} : standardPages),
          };
      if (data.team) {
        delete pages.conexoes;
        document.querySelector(".brand").href = "#agenda";
        document.body.classList.toggle("ag-only", Boolean(data.restricted));
      }
      document.body.classList.add("agenda-enabled");
      document.body.classList.toggle("lv-team", Boolean(data.team));
      document.body.classList.toggle("care-enabled", Boolean(data.queue));
      if (!location.hash || data.restricted)
        history.replaceState(
          null,
          "",
          data.queue && !data.team ? "/#pendencias" : "/#agenda",
        );
    }
    snapshot = data;
    setGuideContext(snapshot);
    care.sync(snapshot);
    chats = data.chats;
    return true;
  }
  async function loadQueue(next, generation) {
    if (
      next.connectedCare || !(next.operational || next.rehearsal) ||
      !["inicio", "conexoes"].includes(route())
    )
      return false;
    const previous = priority;
    pendingRead = true;
    try {
      const result = await request("inbox", {
        view: "queue",
        cursor: priority?.cursor ?? null,
      });
      if (generation !== sequence || !main.isConnected) return false;
      const queue = result.unchanged ? previous : result;
      let all =
        queue?.connected && recent?.snapshot === queue.snapshot ? recent : null;
      if (route() === "inicio" && queue?.connected && !all) {
        const response = await request("inbox", { view: "all" });
        if (generation !== sequence || !main.isConnected) return false;
        if (response.snapshot === queue.snapshot) all = response;
      }
      const changed = previous !== queue || all !== recent;
      priority = queue;
      recent = all;
      return changed;
    } catch {
      if (generation !== sequence) return false;
      priority = recent = null;
      return previous !== priority;
    } finally {
      pendingRead = false;
    }
  }
  const networkStatus = document.createElement("aside");
  networkStatus.className = "lv-network";
  networkStatus.hidden = true;
  networkStatus.innerHTML = '<span role="status"></span><button type="button">Reconectar</button>';
  document.body.append(networkStatus);
  const reconnect = networkStatus.querySelector("button");
  let lastGood = 0;
  let disconnected = false;
  function showDisconnection() {
    const root = document.querySelector("dialog[open]:not(.lv-discard)");
    if (!root || root.querySelector(".lv-interruption")) return;
    const info = document.createElement("p");
    info.className = "lv-interruption";
    info.setAttribute("role", "alert");
    info.textContent = "Sem conexão. Aguarde a reconexão antes de salvar.";
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Reconectar";
    button.onclick = retryConnection;
    info.append(button);
    (root.querySelector(".ag-body") || root).prepend(info);
  }
  function stale() {
    if (!main.isConnected || !snapshot) return;
    disconnected = true;
    showDisconnection();
    // The inbox and the legacy control panel have their own inline recovery.
    networkStatus.hidden = Boolean(main.querySelector('.care-warning [data-care="retry"], .alert [data-action="normal"]'));
    networkStatus.firstChild.textContent = lastGood
      ? "Sem conexão. Última atualização às " + clock(lastGood) + "."
      : "Sem conexão. Os dados podem estar desatualizados.";
  }
  function recover() {
    lastGood = Date.now();
    if (disconnected) {
      document.querySelectorAll(".lv-interruption").forEach(node => node.remove());
      announce("Conexão restabelecida.");
    }
    networkStatus.hidden = true;
    disconnected = false;
  }
  function retryConnection() {
    if (!main.isConnected || document.hidden) return;
    document.dispatchEvent(new Event("livia:retry"));
    refresh();
  }
  reconnect.onclick = retryConnection;
  window.addEventListener("online", retryConnection);
  function disconnect() {
    if (!main.isConnected) return;
    const next = snapshot ? "offline" : "error";
    if (mode !== next) {
      mode = next;
      if (dialog.open && dialog.querySelector('#care-release, #care-recover, [data-finish], [data-action="confirm"]'))
        dialog.close();
      render();
    }
    stale();
  }
  window.addEventListener("offline", disconnect);
  let fetching = false;
  async function refresh(manual = false) {
    if (sending || fetching || !main.isConnected) return;
    const generation = sequence;
    fetching = true;
    reconnect.disabled = true;
    try {
      const { observedAt, ...next } = await request("state");
      if (generation !== sequence || !main.isConnected) return;
      if (next.pendingAccess) {
        if (snapshot) return accessChanged();
        if (mode !== "waiting") {
          mode = "waiting";
          render();
        }
        return;
      }
      const changed = await loadQueue(next, generation);
      if (generation !== sequence || !main.isConnected) return;
      updated = observedAt;
      recover();
      if (
        changed ||
        mode !== "normal" ||
        JSON.stringify(next) !== JSON.stringify(snapshot)
      ) {
        if (
          dialog.open &&
          dialog.querySelector('[data-action="confirm"]') &&
          current &&
          next.chats.find((chat) => chat.id === current?.id)?.review !==
            reviewedRevision
        ) {
          dialog.close();
          warning = "A conversa mudou. Revise o histórico antes de devolver.";
        }
        if (!adopt({ observedAt, ...next })) return;
        mode = "normal";
        render();
      } else {
        care.updateWait();
        for (const node of main.querySelectorAll("[data-since]"))
          node.outerHTML = wait(Number(node.dataset.since));
        const stamp =
          route() === "inicio" && main.querySelector(".heading small");
        const checked = main.querySelector("#stamp");
        if (checked) checked.textContent = clock(updated);
        if (stamp) stamp.textContent = "Atualizado às " + clock(updated);
      }
      if (manual && route() === "conexoes") announce("Estado atualizado.");
    } catch (error) {
      if (
        !main.isConnected ||
        generation !== sequence ||
        error.message === "401"
      )
        return;
      disconnect();
    } finally {
      fetching = false;
      reconnect.disabled = false;
    }
  }

  render();
  refresh();
  setInterval(() => {
    if (document.hidden) return;
    if (lastGood && Date.now() - lastGood > 22000 && !sending) stale();
    refresh();
  }, 5500);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh();
  });
}
