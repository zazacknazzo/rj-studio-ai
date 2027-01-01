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
let version = 0;
let rights,
  verifying,
  checkedAt = 0;
if (scope === "company" || scope === "tribel") {
  const verify = async () => {
    if (document.hidden || verifying) return;
    const turn = version;
    verifying = true;
    try {
      const info = await request(scope === "tribel" ? "tribel/access" : "context");
      if (turn !== version) return;
      if (scope === "company" && rights && JSON.stringify(info) !== rights) return refresh();
      checkedAt = Date.now();
      if (!document.hidden) document.body.classList.remove("covered");
    } catch {
      if (Date.now() - checkedAt > 90000) document.body.classList.add("covered");
    } finally {
      verifying = false;
    }
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) document.body.classList.add("covered");
    else verify();
  });
  window.addEventListener("online", verify);
  setInterval(verify, 35000);
}

let leave = () => {};
async function render() {
  const step = ++version;
  leave();
  leave = () => {};
  if (dialog.open) dialog.close();
  nav.hidden = true;
  main.innerHTML = skeleton();
  main.focus({ preventScroll: true });
  window.scrollTo({ top: 0, behavior: "instant" });
  const live = () => step === version;
  try {
    if (!scope) return await login();
    if (scope === "identity") return await accounts();
    const data = await request(scope === "tribel" ? "tribel" : "context");
    if (!live()) return;
    checkedAt = Date.now();
    if (scope === "company") rights = JSON.stringify(data);
    const cleanup = await workplace(data, live);
    if (document.hidden) document.body.classList.add("covered");
    if (live()) leave = cleanup || leave;
    else cleanup?.();
  } catch (err) {
    if (!live()) return;
    document.body.className = "guest";
    nav.hidden = true;
    main.innerHTML = `<section class="chooser" role="alert">
            <h1>Não conseguimos abrir.</h1><p>${safe(explain(err))}</p>
            <div class="actions">${scope ? '<button type="button" data-exit>Sair</button>' : ""}<button type="button" class="primary" data-retry>${icon("repeat")}Tentar de novo</button></div></section>`;
    action("[data-retry]", refresh);
    action("[data-exit]", logout);
  }
}
window.addEventListener("tribel:reload", render);
window.addEventListener("hashchange", render);
render();
