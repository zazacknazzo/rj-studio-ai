import { request, explain } from "./ui.js";

const groups = [
  [
    "Cabelo",
    /cabel|colorist|barbe|mecha/,
    "Corte,Escova,Progressiva,Hidratação,Luzes,Coloração,Reconstrução,Tonalização,Penteado,Corte masculino,Babyliss,Selagem",
  ],
  [
    "Unhas",
    /unha|manicur|pedicur|nail/,
    "Manicure,Pedicure,Mão e pé,Spa dos pés,Esmaltação em gel,Alongamento em gel,Manutenção de gel,Banho de gel",
  ],
  [
    "Olhar",
    /cilio|sobrancelha|lash/,
    "Design de sobrancelhas,Henna,Extensão de cílios,Lash lifting,Brow lamination",
  ],
  [
    "Beleza",
    /estetic|maquia|depila/,
    "Maquiagem,Limpeza de pele,Depilação facial,Depilação de axilas,Massagem relaxante",
  ],
];
const key = (x) =>
  x
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ");
const money = (s) => {
  const t = s
    .trim()
    .replace(/^R\$\s*/i, "")
    .replace(/\.(?=\d{3}(?:,|$))/, "");
  if (!t) return null;
  if (!/^\d{1,6}([,.]\d{1,2})?$/.test(t)) return -1;
  return Math.round(Number(t.replace(",", ".")) * 100) || -1;
};
const minutes = (s) => {
  if (!s.trim()) return null;
  const m = s.trim().match(/^(\d{1,4})(?:\s*(h|:)\s*(\d{0,2}))?\s*(?:min(?:utos?)?)?$/i);
  if (!m || Number(m[3]) >= 60) return -1;
  return (m[2] ? +m[1] * 60 + Number(m[3] || 0) : +m[1]) || -1;
};
const catalog = groups.flatMap(([group, match, names]) =>
  names.split(",").map((name) => ({ group, match, name })),
);
const matches = (team, s) => team.filter((p) => s.match.test(key(p.job))).map((p) => p.name);
export function serviceLines(root, draft, esc, icon, submit) {
  const { services, team, hours } = draft.facts;
  const limit = hours.pause.length
    ? Math.max(hours.pause[0] - hours.start, hours.end - hours.pause[1])
    : hours.end - hours.start;
  const names = team.map((p) => p.name);
  const suggested = [
    "Corte",
    "Progressiva",
    "Manicure",
    "Pedicure",
    "Escova",
    "Design de sobrancelhas",
    "Maquiagem",
  ]
    .map((name) => catalog.find((o) => o.name === name))
    .sort((a, b) => Number(!!matches(team, b).length) - Number(!!matches(team, a).length));
  const infer = (name) => {
    if (team.length === 1) return names.slice();
    const item = catalog.find((o) => key(o.name) === key(name));
    const people = item ? matches(team, item) : [];
    return people.length === 1 ? people : [];
  };
  let changed = false;
  const rows = services.length
    ? services.map((o) => ({
        name: o.name,
        price: o.cents ? (o.cents / 100).toFixed(2).replace(".", ",") : "",
        time: String(o.minutes || ""),
        people: o.people.filter((n) => names.includes(n)),
        used: true,
      }))
    : suggested
        .slice(0, 3)
        .map(({ name }) => ({ name, price: "", time: "", people: infer(name), used: false }));
  root.innerHTML = `<div class="lineGrid lineHead"><span>Serviço</span><span>Preço (R$)</span><span>Tempo (min)</span></div>
 <div class="lineItems"></div><div class="lineActions"><button type="button" class="addLine">${icon("plus")} Serviço</button><button class="keepLines" type="button">Continuar ${icon("next")}</button></div><div class="lineError" role="alert"></div>`;
  const part = (q) => root.querySelector(q),
    items = part(".lineItems"),
    error = (t) => {
      part(".lineError").textContent = t;
    };
  const update = () => {
    part(".keepLines").disabled = !rows.some((o) => o.used) && !services.length;
  };
  function render() {
    items.innerHTML = rows
      .map(
        (o, i) => `<div class="lineGrid" data-i="${i}">
    <div class="lineName"><input aria-label="Serviço ${i + 1}" data-k="name" placeholder="Serviço" maxlength="90" value="${esc(o.name)}">
    ${team.length > 1 && (!o.people.length || o.manual) ? `<select aria-label="Quem atende ${i + 1}"><option value="">Quem atende?</option>${names.map((n, j) => `<option value="${j}" ${o.people.includes(n) ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>` : ""}</div>
    <input aria-label="Preço ${i + 1}" data-k="price" inputmode="decimal" placeholder="—" value="${esc(o.price)}">
    <input aria-label="Minutos ${i + 1}" data-k="time" inputmode="numeric" placeholder="—" value="${esc(o.time)}">
    <button type="button" aria-label="Remover ${esc(o.name)}">${icon("x")}</button>
   </div>`,
      )
      .join("");
    update();
  }
  function focus(i, k = "name") {
    const el = part(`[data-i="${i}"] [data-k="${k}"]`);
    el?.focus();
    el?.select();
  }
  part(".addLine").onclick = () => {
    if (rows.length >= 300) return error("A tabela comporta até 300 serviços.");
    rows.push({ name: "", price: "", time: "", people: infer(""), used: false });
    render();
    focus(rows.length - 1);
  };
  part(".keepLines").onclick = submit;
  items.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    const [removed] = rows.splice(+b.closest("[data-i]").dataset.i, 1);
    if (removed.used) changed = true;
    render();
  };
  items.oninput = (e) => {
    const el = e.target,
      row = el.closest("[data-i]"),
      o = rows[row.dataset.i];
    error("");
    if (el.matches("select")) {
      o.people = el.value === "" ? [] : [names[+el.value]];
      o.manual = true;
    } else {
      o[el.dataset.k] = el.value;
      if (el.dataset.k === "name" && !o.manual) o.people = infer(o.name);
    }
    changed = true;
    o.used = true;
    update();
  };
  items.onkeydown = (e) => {
    if (e.key !== "Enter" || !e.target.dataset.k || e.isComposing) return;
    e.preventDefault();
    const i = +e.target.closest("[data-i]").dataset.i;
    if (e.target.dataset.k === "time") {
      if (i + 1 < rows.length) focus(i + 1, "price");
      else e.target.blur();
    } else focus(i, e.target.dataset.k === "price" ? "time" : "price");
  };
  items.onpaste = (e) => {
    const raw = e.clipboardData.getData("text/plain");
    if (!raw.includes("\t")) return;
    e.preventDefault();
    const lines = raw
      .split(/\r?\n/)
      .filter((x) => x.trim())
      .map((x) => x.split("\t").map((c) => c.trim()));
    if (/^(nome|serviço|servico|nome do serviço)$/i.test(lines[0]?.[0])) lines.shift();
    const previous = rows.filter((o) => o.used && o.name.trim());
    if (!lines.length || previous.length + lines.length > 300)
      return error("Use até 300 serviços ao todo.");
    for (const [i, fields] of lines.entries()) {
      const [name, price = "", time = "", staff = ""] = fields;
      const people = staff
        ? staff.split(/[,/]/).map((n) => names.find((x) => key(x) === key(n)))
        : infer(name);
      if (
        !name ||
        fields.length > 4 ||
        people.includes(undefined) ||
        new Set(people).size !== people.length
      )
        return error(
          `Confira a linha ${i + 1}. Cole serviço, preço, minutos e, se quiser, profissional.`,
        );
      previous.push({ name, price, time, people, used: true });
    }
    rows.splice(0, rows.length, ...previous);
    changed = true;
    render();
    error("");
  };
  render();
  return {
    changed: () => changed,
    async save() {
      const out = [],
        seen = new Set();
      for (const [i, o] of rows.entries()) {
        if (!o.used) continue;
        const name = o.name.trim(),
          cents = money(o.price),
          duration = minutes(o.time);
        const bad =
          name.length < 2 || name.length > 90 || seen.has(key(name))
            ? "name"
            : cents < 0
              ? "price"
              : duration < 0 || duration > limit
                ? "time"
                : null;
        if (bad) {
          setTimeout(() => focus(i, bad), 0);
          return error(
            bad === "name"
              ? "Confira se cada serviço tem um nome diferente."
              : bad === "price"
                ? "Use um preço como 59,90."
                : `Use de 1 a ${limit} minutos para caber no expediente.`,
          );
        }
        seen.add(key(name));
        out.push({ name, cents, minutes: duration, people: o.people });
      }
      try {
        return await request("guide/services", { revision: draft.revision, services: out });
      } catch (e) {
        error(explain(e));
      }
    },
  };
}
