import { filters, matches } from "./agenda-display.js";
import { request, explain, safe } from "./ui.js";
import { contactPhone } from "./agenda-review.js";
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
  const client = typeof draft.customer === "string"
    ? data.customers.find((c) => c.id === draft.customer) : draft.customer;
  const original = draft.id && data.visits.find((v) => v.id === draft.id);
  function beginning(day, filter) {
    const members = team.filter((p) => matches(p, filter));
    const first = Math.min(...(members.length ? members : team).map((p) => p.start));
    return Math.min(1439, Math.max(first, day === data.today ? data.now + 1 : 0));
  }
  show(
    "Buscar vaga",
    `<form class="ag-flow" id="ag-openings">
    ${client?.name ? `<div class="ag-summary"><strong>${safe(client.name)}</strong><small>${safe(contactPhone(client.phone))}</small></div>` : ""}
    ${
      single
        ? `<label>Serviço<select name="service"><option value="">Qualquer serviço</option>${options(services, item.service)}</select></label>
    <label>Profissional<select name="staff">${filters(team, item.staff)}</select></label>`
        : `<p>Manter os serviços, as profissionais e o intervalo entre os horários.</p>`
    }
    <div class="ag-pair">
      <label>Data<input type="date" min="${data.today}" max="9998-12-15" name="day" required value="${draft.day}"></label>
      <label>A partir de<input type="time" name="start" required value="${time(direct ? beginning(draft.day, item.staff) : start)}"></label>
    </div>
    <div role="status" id="ag-choices"></div>
    ${single ? '<button type="button" class="ag-link" id="ag-wider" hidden>Ver outras profissionais</button>' : ""}
    <button type="button" class="ag-link" id="ag-next-opening">Buscar no próximo dia</button>
  </form>`,
    `<button id="ag-back">${back ? "Voltar" : "Fechar"}</button>
    <button class="primary" form="ag-openings">Atualizar vagas</button>`,
  );
  const form = root.querySelector("#ag-openings");
  const f = form.elements;
  const results = form.querySelector("#ag-choices");
  const next = form.querySelector("#ag-next-opening");
  root.querySelector("#ag-back").onclick = back || ctx.close;
  const submit = root.querySelector('[form="ag-openings"]');
  const wider = form.querySelector("#ag-wider");
  let sequence = 0;
  let automatic = direct;
  function pending(busy) {
    submit.disabled = busy;
    submit.textContent = busy ? "Buscando…" : "Atualizar vagas";
    results.setAttribute("aria-busy", String(busy));
  }
  function clear() {
    sequence++;
    results.replaceChildren();
    pending(false);
    if (wider) wider.hidden = !f.staff.value || team.length < 2;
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
  async function search() {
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
    const scope = f.staff?.selectedOptions[0]?.textContent;
    if (single && selected && query.service &&
        !team.some((p) => query.staff.includes(p.id) &&
          p.skills.some((s) => s.service === query.service))) {
      next.hidden = true;
      submit.disabled = true;
      results.textContent = `${scope} não atende esse serviço.${wider.hidden ? " Escolha outro serviço." : " Consulte a equipe."}`;
      return;
    }
    pending(true);
    results.textContent = "Consultando a agenda…";
    try {
      const { alternatives } = await request("agenda", query);
      if (!form.isConnected || !root.open || id !== sequence) return;
      if (!alternatives.length) {
        results.textContent = single
          ? `${scope} · Sem vagas a partir das ${time(from)}. Tente outro horário ou data.`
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
      results.innerHTML = `<h3>${single ? `${safe(scope)} · Primeira vaga por profissional` : "Próximas vagas"}</h3>`;
      let current;
      for (const slot of alternatives) {
        if (original && slot.day === original.day && slot.start === original.start) {
          current = slot;
          continue;
        }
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
      if (current) {
        const keep = document.createElement("button");
        keep.type = "button";
        keep.className = "ag-link";
        keep.textContent = `Manter horário atual · ${format(current.day)} às ${time(current.start)}`;
        keep.onclick = () => choose(current);
        results.append(keep);
      }
      if (single) exception(query);
    } catch (e) {
      if (id === sequence) {
        results.textContent = e.conflict?.message || e.detail || explain(e);
        pending(false);
        submit.textContent = "Tentar novamente";
      }
    } finally {
      if (id === sequence && submit.disabled) pending(false);
    }
  }
  form.oninput = (e) => {
    if (e.target === f.start) automatic = false;
    clear();
  };
  form.onchange = () => {
    next.textContent = "Buscar no próximo dia";
    if (automatic) f.start.value = time(beginning(f.day.value, f.staff?.value));
    if (form.checkValidity()) search();
  };
  form.onsubmit = (e) => {
    e.preventDefault();
    search();
  };
  if (wider) wider.onclick = () => {
    f.staff.value = "";
    if (automatic) f.start.value = time(beginning(f.day.value));
    search();
  };
  next.onclick = () => {
    f.day.value =
      f.day.value < data.today ? data.today : offset(f.day.value, 1);
    automatic = true;
    f.start.value = time(beginning(f.day.value, f.staff?.value));
    next.textContent = "Buscar no próximo dia";
    search();
  };
  search();
}
