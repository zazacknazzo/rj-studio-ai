import { request, safe, signedIn } from "./ui.js";
const el = (id) => document.getElementById(id);
const brl = (value) =>
  value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const time = (n) =>
  String(Math.floor(n / 60)).padStart(2, "0") +
  "h" +
  String(n % 60).padStart(2, "0");
const stage = {
  interest: "Interesse",
  quoted: "Cotado",
  requested: "Retorno solicitado",
  confirmed: "Confirmado",
  cancelled: "Cancelado",
  booked: "Agendado",
  pending: "Pendente",
  done: "Concluído",
};
const labels = {
  review: "Revisão da equipe",
  approved: "Aguardando a captura…",
  unknown: "Entrega incerta · confira antes de reenviar",
  failed: "Resposta não entregue · confira a agenda",
  cancelled: "Envio cancelado",
  budget: "Limite atingido",
  technical: "Falha técnica",
  timeout: "Prazo encerrado",
  context: "Limite de contexto",
  superseded: "Turno superado",
  suppressed: "Automação suspensa",
  accepted: "Capturada",
};
const group = (label, html) =>
  '<div class="group"><h3>' + label + "</h3>" + html + "</div>";
const card = (label, detail, badge = "") =>
  '<div class="card"><div><b>' +
  safe(label) +
  "</b><small>" +
  safe(detail) +
  "</small></div>" +
  (badge ? '<span class="tag">' + safe(badge) + "</span>" : "") +
  "</div>";
const panel = (label, data) =>
  data != null
    ? "<details><summary>" +
      label +
      "</summary><pre>" +
      safe(JSON.stringify(data, null, 2)) +
      "</pre></details>"
    : "";
const events = {
  interest: "Interesse",
  query: "Consulta",
  choose: "Escolha",
  withdraw: "Desistência",
  replace: "Troca",
  objection: "Objeção",
  callback: "Solicitação de retorno",
  refuse: "Recusa de contato",
  introduction: "Identificação",
  preference: "Preferência",
  temporary: "Exceção temporária",
  revoke: "Revogação",
  decline: "Coleta recusada",
  field: "Ficha",
  consultation: "Pergunta à equipe",
  use_decision: "Decisão da equipe",
  episode: "Atendimento anterior",
  uncertain: "Indefinido",
  check_request: "Pedido à equipe",
  handoff: "Atendimento humano",
};
let state,
  ref = null,
  selected = null,
  sequence = 0,
  sending = false,
  busy = false,
  consent = false;
function confirmation() {
  const dialog = document.querySelector("dialog");
  dialog.innerHTML = `<div class="eyebrow">TESTE PESSOAL · SOMENTE DESTA SESSÃO</div>
  <h2 id="ask">Ativar os dois Lunas?</h2>
  <p>As mensagens que você enviar e o perfil fictício irão à OpenAI. Abrir o painel e consultar o histórico é gratuito.</p>
  <p>Cada mensagem pode usar até quatro chamadas. O teto acumulado de <strong>${brl(state.limit)}</strong> inclui reservas por falhas e permanece após reiniciar.</p>
  <div class="decision"><button id="view" autofocus>Só consultar</button><button id="activate">Ativar para conversar</button></div>`;
  dialog.setAttribute("aria-labelledby", "ask");
  return new Promise((resolve) => {
    dialog.addEventListener(
      "close",
      () => resolve(dialog.returnValue === "allow"),
      { once: true },
    );
    dialog.returnValue = "";
    el("activate").onclick = () => dialog.close("allow");
    el("view").onclick = () => dialog.close("deny");
    dialog.showModal();
  });
}
function notify(text) {
  el("notice").textContent = text;
}
function inspect() {
  const t = state.turns?.find((t) => t.id === selected) || state.turns?.at(-1);
  const leads = (state.leads || [])
    .map((i) =>
      card(
        i.name,
        [i.action, i.due, i.objection].filter(Boolean).join(" · "),
        (stage[i.stage] || i.stage) +
          (i.cents != null ? " · " + brl(i.cents / 100) : ""),
      ),
    )
    .join("");
  const visits = (state.visits || [])
    .map((v) =>
      card(
        v.day.split("-").reverse().join("/"),
        v.items.map((i) => time(i.start) + " " + i.name).join(" · "),
        stage[v.status] || v.status,
      ),
    )
    .join("");
  const pending = state.pending
    ? card(
        state.pending[0],
        [
          state.pending[1]?.split("-").reverse().join("/"),
          ...state.pending.slice(2),
        ]
          .filter(Boolean)
          .join(" · "),
        "A conferir",
      )
    : "";
  const mem = Object.entries(state.memory || {})
    .map(([k, v]) => card(state.memory_names?.[k] || k, typeof v === "string" ? v : JSON.stringify(v)))
    .join("");
  const tasks = (state.tasks || []).map((t) =>
    card(t.reason, t.action, t.owner?.split("@")[0] || "Equipe"),
  ).join("");
  el("effects").innerHTML =
    (state.taken ? card("Recepção assumiu", "A Lívia está em pausa nesta conversa.") : "") +
    (tasks ? group("Pendências", tasks) : "") +
    group(
      "Oportunidades",
      leads || "<small>Nenhum interesse em aberto.</small>",
    ) +
    group(
      "Agenda",
      pending + visits || "<small>Nenhum pedido ou visita.</small>",
    ) +
    group(
      "Memória",
      mem || "<small>Nenhum dado registrado para uso no atendimento.</small>",
    );
  if (!t) {
    el("trace").innerHTML =
      "<strong>Por mensagem</strong><p>Selecione uma fala para conferir como foi entendida, o que a Lívia consultou e o que mudou.</p>";
    return;
  }
  const status = labels[t.delivery] || labels[t.status] || "Em andamento";

  el("trace").innerHTML =
    '<div class="row"><strong>Mensagem ' +
    (state.turns.indexOf(t) + 1) +
    '</strong><span class="tag">' +
    safe(status) +
    "</span></div><p>" +
    safe(t.text) +
    "</p><small>" +
    t.stages.length +
    (t.stages.length === 1 ? " chamada · " : " chamadas · ") +
    (t.latency == null ? "—" : (t.latency / 1000).toFixed(1) + " s") +
    " · " +
    (t.cost == null
      ? "uso pendente"
      : "R$ " + (t.cost / 1e6).toFixed(6) + " estimados") +
    "</small>" +
    (t.events || [])
      .map((e) => card(events[e.kind] || e.kind, e.quote, e.service || ""))
      .join("") +
    panel("Leitura do primeiro Luna", t.reading) +
    panel("Cálculo", t.calculation) +
    panel("Resultado da agenda", t.appointment || t.agenda) +
    panel("Efeito no CRM", t.crm) +
    panel("Proposta inicial", t.original) +
    panel("Parecer do segundo Luna", t.audit) +
    panel("Continuação ou correção", t.correction) +
    panel("Nova auditoria", t.reaudit) +
    panel("Chamadas e limites", t.stages) +
    panel("Falha", t.failure);
  if (!busy && t.delivery === "unknown")
    notify("A entrega precisa de conferência na recepção. Não repita a operação.");
  else if (!busy && state.taken)
    notify("Recepção no atendimento. Atualize para conferir novas respostas.");
  else if (!busy && t.status === "review")
    notify(
      "A resposta ficou retida. Confira o resultado da agenda antes de retomar.",
    );
  else if (!busy && !el("msg").disabled)
    notify("Só dados fictícios. Enter envia. Shift + Enter quebra a linha.");
}
function render() {
  el("history").innerHTML =
    '<option value="">Nova conversa</option>' +
    state.conversations
      .map(
        (c) =>
          '<option value="' +
          safe(c.id) +
          '">Cliente ' +
          c.number +
          " · " +
          (c.external ? "Externa" : "Própria") +
          "</option>",
      )
      .join("");
  el("history").value = ref || "";
  el("mode").textContent =
    (state.revision === "SIMULAÇÃO"
      ? "Simulação programada"
      : state.model
        ? "Dois Lunas reais"
        : "Inferência desligada") +
    " · " +
    (state.revision || "teste").slice(0, 9);
  el("usage").textContent =
    state.calls +
    (state.calls === 1 ? " chamada · " : " chamadas · ") +
    state.remaining +
    (state.remaining === 1 ? " disponível · " : " disponíveis · ") +
    brl(state.reserved / 1e6) +
    " reservados de " +
    brl(state.limit);
  const current = state.conversations.find((c) => c.id === ref);
  if (current)
    el("authority").value = current.external ? "external" : "internal";
  el("authority").disabled = busy || !!current;
  el("history").disabled = el("new").disabled = busy;
  el("refresh").disabled = busy || !ref;
  const log = el("chat"),
    external = el("authority").value === "external";
  const intro = external
    ? "O Salon Soft é a agenda oficial. A equipe recebe apenas o pedido de conferência. A Lívia não enxerga vagas nem reserva nesse modo."
    : "A Lívia pode consultar a agenda fictícia e registrar uma visita após a sua autorização.";
  log.innerHTML =
    (state.turns || [])
      .map(
        (t, i) =>
          '<button class="bubble mine" data-id="' +
          t.id +
          '" aria-pressed="' +
          (selected === t.id) +
          '"><small>Você · ' +
          (i + 1) +
          "</small>" +
          safe(t.text) +
          "</button>" +
          (t.reply
            ? '<button class="bubble" data-id="' +
              t.id +
              '"><small>Lívia</small>' +
              safe(t.reply) +
              "</button>"
            : "<small>" +
              safe(labels[t.delivery] || labels[t.status] || "Aguardando a captura…") +
              "</small>") +
          (t.team || []).map((message) =>
            '<div class="bubble team"><small>Recepção</small>' + safe(message) + "</div>"
          ).join(""),
      )
      .join("") ||
    '<div class="empty"><div class="eyebrow">TESTE PRIVADO · SEM WHATSAPP</div><h2>Converse como cliente</h2><p>Escolha o modo de agenda e escreva livremente. Use somente dados fictícios.</p><p>' +
      intro +
      "</p><small>Fotos, pagamentos e envios externos estão desligados.</small></div>";
  log.querySelectorAll("button").forEach(
    (button) =>
      (button.onclick = () => {
        selected = +button.dataset.id;
        log
          .querySelectorAll(".mine")
          .forEach((b) =>
            b.setAttribute("aria-pressed", String(+b.dataset.id === selected)),
          );
        inspect();
      }),
  );
  log.scrollTop = log.scrollHeight;
  const locked = !state.model || state.remaining < 4 || state.paused;
  el("send").disabled = sending || locked;
  el("msg").disabled = locked;
  notify(
    busy
      ? "Você pode complementar o pedido enquanto a Lívia responde."
      : locked
        ? "Inferência indisponível. Sem cobrança."
        : "Só dados fictícios. Enter envia. Shift + Enter quebra a linha.",
  );
  inspect();
}
async function load(ticket = sequence) {
  const fresh = await request("inspection", { conversation: ref });
  if (ticket !== sequence) return false;
  state = fresh;
  render();
  return true;
}
function failed() {
  busy = sending = false;
  el("send").disabled = true;
  notify(
    "Não foi possível conferir a operação. Reabra o atalho e consulte o histórico antes de reenviar.",
  );
  el("new").disabled = el("history").disabled = false;
}
async function refresh() {
  if (!ref || busy || sending || el("refresh").disabled) return;
  const chat = ref, ticket = sequence;
  el("refresh").disabled = true;
  try {
    const fresh = await request("inspection", { conversation: chat });
    if (ticket === sequence && ref === chat && !busy && !sending) {
      state = fresh;
      render();
    }
  } catch {
    if (ticket === sequence && ref === chat && !busy)
      notify("Não foi possível atualizar. Confira a conexão e tente de novo.");
  } finally {
    el("refresh").disabled = busy || !ref;
  }
}
el("refresh").onclick = refresh;
window.addEventListener("focus", refresh);
el("authority").onchange = () => render();
async function switchTo(id) {
  if (busy) return;
  sequence++;
  busy = true;
  ref = id;
  selected = null;
  el("msg").value = "";
  el("send").disabled =
    el("msg").disabled =
    el("history").disabled =
    el("new").disabled =
      true;
  try {
    state = await request("inspection", { conversation: ref });
    busy = false;
    render();
    el("msg").focus();
  } catch {
    failed();
  }
}
el("history").onchange = () => switchTo(el("history").value || null);
el("new").onclick = () => switchTo(null);
el("msg").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    document.querySelector("form").requestSubmit();
  }
};
document.querySelector("form").onsubmit = async (e) => {
  e.preventDefault();
  const text = el("msg").value.trim();
  if (sending || !text || el("send").disabled) return;
  const confirmed = state.admitted || consent || (await confirmation());
  if (!confirmed) return;
  const ticket = ++sequence;
  busy = sending = true;
  el("msg").value = "";
  selected = null;
  render();
  try {
    const result = await request("action", {
      action: "customer",
      id: ref,
      operation: crypto.randomUUID().replaceAll("-", ""),
      text,
      admission: state.admission,
      confirmed,
      external_request: !ref && el("authority").value === "external",
    });
    ref = result.opened;
    sending = false;
    el("msg").focus();
    for (let n = 0; n < 90; n++) {
      if (!(await load(ticket))) return;
      const last = state.turns.at(-1);
      if (
        last &&
        (last.delivery === "accepted" ||
          ["cancelled", "failed", "unknown"].includes(last.delivery) ||
          [
            "review",
            "technical",
            "budget",
            "timeout",
            "context",
            "superseded",
            "suppressed",
          ].includes(last.status))
      ) {
        busy = false;
        selected = last.id;
        render();
        el("msg").focus();
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
    if (ticket === sequence) failed();
  } catch {
    if (ticket === sequence) {
      if (sending && !el("msg").value) el("msg").value = text;
      failed();
    }
  }
};
if (signedIn)
  load()
    .then(async () => {
      if (state.model && !state.admitted && state.remaining >= 4) {
        el("msg").focus();
        consent = await confirmation();
        if (!consent)
          notify(
            "Histórico disponível. Para enviar uma mensagem, confirme o uso dos Lunas.",
          );
      }
    })
    .catch(failed);
else location.replace("/");
