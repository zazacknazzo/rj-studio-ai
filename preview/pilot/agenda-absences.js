import { safe, icon } from "./ui.js";
import { time, format } from "./agenda-grid.js";

const kinds = ["Ausência", "Pausa", "Folga", "Férias", "Bloqueio", "Feriado"];
const normalize = (text) =>
  text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
const date = (day) =>
  format(day, { day: "numeric", month: "short", year: "numeric" });
const period = (b) =>
  b.start === 0 && b.end === 1440
    ? "Dia inteiro"
    : `${time(b.start)} às ${time(b.end)}`;
export function absences(ctx, edit, back, current = {}) {
  const { data, show, root } = ctx;
  const people = data.staff.filter((p) => p.block);
  const person = (id) => people.find((p) => p.id === id);
  const canEdit = (b) => (b.all ? data.manager : !!person(b.staff));
  const describe = (b) =>
    `${b.all ? "Toda a equipe" : person(b.staff).name} · ${period(b)}`;
  const summary = (b) =>
    [b.kind || "Bloqueio", b.reason]
      .filter((s, i, a) => s && a.indexOf(s) === i)
      .join(" · ");
  show(
    "Ausências e feriados",
    `<form class="at-flow" id="ag-absences">
    <label>Profissional<select name="staff"><option value="">Toda a equipe</option>
      ${people.map((p) => `<option value="${safe(p.id)}">${safe(p.name)}</option>`).join("")}</select></label>
    <div class="at-dates"><label>De<input type="date" name="day" value="${ctx.day}"></label>
      <label>Até<input type="date" name="until"></label></div>
    <label>Tipo<select name="kind"><option value="">Todos</option>
      ${kinds.map((k) => `<option>${k}</option>`).join("")}</select></label>
    <label>Motivo<input type="search" name="reason" placeholder="Buscar pelo motivo" autocomplete="off"></label>
    <section data-absences></section>
    <details><summary>Histórico de alterações</summary><div data-changes></div></details>
    </form>`,
    `<button id="ag-back">Voltar</button>${data.manager ? '<button id="ag-holiday">Feriado</button>' : ""}
      <button class="primary" id="ag-absence">Bloquear horário</button>`,
  );
  const form = root.querySelector("#ag-absences");
  const f = form.elements;
  for (const [k, v] of Object.entries(current)) f[k].value = v;
  const filters = () => Object.fromEntries(new FormData(form));
  const open = (b) => {
    const values = filters();
    edit(ctx, b, () => absences(ctx, edit, back, values));
  };
  root.querySelector("#ag-back").onclick = back;
  root.querySelector("#ag-absence").onclick = () =>
    open({
      day: f.day.value || ctx.day,
      staff: f.staff.value,
      kind: "Ausência",
    });
  if (data.manager)
    root.querySelector("#ag-holiday").onclick = () =>
      open({
        day: f.day.value || ctx.day,
        all: true,
        kind: "Feriado",
        start: 0,
        end: 1440,
      });
  const list = form.querySelector("[data-absences]");
  const history = form.querySelector("[data-changes]");
  function render() {
    const { staff, kind, day, until, reason } = filters();
    const matches = (b) =>
      canEdit(b) &&
      (!staff || b.all || staff === b.staff) &&
      (!kind || kind === (b.kind || "Bloqueio")) &&
      (!day || (b.until || b.day) >= day) &&
      (!until || b.day <= until) &&
      normalize(b.reason || "").includes(normalize(reason));
    const rows = [
      ...new Map(data.blocks.filter(matches).map((b) => [b.id, b])).values(),
    ].sort((a, b) => a.day.localeCompare(b.day) || a.start - b.start);
    list.innerHTML =
      until && until < day
        ? "<p>A data final precisa ser igual ou posterior à inicial.</p>"
        : rows
            .map(
              (
                b,
              ) => `<button type="button" class="ag-row"><span>${date(b.day)} · ${safe(summary(b))}
        <small>${safe(describe(b))}</small></span>${icon("right")}</button>`,
            )
            .join("") ||
          "<p>Nenhum bloqueio encontrado para esses filtros.</p>";
    list
      .querySelectorAll("button")
      .forEach((b, i) => (b.onclick = () => open(rows[i])));
    history.innerHTML =
      (data.blockHistory || [])
        .filter(matches)
        .map(
          (b) =>
            `<p class="ag-detail">${b.action === "unblock" ? "Liberado" : "Bloqueado"} · ${date(b.day)}${b.until && b.until !== b.day ? " a " + date(b.until) : ""}
      <small>${safe(summary(b))}</small><small>${safe(describe(b))}</small>
      <small>${safe(b.actor)} ${b.at ? new Date(b.at).toLocaleString("pt-BR") : ""}</small></p>`,
        )
        .join("") || "<p>Nenhuma alteração encontrada.</p>";
  }
  form.oninput = render;
  form.onsubmit = (e) => {
    e.preventDefault();
    render();
  };
  render();
}
