import {
  main,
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
  value == null ? "—" : (value / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 2 }) + " s";
const count = (value) => value.toLocaleString("pt-BR");
export function metric(label, n, d) {
  const share = d
    ? (n / d).toLocaleString("pt-BR", { style: "percent", maximumFractionDigits: 1 })
    : "—";
  return `<div class="metric"><div><strong>${s(label)}</strong><span>${s(share)}</span></div>
    <progress value="${Number(n)}" max="${Number(d) || 1}" aria-label="${s(label)}"></progress><small>${s(count(n))} de ${s(count(d))}</small></div>`;
}
function service(m) {
  return `<section class="panel">
      <div class="section-title"><h2>WhatsApp no mês</h2>${link("conversas", "Conversas", "arrow", "text-link")}</div>
      ${rows({ Recebidas: m.incoming, "Aceitas pelo provedor": m.accepted, "Com entrega confirmada": m.delivered, "Com leitura confirmada": m.read, "Falhas ou recusas": m.failed })}
      <small>Os recibos podem chegar mais tarde. Uma mensagem aceita ainda pode falhar na entrega.</small>
      ${metric("Entrega confirmada entre as aceitas", m.delivered, m.accepted)}
    </section>
    <section class="panel">
      <div class="section-title"><h2>Tempo de resposta</h2>${pill(m.sample === 1 ? "1 resposta" : count(m.sample) + " respostas")}</div>
      ${m.sample ? rows({ Mediana: seconds(m.median_ms), "Percentil 95": seconds(m.p95_ms) }) + metric("Abaixo de 8 segundos", m.under_eight_seconds, m.sample) : "<p>Assim que houver respostas automáticas com tempo registrado neste mês, os indicadores aparecerão aqui.</p>"}
      <details><summary>Como medimos</summary><p>Da primeira mensagem recebida em cada grupo até a aceitação da resposta automática. Excluímos envios conciliados posteriormente. O percentil 95 indica o tempo em que pelo menos 95% dessas respostas foram aceitas.</p></details>
    </section>
    <section class="panel">
      <div class="section-title"><h2>Fila agora</h2>${link("conversas/equipe", "Ver equipe", "hand", "text-link")}</div>
      ${rows({ "Com a equipe": m.human, "Revisões abertas": m.reviews, "Conversas na fila": m.waiting_threads, "Mensagens na fila": m.waiting, "Maior espera": elapsed(m.oldest_ms), "Há mais de 1 minuto": m.late, "Envios incertos": m.uncertain, "Conflitos em aberto": m.conflicts, "Tentativas a conferir": m.unsettled })}
      ${m.waiting ? link("conversas/fila", "Ver fila", "right", "text-link") : ""}
      <small>A mesma conversa pode pedir mais de uma conferência.</small>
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
           ${d.service ? service(d.service) : ""}
           <section class="panel"><h2>Relacionamento</h2>${rows(
             Object.fromEntries(
               [
                 ["Contatos", d.contacts],
                 ["Oportunidades atuais", d.opportunities],
                 ["Oportunidades ligadas a visitas do mês", d.conversions],
                 ["Visitas no mês", d.visits],
               ].filter((a) => a[1] != null),
             ),
           )}
           ${d.visits !== undefined ? "<small>Consideramos visitas do mês local, inclusive as futuras. Excluímos cancelamentos e faltas.</small>" : ""}
           ${d.conversions !== undefined ? "<small>Várias oportunidades podem corresponder à mesma visita. Esse vínculo não confirma um pagamento.</small>" : ""}
           <div class="actions">${link("clientes", "Contatos", "clientes")}${d.opportunities !== undefined ? link("funil", "Funil", "chart") : ""}</div>
           </section>
         </div><small>Atualizado em ${s(date(d.observed_at, true))} · Horário do dispositivo</small>`;
  bind({ refresh });
}
