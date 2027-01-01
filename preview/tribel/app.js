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
