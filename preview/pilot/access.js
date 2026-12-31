import { main, request, safe, explain, announce, startSession } from "./ui.js";
import { connectGoogle } from "./google-access.js";
import { install } from "./install.js";

const signature = `
  <svg class="livia-sign" viewBox="0 0 60 54" aria-hidden="true">
    <path d="M5 42C31 34 55 1 39 1 24 1 9 40 22 50 32 58 49 44 55 29 44 45 33 51 27 47 17 40 29 4 39 4 49 4 29 32 4 40Z"/>
    <circle cx="53" cy="19" r="3.6"/>
  </svg>`;
const arrow = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16m-6-6 6 6-6 6"/></svg>';

function shell(content, offerInstall = false) {
  document.body.classList.add("online-entry");
  main.innerHTML = `
    <div class="access-top">
      <span class="tribel-brand">
        <svg viewBox="0 0 25 29" aria-hidden="true">
          <path d="M0 9A9 9 0 019 0h16a9 9 0 01-9 9zm12 3h10v7a10 10 0 01-10 10zM0 12h9v8a9 9 0 01-9-8z"/>
        </svg>Tribel
      </span>
      ${offerInstall ? `<button type="button" class="install-link" aria-haspopup="dialog">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4"/></svg>
        Instalar app
      </button>` : ""}
    </div>
    <section class="access-card">${signature}${content}</section>`;
  const download = main.querySelector(".install-link");
  if (download) download.onclick = install;
}

export function accessUnavailable() {
  shell(`<h1>Acesso indisponível</h1>
    <p role="alert">Confira sua conexão e tente de novo.</p>
    <button class="primary" type="button">Tentar novamente</button>`);
  main.querySelector(".primary").onclick = () => location.reload();
}

// A single native field handles selection, paste, keyboard navigation and autofill.
function prepareCode(input) {
  const slots = [...input.parentElement.querySelectorAll("i")];
  function highlight() {
    const { selectionStart: first, selectionEnd: last } = input;
    slots.forEach((slot, i) => {
      slot.classList.toggle("filled", i < input.value.length);
      slot.classList.toggle("current", i >= Math.min(first, 7) && i <= Math.max(first, last - 1));
    });
  }
  input.oninput = () => {
    const digits = input.value.replace(/[^0-9]/g, "");
    if (digits !== input.value) {
      const caret = input.value.slice(0, input.selectionStart).replace(/[^0-9]/g, "").length;
      input.value = digits;
      input.setSelectionRange(caret, caret);
    }
    highlight();
  };
  input.onpaste = event => {
    if (!event.clipboardData) return;
    const pasted = event.clipboardData.getData("text").replace(/[\s-]/g, "");
    if (!/^[0-9]{8}$/.test(pasted)) return;
    event.preventDefault();
    input.value = pasted;
    input.dispatchEvent(new Event("input", { bubbles: true }));
  };
  input.onselectionchange = highlight;
  input.onfocus = highlight;
  highlight();
}

export function onlineAccess(google, entry, message) {
  shell('<form id="auth" method="post" novalidate></form>', true);
  const form = main.querySelector("form");
  let email = "";

  function busy(button, text) {
    form.inert = Boolean(text);
    form.setAttribute("aria-busy", String(Boolean(text)));
    if (button) {
      button.disabled = Boolean(text);
      button.classList.toggle("pending", Boolean(text));
      const caption = button.querySelector("span");
      caption.textContent = text || caption.dataset.label;
    }
    announce(text || "");
  }

  function finish(token) {
    if (!token) throw new Error();
    startSession(token);
    form.innerHTML = `<h1>Acesso confirmado</h1><p role="status">Entrando…</p>`;
    announce("Acesso confirmado. Entrando…");
  }

  function show(step, notice = "") {
    const verify = step === "code";
    const submit = verify ? "Entrar" : "Receber código";
    const title = verify ? "Digite seu código" : entry === "expired" ? "Acesso da equipe" : "Entrar na Lívia";
    document.title = verify ? "Código de acesso · Lívia" : "Entrar na Lívia";
    email = form.elements.email?.value.trim() ?? email;
    busy(null, "");
    form.innerHTML = `
      <div class="entry-heading">
        <h1 tabindex="-1">${title}</h1>
        ${verify ? `<p id="code-help" role="status">${safe(notice || "Use o último código recebido por e-mail. Ele vale por 15 minutos.")}</p>`
          : notice ? "" : "<p>Use a conta da sua equipe.</p>"}
      </div>
      ${!verify && notice ? `<p class="entry-note" role="status">${safe(notice)}</p>` : ""}
      ${!verify && google ? `<div class="google-area">
        <iframe title="Continuar com Google" data-google></iframe>
        <span>ou use seu e-mail</span>
      </div>` : ""}
      <label class="entry-email">
        <span class="sr">E-mail</span>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <rect x="2" y="4" width="20" height="16" rx="4"/><path d="M3 7l7 5q2 1.5 4 0l7-5"/>
        </svg>
        <input name="email" id="email" type="email" autocomplete="username" inputmode="email"
          placeholder="Seu e-mail" maxlength="200" value="${safe(email)}" aria-describedby="entry-error"
          autocapitalize="none" spellcheck="false" enterkeyhint="${verify ? "next" : "send"}" required>
      </label>
      ${verify ? `<label class="entry-code">Código de acesso <span class="sr">de 8 dígitos</span>
        <span class="digits">
          <span aria-hidden="true">${"<i></i>".repeat(8)}</span>
          <input name="code" id="code" type="text" inputmode="numeric" pattern="[0-9]{8}" maxlength="8"
            autocomplete="one-time-code" enterkeyhint="go" aria-describedby="code-help entry-error" required>
        </span>
      </label>` : ""}
      <p id="entry-error" role="alert" class="error"></p>
      <button type="submit" class="primary"><span data-label="${submit}">${submit}</span>${arrow}</button>
      ${verify ? `<div class="code-options">
          <button type="button" data-step="login">Voltar</button>
          <button type="button" data-resend><span data-label="Reenviar código">Reenviar código</span></button>
        </div>` : '<button type="button" data-step="code">Já tenho um código</button>'}`;

    const { elements } = form;
    const action = form.querySelector(".primary");
    const back = form.querySelector("[data-step]");
    const errorLine = form.querySelector(".error");
    function issue(text, field) {
      errorLine.textContent = text;
      if (field) {
        field.setAttribute("aria-invalid", "true");
        field.focus();
      }
      errorLine.scrollIntoView({ block: "nearest" });
    }
    form.oninput = () => {
      errorLine.textContent = "";
      form.querySelector("[aria-invalid]")?.removeAttribute("aria-invalid");
    };
    back.onclick = () => {
      show(back.dataset.step);
      if (verify) form.querySelector("h1").focus();
    };

    function validEmail() {
      if (elements.email.validity.valid) return true;
      issue("Digite um e-mail válido, como nome@empresa.com.", elements.email);
      return false;
    }
    async function sendCode() {
      if (form.inert || !validEmail()) return;
      const button = verify ? form.querySelector("[data-resend]") : action;
      busy(button, "Solicitando…");
      try {
        await request("login/code", { email: elements.email.value.trim() });
        show("code", verify
          ? "Use o código mais recente. Se não o encontrar, confira a pasta de spam."
          : "Se a conta estiver ativa, você receberá um código válido por 15 minutos.");
      } catch (error) {
        busy(button, "");
        issue(explain(error));
      }
    }

    if (verify) {
      form.querySelector("[data-resend]").onclick = sendCode;
      prepareCode(elements.code);
      (elements.email.validity.valid ? elements.code : elements.email).focus();
    } else {
      if (google) connectGoogle(form, show, busy, finish);
      if (notice) form.querySelector("h1").focus();
    }

    form.onsubmit = async event => {
      event.preventDefault();
      if (form.inert) return;
      if (!verify) return sendCode();
      if (!validEmail()) return;
      if (!elements.code.validity.valid)
        return issue("Digite os 8 números do código.", elements.code);
      busy(action, "Verificando…");
      try {
        const result = await request("login", {
          email: elements.email.value.trim(), code: elements.code.value,
        });
        finish(result?.token);
      } catch (error) {
        busy(action, "");
        if (error.message === "401") {
          issue("Confira o e-mail e o código. Se o código venceu, peça outro.", elements.code);
          elements.code.select();
        } else issue(explain(error));
      }
    };
  }

  show(["convite", "codigo", "recuperar"].includes(entry) ? "code" : "login", message);
  if (entry === "instalar") install();
}
