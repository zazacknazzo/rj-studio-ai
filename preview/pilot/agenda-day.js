import { safe, icon } from "./ui.js";
import { format, status, time } from "./agenda-grid.js";

// One row per visit, even when two people work on it or there is a waiting period.
// Project only the part of a visit visible in the selected columns.
export function dayIndex(ctx, members, open) {
  const { data, day, root, show } = ctx;
  const team = new Map(members.map((p) => [p.id, p]));
  const names = new Map(data.customers.map((c) => [c.id, c.name]));
  const visits = [];
  for (const visit of data.visits) {
    if (visit.day !== day || visit.status === "cancelled") continue;
    const items = visit.items.filter((item) => team.has(item.staff));
    if (!items.length) continue;
    visits.push({
      ...visit,
      items,
      name: names.get(visit.customer),
      start: Math.min(...items.map((i) => i.start)),
      end: Math.max(...items.map((i) => i.end)),
    });
  }
  visits.sort((a, b) => a.start - b.start);
  const pending = visits.filter((visit) => visit.status === "pending");
  const next = visits.find((v) =>
    !["done", "missed"].includes(v.status) &&
    (day > data.today || (day === data.today && v.end > data.now))
  );

  function cards(rows, command) {
    return rows.map((v) =>
      `<button class="ag-row ag-event ${v.status}" ${command}="${safe(v.id)}">
         <span><b>${time(v.start)} · ${safe(v.name)}</b>
          <small>${v.items.map((i) => `${safe(i.name)} · ${safe(team.get(i.staff).name)}`).join("<br>")}</small>
          <small>${status[v.status]} · até ${time(v.end)}</small>
         </span>${icon("right")}</button>`,
    ).join("");
  }
  function list(rows, title) {
    const date = format(day, { day: "numeric", month: "long", weekday: "long" });
    show(
      title,
      `<p>${date}</p><div class="ag-index">${cards(rows, "data-booking")}</div>`,
      '<button id="ag-back">Voltar à agenda</button>',
    );
    root.querySelector("#ag-back").onclick = ctx.close;
    root.querySelectorAll("[data-booking]").forEach((b) => {
      b.onclick = () => open(b.dataset.booking);
    });
  }
  return {
    html: !visits.length ? "" : `<div class="ag-briefing">
      <button id="ag-daylist">${icon("agenda")}${visits.length === 1 ? "1 visita" : visits.length + " visitas"}</button>
      ${pending.length ? `<button id="ag-pending">${pending.length} a confirmar</button>` : ""}
      ${next ? `<button id="ag-coming"><span>${day === data.today && next.start <= data.now ? "Agora" : "A seguir"} · </span>${time(next.start)} <b>${safe(next.name)}</b>${icon("right")}</button>` : ""}
    </div>`,
    beside: members.length === 1 && visits.length
      ? `<aside class="ag-upcoming"><h2>Visitas do dia</h2><div class="ag-index">${cards(visits, "data-jump")}</div></aside>`
      : "",
    open,
    all: () => list(visits, "Visitas do dia"),
    pending: () => list(pending, "A confirmar"),
    next: () => open(next.id),
  };
}

// Arrow keys navigate between appointments, blocks and time slots in visual order.
// Tab still reaches every control, including all buttons outside the timetable.
export function navigateGrid(event) {
  const { target, key, currentTarget: grid } = event;
  if (event.altKey || event.metaKey || event.ctrlKey) return;
  if (!target.matches(".ag-col button")) return;
  const col = target.closest(".ag-col");
  const cells = Array.from(col.querySelectorAll("button"));
  const index = cells.indexOf(target);
  let next;
  if (key === "ArrowLeft" || key === "ArrowRight") {
    const cols = Array.from(grid.querySelectorAll(".ag-col"));
    const by = key === "ArrowLeft" ? -1 : 1;
    const adjacent = cols[cols.indexOf(col) + by];
    const gap = (b) => Math.abs(b.offsetTop - target.offsetTop);
    next = adjacent && Array.from(adjacent.querySelectorAll("button")).sort((a,b) => gap(a) - gap(b))[0];
  } else if (key === "ArrowUp") next = cells[index - 1];
  else if (key === "ArrowDown") next = cells[index + 1];
  else if (key === "Home") next = cells[0];
  else if (key === "End") next = cells.at(-1);
  else return;
  event.preventDefault();
  next?.focus({preventScroll: true});
  next?.scrollIntoView({ block: "nearest", inline: "nearest" });
}

// The booking rules allow a pause within a service. A block needs the whole
// interval to be free, so use full items rather than the segmented grid.
export function nextBlock(data, request) {
  const { day, staff, start, end } = request;
  const person = data.staff.find((p) => p.id === staff && p.block);
  if (!person || day !== request.until || request.all || end - start >= 1440)
    return;
  const occupied = [
    ...data.visits
      .filter((v) => v.day === day && v.status !== "cancelled")
      .flatMap((v) => v.items.filter((i) => i.staff === staff)),
    ...data.blocks.filter((b) => b.staff === staff && b.day === day),
    ...person.breaks,
  ];
  let begin = Math.max(start, person.start, day === data.today ? data.now : 0);
  const length = end - start;
  for (const slot of occupied.sort((a, b) => a.start - b.start)) {
    if (slot.start >= begin + length) break;
    begin = Math.max(begin, slot.end);
  }
  if (begin === start || begin + length > person.end) return;
  return { start: time(begin), end: time(begin + length) };
}
