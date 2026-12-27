import { safe, icon } from "./ui.js";
import { format, status, time } from "./agenda-grid.js";

export function duration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return [h && h + "h", m && m + " min"].filter(Boolean).join(" ") || "0 min";
}

export function phone(value) {
  return String(value ?? "").replace(
    /^\+55(\d{2})(\d{4,5})(\d{4})$/,
    "+55 ($1) $2-$3",
  );
}

export function visitTime(v) {
  const weekday = format(v.day, { weekday: "long" });
  return `<div class="visit-time">
    <time class="visit-date" datetime="${safe(v.day)}">
      <span>${format(v.day, { month: "short" })}</span>${format(v.day, { day: "2-digit" })}
    </time>
    <div><span>${weekday} · ${safe(v.day.slice(0, 4))}</span>
    <strong>${time(v.start)} às ${time(v.end)}</strong></div>
  </div>`;
}

export function visitStatus(v) {
  const mark = {
    confirmed: "check",
    done: "finished",
    cancelled: "close",
    missed: "close",
  }[v.status] || "time";
  return `<span class="visit-state ${safe(v.status)}">${icon(mark)}${safe(status[v.status])}</span>`;
}
