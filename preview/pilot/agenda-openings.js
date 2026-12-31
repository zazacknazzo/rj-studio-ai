import { filters, matches } from "./agenda-display.js";
import { request, explain, safe } from "./ui.js";
import { entries, offset, time, minutes, format } from "./agenda-grid.js";

// Never commit a slot here. Reception reviews it in the same editor as a grid click.
export function openings(ctx, draft, choose, back, direct = false) {
  const { root, show, data } = ctx;
  const team = data.staff.filter((p) => p.write);
  const [item] = draft.items;
  const single = draft.items.length === 1 && !draft.id;
  const skillIds = new Set(team.flatMap((p) => p.skills.map((s) => s.service)));
  const services = data.services.filter((s) => skillIds.has(s.id));
  const options = (list, value) =>
    list
      .map(
        (p) =>
          `<option value="${safe(p.id)}" ${p.id === value ? "selected" : ""}>${safe(p.name)}</option>`,
      )
      .join("");
  const start = Math.min(...draft.items.map((i) => i.start));
  show(
    "Buscar vaga",
    `<form class="ag-flow" id="ag-openings">
    ${
      single
        ? `<label>Serviço<select name="service"><option value="">Qualquer serviço</option>${options(services, item.service)}</select></label>
    <label>Profissional<select name="staff">${filters(team, direct ? item.staff : "")}</select></label>`
        : `<p>Manter os serviços, as profissionais e o intervalo entre os horários.</p>`
    }
    <div class="ag-pair">
      <label>Data<input type="date" min="${data.today}" max="9998-12-15" name="day" required value="${draft.day}"></label>
      <label>A partir de<input type="time" name="start" required value="${time(start)}"></label>
    </div>
    <div role="status" id="ag-choices"></div>
    <button type="button" class="ag-link" id="ag-next-opening">Buscar no próximo dia</button>
  </form>`,
    `<button id="ag-back">${back ? "Voltar" : "Fechar"}</button>
    <button class="primary" form="ag-openings">Buscar vagas</button>`,
  );
  const form = root.querySelector("#ag-openings");
  const f = form.elements;
  const results = form.querySelector("#ag-choices");
  const next = form.querySelector("#ag-next-opening");
  root.querySelector("#ag-back").onclick = back || ctx.close;
  let sequence = 0;
  function clear() {
    sequence++;
    results.replaceChildren();
    next.hidden = !f.day.value || f.day.value >= f.day.max;
  }
  function exception({ day, service, start, staff }) {
    if (day === data.today && start <= data.now) return;
    const person = team.find(
      (p) => p.id === f.staff.value && p.fit && staff.includes(p.id),
    );
    const skill = person?.skills.find((s) => s.service === service);
    if (!skill || start < person.start || start + skill.minutes > person.end)
      return;
    const overlaps = entries(data, day, person).filter(
      (e) => e.start < start + skill.minutes && e.end > start,
    );
    if (!overlaps.length || overlaps.some((e) => !e.v)) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ag-link";
    button.textContent = `Revisar encaixe excepcional às ${time(start)}`;
    button.onclick = () =>
      choose({ day, start, staff: person.id, service, fit: true });
    results.append(button);
  }
  async function search(auto = false) {
    clear();
    if (f.day.value < data.today) {
      results.textContent =
        "Esta data já passou. Escolha hoje ou um dia futuro.";
      next.textContent = "Buscar a partir de hoje";
      return;
    }
    if (!form.reportValidity()) return;
    const id = sequence;
    const from = minutes(f.start.value);
    const selected = f.staff?.value;
    const query = {
      key: crypto.randomUUID(),
      day: f.day.value,
      customer: typeof draft.customer === "string" ? draft.customer : undefined,
    };
    if (single) {
      Object.assign(query, {
        op: "next",
        staff: team.filter((p) => matches(p, selected)).map((p) => p.id),
        service: f.service.value || undefined,
        start: from,
      });
    } else {
      Object.assign(query, {
        op: "slots",
        id: draft.id,
        version: draft.version,
        items: draft.items.map((i) => ({
          ...i,
          start: i.start + from - start,
        })),
      });
    }
    results.textContent = "Consultando a agenda…";
    try {
      const { alternatives } = await request("agenda", query);
      if (!form.isConnected || !root.open || id !== sequence) return;
      if (!alternatives.length) {
        results.textContent = single
          ? "Sem vagas para esta seleção no restante do dia. Tente outra profissional, serviço ou data."
          : "Sem vagas para toda a visita nos próximos 15 dias. Experimente outra data ou ajuste os serviços.";
        if (single) {
          const eligible = team.some(
            (p) => p.fit && query.staff.includes(p.id),
          );
          if (
            eligible &&
            (!query.service || !team.some((p) => p.id === selected && p.fit))
          ) {
            results.insertAdjacentHTML(
              "beforeend",
              "<small>Para avaliar um encaixe, indique o serviço, a profissional e o horário exatos.</small>",
            );
          } else exception(query);
        }
        return;
      }
      if (auto) return choose(alternatives[0]);
      results.innerHTML = `<h3>${single ? "Primeira vaga por profissional" : "Próximas vagas"}</h3>`;
      for (const slot of alternatives) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "ag-row";
        const person = team.find((p) => p.id === slot.staff);
        const service = services.find((s) => s.id === slot.service);
        button.innerHTML = `<span>${format(slot.day)} · ${time(slot.start)}${
          single
            ? ` às ${time(slot.end)}<small>${safe(person.name)} · ${safe(service.name)}</small>`
            : ""
        }</span>`;
        button.onclick = () => choose(slot);
        results.append(button);
      }
      if (single) exception(query);
    } catch (e) {
      if (id === sequence)
        results.textContent = e.conflict?.message || e.detail || explain(e);
    }
  }
  form.oninput = clear;
  form.onchange = () => {
    next.textContent = "Buscar no próximo dia";
    if (form.checkValidity()) search();
  };
  form.onsubmit = (e) => {
    e.preventDefault();
    search();
  };
  next.onclick = () => {
    f.day.value =
      f.day.value < data.today ? data.today : offset(f.day.value, 1);
    f.start.value = "00:00";
    next.textContent = "Buscar no próximo dia";
    search();
  };
  search(direct);
}
