import {
  main,
  $,
  safe as s,
  action,
  header,
  link,
  pill,
  money,
  elapsed,
  rows,
  cmd,
  bind,
  update,
  uid,
  notice,
  select,
  date,
  request,
  empty,
  refresh,
  match,
  inputSearch,
  icon,
  stat,
  state,
  avatar,
  listing,
  pageList,
  modal,
  modalForm,
  back,
} from "./ui.js";
import {
  catalogue,
  company,
  label,
  finances,
  ledger,
  lookup,
  precision,
  subscribe,
  subscriptionOptions,
} from "./offers.js";
import { metric, responseTiming, seconds } from "./reports.js";

const serviceName = {
  observer: "Monitoramento",
  provisioner: "Cadastros",
  alerts: "Avisos por e-mail",
  worker: "Atendimento",
  backup: "Cópia de segurança",
  restore: "Restauração verificada",
  web: "Aplicativo",
  hooks: "WhatsApp",
};
const healthName = {
  ok: "Em dia",
  stale: "Desatualizado",
  degraded: "Com alertas",
  stopped: "Parado",
};
const channelName = {
  active: "Ativo",
  verified: "Verificado",
  awaiting: "Aguardando verificação",
  paused: "Pausado",
  requested: "Ativação solicitada",
};
const cleanState = { ...state, quarantine: "Em quarentena" };
const notes = {
  "delivery.conflict": "Os recibos de entrega divergem",
  "delivery.uncertain": "Há envio sem confirmação",
  "effect.pending": "Conferir tentativas pendentes",
  "effect.unknown": "Operação sem confirmação",
  "queue.delayed": "Fila com atraso",
  "queue.pressure": "Conversas acumulando na fila",
  "service.slow": "Tempo de resposta elevado",
  "tariff.review": "Revisar a validade dos preços de IA",
  "channel.expiry": "A autorização do canal vence em breve ou expirou",
  "model.unknown": "Conferir o custo de chamadas de IA",
  "model.near_limit": "Uso de IA atingiu 90% do limite",
  "provision.failed": "Falha ao preparar uma empresa",
  "database.unavailable": "Banco da empresa indisponível",
  "observer.incomplete": "Nem todas as empresas puderam ser verificadas",
  "storage.low": "Pouco espaço em disco",
  "edge.web": "O aplicativo não respondeu à verificação",
  "edge.hooks": "A entrada do WhatsApp não respondeu",
  "alert.offline": "O serviço de avisos precisa de atenção",
  "alert.unconfirmed": "Teste de envio dos avisos pendente",
  "provision.offline": "O serviço de cadastros parou de responder",
  "backup.incomplete": "Há empresas fora da última cópia",
  "restore.incomplete": "Há empresas sem teste de recuperação",
  "worker.restarted": "Atendimento reiniciado. Revise a autorização",
  "worker.failure": "Falha no atendimento",
  "channel.verification": "Verifique os dados do canal",
  "channel.period": "Confira o período de atendimento",
  "database.capacity": "Limite de conexões próximo",
  "restore.unproven": "Restauração completa sem comprovação recente",
  "backup.failed": "Última cópia falhou",
  "backup.busy": "Cópia adiada durante outra operação",
  "backup.unproven": "Cópia de segurança sem comprovação recente",
  "worker.offline": "Atendimento sem sinal recente",
  "authority.revocation": "Conferir revogação do canal",
  "channel.policy": "Revalidar as regras do canal",
  "channel.history": "Conferir o histórico das linhas reconectadas",
  "custody.unproven": "Verificar a cópia externa e o teste de recuperação",
  "custody.missing_business": "Incluir a empresa na cópia e no teste de recuperação",
  "channel.closed": "Canal encerrado",
  "channel.limit": "Canal no limite de uso",
  "authority.unavailable": "Autorização indisponível",
  "channel.pending": "Ativação pendente",
};
const events = {
  signup: "Cadastro da empresa",
  "platform.open": "Acesso ao painel",
  "platform.device_registered": "Navegador autorizado por 30 dias",
  "platform.devices_revoked": "Navegadores esquecidos",
  "invoice.reconciled": "Pagamento registrado",
  "invoice.reopened": "Fatura reaberta",
  "invoice.created": "Fatura registrada",
  "subscription.activate": "Assinatura ativada",
  "subscription.resume": "Empresa retomada",
  "subscription.suspend": "Empresa suspensa",
  "subscription.plan": "Troca de plano agendada",
  "subscription.cancel_change": "Troca de plano cancelada",
  "subscription.renew": "Ciclo renovado",
  "plan.save": "Plano salvo",
  "vertical.save": "Segmento salvo",
  "incident.ack": "Incidente reconhecido",
  "provision.completed": "Empresa preparada",
  "provision.failed": "Falha na preparação",
};
const observed = (x) => (x ? date(x, true) : "Sem leitura");
const size = (n) =>
  n == null
    ? "—"
    : n < 1e9
      ? (n / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " MB"
      : (n / 1e9).toLocaleString("pt-BR", { maximumFractionDigits: 2 }) + " GB";
const top = (title, cta = "") =>
  header("Administração Tribel", title, cta + cmd("refresh", "Atualizar", "repeat"));
const status = (x) =>
  pill(
    cleanState[x.state] || "Indisponível",
    x.state === "active" ? "success" : x.state === "trial" ? "" : "gold",
  );
const sum = (list, k) => list.reduce((acc, x) => acc + Number(x[k] ?? 0), 0);
const cost = (d, key) => d.usage.filter((x) => x.tenant === key);
const alerts = (d, key) => d.incidents.filter((x) => !x.resolved_at && (!key || key === x.tenant));
const current = (d, key) => d.statistics.find((x) => x.tenant === key);
const measured = (d, key) => d.channels.find((x) => x.tenant === key);
function item(d, x) {
  return `<a href="#empresas/${s(x.id)}" class="item firm">
    ${avatar(x.name)}<span><strong>${s(x.name)}</strong>
    <small>${s(x.id.slice(0, 8))} · ${s(lookup(d.verticals, x.vertical))}</small></span>
    <span class="mobile-hide"><strong>${s(lookup(d.plans, x.plan))}</strong><small>${s(channelName[measured(d, x.id)?.state] || "Sem canal")}</small></span>
    ${x.overdue ? pill(money(x.overdue) + " em atraso", "danger") : ""} ${status(x)}${icon("right")}</a>`;
}
function companyView(d, x) {
  const obs = current(d, x.id),
    channel = measured(d, x.id),
    paid = cost(d, x.id),
    issues = alerts(d, x.id);
  const m = obs?.service;
  main.innerHTML =
    back("empresas", "Empresas") +
    header(
      "Empresa · " + x.id.slice(0, 8),
      x.name,
      status(x) + cmd("refresh", "Atualizar", "repeat"),
    ) +
    `<div class="report-grid">
        <section class="panel"><h2>Assinatura</h2>${rows({ Segmento: lookup(d.verticals, x.vertical), Plano: lookup(d.plans, x.plan), "Próximo plano": x.next_plan ? lookup(d.plans, x.next_plan) : "—", "Data base": date(x.billing_anchor), "Em atraso": money(x.overdue), "Acessos habilitados": x.seats, Cadastro: date(x.created_at) })}
        <div class="actions">${link("financeiro/" + x.id, "Faturas", "wallet", "text-link")}${subscriptionOptions(x)}</div>
        </section>
        <section class="panel"><h2>Operação</h2>${rows({ WhatsApp: channelName[channel?.state] || "Sem canal", "Última verificação": observed(channel?.last_verified), "Autorização até": observed(channel?.expires_at), "Uso de IA no mês": precision(sum(paid, "committed_microbrl")), Armazenamento: size(obs?.storage_bytes), "Alertas abertos": issues.length })}
          <div class="actions">${link("consumo/" + x.id, "Uso de IA", "chart", "text-link")}${link("incidentes/" + x.id, "Incidentes", "alert", "text-link")}</div>
          ${notice("O painel recebe apenas indicadores. As mensagens, fichas e reservas ficam na empresa.")}
        </section>
        ${
          obs
            ? `<section class="panel"><h2>Relacionamento</h2>
         ${rows({ Contatos: obs.contacts, Conversas: obs.conversations, "Tarefas abertas": obs.open_tasks, "Visitas no mês": obs.visits, "Oportunidades atuais": obs.opportunities, "Vinculadas a visitas no mês": obs.conversions })}
         <small>Referência em ${date(obs.month)} · Coleta em ${observed(obs.observed_at)}</small></section>`
            : empty("Sem leitura da empresa", "Os indicadores virão com a próxima coleta.")
        }
        ${
          m
            ? `<section class="panel"><h2>Atendimento</h2>${rows({ "Entradas no mês": m.incoming, "Falhas de envio": m.failed, "Com a equipe": m.human, "Conversas na fila": m.waiting_threads ?? "—", "Mensagens na fila": m.waiting, "Maior espera": elapsed(m.oldest_ms), "Envios incertos": m.uncertain, "Respostas cronometradas": m.sample, Mediana: seconds(m.median_ms), "Percentil 95": seconds(m.p95_ms) })}
         <small>Fila na coleta de ${observed(obs.observed_at)}</small>
         ${metric("Entregas confirmadas entre as aceitas", m.delivered, m.accepted)}
         <small>Tempo até a aceitação das respostas automáticas, sem incluir conciliações posteriores.</small>
         ${responseTiming(m)}</section>`
            : ""
        }
    </div>`;
  const change = (op) => () => subscribe(d, x, op);
  bind({
    refresh,
    activate: change("activate"),
    resume: change("resume"),
    suspend: change("suspend"),
    plan: change("plan"),
    cancel_change: change("cancel_change"),
  });
}
function companies(d, id) {
  const x = id && d.companies.find((x) => x.id === id);
  if (x) return companyView(d, x);
  main.innerHTML =
    top("Empresas", link("planos", "Planos", "wallet")) +
    `<div class="filters searchbar">${inputSearch("Buscar nome ou referência")}${select("status", "Situação", { all: "Todas", ...cleanState, overdue: "Com atraso" }, "all")}</div>
       ${listing("businesses", "Cadastros")}`;
  const q = $(".search-field input"),
    which = $("[name=status]");
  function draw() {
    const list = d.companies.filter(
      (x) =>
        match(label(x), q.value) &&
        (which.value === "all" ||
          x.state === which.value ||
          (which.value === "overdue" && x.overdue)),
    );
    pageList(
      $("#businesses"),
      list,
      (x) => item(d, x),
      empty("Nenhuma empresa", "Os cadastros que atenderem aos filtros aparecerão aqui."),
    );
  }
  q.oninput = which.onchange = draw;
  draw();
  bind({ refresh });
}

function businessPick(d, ref) {
  return select(
    "company",
    "Empresa",
    Object.fromEntries([["all", "Todas"], ...d.companies.map((x) => [x.id, label(x)])]),
    ref || "all",
  );
}
function syncFilter(input, route) {
  const key = input.value === "all" ? "" : input.value;
  history.replaceState(null, "", "#" + route + (key ? "/" + key : ""));
  return key;
}
function firstAccess(d, key) {
  const meter = d.firstAccess;
  if (!meter) return "";
  const list = meter.usage.filter((row) => !key || row.tenant === key);
  const usd = (amount) =>
    "US$ " + amount.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 6 });
  return `<section class="panel"><h2>Primeiro acesso</h2>${rows({
    "Comprometido no mês": usd(sum(list, "nano_usd") / 1e9),
    "Limite por conta": usd(meter.account / 100),
    ...(key
      ? {}
      : {
          "Limite mensal total": usd(meter.monthly / 100),
          "Ainda sem empresa": usd(
            sum(
              list.filter((row) => !row.tenant),
              "nano_usd",
            ) / 1e9,
          ),
        }),
    Chamadas: sum(list, "calls"),
    "A conferir": sum(list, "pending"),
  })}<small>Estimativa em dólares, incluindo reservas sem confirmação. O WhatsApp tem orçamento separado.</small></section>`;
}
function usage(d, ref) {
  main.innerHTML =
    top("Uso de IA") +
    `<div class="filters searchbar">${businessPick(d, ref)}</div>
       <div class="kpis money" id="totals"></div>
       <small>Valores em reais no mês de Brasília. O custo comprometido inclui tentativas sem acerto. Uma reserva é um limite estimado por chamada.</small>
       <div id="first-access-cost"></div>
       ${listing("models", "Por empresa e modelo")}`;
  const input = $("[name=company]");
  function draw() {
    const key = syncFilter(input, "consumo");
    $("#first-access-cost").innerHTML = firstAccess(d, key);
    const list = key ? cost(d, key) : d.usage;
    const value = (k) => precision(sum(list, k));
    $("#totals").innerHTML =
      stat("Custo conferido", value("settled_microbrl"), "wallet") +
      stat("Comprometido", value("committed_microbrl"), "lock") +
      stat("Chamadas", sum(list, "calls"), "sim") +
      stat("A conferir", sum(list, "waiting"), "alert");
    pageList(
      $("#models"),
      list,
      (x, i) => `<button type="button" class="item" data-model="${i}">
               <span><strong>${s(company(d, x.tenant))}</strong><small>${s(x.model)} · ${s(x.tariff)}</small></span>
               <span class="trailing"><strong>${s(precision(x.committed_microbrl))}</strong><small>${s(x.calls)} chamada(s)</small></span>
               ${icon("right")}</button>`,
      empty("Nenhuma chamada registrada", "As reservas e custos dos modelos aparecerão aqui."),
      () =>
        action("[data-model]", (btn) => {
          const r = list[Number(btn.dataset.model)];
          modal(
            company(d, r.tenant),
            `<div class="stack"><p>${s(r.model)} · ${s(r.tariff)}</p>${rows({ Referência: date(r.month), Reservas: r.reservations, "Soma dos limites reservados": precision(r.reserved_microbrl), Chamadas: r.calls, "Respostas válidas": r.successes, Falhas: r.failures, "Sem chamada": r.not_started, "Pendentes de acerto": r.waiting, "Tokens de entrada": r.inputs ?? "—", "Tokens de saída": r.outputs ?? "—", "Percentil 95 por chamada": seconds(r.p95_ms), "Custo conferido": precision(r.settled_microbrl), Comprometido: precision(r.committed_microbrl) })}${link("empresas/" + r.tenant, "Empresa", "empresas")}</div>`,
          );
        }),
    );
  }
  input.onchange = draw;
  draw();
  bind({ refresh });
}
function incident(d, x) {
  const h = `<div class="stack"><p>${s(company(d, x.tenant))}</p>
      ${rows({ Código: x.code, Gravidade: x.level === "critical" ? "Crítica" : "Atenção", "Primeira ocorrência": observed(x.first_seen), "Última ocorrência": observed(x.last_seen), Ocorrências: x.occurrences, ...(x.acknowledged_at ? { "Reconhecido em": observed(x.acknowledged_at) } : {}), ...(x.resolved_at ? { "Resolvido em": observed(x.resolved_at) } : {}) })}
      ${x.tenant ? link("empresas/" + x.tenant, "Consultar empresa", "empresas", "text-link") : ""}</div>`;
  if (x.resolved_at || x.acknowledged_at) return modal(notes[x.code] || x.code, h);
  const operation = uid();
  modalForm(
    notes[x.code] || x.code,
    h +
      notice(
        "Ao reconhecer, você assume o acompanhamento. O alerta continua aberto até nova verificação.",
        "alert",
      ),
    "Reconhecer incidente",
    async () => {
      await request("tribel/acknowledge", { operation, id: x.id });
      update("Incidente reconhecido.");
    },
  );
}
function alertList(d, list, target) {
  pageList(
    target,
    list,
    (
      x,
      i,
    ) => `<button type="button" class="item" data-alert="${i}"><span class="bullet ${x.resolved_at ? "done" : "priority"}">${icon(x.resolved_at ? "check" : "alert")}</span>
        <span><strong>${s(notes[x.code] || x.code)}</strong><small>${s(company(d, x.tenant))} · ${observed(x.last_seen)}</small></span>
        ${x.resolved_at ? pill("Resolvido", "success") : x.acknowledged_at ? pill("Em análise") : x.level === "critical" ? pill("Crítico", "danger") : pill("Atenção", "gold")}${icon("right")}</button>`,
    empty("Nada nesta fila", "Consulte também o horário da última leitura de cada serviço."),
    () => action("[data-alert]", (btn) => incident(d, list[Number(btn.dataset.alert)]), target),
  );
}
function incidents(d, ref) {
  main.innerHTML =
    top("Incidentes") +
    `<div class="filters searchbar">${businessPick(d, ref)}
       ${select("filter", "Situação", { open: "Em aberto", new: "Sem responsável", critical: "Críticos em aberto", done: "Resolvidos recentes" }, "open")}</div>
       ${listing("alerts", "Acompanhamento")}`;
  const input = $("[name=company]"),
    filter = $("[name=filter]");
  function draw() {
    const key = syncFilter(input, "incidentes");
    alertList(
      d,
      d.incidents
        .filter((x) => !key || x.tenant === key)
        .filter((x) => {
          if (filter.value === "done") return !!x.resolved_at;
          return (
            !x.resolved_at &&
            (filter.value === "open" ||
              (filter.value === "critical" ? x.level === "critical" : !x.acknowledged_at))
          );
        }),
      $("#alerts"),
    );
  }
  input.onchange = filter.onchange = draw;
  draw();
  bind({ refresh });
}
function audit(d) {
  main.innerHTML = top("Histórico") + listing("events", "Até 100 eventos recentes");
  pageList(
    $("#events"),
    d.audit,
    (x) => `<div class="item"><span><strong>${s(events[x.event] || x.event)}</strong>
        <small>${s(company(d, x.tenant))} · ${observed(x.at)}</small></span><small>${s(x.revision ? "v" + x.revision : "")} · #${Number(x.seq)}</small></div>`,
    empty("Nenhum evento", "As ações administrativas aparecerão aqui."),
  );
  bind({ refresh });
}

function historyOf(health) {
  const all = new Map(health.map((x) => [x.component, x]));
  const items = ["web", "hooks"]
    .map((k) => [serviceName[k], all.get(k)?.metrics])
    .filter(([, m]) => m?.minutes && m?.day?.hours?.length === 24);
  if (!items.length) return "";
  const units = (n) => Number(n).toLocaleString("pt-BR");
  const counts = (period) =>
    rows({
      "Minutos verificados": units(period.sampled),
      "Com falha": units(period.failed),
      "Sem leitura": units(period.unobserved),
    });
  const monthLabel = (period) =>
    new Date(period.month + "-01T12:00:00").toLocaleString("pt-BR", {
      month: "long",
      year: "numeric",
    });
  const timeLabel = (n) =>
    new Date(n * 60000).toLocaleString("pt-BR", {
      timeZone: "America/Sao_Paulo",
      hour: "2-digit",
      minute: "2-digit",
    });
  const section = ([title, m]) => {
    const { first, hours } = m.day;
    const failed = hours.reduce((n, x) => n + x[1], 0);
    const seen = hours.reduce((n, x) => n + x[0], 0);
    const label = failed
      ? units(failed) + " min com falha"
      : seen === 1440
        ? "Sem falhas"
        : "Leitura parcial";
    const state = failed ? "danger" : seen === 1440 ? "success" : "gold";
    const periods = hours
      .map(([sampled, errors], index) => {
        const start = Number(first) + index * 60;
        const desc = `${timeLabel(start)}–${timeLabel(start + 59)} · ${sampled} min verificados · ${errors} min com falha`;
        const style = errors ? "failed" : sampled === 60 ? "good" : sampled ? "partial" : "blank";
        return `<span class="${style}" title="${s(desc)}"></span>`;
      })
      .join("");
    const alt = `${title} nas últimas 24 horas. ${units(seen)} minutos verificados, ${units(failed)} com falha e ${units(1440 - seen)} sem leitura.`;
    return `<details><summary><span class="time-title"><strong>${s(title)}</strong>${pill(label, state)}</span>
       <span class="time-grid" role="img" aria-label="${s(alt)}">${periods}</span>
       <small>${s(units(seen))} de 1.440 min verificados</small></summary>
       <div class="month-detail"><strong>${s(monthLabel(m))}</strong>${counts(m)}
       ${m.previous?.sampled ? `<strong>${s(monthLabel(m.previous))}</strong>${counts(m.previous)}` : ""}</div>
    </details>`;
  };
  return `<section class="panel observations"><h2>Disponibilidade interna</h2>
 <small>Últimas 24 horas até ${s(observed(all.get("web")?.observed_at))}</small>
 ${items.map(section).join("")}
 <div class="legend"><span class="good">Verificado</span><span class="partial">Parcial</span><span class="failed">Com falha</span><span class="blank">Sem leitura</span></div>
 <small>Cada barra representa uma hora. Abra um serviço para ver o mês. A verificação local inclui o banco. O acesso público e a entrega das mensagens exigem conferência separada.</small></section>`;
}

function health(d) {
  const all = new Map(d.health.map((x) => [x.component, x]));
  const data = all.get("observer")?.metrics;
  const systems = new Set(["observer", "worker", "backup", "restore", ...all.keys()]);
  const mailbox = all.get("alerts")?.metrics;
  const accepted = mailbox?.test_accepted
    ? observed(Number(mailbox.test_accepted) * 1000)
    : "Pendente";
  return `<section class="panel"><h2>Serviços</h2>
       <div class="row-list">${[...systems]
         .map((code) => {
           const x = all.get(code);
           return `<div class="item"><span><strong>${s(serviceName[code] || code)}</strong><small>${observed(x?.observed_at)}</small></span>
           ${pill(code === "alerts" && x?.metrics?.configured === false ? "Desativado" : healthName[x?.health] || "Sem leitura", x?.health === "ok" ? "success" : x?.health === "stopped" ? "danger" : "gold")}</div>`;
         })
         .join("")}</div>
       ${data ? rows({ "Empresas verificadas": data.checked + " de " + data.expected, "Espaço livre": size(data.free_bytes), "Carga em 1 min": data.load_1m, Processadores: data.processors, "Validade da tarifa": observed(data.tariff_until) }) : ""}
       ${data?.maximum ? metric("Conexões ao banco", data.sessions, data.maximum) : ""}
       ${mailbox?.configured ? rows({ "Teste aceito para envio": accepted }) : ""}
       <small>Os sinais refletem a última coleta. Confira a data antes de tomar decisões.</small>
       </section>`;
}
function summary(d) {
  const issues = alerts(d);
  const data = d.statistics.filter((row) =>
    d.companies.some((x) => x.id === row.tenant && ["active", "trial"].includes(x.state)),
  );
  const counts = (k) => d.companies.filter((x) => x.state === k).length;
  const high = issues.filter((x) => x.level === "critical").length;
  const measured = d.health.some(
    (x) => x.component === "observer" && ["ok", "degraded"].includes(x.health),
  );
  main.innerHTML =
    top("Visão geral", link("empresas", "Empresas", "empresas", "primary")) +
    `<div class="kpis">
        ${stat("Empresas", d.companies.length, "empresas", "Limite configurado de " + d.limit)}
        ${stat("Ativas", counts("active"), "check", counts("trial") + " em demonstração")}
        ${stat("Canais ativos", d.channels.filter((x) => x.state === "active").length, "conexoes", "Estado registrado")}
        ${stat("Alertas críticos", measured || high ? high : "—", "alert", measured ? issues.length + " em aberto" : "Sem leitura recente")}
        </div>
        ${finances(d)}
        <div class="split"><div class="stack">
        <section class="panel index-list"><div class="section-title"><h2>Incidentes</h2>${link("incidentes", "Ver todos", "arrow", "text-link")}</div>
        <small data-count hidden></small><div id="risks" class="row-list"></div><div data-more></div></section>
        <section class="panel"><h2>Operação</h2>
        ${data.length ? rows({ Contatos: sum(data, "contacts"), Conversas: sum(data, "conversations"), "Visitas no mês": sum(data, "visits"), "Oportunidades ligadas às visitas": sum(data, "conversions"), "Tarefas abertas": sum(data, "open_tasks") }) : "<p>Aguardando a primeira leitura das empresas.</p>"}
        ${data.length ? `<small>Com base nas últimas coletas de ${data.length} de ${counts("active") + counts("trial")} empresas em operação ou demonstração. Mês local de cada coleta.</small>` : ""}
        </section>
        <section class="panel"><div class="section-title"><h2>IA no mês</h2>${link("consumo", "Detalhes", "arrow", "text-link")}</div>
         ${rows({ Comprometido: precision(sum(d.usage, "committed_microbrl")), "Custo conferido": precision(sum(d.usage, "settled_microbrl")), Chamadas: sum(d.usage, "calls"), "A conferir": sum(d.usage, "waiting") })}
        </section>${historyOf(d.health)}</div>
        <aside class="stack">${health(d)}</aside></div>`;
  alertList(
    d,
    [...issues]
      .sort((a, b) => (a.level === "critical" ? 0 : 1) - (b.level === "critical" ? 0 : 1))
      .slice(0, 5),
    $("#risks"),
  );
  bind({ refresh });
}
export async function administration(d, live, page, ref) {
  const render = {
    inicio: summary,
    empresas: () => companies(d, ref),
    financeiro: () => ledger(d, live, ref),
    consumo: () => usage(d, ref),
    incidentes: () => incidents(d, ref),
    eventos: audit,
    planos: () => catalogue(d, true),
    segmentos: () => catalogue(d, false),
  };
  await render[page](d);
  if (live())
    main.insertAdjacentHTML(
      "beforeend",
      `<small class="snapshot">Painel consultado em ${observed(d.at)} · Horário do dispositivo</small>`,
    );
}
