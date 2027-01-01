import { safe } from "./ui.js";
import { time, format, status } from "./agenda-grid.js";
import { phone } from "./visit-summary.js";

const digits = (value) =>
  String(value ?? "").replace(/\D/g, "").replace(/^55(?=\d{10,11}$)/, "");

export const contactPhone = (value) => {
  if (/^\s*\+(?!55)/.test(value)) return phone(value);
  const n = digits(value);
  return n.length === 10 || n.length === 11
    ? phone("+55" + n)
    : phone(value);
};

// A shared family number is possible. Only compare against records in this user's view.
// An explicit choice never silently moves a visit or merges records.
export function phoneCheck(form, customers, current, choose) {
  const input = form.elements.phone;
  const box = document.createElement("div");
  box.className = "ag-shared";
  box.setAttribute("role", "status");
  input.closest("label").after(box);
  let accepted;
  function check() {
    const n = digits(input.value);
    if (n.length < 8 || n === digits(current?.phone) || n === accepted) {
      box.hidden = true;
      return true;
    }
    const matches = customers.filter((c) => c.id !== current?.id && n === digits(c.phone));
    if (!matches.length) {
      box.hidden = true;
      return true;
    }
    box.hidden = false;
    box.innerHTML = `<strong>Telefone já cadastrado</strong>
      <p>Confira se é a mesma pessoa antes de salvar.</p>
      ${matches.map((c) => choose
         ? `<button type="button" class="ag-link">Usar ficha de ${safe(c.name)}</button>`
         : `<p>${safe(c.name)}</p>`).join("")}
      <button type="button" class="ag-share-number">${current ? "Usar também nesta ficha" : "Cadastrar outra pessoa com este telefone"}</button>`;
    box.querySelectorAll(".ag-link").forEach((b, i) => {
      b.onclick = () => choose(matches[i].id);
    });
    box.querySelector(".ag-share-number").onclick = () => {
      accepted = n;
      box.hidden = true;
      form.elements.preferences?.focus();
    };
    return false;
  }
  input.addEventListener("input", () => {
    accepted = null;
    check();
  });
  check();
  return () => {
    if (check()) return true;
    box.querySelector("button").focus();
    return false;
  };
}

// Mirror only the overlap rules for services within one visit. The server remains
// authoritative for shifts, availability and access, including changes during editing.
export function collision(items, pairs) {
  return items.findIndex((b, j) => b.minutes && items.slice(0, j).some((a) =>
    a.minutes && b.start < a.end && a.start < b.end &&
    (b.staff === a.staff || !pairs.some(([x, y]) =>
      (x === a.service && y === b.service) || (x === b.service && y === a.service)
    ))
  ));
}

export function changes(original, draft, items, person, client) {
  const lines = [];
  const stamp = (d) => format(d, {day:"numeric", month:"short", year:"numeric"});
  const who = (id) => {
    const c = typeof id === "string" ? client(id) : id;
    return c ? `${c.name} · ${contactPhone(c.phone)}` : "A própria cliente";
  };
  const describe = (i) => i
    ? `${i.name} · ${person(i.staff)?.name} · ${time(i.start)}–${time(i.end)} · ${i.price}`
    : "Sem serviço";
  const delta = (label, before, after) => lines.push(
    `<div class="ag-change"><b>${safe(label)}</b><span>${safe(before)} → <strong>${safe(after)}</strong></span></div>`,
  );
  if (draft.customer !== original.customer)
    delta("Cliente", who(original.customer), who(draft.customer));
  if (draft.day !== original.day) delta("Data", stamp(original.day), stamp(draft.day));
  if (draft.status !== original.status)
    delta("Situação", status[original.status], status[draft.status]);
  if ((draft.sender || null) !== (original.sender || null))
    delta("Solicitante", who(original.sender), who(draft.sender));
  if (!!draft.fit !== !!original.fit)
    delta("Encaixe", original.fit ? "Sim" : "Não", draft.fit ? "Sim" : "Não");
  if ((draft.note || "").trim() !== (original.note || "").trim())
    delta("Observação interna", original.note || "Sem nota", draft.note || "Sem nota");

  const sorted = [...items].sort((a, b) => a.start - b.start);
  const range = (s) => `${time(s.start)}–${time(s.end)}`;
  const wait = (s) => s.waitEnd ? `${time(s.start + s.waitStart)}–${time(s.start + s.waitEnd)}` : "Sem pausa";
  const n = lines.length;
  for (let i = 0; i < Math.max(sorted.length, original.items.length); i++) {
    const a = original.items[i], b = sorted[i];
    if (!a || !b || a.service !== b.service || a.name !== b.name) {
      delta(`Serviço ${i + 1}`, describe(a), describe(b));
      continue;
    }
    if (a.staff !== b.staff)
      delta(`Profissional · ${b.name}`, person(a.staff)?.name, person(b.staff)?.name);
    if (a.start !== b.start || a.end !== b.end)
      delta(`${b.name} · ${person(b.staff)?.name}`, range(a), range(b));
    if (a.price !== b.price || (a.cents ?? null) !== (b.cents ?? null))
      delta(`Preço · ${b.name}`, a.price, b.price);
    if ((a.waitStart || 0) !== (b.waitStart || 0) || (a.waitEnd || 0) !== (b.waitEnd || 0))
      delta(`Tempo de ação · ${b.name}`, wait(a), wait(b));
  }
  if (!lines.length) return "";
  if (lines.length === n) lines.push("<small>Serviços e horários mantidos.</small>");
  return lines.join("");
}
