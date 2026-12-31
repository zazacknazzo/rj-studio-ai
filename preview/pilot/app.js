import {
  main,
  dialog,
  signedIn,
  leave,
  request,
  explain,
  safe,
  modal,
  icon,
} from "./ui.js";
import { install } from "./install.js";
import { accessUnavailable } from "./access.js";
import { login, admin } from "./account.js";
import { operate } from "./operations.js";
import { hasChanges } from "./studio.js";
import { guideButton } from "./onboarding.js";
import { installInteractions } from "./experience.js";

installInteractions();

const account = document.querySelector("[data-action=profile]");
const roles = {
  admin: "Administração",
  operator: "Operação",
  reader: "Somente leitura",
};
let identity;
document.addEventListener("click", (event) => {
  const action = event.target.closest("button")?.dataset.action;
  if (action === "profile" && identity) {
    modal(
      "Minha conta",
      `
      <dl class="profile">
        <div><dt>E-mail</dt><dd>${safe(identity.email)}</dd></div>
        <div><dt>Acesso</dt><dd>${account.dataset.access || roles[identity.role]}</dd></div>
        ${account.dataset.company ? `<div><dt>Empresa</dt><dd>${safe(account.dataset.company)}</dd></div>` : ""}
      </dl>
      ${guideButton()}
      ${hasChanges() ? '<p class="error">Ao sair, você perderá as alterações que ainda não salvou.</p>' : ""}
      <div class="decision"><button data-action="close" autofocus>Voltar</button>
      <button class="primary" data-action="logout">Sair da conta</button></div>`,
    );
  }
  if (action === "logout") leave(true);
  if (action === "skip") main.focus();
  if (
    action === "close" &&
    dialog.dispatchEvent(new Event("cancel", { cancelable: true }))
  )
    dialog.close();
});

async function init() {
  if (!signedIn) {
    const context = await request("context").catch(() => null);
    if (!context?.mode && !context?.online) return accessUnavailable();
    return login(context);
  }
  try {
    identity = await request("me");
    const requestedInstall = location.hash === "#instalar";
    if (requestedInstall) history.replaceState(null, "", "/");
    document.body.classList.remove("welcome");
    account.hidden = false;
    account.innerHTML = `<b>${identity.role === "admin" ? "Minha conta" : roles[identity.role]}</b>${icon("usuarios")}`;
    if (identity.role === "admin") admin();
    else operate();
    if (requestedInstall) install();
  } catch (error) {
    main.innerHTML = `<h1>Acesso indisponível</h1>
      <p role="alert">${safe(explain(error))}</p><button>Tentar novamente</button>`;
    main.querySelector("button").onclick = () => location.reload();
  }
}
init();
