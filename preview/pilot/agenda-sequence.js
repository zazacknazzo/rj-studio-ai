import { safe } from "./ui.js";
import { minutes, time } from "./agenda-grid.js";
import { duration } from "./visit-summary.js";

const skill = (p, id) => p.skills.find((s) => s.service === id);
const normalize = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

// Never flatten separate professionals, duplicated services or intentional gaps.
export function canSequence(items, team, services) {
  const who = team.find((p) => p.id === items[0].staff);
  if (!who) return false;
  if (items.length === 1 && !items[0].service) return true;
  let next = items[0].start;
  const ids = new Set();
  for (const i of items) {
    const s = skill(who, i.service);
    if (!s || i.staff !== who.id || i.start !== next || ids.has(i.service) ||
        !services.some((v) => v.id === i.service)) return false;
    ids.add(i.service);
    next += s.minutes;
  }
  return true;
}

// Only the ordered stages go to the server. Prices and duration remain server-owned.
export function sequence(root, draft, team, services, onUpdate) {
  let who = team.find((p) => p.id === draft.items[0].staff);
  let start = draft.items[0].start;
  const ids = draft.items.map((i) => i.service).filter(Boolean);
  const find = (id) => services.find((s) => s.id === id);
  root.innerHTML = `
    <section class="ag-sequence">
      <label>Profissional<select name="pro0">${team.map(p =>
        `<option value="${safe(p.id)}" ${p === who ? "selected" : ""}>${safe(p.name)}</option>`
      ).join("")}</select></label>
      <div class="ag-clock-pair">
        <label>Início<input type="time" required name="start0" value="${time(start)}"></label>
        <label>Término<input type="time" name="finish" aria-describedby="ag-clock-hint"></label>
      </div>
      <div class="ag-shift">
        <button type="button" data-shift="-5" aria-label="Adiantar a visita em 5 minutos">−5 min</button>
        <small id="ag-clock-hint">Mudar o fim desloca o início.</small>
        <button type="button" data-shift="5" aria-label="Atrasar a visita em 5 minutos">+5 min</button>
      </div>
    </section>
    <section class="ag-picker" aria-label="Seleção de serviços">
      <div class="ag-pick-head"><b>Serviços</b><span role="status"></span></div>
      <div id="ag-order"></div>
      <input type="search" aria-label="Buscar serviços" placeholder="Buscar serviços" autocomplete="off">
      <div id="ag-options" role="group" aria-label="Serviços disponíveis"></div>
      <small id="ag-empty" hidden>Nenhum serviço encontrado.</small>
    </section>`;
  const $ = (s) => root.querySelector(s);
  const pro = $("select"), from = $('[name="start0"]'), to = $('[name="finish"]');
  const order = $("#ag-order"), list = $("#ag-options"), search = $('input[type="search"]');
  let length;
  function filter() {
    const query = normalize(search.value);
    let count = 0;
    for (const label of list.children) {
      label.hidden = !normalize(label.querySelector("b").textContent).includes(query);
      if (!label.hidden) count++;
    }
    $("#ag-empty").hidden = count > 0;
  }
  function options() {
    list.innerHTML = services.filter((s) => skill(who, s.id)).map((s) =>
      `<label><input name="selection" type="checkbox" value="${safe(s.id)}">
        <span><b>${safe(s.name)}</b><small>${duration(skill(who, s.id).minutes)}</small></span>
        <span>${safe(s.price)}</span></label>`).join("");
    filter();
  }
  function refresh() {
    let next = start;
    draft.items = ids.map((service) => {
      const item = { staff: who.id, service, start: next };
      next += skill(who, service).minutes;
      return item;
    });
    length = next - start;
    if (!ids.length) draft.items.push({ staff: who.id, start, service: "" });
    to.setCustomValidity("");
    from.value = time(start);
    to.disabled = !length || next > 1440;
    to.required = !to.disabled;
    to.value = to.disabled ? "" : time(next);
    for (const button of root.querySelectorAll("[data-shift]")) {
      const delta = +button.dataset.shift;
      button.disabled = start + delta < 0 || start + delta >= 1440 || (delta > 0 && next + delta > 1440);
    }
    for (const opt of pro.options) {
      const p = team.find((x) => x.id === opt.value);
      opt.disabled = !ids.every((id) => skill(p, id));
    }
    for (const box of list.querySelectorAll("input")) {
      box.checked = ids.includes(box.value);
      box.disabled = !box.checked && ids.length >= 20;
    }
    $(".ag-pick-head span").textContent = length
      ? `${ids.length === 20 ? "Limite de 20" : ids.length + (ids.length === 1 ? " serviço" : " serviços")} · ${duration(length)}`
      : "Selecione na ordem do atendimento";
    order.innerHTML = ids.map((id, n) => {
      const name = safe(find(id).name);
      const i = draft.items[n];
      const s = skill(who, id);
      const until = i.start + s.minutes;
      const range = until > 1440 ? "Excede o dia" : time(i.start) + " – " + time(until);
      const wait = s.waitEnd ? ` · Ação livre ${time(i.start + s.waitStart)} – ${time(i.start + s.waitEnd)}` : "";
      return `<div><span><b>${name}</b><small>${range}${wait}</small></span>
        ${n ? `<button type="button" data-up="${n}" aria-label="Antecipar ${name} na sequência">↑</button>` : ""}
        <button type="button" data-remove="${n}" aria-label="Remover ${name}">×</button></div>`;
    }).join("");
    onUpdate();
  }
  function updateStart(value) {
    if (value < 0 || value >= 1440) {
      to.setCustomValidity("Escolha um término que mantenha toda a visita neste dia.");
      to.reportValidity();
      return;
    }
    start = value;
    refresh();
  }
  pro.onchange = () => {
    who = team.find((p) => p.id === pro.value);
    options();
    refresh();
  };
  from.oninput = () => { if (from.value) updateStart(minutes(from.value)); };
  to.oninput = () => { if (to.value) updateStart((minutes(to.value) || 1440) - length); };
  for (const button of root.querySelectorAll("[data-shift]"))
    button.onclick = () => updateStart(start + Number(button.dataset.shift));
  search.oninput = filter;
  search.onkeydown = (e) => { if (e.key === "Enter") e.preventDefault(); };
  list.onchange = ({ target }) => {
    if (target.checked) ids.push(target.value);
    else ids.splice(ids.indexOf(target.value), 1);
    refresh();
    // The ordered summary grows above the picker. Keep the current row in reach.
    target.closest("label").scrollIntoView({ block: "nearest" });
  };
  order.onclick = (e) => {
    const button = e.target.closest("button");
    if (!button) return;
    const { up, remove } = button.dataset;
    if (up != null) root.closest("form").dataset.agDirty = "true";
    if (up != null) ids.splice(+up - 1, 0, ...ids.splice(+up, 1));
    else ids.splice(+remove, 1);
    refresh();
    const index = up == null ? Math.min(+remove, ids.length - 1) : +up - 1;
    (order.children[index]?.querySelector("button") || search).focus({ preventScroll: true });
  };
  options();
  refresh();
}
