import {
  main,
  nav,
  dialog,
  startSession,
  route,
  safe,
  request,
  icon,
  modal,
  announce,
  skeleton,
  explain,
  feedback,
} from "./ui.js";
import { connectGoogle } from "./google-access.js";
import { install } from "./install.js";
import { guideButton, setGuideContext } from "./onboarding.js";

function passwordField(title, fresh, optional = false) {
  return `<div class="password-field">
    <label for="password">${title}</label>
    <div>
      <input type="password" name="password" id="password" ${optional ? "" : "required"}
        autocomplete="${fresh ? "new-password" : "current-password"}" maxlength="128"
        ${fresh ? 'minlength="12" aria-describedby="password-help"' : ""}>
      <button type="button" data-password aria-controls="password" aria-label="Mostrar senha">Mostrar</button>
    </div>
    ${fresh ? '<small id="password-help">Use de 12 a 128 caracteres.</small>' : ""}
  </div>`;
}

function prepareForm(form) {
  const toggle = form.querySelector("[data-password]");
  if (toggle) {
    const password = form.elements.password;
    toggle.onclick = () => {
      const hidden = password.type === "password";
      password.type = hidden ? "text" : "password";
      toggle.textContent = hidden ? "Ocultar" : "Mostrar";
      toggle.setAttribute("aria-label", toggle.textContent + " senha");
    };
    form.addEventListener("submit", () => {
      if (password.type === "text") toggle.click();
    });
  }
  form.addEventListener("input", ({ target }) => target.setCustomValidity(""));
  form.addEventListener(
    "invalid",
    ({ target }) => {
      const field = target.name;
      const hint = {
        email: "Informe um e-mail válido, como nome@empresa.com.",
        name: "Informe o nome da empresa.",
        password:
          target.minLength === 12
            ? "Use de 12 a 128 caracteres."
            : "Digite sua senha.",
        code: "Digite o código de acesso.",
        company: "Selecione a empresa desta pessoa.",
        limit: "Informe um número inteiro entre 1 e 10.000.",
      }[field];
      if (hint) target.setCustomValidity(hint);
    },
    true,
  );
}

export function login({mode: context, recovery, inbox, online, google}) {
  const mailbox = recovery === "mail";
  const team = context === "team";
  const access =
    team
      ? [
          "Agenda da Lívia",
          "Cada pessoa usa sua própria conta. Para proteger as fichas das clientes, saia ao terminar o turno.",
        ]
      : context === "demo"
      ? [
          "Demonstração",
          "Use apenas dados fictícios. Nenhuma mensagem será enviada pelo WhatsApp.",
        ]
      : context === "live"
        ? [
            "Atendimento da empresa",
            "Use sua própria conta e saia ao terminar para proteger os dados dos clientes.",
          ]
        : ["Acesso da equipe", "Use sua própria conta e saia ao terminar."];
  let email = "";
  let busy = false;
  function authenticate(form, credentials, challenge) {
    const setup = challenge.challenge === "enroll";
    const contextLabel = credentials.proof
      ? (credentials.profile === "admin" ? "Administração · " : "Agenda · ") : "";
    document.title = "Verificação em duas etapas · Lívia";
    form.innerHTML = `
      <div>
        <h1>${setup ? "Configure seu autenticador" : "Verifique seu acesso"}</h1>
        <p class="factor-account">${safe(contextLabel + (challenge.email || credentials.email))}</p>
        ${setup
          ? `<ol class="start-auth">
              <li>Abra um autenticador no computador ou celular. No Mac, você também pode usar o app Senhas.</li>
              <li>Na conta da Agenda, configure um código de verificação usando a chave abaixo. Escolha a opção baseada em tempo.</li>
              <li>Digite os seis números gerados pelo aplicativo. Guarde o autenticador para os próximos acessos.</li>
            </ol>`
          : "<p>Use os seis números que o autenticador mostra para esta conta. O código muda a cada 30 segundos.</p>"}
      </div>
      ${setup ? `<div class="factor-key"><small>Chave pessoal</small>
        <code>${safe(challenge.secret)}</code>
        <small>Não compartilhe esta chave. Ela não aparecerá depois da confirmação.</small></div>` : ""}
      <label>Código do autenticador<input name="otp" type="text" inputmode="numeric"
        pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code" required></label>
      <p role="alert" class="error"></p>
      <button type="submit" class="primary">Confirmar e entrar</button>
      <button type="button" data-back>Voltar para entrar</button>
      <small>Se perdeu o aparelho, procure quem administra seu acesso.</small>`;
    const input = form.elements.otp;
    input.addEventListener("paste", (event) => {
      const digits = event.clipboardData?.getData("text").replace(/\s/g, "");
      if (!/^[0-9]{6}$/.test(digits)) return;
      event.preventDefault();
      input.value = digits;
      input.setCustomValidity("");
    });
    const submit = form.querySelector(".primary");
    form.querySelector("[data-back]").onclick = () => show("login");
    const title = form.querySelector("h1");
    title.tabIndex = -1;
    title.focus();
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (busy) return;
      busy = form.inert = true;
      submit.textContent = "Verificando…";
      try {
        const result = await request(credentials.proof ? "google/confirm" : "login", { ...credentials, otp: input.value });
        if (!result?.token) throw new Error();
        return startSession(result.token);
      } catch (error) {
        form.inert = false;
        input.select();
        feedback(error.message === "401"
          ? "Confira a hora do aparelho e tente com um novo código. Se já passaram cinco minutos, volte e entre de novo."
          : explain(error));
      } finally {
        busy = form.inert = false;
        submit.textContent = "Confirmar e entrar";
      }
    };
  }
  function show(mode, message = "", invitation = false) {
    const reset = mode === "reset";
    const forgot = mode === "forgot";
    const signIn = mode === "login";
    const submit = signIn
      ? "Entrar"
      : reset
        ? invitation ? "Criar senha" : "Redefinir senha"
        : "Solicitar código";
    document.title = submit + " · Lívia";
    main.innerHTML = `
    <aside class="studio-portrait">
      <div class="studio-brand"><img src="livia.svg" alt="">Lívia <span>por Tribel</span></div>
      <div class="studio-note">
        ${online ? '<p>Agenda da Lívia</p><h2>Tempo para<br> <em>cuidar de perto.</em></h2>' : `<h2>${access[0]}</h2><div>${access[1]}</div>`}
      </div>
    </aside>
    <section class="access-panel">
    ${online ? '<button type="button" class="install-link"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/></svg>Instalar app</button>' : ""}
    <form class="stack" id="auth" method="post">
      <div>
        <h1>${signIn ? team ? "Acesso da equipe" : "Acesse sua conta" : invitation ? "Ativar meu convite" : reset ? "Crie uma nova senha" : "Recupere seu acesso"}</h1>
        <p>${
          signIn
            ? online
              ? "Entre para acompanhar o dia no salão."
              : "Entre com o e-mail cadastrado pela sua equipe."
            : invitation
              ? "Use o e-mail e o código do convite. Copie o endereço completo, inclusive o trecho com +, se houver. O código vale por 15 minutos."
            : mailbox
              ? forgot
                ? "Informe o e-mail da sua conta para receber um código de uso único."
                : "Use o endereço completo e o código do e-mail de recuperação. Ele vale por 15 minutos."
              : forgot
                ? "Informe o e-mail da sua conta. Depois, peça o código a quem administra o acesso."
                : "Use o código fornecido por quem administra o acesso. Ele vale por 15 minutos."
        }</p>
        ${reset && mailbox && inbox?.startsWith("https://") ? `<a class="back" href="${safe(inbox)}" target="_blank" rel="noopener noreferrer">Abrir caixa de teste em outra aba ${icon("right")}</a>` : ""}
      </div>
      ${signIn && google ? '<div class="google-area"><iframe title="Continuar com Google" data-google></iframe><span>ou use seu e-mail</span></div>' : ""}
      ${message ? `<p class="hint" role="status">${safe(message)}</p>` : ""}
      <label>E-mail<input name="email" id="email" placeholder="seu@email.com" type="email" value="${safe(email)}" maxlength="200" autocomplete="username" autocapitalize="none" spellcheck="false" required></label>
      ${reset ? `<label>${invitation ? "Código do convite" : "Código de recuperação"}<input id="code" name="code" maxlength="128" required autocomplete="one-time-code" autocapitalize="none" spellcheck="false"></label>` : ""}
      ${forgot ? "" : passwordField(reset ? "Nova senha" : "Senha", reset)}
      <p role="alert" class="error"></p>
      <button type="submit" class="primary">${submit}</button>
      ${forgot ? '<button type="button" data-step="reset">Já tenho um código</button>' : ""}
      ${reset ? '<button type="button" data-step="forgot">Solicitar outro código</button>' : ""}
      ${signIn && recovery === "disabled" ? '<small>Para recuperar o acesso, procure quem administra sua conta.</small>' : `<button type="button" data-step="${signIn ? "forgot" : "login"}">${signIn ? "Esqueci minha senha" : "Voltar para entrar"}</button>`}
      ${online && signIn ? '<div class="first-link">Primeira vez aqui? <button type="button" data-step="reset" class="start-activate">Ativar meu convite</button></div>' : ""}
    </form>
    <div class="privacy"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M5 5 12 2l7 3v7q0 6-7 10-7-4-7-10zM9 12l2 2 4-5"/></svg>${online ? "Acesso protegido em duas etapas" : "Acesso individual"}</div>
    </section>`;
    const download = main.querySelector(".install-link");
    if (download) download.onclick = install;
    const form = main.querySelector("form");
    prepareForm(form);
    if (signIn && google) connectGoogle(form, authenticate, show);
    const action = form.querySelector(".primary");
    const focusStep = () => {
      const title = form.querySelector("h1");
      title.tabIndex = -1;
      title.focus();
    };
    form.querySelectorAll("[data-step]").forEach((button) => {
      button.onclick = () => {
        if (busy) return;
        email = form.elements.email.value;
        show(button.dataset.step, "", button.classList.contains("start-activate"));
      };
    });
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (busy) return;
      const data = Object.fromEntries(new FormData(form));
      email = data.email.trim();
      if (reset) data.code = data.code.trim();
      if (reset && !data.code) {
        form.elements.code.focus();
        return feedback(invitation ? "Digite o código do convite." : "Digite o código de recuperação.");
      }
      action.textContent = signIn
        ? "Entrando…"
        : forgot
          ? "Solicitando código…"
          : invitation ? "Criando senha…" : "Alterando senha…";
      busy = true;
      form.inert = true;
      try {
        const result = await request(mode, data);
        if (signIn) {
          if (online && ["enroll", "otp"].includes(result?.challenge))
            return authenticate(form, data, result);
          if (!result?.token) throw new Error();
          return startSession(result.token);
        }
        if (!result?.ok) throw new Error();
        if (forgot) show("reset");
        else if (online && reset) {
          // Only the password is reused in memory. The mail code is single-use.
          const credentials = { email, password: data.password };
          const challenge = await request("login", credentials).catch(() => null);
          if (["enroll", "otp"].includes(challenge?.challenge))
            return authenticate(form, credentials, challenge);
          show("login", "Sua senha foi salva. Entre com ela para continuar a verificação.");
        }
        else show("login", "Senha alterada. Entre com a nova senha.");
      } catch (error) {
        const invalid = ["400", "401", "422"].includes(error.message);
        const message =
          error.message === "429"
            ? "Muitas tentativas. Aguarde um minuto e tente novamente."
            : invalid && reset
              ? "Confira o e-mail, o código e a nova senha. Se o código expirou, solicite outro."
              : invalid && signIn
                ? "Confira o e-mail e a senha e tente novamente."
                : invalid
                  ? "Confira o e-mail da sua conta e tente novamente."
                  : reset
                    ? "Não conseguimos confirmar a alteração. Tente entrar com a nova senha."
                    : "Não foi possível continuar. Confira sua conexão e tente novamente.";
        form.inert = false;
        if (invalid)
          (reset
            ? form.elements.code
            : signIn
              ? form.elements.password
              : form.elements.email
          ).focus();
        else action.focus();
        feedback(message);
      } finally {
        busy = false;
        form.inert = false;
        action.textContent = submit;
      }
    };
    if (!signIn || message) focusStep();
  }
  const message =
    route() === "expired"
      ? "Sua sessão terminou. Entre novamente."
      : route() === "uncertain"
        ? "Você saiu deste navegador. Não conseguimos confirmar o encerramento do acesso. Avise quem administra sua conta."
        : "";
  const entry = route();
  history.replaceState(null, "", "/");
  if (online && mailbox && ["convite", "recuperar"].includes(entry))
    show("reset", "", entry === "convite");
  else show("login", message);
  if (entry === "instalar" && online) install();
}

export function admin() {
  const tabs = { empresas: "Empresas", usuarios: "Usuários" };
  document.querySelector(".brand").href = "#empresas";
  let data;
  let busy = false;
  let seq = 0;
  function render() {
    setGuideContext({ admin: true, online: data.online, linked: data.linked });
    if (data.online) {
      delete tabs.empresas;
      document.querySelector(".brand").href = "#usuarios";
    }
    const key = data.online ? "usuarios" : Object.hasOwn(tabs, route()) ? route() : "empresas";
    const people = key === "usuarios";
    const rows = people ? data.users : data.companies;
    const names = new Map(data.companies.map((c) => [c.key, c.name]));
    const managers = new Map(data.companies.map((c) => [c.key, c.manager]));
    const suspended = (company) => data.online && data.users.some(
      (user) => user.email === managers.get(company) && !user.active,
    );
    const site = data.companies[0];
    const fixed = data.linked ? (site.managers || [site.manager]) : [];
    const account = (email) => data.users.find((u) => u.email === email && u.company === site.key);
    const missing = fixed.find((email) => !account(email));
    const setup = data.linked
      ? fixed.some((email) => {
          const u = account(email);
          return !u?.active || u.role !== "operator" || !u.verified;
        })
      : data.online && data.companies.some((c) => !c.manager || suspended(c.key));
    function guidance() {
      if (!data.linked) return setup
        ? "Convide quem vai gerenciar a agenda com a permissão de Operação. Após o primeiro acesso, atualize a lista e defina a gerência."
        : "Convide cada pessoa pelo e-mail individual. A gerência libera o acesso às agendas.";
      return fixed.map(managerGuidance).join(" ");
    }
    function managerGuidance(email) {
      const manager = account(email);
      const name = `<strong>${safe(email)}</strong>`;
      if (!manager) return `Convide ${name} para gerenciar a agenda. Confira o e-mail antes de enviar.`;
      if (!manager.active && !manager.verified) return `O acesso de ${name} está desativado. Quando estiver tudo pronto, edite a conta para permitir a entrada. O convite é enviado separadamente.`;
      if (!manager.active) return `A gerência de ${name} está suspensa. Para trocar a pessoa responsável, fale com o suporte.`;
      if (manager.role !== "operator") return `Para liberar a gerência de ${name}, edite a conta e selecione Operação.`;
      if (!manager.verified) return `Aguardando o primeiro acesso de ${name}. Depois da confirmação do autenticador, atualize a lista.`;
      return `${name} gerencia a agenda e libera as permissões da equipe.`;
    }
    document.title = tabs[key] + " · Administração · Lívia";
    nav.innerHTML = Object.entries(tabs)
      .map(
        ([tab, label]) =>
          `<a href="#${tab}" ${key === tab ? 'aria-current="page"' : ""}>${icon(tab)}${label}</a>`,
      )
      .join("");
    main.innerHTML = `<p class="eyebrow">Administração</p>
      <div class="heading"><h1>${tabs[key]}</h1>
      <button class="primary" data-action="${people ? "user" : "company"}-new"
        ${people && !names.size ? "disabled" : ""}>
        ${icon("add")}${data.online ? "Convidar pessoa" : people ? "Novo usuário" : "Nova empresa"}</button></div>
      <p class="intro">${
        people
          ? data.online
            ? guidance() + " Editar uma conta encerra suas sessões."
            : names.size
            ? "Cada pessoa acessa uma empresa. Ao editar uma conta, você encerra as sessões dessa pessoa."
            : 'Antes de criar usuários, <a href="#empresas">cadastre uma empresa</a>.'
          : "A pausa e o limite desta tela valem apenas para as simulações. O atendimento pelo WhatsApp é gerenciado em Conexões."
      }</p>
      ${missing ? '<button type="button" class="ag-link" data-invite-manager>Preparar convite da gerência</button>' : ""}
      ${setup ? guideButton() : ""}
      <div class="section-title"><h2>${rows.length} ${rows.length === 1 ? (people ? "conta" : "empresa") : people ? "contas" : "empresas"}</h2>
        <button data-action="refresh">Atualizar</button></div>
      <div class="panel admin">
        ${
          rows
            .map((item, i) => {
              const label = people ? item.email : item.name;
              const inactive = people ? !item.active : item.paused;
              const unavailable = !people && item.used == null;
              const limited =
                !people && !unavailable && item.used >= item.limit;
              const badge = unavailable
                ? "Indisponível"
                : people
                  ? inactive
                    ? data.online && !item.verified ? "Desativado" : "Revogado"
                    : data.online && !item.verified ? "Pendente" : "Ativo"
                  : inactive
                    ? "Pausada"
                    : limited
                      ? "Limite atingido"
                      : "Ativa";
              const detail = people
                ? item.role === "admin"
                  ? "Administrador da plataforma"
                  : `${item.role === "reader" ? "Somente leitura" : (fixed.includes(item.email) || managers.get(item.company) === item.email) ? "Gerência da agenda" : "Operação"} · ${safe(names.get(item.company))}`
                : unavailable
                  ? "Atualize a lista para consultar o uso."
                  : `${item.used} de ${item.limit} ${item.limit === 1 ? "tentativa" : "tentativas"}${item.summary ? " · Com resumo" : ""}`;
              return `<div class="admin-row">
              <div><strong>${safe(label)}</strong>
              <p>${detail}</p>
              ${people && data.online && item.active && !item.verified && item.role !== "admin" ? `<button class="ag-link" data-invitation="${i}">Enviar convite</button>` : ""}
              ${people && !data.linked && item.role === "operator" && item.active && (!data.online || item.verified) && (managers.get(item.company) === null || suspended(item.company)) ? `<button class="ag-link" data-manager="${i}">${suspended(item.company) ? "Substituir gerência suspensa" : "Definir como gerente da agenda"}</button>` : ""}
              ${!people && item.used != null ? `<progress max="${item.limit}" value="${item.used}" aria-label="Uso de ${safe(label)}"></progress>` : ""}</div>
              <span class="tag ${inactive || limited || unavailable ? "caution" : ""}">${badge}</span>
              ${!unavailable && item.role !== "admin" ? `<button data-edit="${i}" aria-label="Editar ${safe(label)}">Editar</button>` : ""}
            </div>`;
            })
            .join("") ||
          `<div class="empty"><h2>${people ? "Nenhum usuário" : "Nenhuma empresa"}</h2>
          <p>${people ? "Aqui aparecerão as contas da sua equipe." : "Comece cadastrando uma empresa para criar os acessos da equipe."}</p></div>`
        }
      </div><p role="alert" class="error"></p>`;
    main.querySelector('[data-action="refresh"]').onclick = () => refresh(true);
    main.querySelector('[data-action$="-new"]').onclick = () => edit(people);
    main.querySelector("[data-invite-manager]")?.addEventListener("click", () => edit(true, null, missing));
    main.querySelectorAll("[data-invitation]").forEach(button => {
      button.onclick = () => {
        const { email, revision } = rows[button.dataset.invitation];
        modal("Enviar convite?", `<p>Um novo código de acesso será enviado para <strong>${safe(email)}</strong>. Ele vale por 15 minutos e substitui o código anterior.</p>
          <div class="decision"><button data-action="close" autofocus>Voltar</button>
          <button class="primary" data-send>Enviar convite</button></div>`);
        const send = dialog.querySelector("[data-send]");
        send.onclick = async () => {
          send.disabled = true;
          try {
            const result = await request("admin/invitation", { email, revision });
            if (!send.isConnected) return;
            if (result.invited) {
              dialog.close();
              announce("Convite enviado.");
            } else feedback("Envio não confirmado. Atualize a lista e confira o serviço de e-mail.", dialog);
          } catch (error) {
            if (send.isConnected) feedback(explain(error), dialog);
          }
        };
      };
    });
    main.querySelectorAll("[data-manager]").forEach((button) => {
      button.onclick = () => {
        const { email, company } = rows[button.dataset.manager];
        const previous = managers.get(company) || undefined;
        modal(
          "Definir gerência da agenda?",
          `<p><strong>${safe(email)}</strong> terá acesso às fichas e agendas de ${safe(names.get(company))} e poderá conceder permissões à equipe.</p>
          <p>${previous
            ? "Esta pessoa substituirá " + safe(previous) + ". A conta anterior continuará suspensa."
            : data.online
              ? "Uma troca posterior exige suspender a gerência anterior."
              : "Esta escolha inicial é feita uma única vez."}</p>
          <div class="decision"><button data-action="close" autofocus>Voltar</button>
          <button class="primary" id="appoint-manager">Definir gerente</button></div>`,
        );
        const appoint = dialog.querySelector("#appoint-manager");
        appoint.onclick = async () => {
          if (busy) return;
          busy = appoint.disabled = true;
          try {
            const result = await request("admin/manager", { company, email, previous });
            if (!result?.ok) throw new Error();
            if (appoint.isConnected) dialog.close();
            announce("Gerência da agenda definida.");
            await refresh(true);
          } catch (error) {
            if (appoint.isConnected) feedback(explain(error), dialog);
          } finally {
            busy = appoint.disabled = false;
          }
        };
      };
    });
    main.querySelectorAll("[data-edit]").forEach((button) => {
      button.onclick = () => {
        const item = rows[button.dataset.edit];
        edit(people, item, fixed.includes(item.email) ? item.email : null);
      };
    });
  }

  function edit(people, item, fixed) {
    if (busy) return;
    const type = people ? "user" : "company";
    const title = people
      ? item
        ? "Editar usuário"
        : data.online ? "Enviar convite" : "Criar usuário"
      : item
        ? "Editar empresa"
        : "Criar empresa";
    modal(
      title,
      `<form class="stack account-form" id="${type}" method="post">
      ${
        people
          ? `
        <label>E-mail<input type="email" name="email" value="${safe(item?.email || fixed)}" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="200" required ${item || fixed ? "readonly" : ""}></label>
        <label>Empresa<select name="company" required>
            <option value="">Selecione a empresa</option>
            ${data.companies.map((c) => `<option value="${safe(c.key)}" ${data.online || item?.company === c.key ? "selected" : ""}>${safe(c.name)}</option>`).join("")}
        </select></label>
        <label>Permissão<select name="role" aria-describedby="role-help">
          <option value="reader" ${fixed ? "disabled" : ""}>Somente leitura</option>
          <option value="operator" ${fixed || item?.role === "operator" ? "selected" : ""}>Operação</option>
        </select><small id="role-help">${fixed
          ? "Após configurar o autenticador, esta pessoa poderá gerenciar a equipe, as conversas, as fichas e todas as agendas."
          : data.online
          ? "A operação permite alterar horários nas colunas concedidas. O acesso às fichas exige permissão de recepção ou gerência."
          : "Quem tem acesso de operação pode responder a clientes, editar e publicar conteúdo."}</small></label>
        ${data.online
          ? item ? "" : "<small>Vamos enviar um código de uso único por e-mail. Ele vale por 15 minutos. A pessoa cria a própria senha e configura seu autenticador.</small>"
          : passwordField(item ? "Nova senha (opcional)" : "Senha inicial", true, Boolean(item))}
        <label class="check"><input type="checkbox" name="active" ${item?.active === false ? "" : "checked"}>Permitir acesso à conta</label>`
          : `
        <label>Nome da empresa<input name="name" value="${safe(item?.name)}" maxlength="80" required></label>
        <label>Limite de respostas simuladas<input type="number" inputmode="numeric" name="limit" min="1" max="10000" value="${item?.limit ?? 100}" aria-describedby="limit-help" required>
          <small id="limit-help">Cada tentativa conta, mesmo quando a Lívia não consegue responder. Não há cobrança.</small></label>
        <label class="check"><input type="checkbox" name="summary" ${item?.summary ? "checked" : ""}>Mostrar resumo das mensagens</label>
        <div><label class="check"><input type="checkbox" name="paused" ${item?.paused ? "checked" : ""}>Pausar a simulação</label>
          <small>Ao retomar, a Lívia só responde a novas mensagens.</small></div>`
      }
      <button type="submit" class="primary">${item ? "Revisar alterações" : title}</button>
      <button type="button" data-action="close">Cancelar</button>
    </form>
    <section hidden class="account-review" aria-label="Revisão das alterações"></section>`,
    );
    const form = dialog.querySelector("form");
    const review = dialog.querySelector(".account-review");
    const heading = dialog.querySelector("#dialog-title");
    const submit = form.querySelector(".primary");
    prepareForm(form);
    function back() {
      review.hidden = true;
      form.hidden = false;
      heading.textContent = title;
      submit.focus();
    }
    function confirmEdit(body) {
      const changes = [];
      if (people) {
        if (item.company !== body.company)
          changes.push(
            "Empresa alterada para " +
              form.elements.company.selectedOptions[0].text +
              ".",
          );
        if (item.role !== body.role)
          changes.push(
            body.role === "reader"
              ? "Acesso limitado à leitura."
              : data.online
                ? "Operação nas colunas concedidas. Confira as permissões da agenda."
                : "Permissão para responder, editar e publicar.",
          );
        if (body.password) changes.push("A senha atual será substituída.");
        if (item.active !== body.active)
          changes.push(
            body.active ? "Acesso reativado." : "A pessoa perderá o acesso.",
          );
      } else {
        if (item.name !== body.name)
          changes.push("Novo nome da empresa — " + body.name);
        if (item.summary !== body.summary)
          changes.push(
            body.summary
              ? "Exibir o resumo das mensagens."
              : "Ocultar o resumo das mensagens.",
          );
        if (item.limit !== body.limit)
          changes.push(
            `Limite de tentativas na simulação de ${item.limit} para ${body.limit}.`,
          );
        if (item.paused !== body.paused)
          changes.push(
            body.paused
              ? "A Lívia deixará de responder na simulação."
              : "A Lívia poderá responder a novas mensagens na simulação.",
          );
        if (body.limit <= item.used && changes.length)
          changes.push(
            "O limite já foi atingido. A simulação ficará sem novas respostas.",
          );
      }
      if (!changes.length)
        return feedback("Não houve alterações para salvar.", dialog);
      heading.textContent = "Confirmar alterações?";
      review.innerHTML = `<strong>${safe(people ? item.email : item.name)}</strong>
        <ul>${changes.map((line) => `<li>${safe(line)}</li>`).join("")}</ul>
        <p>${people ? "As sessões desta pessoa serão encerradas." : "A pausa e o limite da simulação não alteram o WhatsApp."}</p>
        <button type="button" class="primary">Salvar alterações</button>
        <button type="button" data-back>Voltar à edição</button>`;
      const apply = review.querySelector(".primary");
      apply.onclick = () => save(body, apply);
      const cancel = review.querySelector("[data-back]");
      cancel.onclick = back;
      form.hidden = true;
      review.hidden = false;
      dialog.scrollTop = 0;
      cancel.focus();
    }
    form.onsubmit = (event) => {
      event.preventDefault();
      if (busy) return;
      dialog.querySelector(".error").textContent = "";
      const body = Object.fromEntries(new FormData(form));
      if (item) body.revision = item.revision;
      if (people) {
        body.active = form.elements.active.checked;
        if (!body.password) delete body.password;
      } else {
        body.name = body.name.trim();
        if (!body.name) {
          form.elements.name.focus();
          return feedback("Informe o nome da empresa.", dialog);
        }
        if (item) body.key = item.key;
        body.limit = Number(body.limit);
        body.paused = form.elements.paused.checked;
        body.summary = form.elements.summary.checked;
      }
      if (item) confirmEdit(body);
      else save(body, submit);
    };
    async function save(body, button) {
      if (busy || !dialog.open || !form.isConnected) return;
      busy = true;
      const original = button.textContent;
      button.textContent = "Salvando…";
      button.parentElement.inert = true;
      try {
        const result = await request("admin/" + type, body);
        if (!result?.ok) throw new Error();
        if (form.isConnected) dialog.close();
        await refresh(true);
        if (typeof result.invited === "boolean") {
          modal(result.invited ? "Convite enviado" : "Convite não confirmado",
            `<p>${result.invited
              ? "Confira com a pessoa se o código chegou. Após o primeiro acesso, atualize a lista e revise as permissões."
              : "A conta foi criada, mas o e-mail falhou. Confira o serviço de envio. Depois, peça à pessoa que solicite um código em Esqueci minha senha."}</p>
            <button class="primary" data-action="close" autofocus>Entendi</button>`);
        } else announce(people ? "Acesso salvo." : "Empresa salva.");
      } catch (error) {
        if (!form.isConnected || !dialog.open) return;
        button.parentElement.inert = false;
        if (item) back();
        const duplicate = people
          ? "Este e-mail já pode estar em uso. Confira a lista de usuários."
          : "Confira se já existe uma empresa com esse nome.";
        feedback(
          error.message === "409"
            ? item
              ? "Não foi possível salvar. Feche esta janela e atualize a lista para conferir os dados."
              : duplicate
            : explain(error),
          dialog,
        );
        if (!item) form.elements[people ? "email" : "name"].focus();
      } finally {
        busy = false;
        button.textContent = original;
        if (button.isConnected) button.parentElement.inert = false;
      }
    }
  }
  async function refresh(restoreFocus = false) {
    const id = ++seq;
    if (!data) main.innerHTML = skeleton("Carregando contas…");
    main.inert = true;
    main.setAttribute("aria-busy", "true");
    const action = main.querySelector('[data-action="refresh"]');
    if (action) action.textContent = "Atualizando…";
    try {
      const next = await request("admin");
      if (id !== seq) return;
      data = next;
      render();
    } catch (error) {
      if (id !== seq) return;
      if (!data) {
        main.innerHTML =
          '<h1>Administração</h1><p class="error" role="alert"></p><button>Atualizar</button>';
        main.querySelector("button").onclick = () => refresh(true);
      }
      feedback(
        data
          ? "Não foi possível atualizar. Você está vendo os últimos dados disponíveis. Confira sua conexão e atualize a lista."
          : explain(error),
      );
    } finally {
      if (id === seq) {
        if (action) action.textContent = "Atualizar";
        main.inert = false;
        main.removeAttribute("aria-busy");
        if (restoreFocus && !dialog.open)
          (main.querySelector('[data-action="refresh"]') || main).focus();
      }
    }
  }
  window.addEventListener("hashchange", () => {
    dialog.close();
    if (data) render();
    main.focus();
    window.scrollTo(0, 0);
  });
  refresh();
  setInterval(() => {
    if (!document.hidden) request("me").catch(() => {});
  }, 5000);
}
