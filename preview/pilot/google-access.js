import { main, request } from "./ui.js";

// Keep the short-lived proof in this closure, never in URLs or browser storage.
export function connectGoogle(form, show, busy, finish) {
  const frame = form.querySelector("[data-google]");
  const fail = () => show("login", "Não foi possível entrar com Google. Use uma conta autorizada ou entre por e-mail.");
  async function choose({ proof, profiles }) {
    if (!form.isConnected) return;
    const select = async profile => {
      if (form.inert) return;
      const selected = [...form.querySelectorAll("[data-profile]")].find(
        button => button.dataset.profile === profile,
      );
      busy(selected, "Entrando…");
      try {
        const result = await request("google/confirm", { proof, profile });
        if (form.isConnected) finish(result?.token);
      } catch {
        if (form.isConnected) fail();
      }
    };
    form.onsubmit = event => event.preventDefault();
    if (profiles.length === 1) return select(profiles[0]);
    document.title = "Escolha seu acesso · Lívia";
    form.innerHTML = `
      <div class="entry-heading">
        <h1 tabindex="-1">Onde quer entrar?</h1>
        <p>Escolha o perfil para esta sessão.</p>
      </div>
      <button type="button" data-profile="agenda">
        <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"/>
          <path d="M7 3v4m10-4v4M3 10h18M7 14h2m3 0h2m-7 3h2"/></svg>
        <span>Agenda</span>
      </button>
      <button type="button" data-profile="admin">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 6h4m4 0h8M4 12h10m4 0h2M4 18h2m4 0h10"/>
          <circle cx="10" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>
        </svg>
        <span>Administração</span>
      </button>
      <button type="button" data-back>Voltar</button>`;
    form.querySelectorAll("[data-profile]").forEach(button => {
      button.onclick = () => select(button.dataset.profile);
    });
    form.querySelector("[data-back]").onclick = () => {
      show("login");
      form.querySelector("h1").focus();
    };
    form.querySelector("h1").focus();
  }

  let nonce;
  // A blocked provider may never fire an error. The email path stays independent.
  let timeout;
  function loadFrame() {
    clearTimeout(timeout);
    timeout = setTimeout(() => {
      if (frame.isConnected) unavailable();
    }, 18000);
    frame.src = "/google.html";
  }
  function unavailable() {
    const area = frame.parentElement;
    area.setAttribute("role", "status");
    area.replaceChildren("Google indisponível. Entre por e-mail.");
  }
  // A tab left open overnight needs a fresh provider nonce.
  let refresh;
  function renew() {
    if (document.hidden) {
      document.addEventListener("visibilitychange", renew, { once: true });
    } else if (frame.isConnected && !form.inert) {
      loadFrame();
    }
  }
  async function receive(event) {
    if (!frame.isConnected || event.origin !== location.origin ||
        event.source !== frame.contentWindow) return;
    if (event.data?.rendered) {
      clearTimeout(timeout);
      return;
    }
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
      clearTimeout(timeout);
      window.removeEventListener("message", receive);
      busy(null, "Verificando conta…");
      frame.parentElement.classList.add("checking");
      try {
        const data = await request("google/verify", { nonce, credential: event.data.credential });
        busy(null, "");
        return await choose(data);
      } catch {
        if (form.isConnected) fail();
        return;
      }
    } else if (!event.data?.failed) return;
    if (frame.isConnected) unavailable();
  }
  window.addEventListener("message", receive);
  const observer = new MutationObserver(() => {
    if (frame.isConnected) return;
    clearTimeout(timeout);
    clearTimeout(refresh);
    document.removeEventListener("visibilitychange", renew);
    observer.disconnect();
    window.removeEventListener("message", receive);
  });
  observer.observe(main, {childList:true, subtree:true});
  loadFrame();
}
