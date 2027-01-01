import {
  main,
  icon,
  elapsed,
  header,
  link,
  stat,
  request,
  date,
  pill,
  cmd,
  bind,
  refresh,
  rows,
  safe as s,
} from "./ui.js";

export const seconds = (value) =>
  value == null
    ? "—"
    : value < 10
      ? "< 0,01 s"
      : (value / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 2 }) + " s";
const count = (value) => value.toLocaleString("pt-BR");
export function metric(label, n, d) {
  const share = d
    ? (n / d).toLocaleString("pt-BR", { style: "percent", maximumFractionDigits: 1 })
    : "—";
  return `<div class="metric"><div><strong>${s(label)}</strong><span>${s(share)}</span></div>
    <progress value="${Number(n)}" max="${Number(d) || 1}" aria-label="${s(label)}"></progress><small>${s(count(n))} de ${s(count(d))}</small></div>`;
}
const classes = {
  information: "Conversa e informações",
  request: "Agenda e pedidos",
  decision: "Decisão sobre a proposta",
  unclassified: "Histórico sem categoria",
};

function responseClasses(m) {
  const parts = Object.entries(classes)
    .filter(([key]) => m?.by_class?.[key]?.sample)
    .map(([key, name]) => {
      const item = m.by_class[key];
      return `<section class="response-kind">
        <h3>${s(name)}</h3>
        ${rows({ Mediana: seconds(item.median_ms), "Percentil 95": seconds(item.p95_ms) })}
        ${metric("Abaixo de 8 segundos", item.under_eight_seconds, item.sample)}
      </section>`;
    });
  if (!parts.length) return "";
  return `<details class="response-classes">
    <summary>Tempo por tipo de resposta</summary>
    ${parts.join("")}
    <small>Conversa inclui perguntas, orientações e preços. Agenda e pedidos incluem consultas e propostas. Uma decisão aceita ou recusa uma proposta. Contamos cada resposta uma vez, antes de arredondar os tempos.</small>
  </details>`;
}

export function responseTiming(m) {
  return responseClasses(m) + timeParts(m);
}

function timeParts(m) {
  const t = m?.timing;
  if (!t?.sample) return "";
  const n = t.sample === 1 ? "1 resposta" : count(t.sample) + " respostas";
  return `<details class="response-timing">
    <summary>Tempo médio por etapa</summary>
    <p>${s(n)} com todas as etapas medidas, de ${s(count(m.sample))} no total.</p>
    ${rows({
      "Espera na fila": seconds(t.queue_ms),
      Autorizações: seconds(t.authorization_ms),
      "Chamadas de IA": seconds(t.model_ms),
      "Envio ao WhatsApp": seconds(t.transport_ms),
      "Outras etapas da plataforma": seconds(t.platform_ms),
      "Média até o aceite": seconds(t.mean_ms),
    })}
    <small>A fila inclui o tempo para juntar mensagens seguidas. As autorizações incluem a conferência do limite e o registro dos custos. Os tempos são arredondados.</small>
  </details>`;
}
function service(m) {
  const quiet =
    !m.waiting && !m.human && !m.reviews && !m.uncertain && !m.conflicts && !m.unsettled;
  if (!m.incoming && !m.accepted && !m.failed && !m.sample && !m.delivered && !m.read && quiet) {
    return `<section class="panel">
      <h2>${icon("chat")}WhatsApp no mês</h2>
      <div class="note">${icon("check")}Nenhuma conversa na fila.</div>
      <p>Quando houver mensagens, você verá aqui as entregas e o tempo de resposta da assistente.</p>
      ${link("conversas", "Abrir conversas", "arrow", "text-link")}
    </section>`;
  }
  return `<section class="panel">
      <div class="section-title"><h2>${icon("chat")}WhatsApp no mês</h2>${link("conversas", "Conversas", "arrow", "text-link")}</div>
      ${rows({ Recebidas: m.incoming, "Aceitas pelo provedor": m.accepted, "Com entrega confirmada": m.delivered, "Com leitura confirmada": m.read, "Falhas ou recusas": m.failed })}
      <small>Os recibos podem chegar mais tarde. Uma mensagem aceita ainda pode falhar na entrega.</small>
      ${metric("Entrega confirmada entre as aceitas", m.delivered, m.accepted)}
    </section>
    <section class="panel">
      <div class="section-title"><h2>${icon("time")}Tempo de resposta</h2>${pill(m.sample === 1 ? "1 resposta" : count(m.sample) + " respostas")}</div>
      ${m.sample ? rows({ Mediana: seconds(m.median_ms), "Percentil 95": seconds(m.p95_ms) }) + metric("Abaixo de 8 segundos", m.under_eight_seconds, m.sample) : "<p>Assim que houver respostas automáticas com tempo registrado neste mês, os indicadores aparecerão aqui.</p>"}
      ${responseTiming(m)}
      <details><summary>Como medimos</summary><p>Contamos as respostas automáticas com hora de aceite registrada neste mês, desde a primeira mensagem de cada grupo até o aceite pelo provedor. Excluímos envios conciliados posteriormente. O percentil 95 indica o tempo em que pelo menos 95% dessas respostas foram aceitas.</p>
      <p>Se outra mensagem chegou durante o processamento e mudou o grupo, contamos o tempo total. Para as médias por etapa usamos apenas grupos sem reprocessamento e com medições completas.</p></details>
    </section>
    <section class="panel">
      <div class="section-title"><h2>${icon("pendencias")}Fila agora</h2>${link("conversas/equipe", "Ver equipe", "hand", "text-link")}</div>
      ${quiet ? `<div class="note">${icon("check")}Nenhuma conversa aguardando atenção.</div>` : rows({ "Com a equipe": m.human, "Revisões abertas": m.reviews, "Conversas na fila": m.waiting_threads, "Mensagens na fila": m.waiting, "Maior espera": elapsed(m.oldest_ms), "Há mais de 1 minuto": m.late, "Envios incertos": m.uncertain, "Conflitos em aberto": m.conflicts, "Tentativas a conferir": m.unsettled })}
      ${m.waiting ? link("conversas/fila", "Ver fila", "right", "text-link") : ""}
      ${quiet ? "" : "<small>A mesma conversa pode pedir mais de uma conferência.</small>"}
    </section>`;
}

// Dates arrive as civil days of the business. UTC here only indexes calendar cells.
function monthGrid(d, month) {
  if (d.visits_by_day === undefined) return "";
  const [year, number] = d.month.split("-").map(Number);
  const days = new Date(Date.UTC(year, number, 0)).getUTCDate();
  const before = (new Date(Date.UTC(year, number - 1, 1)).getUTCDay() + 6) % 7;
  const peak = Math.max(1, ...Object.values(d.visits_by_day));
  const cells = Array.from({ length: days }, (_, i) => {
    const day = d.month.slice(0, 8) + String(i + 1).padStart(2, "0");
    const n = d.visits_by_day[day] || 0;
    const label = `${i + 1} de ${month}, ${n === 1 ? "1 visita" : n + " visitas"}. Abrir agenda`;
    const level = Math.ceil((4 * n) / peak);
    return `<a class="load-${level}" href="#agenda/dia/${day}" aria-label="${s(label)}" title="${s(label)}" ${day === d.today ? 'aria-current="date"' : ""}>
      <span>${i + 1}</span>${n ? `<b>${count(n)}</b>` : ""}</a>`;
  });
  return `<section class="panel month-load">
    <div class="section-title"><h2>${icon("agenda")}Visitas por dia</h2>${link("agenda/dia/" + d.today, "Hoje", "arrow", "text-link")}</div>
    <p>Escolha uma data para abrir a agenda.</p>
    <div class="month-days">${["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"].map((day) => `<span>${day}</span>`).join("")}
    ${'<i aria-hidden="true"></i>'.repeat(before)}${cells.join("")}</div>
    <small>O número em destaque indica o total de visitas. Inclui as futuras e exclui faltas e cancelamentos.</small>
  </section>`;
}

export async function reports(ctx, live) {
  const d = await request("reports");
  if (!live()) return;
  const month = new Date(d.month + "T12:00:00").toLocaleString("pt-BR", {
    month: "long",
    year: "numeric",
  });
  const items = [
    ["Contatos", d.contacts, "clientes", "Total cadastrado"],
    ["Visitas", d.visits, "agenda", "No mês"],
    ["Conversas", d.conversations, "conversas", "Desde o início"],
    ["Pendências", d.open_tasks, "pendencias", "Em aberto"],
  ];
  main.innerHTML =
    header(month, "Relatórios", cmd("refresh", "Atualizar", "repeat")) +
    `<div class="kpis">${items
      .filter((x) => x[1] !== undefined)
      .map(([name, n, icon, info]) => stat(name, count(n), icon, info))
      .join("")}</div>
         <div class="report-grid">
           ${monthGrid(d, month)}
           <section class="panel"><h2>${icon("clientes")}Relacionamento</h2>${rows(
             Object.fromEntries(
               [
                 ["Contatos", d.contacts],
                 ["Oportunidades atuais", d.opportunities],
                 ["Oportunidades ligadas a visitas do mês", d.conversions],
                 ["Visitas no mês", d.visits],
               ].filter((a) => a[1] != null),
             ),
           )}

           ${d.conversions !== undefined ? "<small>Várias oportunidades podem corresponder à mesma visita. Esse vínculo não confirma um pagamento.</small>" : ""}
           <div class="actions">${link("clientes", "Contatos", "clientes")}${d.opportunities !== undefined ? link("funil", "Funil", "chart") : ""}</div>
           </section>
           ${d.service ? service(d.service) : ""}
         </div><small>Atualizado em ${s(date(d.observed_at, true))} · Horário do dispositivo</small>`;
  bind({ refresh });
}
