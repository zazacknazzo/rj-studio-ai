import { request, explain } from "./ui.js";

export function setupLines(root, draft, esc, icon, submit, step) {
  const { team, hours } = draft.facts;
  const part = (q) => root.querySelector(q);
  let dirty = false;
  const mark = () => {
    dirty = true;
    part(".lineError").textContent = "";
  };
  const roster = step === 1;
  const clock = (m) =>
    String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
  const parseClock = (value) => {
    const m = value.trim().match(/^(\d{1,2})(?:[:h]?(\d{2}))?$/i);
    if (!m) return NaN;
    const h = Number(m[1]),
      minutes = Number(m[2] || 0);
    return minutes < 60 && (h < 24 || (h === 24 && !minutes)) ? h * 60 + minutes : NaN;
  };
  const pair = (a, b, start, end) =>
    `<div class="timePair"><label>${a}<input type="text" inputmode="numeric" maxlength="5" aria-label="${a}" value="${clock(start)}"></label><label>${b}<input type="text" inputmode="numeric" maxlength="5" aria-label="${b}" value="${clock(end)}"></label></div>`;
  const days = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
  root.innerHTML =
    (roster
      ? `<div class="lineGrid lineHead teamLine"><span>Nome</span><span>Especialidade</span></div><div class="lineItems"></div>`
      : `<div class="weekPick">${days.map((d, i) => `<button type="button" aria-pressed="${!!hours?.days.includes(i + 1)}">${d}</button>`).join("")}</div>
 ${pair("Abertura", "Fechamento", hours?.start ?? 540, hours?.end ?? 1080)}
 <div class="pauseLine" ${hours?.pause.length ? "" : "hidden"}>${pair("Início da pausa", "Fim da pausa", hours?.pause[0] ?? 720, hours?.pause[1] ?? 780)}</div>`) +
    `<div class="lineActions"><button type="button" class="addLine"></button><button type="button" class="keepLines">Continuar ${icon("next")}</button></div><div class="lineError" role="alert"></div>`;
  const add = part(".addLine");
  const all = (q) => Array.from(root.querySelectorAll(q));
  const selected = () =>
    all(".weekPick button").flatMap((b, i) => (b.ariaPressed === "true" ? [i + 1] : []));
  const enabled = () => {
    part(".keepLines").disabled = roster
      ? !all("[data-name]").some((el) => el.value.trim())
      : !selected().length;
  };
  function member(p = {}) {
    const row = document.createElement("div");
    row.className = "lineGrid teamLine";
    row.dataset.original = p.name || "";
    row.innerHTML = `<input aria-label="Nome" data-name maxlength="90" placeholder="Ex.: Ana" value="${esc(p.name)}"><input aria-label="Especialidade" data-job maxlength="70" placeholder="Ex.: Cabelo" value="${esc(p.job)}"><button type="button" aria-label="Remover pessoa">${icon("x")}</button>`;
    row.querySelector("button").onclick = () => {
      if (row.dataset.original) mark();
      row.remove();
      if (!part(".teamLine input")) member();
      enabled();
    };
    part(".lineItems").append(row);
    return row;
  }
  if (roster) {
    (team.length ? team : [{}]).forEach(member);
    add.innerHTML = icon("plus") + " Pessoa";
    add.onclick = () => {
      if (all("[data-name]").length >= 15) {
        part(".lineError").textContent = "Até 15 pessoas nesta etapa.";
        return;
      }
      member().querySelector("input").focus();
    };
    root.onkeydown = (e) => {
      if (e.key !== "Enter" || e.target.tagName !== "INPUT" || e.isComposing) return;
      e.preventDefault();
      const inputs = all("input"),
        next = inputs[inputs.indexOf(e.target) + 1];
      if (next) next.focus();
      else e.target.blur();
    };
  } else {
    for (const input of all(".timePair input")) {
      input.onfocus = () => input.select();
      input.onblur = () => {
        const n = parseClock(input.value);
        if (Number.isFinite(n)) input.value = clock(n);
      };
    }
    const pause = part(".pauseLine");
    const toggle = () => {
      add.innerHTML = pause.hidden ? icon("plus") + " Intervalo" : icon("x") + " Retirar intervalo";
    };
    toggle();
    add.onclick = () => {
      mark();
      pause.hidden = !pause.hidden;
      toggle();
      if (!pause.hidden) pause.querySelector("input").focus();
    };
    for (const b of all(".weekPick button"))
      b.onclick = () => {
        mark();
        b.ariaPressed = b.ariaPressed === "true" ? "false" : "true";
        enabled();
      };
  }
  root.oninput = () => {
    mark();
    enabled();
  };
  part(".keepLines").onclick = submit;
  enabled();
  const error = (t) => {
    part(".lineError").textContent = t;
  };
  return {
    changed: () => dirty,
    async save() {
      const body = { revision: draft.revision };
      if (roster) {
        body.team = all("[data-original]")
          .map((row) => ({
            original: row.dataset.original || null,
            name: row.querySelector("[data-name]").value.trim(),
            job: row.querySelector("[data-job]").value.trim(),
          }))
          .filter((p) => p.original || p.name || p.job);
        if (!body.team.length || body.team.some((p) => p.name.length < 2 || !p.job))
          return error("Preencha nome e especialidade de cada pessoa.");
      } else {
        const [start, end, a, b] = all("input").map((el) => parseClock(el.value));
        const pause = part(".pauseLine").hidden ? [] : [a, b];
        if (!selected().length || !(start < end))
          return error("Escolha os dias e confira a abertura e o fechamento.");
        if (pause.length && !(start < a && a < b && b < end))
          return error("O intervalo precisa ficar dentro do expediente.");
        body.hours = { days: selected(), start, end, pause };
      }
      try {
        return await request("guide/setup", body);
      } catch (e) {
        error(explain(e));
      }
    },
  };
}
