import {
  main,
  scope,
  safe,
  mark,
  icon,
  brand,
  submit,
  action,
  $,
  errorBox,
  request,
  modal,
  dialog,
  move,
  logout,
  uid,
  role,
  state,
  modalForm,
  refresh,
} from "./ui.js";

let installer;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  installer = e;
});
window.addEventListener("appinstalled", () => {
  installer = null;
  if (dialog.open) dialog.close();
});
export async function install() {
  if (installer) {
    const prompt = installer;
    installer = null;
    await prompt.prompt();
    return;
  }
  const standalone = matchMedia("(display-mode:standalone)").matches || navigator.standalone;
  if (standalone) return modal("Lívia instalada", "<p>Você já está usando o aplicativo.</p>");
  const apple =
    /iPhone|iPad|iPod/.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const instructions = [
    [
      "iPhone ou iPad",
      "No Safari, toque em <strong>Compartilhar</strong>, escolha <strong>Adicionar à Tela de Início</strong> e confirme.",
    ],
    [
      "Android",
      "No menu do Chrome, toque em <strong>Adicionar à tela inicial</strong> e escolha <strong>Instalar</strong>.",
    ],
    [
      "Computador",
      "Use o botão de instalação na barra de endereço do Chrome ou Edge. No Safari do Mac, escolha <strong>Arquivo</strong> e <strong>Adicionar ao Dock</strong>.",
    ],
  ];
  const current = apple ? 0 : /Android/.test(navigator.userAgent) ? 1 : 2;
  modal(
    "Instalar a Lívia",
    `<p>Abra pelo ícone e entre com sua conta. Você precisará de internet para usar os dados da empresa.</p><div data-install-guide>${[current, ...[0, 1, 2].filter((x) => x !== current)].map((i) => `<details ${i === current ? "open" : ""}><summary>${instructions[i][0]}</summary><p>${instructions[i][1]}</p></details>`).join("")}</div>`,
  );
}

function chrome(content, kind) {
  document.body.className = "guest " + kind;
  main.innerHTML = `<div class="access-top">${brand}<div class="actions"><button type="button" class="install-link" data-install>${icon("download")}Instalar app</button>${scope ? `<button data-exit class="secondary">Sair</button>` : ""}</div></div>${content}`;
  action("[data-install]", install);
  action("[data-exit]", logout);
}

function google(form) {
  const frame = $("iframe", form);
  let proof;
  const cleanup = () => {
    clearTimeout(timer);
    window.removeEventListener("message", listen);
  };
  const stop = () => {
    cleanup();
    if (frame.isConnected) frame.parentElement.textContent = "Google indisponível no momento.";
  };
  const timer = setTimeout(stop, 20000);
  async function listen(e) {
    if (e.origin !== location.origin || e.source !== frame.contentWindow || !frame.isConnected)
      return;
    try {
      if (e.data?.ready && !proof) {
        proof = await request("login/nonce", {});
        frame.contentWindow?.postMessage(proof, location.origin);
      } else if (e.data?.rendered) clearTimeout(timer);
      else if (e.data?.failed) stop();
      else if (proof && !form.inert && typeof e.data?.credential === "string") {
        cleanup();
        form.inert = true;
        try {
          const ticket = await request("login/google", {
            nonce: proof.nonce,
            credential: e.data.credential,
          });
          if (form.isConnected) move(ticket);
        } catch {
          stop();
          if (form.isConnected)
            $("[role=alert]", form).textContent =
              "Não conseguimos verificar essa conta. Atualize a página para tentar de novo.";
        } finally {
          form.inert = false;
        }
      }
    } catch {
      stop();
    }
  }
  window.addEventListener("message", listen);
  frame.src = "/entrar/google";
  return cleanup;
}

export async function login() {
  const options = await request("login");
  document.title = "Entrar na Lívia · Tribel";
  chrome(
    `<section class="access-card">${mark}<form id="auth" method="post"></form></section>
        <small class="entry-end">${icon("lock")} Acesso individual da sua equipe</small>`,
    "online-entry",
  );
  const form = $("#auth");
  let address = "",
    ticket,
    timer,
    remove;
  const reset = () => {
    clearInterval(timer);
    remove?.();
    form.innerHTML = `<div class="entry-heading"><h1 tabindex="-1">Entrar na Lívia</h1>
          <p>${options.google ? "Entre ou crie sua empresa." : options.email ? "Use seu e-mail para entrar ou criar sua empresa." : "O acesso ainda está em preparação."}</p></div>
          ${options.google ? `<div class="google-area"><iframe title="Continuar com Google" data-google></iframe>${options.email ? "<span>ou use seu e-mail</span>" : ""}</div>` : ""}
          ${
            options.email
              ? `<label class="entry-email"><span class="sr">E-mail</span>
      <svg viewBox="0 0 24 24" aria-hidden="true" class="ico"><rect x="2" y="4" width="20" height="16" rx="4"/><path d="M3 7l7 5q2 1.5 4 0l7-5"/></svg>
      <input id="email" autocapitalize="none" spellcheck="false" inputmode="email" required type="email" maxlength="250" name="email" autocomplete="username" placeholder="voce@empresa.com.br" value="${safe(address)}"></label>`
              : ""
          }
          <div role="alert" class="error"></div>
          ${options.email ? `<button class="primary" type="submit"><span>Receber código</span>${icon("arrow")}</button>` : ""}`;
    if (options.lab) {
      form.querySelector(".entry-heading p").textContent =
        "Homologação com IA · Use dados fictícios.";
      form.insertAdjacentHTML(
        "beforeend",
        '<button type="button" class="primary" data-lab>Criar conta de teste</button>',
      );
      form.querySelector("[data-lab]").onclick = async () => {
        form.inert = true;
        try {
          move(await request("lab/new", {}));
        } catch (err) {
          errorBox(form, err);
        } finally {
          form.inert = false;
        }
      };
    }
    if (options.google) remove = google(form);
    if (options.email)
      submit(form, async (data) => {
        address = data.email.trim().toLowerCase();
        ticket = await request("login/email", { email: address });
        verify();
      });
  };
  function verify() {
    remove?.();
    clearInterval(timer);
    form.innerHTML = `<div class="entry-heading"><h1>Confira seu e-mail</h1><p id="code-help">Enviamos um código de 8 dígitos para <strong>${safe(address)}</strong>. Ele vale por 10 minutos.</p></div>
        <label class="entry-code">Código de acesso <span class="digits">
        <span aria-hidden="true">${"<i></i>".repeat(8)}</span>
        <input id="code" inputmode="numeric" pattern="[0-9]{8}" autocomplete="one-time-code" name="code" maxlength="8" required aria-describedby="code-help"></span></label>
        <div role="alert" class="error"></div>
        <button class="primary" type="submit"><span>Entrar</span>${icon("arrow")}</button>
        <div class="code-options"><button data-back type="button">Trocar e-mail</button><button type="button" data-again data-resend disabled>Reenviar em 60 s</button></div>`;
    requestAnimationFrame(() => $("#code")?.focus());
    $("[data-back]").onclick = reset;
    const resend = $("[data-again]");
    const until = Date.now() + 60000;
    timer = setInterval(() => {
      const left = Math.ceil((until - Date.now()) / 1000);
      resend.textContent = left > 0 ? "Reenviar em " + left + " s" : "Reenviar código";
      if (left <= 0) {
        resend.disabled = false;
        clearInterval(timer);
      }
    }, 1000);
    resend.onclick = async () => {
      form.inert = true;
      try {
        ticket = await request("login/email", { email: address });
        verify();
      } catch (err) {
        errorBox(form, err);
      } finally {
        form.inert = false;
      }
    };
    submit(form, async (data) => {
      try {
        move(await request("login/code", { challenge: ticket.challenge, code: data.code }));
      } catch (err) {
        if (err.message === "401")
          err.detail = "Código inválido ou vencido. Use o último que chegou no e-mail.";
        throw err;
      }
    });
  }
  reset();
}

const segmentInfo = {
  beleza: ["beauty", "Serviços, profissionais e horários em uma só visita."],
  clinica: ["clinic", "Agendamentos e pedidos de avaliação para a equipe clínica."],
  escritorio: ["law", "Primeiro contato, reuniões e encaminhamento ao escritório."],
  agencia: ["agency", "Projetos, briefings e mudanças de escopo com aprovação."],
};
export async function accounts(data) {
  const available = data.companies.filter((c) => c.available);
  async function enter(id) {
    move(await request("account/enter", { company: id }));
  }
  if (
    location.hash !== "#empresas" &&
    !data.platform &&
    data.companies.length === 1 &&
    available.length === 1
  )
    return enter(available[0].id);
  const mayCreate = data.verticals.length > 0;
  function choose() {
    document.title = "Suas empresas · Lívia";
    chrome(
      `<section class="chooser">
         <div class="eyebrow">${safe(data.email)}</div>
         <h1>Onde vamos <em>entrar?</em></h1>
         <div class="stack">
          ${data.companies.map((c) => `<button type="button" class="choice" data-enter="${safe(c.id)}" ${c.available ? "" : "disabled"}>${icon("empresas")}<span><strong>${safe(c.name)}</strong><small>${safe(c.segment)} · ${role[c.role]}${c.available ? "" : " · " + state[c.state]}</small></span>${icon("arrow")}</button>`).join("")}
          ${data.platform ? `<button type="button" class="choice admin-choice" data-admin>${icon("lock")}<span><strong>Administração Tribel</strong><small>Empresas, planos e operação</small></span>${icon("arrow")}</button>` : ""}
         </div>
         ${!data.companies.length && !mayCreate ? "<p>Peça à gerência para habilitar seu e-mail.</p>" : ""}
         ${mayCreate ? ' <button type="button" class="secondary" data-create>+ Cadastrar empresa</button>' : ""}
         <div role="alert" class="error"></div>
        </section>`,
      "identity",
    );
    action("[data-enter]", (btn) => enter(btn.dataset.enter));
    action("[data-admin]", async () => {
      if (data.trusted) {
        try {
          return move(await request("account/tribel", {}));
        } catch (err) {
          if (err.message !== "403") throw err;
          data.trusted = false;
        }
      }
      modalForm(
        "Administração Tribel",
        `<label>Chave de administração<input type="password" name="key" autocomplete="off" required minlength="43" maxlength="43"></label>
         <label class="inline"><input type="checkbox" name="remember">Confiar neste navegador por 30 dias</label>
         <small>Você ainda vai entrar com sua conta. Use apenas em um dispositivo pessoal.</small>`,
        "Entrar",
        async ({ key, remember }) =>
          move(await request("account/tribel", { key, remember: remember === "on" })),
      );
    });
    action("[data-create]", create);
  }
  function create() {
    document.title = "Seu negócio · Lívia";
    const operation = uid();
    const one = data.verticals.length === 1;
    chrome(
      `<section class="chooser registration"><div class="eyebrow">Primeiro acesso</div>
           <h1>${one ? "Como se chama <em>sua empresa?</em>" : "Qual é o seu <em>negócio?</em>"}</h1>
           <p>Vamos adaptar a Lívia à rotina da sua equipe.</p>
           <form id="create" method="post">
           <fieldset class="tiles ${one ? "single" : ""}"><legend class="sr">Escolha o ramo da empresa</legend>
           ${data.verticals
             .map((v) => {
               const [glyph, copy] = segmentInfo[v.code] || [
                 "empresas",
                 "Experiência configurada pela Tribel.",
               ];
               return `<label class="segment"><input type="radio" required name="vertical" value="${safe(v.code)}" ${one ? "checked" : ""}>${icon(glyph)}<strong>${safe(v.name)}</strong><span>${copy}</span></label>`;
             })
             .join("")}</fieldset>
           <label>Nome da empresa<input name="name" required minlength="2" maxlength="90" autocomplete="organization" placeholder="Como seus clientes conhecem você?"></label>
           <div role="alert" class="error"></div>
           <div class="actions">${data.platform || data.companies.length ? '<button type="button" data-back>Voltar</button>' : ""}
           <button class="primary" type="submit">Criar demonstração${icon("arrow")}</button></div></form>
           <small>O cadastro não ativa o WhatsApp nem gera cobrança.</small>
        </section>`,
      "identity",
    );
    action("[data-back]", choose);
    submit($("#create"), async (data) => {
      const result = await request("account/signup", { operation, ...data });
      preparing(result.id);
    });
  }
  function preparing(id) {
    chrome(
      `<div class="chooser"><div class="eyebrow">Primeiro acesso</div><h1>Preparando <em>sua empresa.</em></h1>
        <p role="status">Você pode sair e voltar com o mesmo e-mail.</p>
        <button type="button" class="secondary" data-check>Verificar agora</button></div>`,
      "identity",
    );
    const check = $("[data-check]");
    const begin = Date.now();
    action("[data-check]", refresh);
    const inspect = async () => {
      if (!check.isConnected) return;
      try {
        const info = await request("account");
        if (!check.isConnected) return;
        const item = info.companies.find((c) => c.id === id);
        if (item?.available) return await enter(id);
      } catch {}
      if (Date.now() - begin < 65000) setTimeout(inspect, 2000);
    };
    setTimeout(inspect, 1400);
  }
  const waiting = data.companies.find((c) => c.state === "pending");
  if (waiting && !available.length && !data.platform) return preparing(waiting.id);
  if (!data.companies.length && mayCreate && !data.platform) create();
  else choose();
}
