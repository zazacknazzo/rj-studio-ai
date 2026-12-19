import { main, dialog, signedIn, leave, request, explain, safe } from "./ui.js";
import { login, admin } from "./account.js";
import { operate } from "./operations.js";

document.addEventListener("click", (event) => {
  const action = event.target.closest("button")?.dataset.action;
  if (action === "logout") leave(true);
  if (action === "skip") main.focus();
  if (action === "close") dialog.close();
});

async function init() {
  if (!signedIn) return login();
  const button = document.querySelector(".demo");
  button.hidden = false;
  try {
    const identity = await request("me");
    document.body.classList.remove("welcome");
    if (identity.role === "admin") admin();
    else operate();
  } catch (error) {
    main.innerHTML = `<h1>Acesso indisponível</h1>
      <p role="alert">${safe(explain(error))}</p><button>Tentar novamente</button>`;
    main.querySelector("button").onclick = () => location.reload();
  }
}
init();
