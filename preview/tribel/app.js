import {
  main,
  nav,
  dialog,
  scope,
  request,
  action,
  logout,
  icon,
  explain,
  safe,
  refresh,
  skeleton,
} from "./ui.js";
import { login, accounts } from "./login.js";
import { workplace } from "./workspace.js";

if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker
    .register("/sw.js", { scope: "/", updateViaCache: "none" })
    .catch(() => {});
}
document.getElementById("skip").onclick = () => main.focus();
const page = document.documentElement;
const path = { company: "context", identity: "account", tribel: "tribel" };
let version = 0,
  verification = 0,
  checkedAt = 0,
  rights,
  building = 0;
let leave = () => {};

function cover() {
  ++verification;
  page.classList.add("covered");
}
function reveal() {
  checkedAt = Date.now();
  if (!document.hidden) page.classList.remove("covered");
}
function access(data) {
  return scope === "tribel" ? "tribel" : JSON.stringify(data);
}
if (scope) {
  async function verify() {
    if (document.hidden) return;
    if (!rights && !building) return refresh();
    if (building) return;
    const id = ++verification;
    try {
      const current = await request(scope === "tribel" ? "tribel/access" : path[scope]);
      if (id !== verification || document.hidden) return;
      if (access(current) !== rights) {
        cover();
        return refresh();
      }
      reveal();
    } catch {
      if (id === verification && Date.now() - checkedAt > 90000) cover();
    }
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cover();
      // A response started before this transition cannot unlock any screen.
      if (building) {
        ++version;
        building = 0;
        rights = undefined;
      }
    } else verify();
  });
  window.addEventListener("online", verify);
  setInterval(verify, 35000);
}
async function render() {
  const step = ++version;
  ++verification;
  leave();
  leave = () => {};
  if (dialog.open) dialog.close();
  nav.hidden = true;
  main.innerHTML = skeleton();
  main.focus({ preventScroll: true });
  window.scrollTo({ top: 0, behavior: "instant" });
  if (scope && document.hidden) {
    cover();
    rights = undefined;
    building = 0;
    return;
  }
  const live = () => step === version;
  building = step;
  try {
    if (!scope) return await login();
    const data = await request(path[scope]);
    if (!live()) return;
    rights = access(data);
    reveal();
    if (
      data.guide &&
      ((scope === "company" && ["", "#inicio", "#primeiro-acesso"].includes(location.hash)) ||
        (scope === "identity" && !data.companies.length))
    ) {
      const { guide } = await import("./guide.js");
      if (!live()) return;
      const cleanup = await guide(scope === "company", live, data.guideLive);
      if (live()) leave = cleanup || leave;
      else cleanup?.();
      return;
    }
    if (scope === "identity") return await accounts(data);
    const cleanup = await workplace(data, live);
    if (live()) leave = cleanup || leave;
    else cleanup?.();
  } catch (err) {
    if (!live()) return;
    rights = undefined;
    document.body.className = "guest";
    nav.hidden = true;
    main.innerHTML = `<section class="chooser" role="alert">
       <h1>Não conseguimos abrir.</h1><p>${safe(explain(err))}</p>
       <div class="actions">${scope ? '<button type="button" data-exit>Sair</button>' : ""}<button type="button" class="primary" data-retry>${icon("repeat")}Tentar de novo</button></div></section>`;
    action("[data-retry]", refresh);
    action("[data-exit]", logout);
    if (!document.hidden) page.classList.remove("covered");
  } finally {
    if (building === step) building = 0;
  }
}
window.addEventListener("tribel:reload", render);
window.addEventListener("hashchange", render);
render();

// Both contact editors share a telephone field. Keep the caret anchored to digits
// so editing the middle of a number never drops digits at the 10/11 transition.
function formatTelephone(event) {
  const input = event.target;
  if (event.isComposing || !input.matches('input[type="tel"][name="phone"]') || input.readOnly)
    return;
  const raw = input.value;
  if (!/^\+?[\d\s()-]+$/.test(raw)) return;
  const digits = raw.replace(/\D/g, "");
  if (!digits && event.inputType?.startsWith("delete")) {
    input.value = "";
    return;
  }
  const country = digits.startsWith("55") && (raw.startsWith("+") || digits.length > 11);
  if (raw.startsWith("+") && !country) return;
  const local = country ? digits.slice(2) : digits;
  if (local.length > 11 || !local.length) return;
  const split = local.length === 11 ? 7 : 6;
  const value =
    (country ? "+55 " : "") +
    "(" +
    local.slice(0, 2) +
    (local.length > 2 ? ") " + local.slice(2, split) : "") +
    (local.length > split ? "-" + local.slice(split) : "");
  if (value === raw) return;
  const n = raw.slice(0, input.selectionStart).replace(/\D/g, "").length;
  input.value = value;
  const indexes = [...value.matchAll(/\d/g)];
  const caret =
    event.inputType === "deleteContentForward" && n < indexes.length
      ? indexes[n].index
      : n
        ? indexes[n - 1].index + 1
        : 0;
  input.setSelectionRange(caret, caret);
}
document.addEventListener("input", formatTelephone, true);
document.addEventListener("compositionend", formatTelephone, true);
