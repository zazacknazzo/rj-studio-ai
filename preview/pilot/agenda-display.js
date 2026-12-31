import { icon, safe } from "./ui.js";

const key = "livia.agenda.display";
const specialty = (p) => "@" + p.title.trim().toLocaleLowerCase("pt-BR");
export function matches(p, filter) {
  return !filter || p.id === filter || specialty(p) === filter;
}

export function filters(staff, filter) {
  const titles = new Map(
    staff
      .filter((p) => p.title.trim())
      .map((p) => [specialty(p), p.title.trim()]),
  );
  const option = ([id, name]) =>
    `<option value="${safe(id)}" ${id === filter ? "selected" : ""}>${safe(name)}</option>`;
  return `<option value="">Toda a equipe</option><optgroup label="Profissionais">${staff.map((p) => option([p.id, p.name])).join("")}</optgroup>
    ${titles.size ? `<optgroup label="Especialidades">${[...titles].map(option).join("")}</optgroup>` : ""}`;
}

export function preferences() {
  // Only the column count and time are local to the device. Never persist identities.
  try {
    const { start, columns } = JSON.parse(localStorage.getItem(key) || "{}");
    return {
      start:
        Number.isInteger(start) && start >= 0 && start < 1440 ? start : null,
      columns:
        Number.isInteger(columns) && columns > 0 && columns <= 12
          ? columns
          : null,
    };
  } catch {
    return { start: null, columns: null };
  }
}

const modes = [
  ["day", "agenda", "Grade por profissional", "Horários livres e detalhes das visitas"],
  ["compact", "tune", "Dia compacto", "Todo o expediente em uma tela"],
  ["week", "agenda", "Semana", "Visitas agrupadas por dia"],
  ["list", "pendencias", "Lista", "Visitas em ordem de horário"],
];

export function display(ctx, view, filter, apply, mode, selectMode) {
  const { root, show, data, minutes, time } = ctx;
  show(
    "Exibição da agenda",
    `<div class="ag-modes">${modes.map(([key, glyph, label, hint]) =>
      `<button class="ag-row" data-mode="${key}" aria-pressed="${mode === key}">
         ${icon(glyph)}<span>${label}<small>${hint}</small></span>${mode === key ? icon("check") : ""}
       </button>`,
    ).join("")}</div>
    <form id="ag-display" class="ag-flow">
    <label>Equipe ou especialidade<select name="scope">${filters(data.staff, filter)}</select></label>
    <label>Hora inicial<input type="time" name="start" value="${view.start === null ? "" : time(view.start)}"></label>
    <small>Em branco, a agenda de hoje abre perto da hora atual. Role para ver horários anteriores.</small>
    <label>Colunas na tela grande<select name="columns"><option value="">Automático</option>
      ${Array.from({ length: 12 }, (_, i) => `<option ${i + 1 === view.columns ? "selected" : ""}>${i + 1}</option>`).join("")}</select></label>
    <small>O horário e o limite de colunas ficam neste navegador. Deslize para o lado para ver o restante da equipe.</small>
    <button type="button" class="ag-link" id="ag-default-display">Restaurar padrão</button>
    </form>`,
    '<button id="ag-back">Cancelar</button><button class="primary" form="ag-display">Aplicar</button>',
  );
  root.querySelectorAll("[data-mode]").forEach((b) => {
    b.onclick = () => {
      ctx.close();
      selectMode(b.dataset.mode);
    };
  });
  const form = root.querySelector("#ag-display");
  const f = form.elements;
  root.querySelector("#ag-default-display").onclick = () => {
    f.start.value = f.columns.value = f.scope.value = "";
  };
  root.querySelector("#ag-back").onclick = ctx.close;
  form.onsubmit = (e) => {
    e.preventDefault();
    const prefs = {
      start: f.start.value ? minutes(f.start.value) : null,
      columns: Number(f.columns.value) || null,
    };
    let saved = true;
    try {
      localStorage.setItem(key, JSON.stringify(prefs));
      window.dispatchEvent(
        new CustomEvent("livia-agenda-display", { detail: prefs }),
      );
    } catch {
      saved = false;
    }
    apply(prefs, f.scope.value, saved);
  };
}
