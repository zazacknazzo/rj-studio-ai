import { main, request } from "./ui.js";

// Keep the short-lived proof in this closure, never in URLs or browser storage.
export function connectGoogle(form, authenticate, show) {
  const frame = form.querySelector("[data-google]");
  const fail = () => show("login", "Não foi possível entrar com Google. Use uma conta autorizada ou entre com sua senha.");
  async function choose({ proof, profiles, email }) {
    if (!form.isConnected) return;
    const select = async profile => {
      form.inert = true;
      try {
        const challenge = await request("google/confirm", { proof, profile });
        if (!form.isConnected) return;
        authenticate(form, { proof, profile }, { ...challenge, email });
      } catch {
        if (form.isConnected) fail();
      } finally {
        form.inert = false;
      }
    };
    form.onsubmit = event => event.preventDefault();
    if (profiles.length === 1) return select(profiles[0]);
    form.innerHTML = '<div><h1>Onde quer entrar?</h1><p>Escolha o acesso que vai usar agora.</p></div>' +
      '<button type="button" class="primary" data-profile="agenda">Agenda</button>' +
      '<button type="button" data-profile="admin">Administração</button>' +
      '<button type="button" data-back>Voltar para entrar</button>';
    form.querySelectorAll("[data-profile]").forEach(button => {
      button.onclick = () => select(button.dataset.profile);
    });
    form.querySelector("[data-back]").onclick = () => show("login");
    form.querySelector(".primary").focus();
  }

  let nonce;
  // A tab left open overnight needs a fresh provider nonce.
  let refresh;
  function renew() {
    if (document.hidden) {
      document.addEventListener("visibilitychange", renew, { once: true });
    } else if (frame.isConnected && !form.inert) {
      frame.src = "/google.html";
    }
  }
  async function receive(event) {
    if (!frame.isConnected || event.origin !== location.origin ||
        event.source !== frame.contentWindow) return;
    if (event.data?.ready) {
      try {
        const config = await request("google/start", {});
        if (!frame.isConnected) return;
        clearTimeout(refresh);
        refresh = setTimeout(renew, 270000);
        nonce = config.nonce;
        frame.contentWindow.postMessage(config, location.origin);
        return;
      } catch { /* Keep the email form usable. */ }
    } else if (event.data?.credential && nonce && !form.inert) {
      window.removeEventListener("message", receive);
      form.inert = true;
      try {
        const data = await request("google/verify", { nonce, credential: event.data.credential });
        form.inert = false;
        return await choose(data);
      } catch {
        if (form.isConnected) fail();
        return;
      }
    } else if (!event.data?.failed) return;
    frame.parentElement.replaceChildren("Google indisponível. Entre com sua senha.");
  }
  window.addEventListener("message", receive);
  const observer = new MutationObserver(() => {
    if (frame.isConnected) return;
    clearTimeout(refresh);
    document.removeEventListener("visibilitychange", renew);
    observer.disconnect();
    window.removeEventListener("message", receive);
  });
  observer.observe(main, {childList:true, subtree:true});
  frame.src = "/google.html";
}
