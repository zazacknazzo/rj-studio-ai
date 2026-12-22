import { request, modal, dialog, safe, announce, explain } from "./ui.js";

const cost = (n) =>
  n == null
    ? "Custo pendente"
    : (n / 1e6).toLocaleString("pt-BR", {
        style: "currency",
        currency: "BRL",
        maximumFractionDigits: 6,
      });
const stages = {
  generation: "Luna 1",
  audit: "Luna 2",
  correction: "Correção",
  reaudit: "Reauditoria",
};
const states = {
  approved: "Capturada",
  review: "Revisão humana",
  technical: "Falha técnica",
  timeout: "Tempo esgotado",
  budget: "Limite atingido",
  superseded: "Turno superado",
};
const verdict = {
  supported: "Com evidência",
  unsupported: "Sem evidência",
  contradicted: "Contradição",
};
const labels = {
  unknown: "Sem avaliação",
  correct: "Correta",
  incorrect: "Incorreta",
  unsupported: "Sem evidência",
};

function decision(a) {
  if (!a) return "Sem resultado";
  return (
    "<b>" +
    (a.approved ? "Aprovada" : "Reprovada") +
    "</b>" +
    (a.claims.length
      ? a.claims
          .map(
            (c) => `<p>“${safe(c.excerpt)}”</p>
      <small>${safe(c.category)} · ${verdict[c.status]}</small>
      <p>${safe(c.reason)}</p><small>${safe(c.references.join(" · "))}</small>`,
          )
          .join("")
      : "<p>Sem alegações materiais.</p>")
  );
}

function select(title, key, review, values = labels) {
  return `<label>${title}<select name="${key}">${Object.entries(values)
    .map(
      ([k, v]) =>
        `<option value="${k}" ${String(review[key]) === k ? "selected" : ""}>${v}</option>`,
    )
    .join("")}</select></label>`;
}

function summary(s) {
  const rate = (label, m) =>
    `<p>${label} <b>${m.count}/${m.total}${m.total ? " · " + (100 * m.rate).toFixed(1) + "%" : ""}</b></p>`;
  return `<details><summary>Desempenho · ${s.turns} turnos</summary>
    <p>Até 250 turnos desta empresa e origem. Erros usam a sua avaliação independente. Poucos casos deixam as taxas incertas.</p>
    ${rate("Erros do Luna 1", s.raw_errors)}${rate("Sem evidência", s.raw_unsupported)}
    ${rate("Erros detectados", s.detected)}${rate("Erros que passaram", s.missed)}
    ${rate("Falsos bloqueios", s.false_blocks)}${rate("Cobertura de alegações", s.claim_coverage)}
    ${rate("Correções bem-sucedidas", s.fixed)}${rate("Erros após correção", s.final_errors)}
    ${rate("Erros na reauditoria que passaram", s.reaudit_missed)}
    ${rate("Falsos bloqueios na reauditoria", s.reaudit_false_blocks)}
    ${rate("Saídas sem evidência", s.final_unsupported)}
    ${rate("Preservação literal", s.literal)}
    <p>${s.delivered} capturadas · ${s.retained} retidas · média por turno ${cost(s.cost_per_turn_microbrl)}</p>
    <p>${s.corrections} correções · ${s.human_review} revisões humanas · ${s.severe} graves</p>
    <p>${s.technical} falhas técnicas · ${s.timeout} por tempo · ${s.budget} por limite</p>
    <p>p50 ${s.latency_p50_ms} ms · p95 ${s.latency_p95_ms} ms · total ${cost(s.cost_microbrl)}</p>
  </details>`;
}

window.liviaDiagnosis = async (ticket, review) => {
  try {
    const { turn: t, summary: s } = await request("diagnosis", {
      ticket,
      review,
    });
    const v = t.review || {};
    const detail = (title, content) =>
      `<section><h3>${title}</h3>${content}</section>`;
    const prose = (text) => `<p class="literal">${safe(text ?? "—")}</p>`;
    modal(
      "Diagnóstico da Lívia",
      `<div class="diagnosis">
      <p>${t.source === "simulation" ? "Simulação · sem API" : "GPT-6 Luna · custo estimado"} · ${Number(t.version) < 0 ? "Rascunho " + Math.abs(Number(t.version)) : "Versão " + safe(t.version)} · ${states[t.status]}</p>
      <p><b>${t.stages.length} etapas · ${t.latency_ms} ms · ${cost(t.cost_microbrl)}</b></p>
      ${v.severe ? '<p role="alert">Erro grave registrado. Revise antes de liberar o piloto.</p>' : ""}
      <div class="turn-grid">
      ${detail("Luna 1 · original", prose(t.original))}
      ${detail("Luna 2 · fatos", decision(t.audit))}
      ${t.correction ? detail("Luna 1 · correção", prose(t.correction)) + detail("Luna 2 · reauditoria", decision(t.reaudit)) : ""}
      ${detail("Resposta final", t.final ? prose(t.final) : "Sem captura")}
      ${detail("Custo por etapa", t.stages.map((x) => `<p>${stages[x.purpose]} · ${x.latency_ms} ms · ${cost(x.cost_microbrl)}</p>`).join(""))}
      </div>
      ${
        Object.keys(t.evidence).length
          ? `<details><summary>Evidências citadas</summary>${Object.entries(
              t.evidence,
            )
              .map(
                ([k, value]) =>
                  `<p><b>${safe(k)}</b></p>${prose(JSON.stringify(value, null, 2))}`,
              )
              .join("")}</details>`
          : ""
      }
      ${
        t.original
          ? `<details><summary>Sua avaliação independente</summary><form id="diagnosis-review">
       ${select("Primeira proposta", "original", v)}${t.correction ? select("Correção", "correction", v) : ""}
       ${select("A primeira proposta contém alegações?", "claims", v, { unknown: "Sem avaliação", true: "Sim", false: "Não" })}
       <label><input type="checkbox" name="severe" ${v.severe ? "checked" : ""}> Erro grave</label>
       <button type="submit" class="primary">Salvar avaliação</button>
      </form></details>`
          : ""
      }
      ${summary(s)}</div>`,
    );
    const form = dialog.querySelector("#diagnosis-review");
    if (form)
      form.onsubmit = (e) => {
        e.preventDefault();
        const data = Object.fromEntries(new FormData(form));
        window.liviaDiagnosis(ticket, {
          ...data,
          correction: data.correction || "unknown",
          claims: data.claims === "unknown" ? null : data.claims === "true",
          severe: !!data.severe,
        });
      };
    if (review) announce("Avaliação salva");
  } catch (e) {
    announce(explain(e));
  }
};
