import { nav, icon } from "./ui.js";
export function installMonth() {
  // This month picker only navigates. The schedule continues to own its date,
  // time zone, access checks, unsaved edits and all reads.
  const month = document.createElement("section");
  month.className = "lv-month";
  month.setAttribute("aria-label", "Calendário da agenda");
  let chosenDay, monthStart;
  function drawMonth() {
    const title = monthStart.toLocaleDateString("pt-BR", {
      month: "long",
      year: "numeric",
      timeZone: "UTC",
    });
    const start = new Date(monthStart);
    start.setUTCDate(1 - ((start.getUTCDay() + 6) % 7));
    let days = "";
    for (let n = 0; n < 42; n++) {
      if (n >= 35 && start.getUTCMonth() !== monthStart.getUTCMonth()) break;
      const date = start.toISOString().slice(0, 10);
      const label = start.toLocaleDateString("pt-BR", { dateStyle: "full", timeZone: "UTC" });
      days += `<button type="button" data-date="${date}" aria-label="${label}"
        class="${start.getUTCMonth() === monthStart.getUTCMonth() ? "" : "outside"}"
        aria-pressed="${date === chosenDay}">${start.getUTCDate()}</button>`;
      start.setUTCDate(start.getUTCDate() + 1);
    }
    month.innerHTML = `<div class="lv-month-title"><b aria-live="polite">${title.replace(" de ", " ")}</b>
      <button type="button" data-step="-1" aria-label="Mês anterior">${icon("back")}</button>
      <button type="button" data-step="1" aria-label="Próximo mês">${icon("right")}</button></div>
      <div class="lv-days">${Array.from("STQQSSD", (letter) => `<small aria-hidden="true">${letter}</small>`).join("")}${days}</div>`;
  }
  document.addEventListener("livia:agenda-day", ({ detail }) => {
    if (document.body.dataset.page !== "agenda" || !/^\d{4}-\d{2}-\d{2}$/.test(detail?.day)) return;
    if (!month.isConnected) nav.querySelector(".nav-list").append(month);
    if (chosenDay === detail.day) return;
    chosenDay = detail.day;
    monthStart = new Date(chosenDay.slice(0, 7) + "-01T12:00:00Z");
    drawMonth();
  });
  month.onclick = (e) => {
    const button = e.target.closest("button");
    if (!button || document.body.dataset.page !== "agenda") return;
    const { date, step } = button.dataset;
    if (step) {
      monthStart.setUTCMonth(monthStart.getUTCMonth() + Number(step));
      drawMonth();
      month.querySelector(`[data-step="${step}"]`).focus({ preventScroll: true });
    } else if (date) {
      document.dispatchEvent(new CustomEvent("livia:agenda-select", { detail: { day: date } }));
    }
  };
}
