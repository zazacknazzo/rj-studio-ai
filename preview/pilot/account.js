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
  explain,
  feedback,
} from "./ui.js";

function passwordField(title, fresh, optional = false) {
  return `<label>${title}
    <input type="password" name="password" id="password" ${optional ? "" : "required"}
    ${fresh ? 'minlength="12" autocomplete="new-password"' : 'autocomplete="current-password"'} maxlength="128">
    ${fresh ? "<small>Use de 12 a 128 caracteres.</small>" : ""}</label>`;
}

export function login() {
  let email = "";
  let busy = false;
  function show(mode, message = "") {
    const reset = mode === "reset";
    const forgot = mode === "forgot";
    const signIn = mode === "login";
    const submit = signIn
      ? "Entrar"
      : reset
        ? "Redefinir senha"
        : "Solicitar código";
    document.title = submit + " · Lívia";
    main.innerHTML = `<form class="stack" id="auth" method="post">
      <div>
        <h1>${signIn ? "Acesse sua conta" : "Recuperar acesso"}</h1>
        <p>${
          signIn
            ? "Entre para acompanhar o atendimento."
            : forgot
              ? "Informe o e-mail da sua conta para receber o código de acesso."
              : "Se a conta existir, consulte a pasta privada mail neste Mac. O código expira em 15 minutos."
        }</p>
      </div>
      ${message ? `<p class="hint" role="status">${safe(message)}</p>` : ""}
      <label>E-mail<input name="email" id="email" type="email" value="${safe(email)}" maxlength="200" autocomplete="username" required></label>
      ${reset ? '<label>Código de recuperação<input id="code" name="code" required autocomplete="one-time-code"></label>' : ""}
      ${forgot ? "" : passwordField(reset ? "Nova senha" : "Senha", reset)}
      <p role="alert" class="error"></p>
      <button class="primary">${submit}</button>
      <button type="button" data-step="${signIn ? "forgot" : "login"}">${signIn ? "Esqueci minha senha" : "Voltar para entrar"}</button>
      ${forgot ? '<button type="button" data-step="reset">Já tenho um código</button>' : ""}
    </form>
    <aside class="access-art status">
      <div class="voice">${Array.from(
        { length: 15 },
        (_, i) =>
          `<svg viewBox="0 0 300 130" preserveAspectRatio="none" aria-hidden="true">
        <path d="M-1 ${100 - i * 3} C80 ${120 - i * 7} 94 ${-65 + i * 9} 160 ${57 + i * 3} S246 ${138 - i * 8} 301 ${22 + i * 4}"/></svg>`,
      ).join("")}</div>
      <h2>Ambiente local</h2><p>Use apenas informações fictícias. As mensagens de teste ficam neste Mac.</p>
    </aside>`;
    const form = main.querySelector("form");
    form.querySelectorAll("[data-step]").forEach((button) => {
      button.onclick = () => {
        if (busy) return;
        email = form.elements.email.value;
        show(button.dataset.step);
        main.focus();
      };
    });
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (busy) return;
      const data = Object.fromEntries(new FormData(form));
      email = data.email.trim();
      if (reset) data.code = data.code.trim();
      busy = true;
      form.inert = true;
      try {
        const result = await request(mode, data);
        if (signIn) return startSession(result.token);
        if (forgot) show("reset");
        else show("login", "Senha alterada. Entre com a nova senha.");
      } catch (error) {
        feedback(
          reset && ["400", "401", "403", "422"].includes(error.message)
            ? "Confira o código e a nova senha. Solicite outro código se ele expirou."
            : explain(error),
        );
      } finally {
        busy = false;
        form.inert = false;
      }
    };
  }
  const message =
    route() === "expired"
      ? "Sua sessão terminou. Entre novamente."
      : route() === "uncertain"
        ? "Você saiu deste navegador. O servidor não confirmou a revogação da sessão."
        : "";
  history.replaceState(null, "", "/");
  show("login", message);
}

export function admin() {
  const tabs = { empresas: "Empresas", usuarios: "Usuários" };
  document.querySelector(".demo").textContent = "Administração · Sair";
  document.querySelector(".brand").href = "#empresas";
  let data;
  let busy = false;
  let seq = 0;
  function render() {
    const key = Object.hasOwn(tabs, route()) ? route() : "empresas";
    const people = key === "usuarios";
    const rows = people ? data.users : data.companies;
    const names = new Map(data.companies.map((c) => [c.key, c.name]));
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
        ${icon("add")}${people ? "Novo usuário" : "Nova empresa"}</button></div>
      <p class="intro">${
        people
          ? names.size
            ? "Cada pessoa tem acesso a uma empresa. Mudanças de acesso encerram a sessão atual."
            : 'Antes de criar usuários, <a href="#empresas">cadastre uma empresa</a>.'
          : "O limite conta as tentativas de geração da simulação, inclusive as que falharam. Sem cobrança."
      }</p>
      <div class="section-title"><h2>${rows.length} ${rows.length === 1 ? (people ? "conta" : "empresa") : people ? "contas" : "empresas"}</h2>
        <button data-action="refresh">Atualizar</button></div>
      <div class="panel admin">
        ${
          rows
            .map((item, i) => {
              const label = people ? item.email : item.name;
              const inactive = people ? !item.active : item.paused;
              const unavailable = !people && item.used == null;
              const badge = unavailable
                ? "Indisponível"
                : people
                  ? inactive
                    ? "Revogado"
                    : "Ativo"
                  : inactive
                    ? "Pausada"
                    : "Ativa";
              const detail = people
                ? item.role === "admin"
                  ? "Administrador da plataforma"
                  : `${item.role === "reader" ? "Leitura" : "Operação"} · ${safe(names.get(item.company))}`
                : `${item.used ?? "—"} de ${item.limit} tentativas${item.summary ? " · Com resumo" : ""}`;
              return `<div class="admin-row">
              <div><strong>${safe(label)}</strong>
              <p>${detail}</p>
              ${!people && item.used != null ? `<progress max="${item.limit}" value="${item.used}" aria-label="Uso de ${safe(label)}"></progress>` : ""}</div>
              <span class="tag ${inactive ? "caution" : ""}">${badge}</span>
              ${!unavailable && item.role !== "admin" ? `<button data-edit="${i}" aria-label="Editar ${safe(label)}">Editar</button>` : ""}
            </div>`;
            })
            .join("") ||
          `<div class="empty"><h2>${people ? "Nenhum usuário" : "Nenhuma empresa"}</h2>
          <p>${people ? "Aqui aparecerão as contas da sua equipe." : "Comece cadastrando uma empresa para criar os acessos da equipe."}</p></div>`
        }
      </div><p role="alert" class="error"></p>`;
    main.querySelector('[data-action="refresh"]').onclick = refresh;
    main.querySelector('[data-action$="-new"]').onclick = () => edit(people);
    main.querySelectorAll("[data-edit]").forEach((button) => {
      button.onclick = () => edit(people, rows[button.dataset.edit]);
    });
  }

  function edit(people, item) {
    const type = people ? "user" : "company";
    const title = people
      ? item
        ? "Editar usuário"
        : "Criar usuário"
      : item
        ? "Editar empresa"
        : "Criar empresa";
    modal(
      title,
      `<form class="stack" id="${type}" method="post">
      ${
        people
          ? `
        <label>E-mail<input type="email" name="email" value="${safe(item?.email)}" autocomplete="off" maxlength="200" required ${item ? "readonly" : ""}></label>
        <label>Empresa<select name="company" required>
            ${data.companies.map((c) => `<option value="${safe(c.key)}" ${item?.company === c.key ? "selected" : ""}>${safe(c.name)}</option>`).join("")}
        </select></label>
        <label>Permissão<select name="role">
          <option value="reader">Leitura</option>
          <option value="operator" ${item?.role === "operator" ? "selected" : ""}>Operação</option>
        </select><small>Operadores podem responder, alterar e publicar conteúdo.</small></label>
        ${passwordField(item ? "Nova senha (opcional)" : "Senha inicial", true, Boolean(item))}
        <label class="check"><input type="checkbox" name="active" ${item?.active === false ? "" : "checked"}>Acesso ativo</label>
        <small>Desmarque para revogar o acesso.</small>`
          : `
        <label>Nome da empresa<input name="name" value="${safe(item?.name)}" maxlength="80" required></label>
        <label>Limite de tentativas<input type="number" name="limit" min="1" max="10000" value="${item?.limit ?? 100}" required></label>
        <label class="check"><input type="checkbox" name="summary" ${item?.summary ? "checked" : ""}>Resumo de mensagens</label>
        <label class="check"><input type="checkbox" name="paused" ${item?.paused ? "checked" : ""}>Pausar automação</label>
        <small>Ao retomar, a Lívia atende apenas novas mensagens.</small>`
      }
      <button class="primary">${item ? "Salvar alterações" : title}</button>
    </form>`,
    );
    const form = dialog.querySelector("form");
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (busy) return;
      const body = Object.fromEntries(new FormData(form));
      if (item) body.revision = item.revision;
      if (people) {
        body.active = form.elements.active.checked;
        if (!body.password) delete body.password;
      } else {
        if (item) body.key = item.key;
        body.limit = Number(body.limit);
        body.paused = form.elements.paused.checked;
        body.summary = form.elements.summary.checked;
      }
      busy = true;
      form.inert = true;
      try {
        await request("admin/" + type, body);
        dialog.close();
        announce(people ? "Acesso salvo." : "Empresa salva.");
        await refresh();
      } catch (error) {
        feedback(
          error.message === "409"
            ? "Registro existente ou alterado. Feche a janela e use Atualizar para revisar."
            : explain(error),
          dialog,
        );
      } finally {
        busy = false;
        form.inert = false;
      }
    };
  }
  async function refresh() {
    const id = ++seq;
    main.inert = true;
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
        main.querySelector("button").onclick = refresh;
      }
      feedback(explain(error));
    } finally {
      if (id === seq) main.inert = false;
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
