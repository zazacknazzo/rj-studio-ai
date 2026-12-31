import { icon, safe } from "./ui.js";
const pad = (n) => String(n).padStart(2, "0");
const time = (n) =>
  n === 1440 ? "00:00" : `${pad(Math.floor(n / 60))}:${pad(n % 60)}`;
const minutes = (value) => {
  let [h, m] = value.split(":").map(Number);
  return h * 60 + m;
};
const date = (day) => new Date(day + "T12:00Z");
const weekday = (day) => date(day).getUTCDay() || 7;
const offset = (day, n) =>
  new Date(+date(day) + n * 86400000).toISOString().slice(0, 10);
const format = (day, options = { day: "numeric", month: "short" }) =>
  date(day)
    .toLocaleDateString("pt-BR", { ...options, timeZone: "UTC" })
    .replaceAll(".", "");
const status = {
  booked: "Agendado",
  pending: "A confirmar",
  confirmed: "Confirmado",
  active: "Em atendimento",
  done: "Finalizado",
  missed: "Faltou",
  cancelled: "Cancelado",
};
const marks = {
  booked: "agenda",
  pending: "time",
  confirmed: "check",
  active: "running",
  done: "finished",
  missed: "close",
  cancelled: "close",
};
function avatar(p, index) {
  const words = p.name.trim().split(" ");
  return `<span class="ag-avatar tone${index % 5}">${safe(words[0][0] + (words.length > 1 ? words.at(-1)[0] : ""))}</span>`;
}
function entries(data, day, p) {
  const events = [];
  for (const v of data.visits) {
    if (v.day !== day || v.status === "cancelled") continue;
    let previous;
    v.items.forEach((i, n) => {
      if (i.staff !== p.id) return;
      const name =
        data.customers.find((c) => c.id === v.customer)?.name || "Cliente";
      // Merge adjacent occupied time only. A processing break must remain bookable.
      if (previous && previous.end === i.start && !i.waitEnd) {
        previous.end = i.end;
        previous.name += " + " + i.name;
        previous.indices.push(n);
        return;
      }
      const item = { ...i, v, n, person: name, indices: [n] };
      if (i.waitEnd > i.waitStart) {
        events.push(
          { ...item, end: i.start + i.waitStart },
          { ...item, start: i.start + i.waitEnd, resume: true },
        );
        previous = null;
      } else {
        events.push(item);
        previous = item;
      }
    });
  }
  const blocks = data.blocks.filter((b) => b.staff === p.id && b.day === day);
  events.push(
    ...blocks.map((b) => ({
      ...b,
      locked: b.all && !data.manager,
      start: Math.max(b.start, p.start),
      end: Math.min(b.end, p.end),
    })),
  );
  if (!p.days.includes(weekday(day)))
    events.push({ start: p.start, end: p.end, reason: "Folga" });
  else events.push(...p.breaks.map((b) => ({ ...b, reason: "Intervalo" })));
  return events
    .filter((e) => e.end > e.start)
    .sort((a, b) => a.start - b.start || b.end - a.end);
}
// Overlaps (human overrides) share a lane group. Adjacent intervals never intersect.
function lanes(events) {
  let group = [],
    ends = [];
  for (const e of events) {
    if (ends.every((t) => t <= e.start)) {
      group = [];
      ends = [];
    }
    let lane = ends.findIndex((t) => t <= e.start);
    if (lane < 0) lane = ends.length;
    ends[lane] = e.end;
    e.lane = lane;
    e.group = group;
    group.push(e);
  }
  for (const e of events) e.count = Math.max(...e.group.map((i) => i.lane)) + 1;
}
function card(e, p, list = false, staff = []) {
  const range = `${time(e.start)} – ${time(e.end)}`;
  if (!e.v) {
    const editable = e.id && p.block && !e.locked;
    const tag = editable ? "button" : "div";
    return `<${tag} class="ag-event ag-break" ${editable ? `data-unblock="${safe(e.id)}"` : ""}><b>${safe(e.reason)}</b><small>${range}${list ? " · " + safe(p.name) : ""}</small></${tag}>`;
  }
  const { v, n, person, name } = e;
  const label = [
    person,
    name,
    p.name,
    range,
    status[v.status],
    v.items.length > 1 ? "Visita conjunta" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  const size = list
    ? ""
    : e.end - e.start <= 23
      ? "brief"
      : e.end - e.start <= 35
        ? "short"
        : "";
  const drag =
    !list &&
    !v.partial &&
    v.items.every((i) => staff.some((x) => x.id === i.staff && x.write)) &&
    !["done", "missed"].includes(v.status);
  const parts = person.trim().split(/\s+/);
  const compact = size === "brief" || (!list && person.length > 17);
  const who =
    !compact || parts.length === 1
      ? person
      : size === "brief"
        ? `${parts[0]} ${parts.at(-1)[0]}.`
        : `${parts[0]} ${parts.at(-1)}`;
  return `<button class="ag-event ${v.status} ${size} ${e.indices.length > 1 ? "ag-grouped" : ""}" data-visit="${v.id}" data-item="${n}" data-stages="${e.indices.join(",")}" draggable="${drag}" aria-label="${safe(label)}" title="${safe(label)}">
 <span class="ag-line">${size === "brief" ? `<span>${time(e.start)}</span>` : ""}<b>${safe(who)}</b>${v.items.length > 1 ? icon("conexoes") : ""}${icon(marks[v.status])}</span>
 <span class="ag-service">${safe(e.resume ? "Retorno · " + name : name)}${list ? " · " + safe(p.name) : ""}</span>
 <span class="ag-range">${range}</span><span class="ag-state">${list ? "" : icon(marks[v.status])}${status[v.status]}</span></button>`;
}
// Keep the exact end of a service, pause or block. Resume the quarter-hour
// rhythm after that first target, without putting two buttons on top of each other.
function* openings(events, p, day, data) {
  if (day < data.today) return;
  let from = Math.max(p.start, day === data.today ? data.now + 1 : 0);
  for (const busy of [...events, { start: p.end, end: p.end }].sort(
    (a, b) => a.start - b.start,
  )) {
    const end = Math.min(busy.start, p.end);
    for (let t = from; t < end;) {
      const next = Math.min(end, Math.ceil((t + 10) / 15) * 15);
      yield { start: t, end, until: next };
      t = next;
    }
    from = Math.max(from, busy.end);
    if (from >= p.end) break;
  }
}
function grid(target, data, day, staff, week, mobile, list, columns, compact, filter) {
  const days = week
    ? Array.from({ length: 7 }, (_, i) => offset(day, 1 - weekday(day) + i))
    : [day];
  const rows = days.map((d) => ({
    day: d,
    columns: staff.map((p) => ({ p, events: entries(data, d, p) })),
  }));
  if (list || week) {
    target.classList.add("ag-list");
    target.classList.toggle("ag-week", week);
    for (const row of rows) {
      const all = row.columns
        .flatMap(({ p, events }) => events.map((e) => ({ e, p })))
        .sort((a, b) => a.e.start - b.e.start);
      target.insertAdjacentHTML(
        "beforeend",
        `<section><button class="ag-listday" data-day="${row.day}">${format(row.day, { weekday: "long", day: "numeric", month: "long" })}${icon("right")}</button>${all.map(({ e, p }) => card(e, p, true)).join("") || "<p>Nenhuma visita marcada.</p>"}</section>`,
      );
    }
    return;
  }
  const cols = rows[0].columns;
  // Preserve the actual shift bounds, including half-hour closing times and
  // appointments outside the usual shift. Never invent a slot after closing.
  const start = Math.min(...cols.map(({ p, events }) =>
    Math.min(p.start, ...events.map((e) => e.start))));
  const first = Math.floor(start / 30) * 30;
  const last = Math.max(...cols.map(({ p, events }) =>
    Math.max(p.end, ...events.map((e) => e.end))));
  target.classList.add("ag-grid");
  target.classList.toggle("ag-compact", compact);
  const ruler = parseFloat(getComputedStyle(target).getPropertyValue("--ruler"));
  const width = Math.max(1, target.clientWidth - ruler);
  const maximum = mobile ? 4 : columns || staff.length;
  const minimum = mobile ? (width < 325 ? 128 : 142) : 168;
  const capacity = Math.max(1, Math.min(maximum, Math.floor(width / minimum)));
  const colWidth = Math.floor(width / Math.min(capacity, staff.length));
  target.style.gridTemplateColumns =
    `var(--ruler) repeat(${staff.length},minmax(${colWidth}px,1fr))`;
  target.innerHTML = `<div class="ag-head ag-corner">${capacity < staff.length
    ? `<button id="ag-more-staff" aria-label="Mais profissionais">${icon("right")}</button>`
    : icon("time")}</div>${cols.map(({ p, events }) => {
      const visits = new Set(events.filter((e) => e.v).map((e) => e.v.id)).size;
      return `<button data-p="${safe(p.id)}" class="ag-head" aria-pressed="${filter === p.id}"
        title="${safe(p.name)} · ${safe(p.title)}">${avatar(p, data.staff.indexOf(p))}
        <span><b>${safe(p.name)}</b><small>${visits} ${visits === 1 ? "visita" : "visitas"}</small></span></button>`;
    }).join("")}<div class="ag-ruler"></div>`;
  const header = target.querySelector(".ag-head").offsetHeight;
  const unit = compact ? Math.max(0.46, (target.clientHeight - header - 22) / (last - first))
    : (mobile ? 100 : 118) / 60;
  const px = (t) => `${(t - first) * unit}px`;
  target.style.setProperty("--hour", `${60 * unit}px`);
  target.style.setProperty("--height", px(last));
  const current = data.today === day && data.now >= first && data.now < last;
  const times = target.querySelector(".ag-ruler");
  const tick = (t) => {
    const half = t % 60 && t !== first && t !== last;
    if ((half && unit < 0.82) || (t < last && (last - t) * unit < 16)) return;
    const near = current && Math.abs(data.now - t) * unit < 18;
    const label = document.createElement("div");
    label.classList.toggle("half", Boolean(half));
    label.hidden = near;
    label.style.top = px(t);
    label.textContent = time(t);
    times.append(label);
  };
  for (let t = first; t < last; t += 30) tick(t);
  tick(last);
  if (current) {
    const clock = document.createElement("span");
    clock.className = "ag-clock";
    clock.textContent = time(data.now);
    clock.style.top = px(data.now);
    times.append(clock);
  }
  let free = 0;
  for (const { p, events } of cols) {
    const col = document.createElement("div");
    col.className = "ag-col";
    col.dataset.staff = p.id;
    col.dataset.first = first;
    col.dataset.unit = unit;
    target.append(col);
    lanes(events);
    if (p.start > first)
      events.push({ start: first, end: p.start, reason: "Fechado" });
    if (p.end < last)
      events.push({ start: p.end, end: last, reason: "Fechado" });
    let nextOpening = day >= data.today;
    const shortest = Math.min(
      ...p.skills
        .filter((skill) => data.services.some((s) => s.id === skill.service))
        .map((skill) => skill.minutes),
    );
    for (const { start: t, end, until } of openings(events, p, day, data)) {
      const fits = t + shortest <= end;
      if (fits) free++;
      if (!p.write && !p.block) continue;
      if (until - t < 8 && !fits) continue;
      const b = document.createElement("button");
      b.dataset.slot = t;
      b.className = "ag-slot";
      b.style.top = px(t);
      b.style.height = `${(until - t) * unit}px`;
      b.ariaLabel = `${p.name} às ${time(t)}`;
      b.textContent = `+ ${time(t)}`;
      if (t % 30 === 0 && fits) b.classList.add("ag-hint");
      if (nextOpening && p.write && fits) {
        nextOpening = false;
        b.classList.add("ag-open");
        b.textContent = "+ " + time(t) + " livre";
      }
      col.append(b);
    }
    for (const e of events) {
      col.insertAdjacentHTML("beforeend", card(e, p, false, data.staff));
      const b = col.lastElementChild;
      const inset = compact ? 1.5 : 3;
      const height = Math.max(1, (e.end - e.start) * unit - inset * 2);
      b.style.top = `${(e.start - first) * unit + inset}px`;
      b.style.height = `${height}px`;
      b.dataset.size = height < 31 ? "name" : height < 50 ? "service" :
        height < 89 ? "time" : "full";
      if (e.count > 1) {
        b.style.left = `calc(${(100 * e.lane) / e.count}% + 2px)`;
        b.style.width = `calc(${100 / e.count}% - 4px)`;
      }
    }
    // Keep tab order chronological even with short visits between empty slots.
    for (const b of Array.from(col.children).sort(
      (a, b) => parseFloat(a.style.top) - parseFloat(b.style.top),
    ))
      col.append(b);
    if (current) {
      const line = document.createElement("div");
      line.className = "ag-now";
      line.style.top = px(data.now);
      col.append(line);
    }
  }
  if (current) placeClock(target);
  if (!free)
    target.closest(".ag-main").querySelector(".ag-note").textContent =
      data.externalAgenda
        ? "Confirme a disponibilidade no Salon Soft."
        : day < data.today ? "Histórico do dia"
        : day === data.today && staff.every((p) => p.end <= data.now)
          ? "Expediente encerrado. Avance a data para ver novos horários."
          : staff.length === 1
            ? `${staff[0].name} sem vagas neste dia`
            : "Sem vagas neste dia para a equipe selecionada";
  else if (!cols.some((c) => c.events.some((e) => e.v)))
    target.closest(".ag-main").querySelector(".ag-note").textContent =
      "Dia sem visitas";
}
// Keep the line at the exact time. Move only the text that crosses it.
function placeClock(target) {
  const center = target.querySelector(".ag-now").getBoundingClientRect().top + 1;
  for (const card of target.querySelectorAll(".ag-event")) {
    const box = card.getBoundingClientRect();
    if (center <= box.top || center >= box.bottom) continue;
    const above = center - box.top, below = box.bottom - center;
    const room = Math.max(above, below) - 4;
    if (card.dataset.size !== "full" || card.classList.contains("ag-break")) {
      if (room < 32) card.dataset.size = "name";
      else if (room < 49) card.dataset.size = "service";
      if (room >= 12) {
        card.style.paddingTop = (above < below ? above + 3 : 0) + "px";
        card.style.paddingBottom = (above < below ? 0 : below + 3) + "px";
      }
      continue;
    }
    for (const line of card.children) {
      const r = line.getBoundingClientRect();
      if (r.bottom <= center - 3 || r.top >= center + 4) continue;
      if (line.classList.contains("ag-state")) {
        card.style.paddingBottom = (below + 4) + "px";
      } else line.style.marginTop = Math.ceil(center + 5 - r.top) + "px";
      break;
    }
  }
}
export { grid, avatar, format, offset, time, minutes, status, entries };
