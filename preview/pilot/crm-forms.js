import { recent } from "./agenda-link.js";
import { contactPhone, phoneCheck } from "./agenda-review.js";
import {
  announce,
  dialog,
  explain,
  feedback,
  modal,
  request,
  safe,
} from "./ui.js";

function options(pairs, current) {
  return pairs
    .map(
      ([value, title]) =>
        `<option value="${safe(value)}" ${value === current ? "selected" : ""}>${safe(title)}</option>`,
    )
    .join("");
}

function check(key, text, checked = false, extra = "") {
  return `<label class="ag-check"><input type="checkbox" name="${safe(key)}" ${checked ? "checked" : ""} ${extra}>${safe(text)}</label>`;
}

function input(key, title, value = "", attrs = "", wide = false) {
  return `<label${wide ? ' class="wide"' : ""}>${safe(title)}
    <input name="${safe(key)}" value="${safe(value)}" ${attrs}></label>`;
}

function note(key, title, value, max) {
  return `<label class="wide">${safe(title)}
    <textarea rows="2" name="${key}" maxlength="${max}">${safe(value)}</textarea></label>`;
}

function select(key, title, pairs, current, attrs = "", wide = false) {
  return `<label${wide ? ' class="wide"' : ""}>${safe(title)}
    <select name="${key}" ${attrs}>${options(pairs, current)}</select></label>`;
}

// Keep the operation ID on retry. A lost response may already have committed.
function panel(ctx, title, content, label, command, back) {
  modal(
    title,
    `<form autocomplete="off" class="stack">
    <div class="care-form">${content}</div>
    <footer class="decision">
      <button type="button" ${back ? "data-back" : 'data-action="close"'}>${back ? "Voltar" : "Cancelar"}</button>
      <button type="submit" class="primary">${label}</button>
    </footer></form>`,
  );
  const form = dialog.querySelector("form");
  if (back) form.querySelector("[data-back]").onclick = back;
  const save = form.querySelector(".primary");
  const key = crypto.randomUUID();
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (save.disabled) return;
    const data = new FormData(form);
    const cmd = command(data, form);
    if (!cmd) return;
    const { path = "crm", payload, selectId, saved } = cmd;
    save.disabled = form.inert = true;
    save.textContent = "Salvando…";
    try {
      const result = await request(path, { ...payload, key });
      if (!form.isConnected || !dialog.open) return;
      dialog.close();
      announce(saved);
      await ctx.reload(selectId === true ? (result.result?.id ?? result.id) : selectId);
    } catch (error) {
      if (!form.isConnected || !dialog.open) return;
      feedback(
        error.detail || error.conflict?.message || explain(error),
        dialog,
      );
    } finally {
      save.disabled = form.inert = false;
      save.textContent = label;
    }
  };
  return form;
}

function custom(field, person) {
  const name = "custom-" + field.id;
  const value = person.values[field.id] || "";
  const title =
    field.name + (field.visibility === "internal" ? " · interno" : "");
  if (field.type === "choice") {
    return select(
      name,
      title,
      [["", "Sem informação"], ...field.options.map((o) => [o, o])],
      value,
    );
  }
  const attrs = {
    birthday:
      'maxlength="10" inputmode="text" placeholder="Dia/mês ou dia/mês/ano"',
    text: 'maxlength="500"',
    number: 'maxlength="20" inputmode="decimal"',
  };
  return input(name, title, value, attrs[field.type]);
}

export function editProfile(ctx, person) {
  const query = ctx.query || "";
  const draft = person || {
    name: /^[\p{L} '-]{2,120}$/u.test(query) ? query : "",
    phone: /^\+?[\d\s()-]{8,32}$/.test(query) ? query : "",
  };
  const fields = ctx.crm.fields;
  const checkOwner = draft.provisional && draft.threadRevision && !draft.identityReview;
  const reviewOnly = ctx.contactPath === "contacts" && draft.provisional && draft.identityReview;
  const hasFollowup = ctx.contactPath === "contacts" && !draft.provisional &&
    !draft.conversation && draft.leads?.some((item) => item.action || item.returnBlocked);
  const form = panel(
    ctx,
    person ? "Editar ficha" : "Nova cliente",
    `
    ${input("name", "Nome completo", draft.name, 'maxlength="120" autofocus' + (draft.provisional ? "" : " required"), true)}
    ${input("phone", "Telefone com DDD", contactPhone(draft.phone), 'type="tel" minlength="8" maxlength="32" required')}
    ${
      person
        ? select(
            "kind",
            "Tipo de contato",
            [
              ["customer", "Cliente"],
              ["supplier", "Fornecedor"],
              ["personal", "Pessoal"],
              ["spam", "Spam"],
            ],
            draft.kind,
          )
        : ""
    }
    ${person ? input("origin", "Origem", draft.origin, 'maxlength="120"', true) : ""}
    ${note("preferences", "Preferências informadas", draft.preferences, 1000)}
    ${person ? note("summary", "Resumo do atendimento", draft.summary, 1200) : ""}
    ${person ? note("note", "Anotações internas", draft.note, 3000) : ""}
    ${person && fields.length ? `<h3 class="wide">Dados adicionais</h3>${fields.map((f) => custom(f, draft)).join("")}` : ""}
    ${hasFollowup ? '<p class="wide">Se você trocar o número, os retornos do telefone anterior serão cancelados. Confirme com a cliente antes de programar um novo retorno.</p>' : ""}
    ${draft.provisional ? `<p class="wide" data-register>${reviewOnly ? "Esta confirmação mantém a ficha provisória. Depois, use Vincular ficha se a cliente já estiver na Agenda." : "Confirme o nome e sobrenome da titular para liberar a ficha na Agenda. Se já houver cadastro, use Vincular ficha."}</p>` : ""}
    ${checkOwner ? `<div class="wide" data-confirm-owner>${check("verified", "Confirmei que o nome e o número pertencem à mesma pessoa", false, "")}</div>` : ""}
    ${draft.identityReview ? `<div class="wide"><p>A conversa trouxe outro nome. Confira a titular antes de liberar o atendimento.</p>${check("verified", "Confirmei a identidade da titular", false, "required")}</div>` : ""}
    <p class="wide" data-private hidden>Ao mudar o tipo de contato, as memórias deixam de ser usadas no atendimento.</p>
  `,
    person ? "Salvar ficha" : "Cadastrar",
    (data) => {
      if (!verify()) return;
      const base = {
        ...(reviewOnly ? {} : { name: data.get("name") }),
        phone: person && data.get("phone") === contactPhone(person.phone)
          ? person.phone : data.get("phone"),
        preferences: data.get("preferences"),
      };
      if (!person)
        return {
          path: ctx.contactPath || "agenda",
          payload: { op: "customer", ...base },
          selectId: true,
          saved: "Cliente cadastrada",
        };
      const values = Object.fromEntries(
        fields
          .map((f) => [f.id, data.get("custom-" + f.id)])
          .filter(([key, value]) => value !== (person.values[key] || "")),
      );
      return {
        payload: {
          op: "profile",
          id: person.id,
          version: person.version,
          ...base,
          values,
          fieldVersions: Object.fromEntries(
            fields.map((f) => [f.id, f.version]),
          ),
          previousValues: Object.fromEntries(
            Object.keys(values).map((k) => [k, person.values[k] || ""]),
          ),
          kind: data.get("kind"),
          origin: data.get("origin"),
          ...(person.threadRevision ? { threadRevision: person.threadRevision } : {}),
          verified: data.has("verified"),
          note: data.get("note"),
          summary: data.get("summary"),
        },
        selectId: person.id,
        saved: "Ficha atualizada",
      };
    },
  );
  const verify = phoneCheck(form, ctx.crm.customers, person, person ? null : (id) => {
    dialog.close();
    location.hash = "#clientes/" + encodeURIComponent(id);
  });
  if (person) {
    const kind = form.elements.kind;
    if (reviewOnly) {
      form.elements.namedItem("name").readOnly = true;
      form.elements.phone.readOnly = true;
    }
    const confirmOwner = () => {
      if (!checkOwner) return;
      const needed = kind.value === "customer" && !!form.elements.namedItem("name").value.trim();
      form.querySelector("[data-confirm-owner]").hidden = !needed;
      form.elements.verified.required = needed;
      form.elements.verified.checked = false;
    };
    if (checkOwner) {
      form.elements.namedItem("name").addEventListener("input", confirmOwner);
      form.elements.phone.addEventListener("input", confirmOwner);
    }
    kind.onchange = () => {
      confirmOwner();
      form.querySelector("[data-private]").hidden =
        kind.value === "customer" || person.kind !== "customer";
      if (person.provisional)
        form.querySelector("[data-register]").hidden =
          kind.value !== "customer";
    };
    kind.onchange();
  }
}

export function editField(ctx, field) {
  const fields = ctx.crm.fields;
  if (field === undefined && fields.length) {
    modal(
      "Campos da ficha",
      `<div class="stack">
      ${fields.map((f) => `<button type="button" data-field>${safe(f.name)} · ${f.visibility === "care" ? "Atendimento" : "Somente equipe"}</button>`).join("")}
      <div class="decision"><button data-action="close">Voltar</button>
      <button type="button" data-new class="primary" autofocus>Novo campo</button></div>
    </div>`,
    );
    dialog.querySelectorAll("[data-field]").forEach((button, i) => {
      button.onclick = () => editField(ctx, fields[i]);
    });
    dialog.querySelector("[data-new]").onclick = () => editField(ctx, null);
    return;
  }
  const draft = field || {};
  const form = panel(
    ctx,
    field ? "Editar campo" : "Novo campo",
    `
    ${input("name", "Nome do campo", draft.name, 'required maxlength="120" autofocus placeholder="Ex. Técnica"', true)}
    ${select(
      "type",
      "Formato",
      [
        ["text", "Texto"],
        ["number", "Número"],
        ["choice", "Escolha"],
        ["birthday", "Aniversário"],
      ],
      draft.type,
    )}
    ${select("unit", "Unidade para conferir o valor", [["", "Sem unidade"], ...["g", "kg", "mg", "cm", "mm", "ml", "m", "min"].map((u) => [u, u])], draft.unit || "")}
    ${input("days", "Validade em dias", draft.days, 'type="number" min="1" max="3650" placeholder="Opcional"')}
    ${note("options", "Opções, uma por linha", (draft.options || []).join("\n"), 6050)}
    ${input("purpose", "Para que serve", draft.purpose, 'required maxlength="320" placeholder="Ex. Orientar a manutenção"', true)}
    ${
      ctx.crm.services.length
        ? `<details class="wide">
      <summary>Serviços <span data-scope></span></summary>
      <p>Deixe todos desmarcados para aplicar a qualquer serviço.</p>
      ${ctx.crm.services.map((s) => check("service", s.name, draft.services?.includes(s.id), `value="${safe(s.id)}"`)).join("")}
    </details>`
        : ""
    }
    ${select(
      "visibility",
      "Visibilidade",
      [
        ["internal", "Somente equipe"],
        ["care", "Atendimento"],
      ],
      draft.visibility,
      "",
      true,
    )}
    <div class="wide" data-permissions>
      ${check("ask", "A Lívia pode perguntar", draft.ask)}
      ${check("fill", "Preencher pelo que a cliente contou", draft.fill)}
      ${check("use", "Usar o dado na resposta", draft.use)}
    </div>
    ${field ? '<p class="wide">Ao alterar o campo, os valores anteriores deixam de aparecer e precisam ser conferidos novamente.</p>' : ""}
  `,
    "Salvar campo",
    (data) => ({
      payload: {
        op: "field",
        id: field?.id,
        version: field?.version,
        name: data.get("name"),
        type: data.get("type"),
        unit: data.get("type") === "number" ? data.get("unit") || null : null,
        days: Number(data.get("days")) || null,
        options:
          data.get("type") === "choice"
            ? data
                .get("options")
                .split("\n")
                .map((v) => v.trim())
                .filter(Boolean)
            : [],
        services: data.getAll("service"),
        purpose: data.get("purpose"),
        visibility: data.get("visibility"),
        ask: data.has("ask"),
        fill: data.has("fill"),
        use: data.has("use"),
      },
      saved: "Campo salvo",
    }),
    fields.length ? () => editField(ctx) : null,
  );
  function update() {
    form.elements.unit.closest("label").hidden = form.elements.type.value !== "number";
    const choices = form.elements.type.value === "choice";
    const list = form.elements.options;
    list.closest("label").hidden = !choices;
    list.required = choices;
    const permissions = form.querySelector("[data-permissions]");
    permissions.hidden = form.elements.visibility.value !== "care";
    permissions
      .querySelectorAll("input")
      .forEach((el) => (el.disabled = permissions.hidden));
    const scope = form.querySelector("[data-scope]");
    if (scope) {
      const count = form.querySelectorAll('[name="service"]:checked').length;
      scope.textContent = count
        ? `· ${count} selecionado${count === 1 ? "" : "s"}`
        : "· Todos";
    }
  }
  form.onchange = update;
  update();
}

export function editLead(ctx, person, lead) {
  const services = ctx.crm.services.map((s) => [s.id, s.name]);
  const draft = lead || {};
  const amount =
    draft.cents == null ? "" : (draft.cents / 100).toFixed(2).replace(".", ",");
  const form = panel(
    ctx,
    lead ? "Editar oportunidade" : "Nova oportunidade",
    `
    <p class="wide">${safe(person.name || person.phone)}</p>
    ${person.contactStopped ? '<p class="wide">Número com restrição de contato. Não programe retorno.</p>' : ""}
    ${draft.returnBlocked ? '<p class="wide">O retorno foi cancelado. Para encerrar a oportunidade, escolha Encerrada e salve. Para manter o registro como está, clique em Cancelar.</p>' : ""}
    ${select("service", "Serviço de interesse", [["", "Escolher serviço"], ...services], draft.service, "autofocus required", true)}
    ${select(
      "stage",
      "Etapa",
      draft.returnBlocked ? [["", "Escolher etapa"], ["lost", "Encerrada"]] : [
        ["interest", "Demonstrou interesse"],
        ["quoted", "Recebeu orçamento"],
        ["requested", "Pediu retorno"],
        ["maintenance", "Manutenção a avaliar"],
        ["lost", "Encerrada"],
      ],
      draft.returnBlocked ? "" : draft.stage,
      "required",
    )}
    ${input("amount", "Orçamento em R$", amount, 'inputmode="decimal" placeholder="Ex. 180,00" pattern="[0-9]{1,7}([,.][0-9]{1,2})?"')}
    ${input("origin", "Origem", draft.origin || person.origin || "Recepção", 'maxlength="120" required', true)}
    ${input("objection", "Objeção informada", draft.objection, 'maxlength="500" placeholder="Opcional"', true)}
    ${input("action", "Próxima ação", draft.action, 'maxlength="500" placeholder="Ex. Retornar sobre a manutenção"', true)}
    ${input("due", "Data do retorno", draft.due, 'type="date"', true)}
    <p class="wide" data-hint>Preencha a próxima ação para criar uma pendência. Sem data, ela entra na fila de hoje.</p>
  `,
    "Salvar oportunidade",
    (data) => ({
      payload: {
        op: "lead",
        customer: person.id,
        ...(ctx.contactPath === "contacts" ? { customerVersion: person.version } : {}),
        id: lead?.id,
        version: lead?.version,
        service: data.get("service"),
        stage: data.get("stage"),
        origin: data.get("origin"),
        cents: data.get("amount")
          ? Math.round(Number(data.get("amount").replace(",", ".")) * 100)
          : null,
        objection: data.get("objection"),
        action: data.get("action") || "",
        due: data.get("due") || null,
      },
      selectId: person.id,
      saved: "Oportunidade salva",
    }),
  );
  function update() {
    const closed = form.elements.stage.value === "lost" || !!person.contactStopped;
    if (person.contactStopped && !draft.returnBlocked) {
      form.elements.stage.querySelector('[value="requested"]').disabled = true;
    }
    for (const key of ["action", "due"]) {
      const control = form.elements.namedItem(key);
      control.disabled = closed;
      control.closest("label").hidden = closed;
    }
    form.elements.namedItem("action").required =
      Boolean(form.elements.due.value) ||
      form.elements.stage.value === "requested";
    form.querySelector("[data-hint]").hidden = closed;
  }
  form.onchange = update;
  update();
}

export async function linkProfile(ctx, person) {
  const list = ctx.crm.customers.filter(
    (p) => p.kind === "customer" && !p.conversation && !p.provisional,
  );
  const refs = new Map();
  const describe = (p) =>
    [p.name || "Sem nome", p.phone, refs.get(p.id)].filter(Boolean).join(" · ");
  modal(
    "Vincular ficha",
    `<div class="stack">
    <p>Conversa de <strong>${safe(describe(person))}</strong></p>
    <label>Buscar ficha existente<input type="search" placeholder="Nome ou telefone" autofocus></label>
    <div class="stack" data-options></div></div>`,
  );
  const box = dialog.querySelector("[data-options]");
  const search = dialog.querySelector("input");
  box.setAttribute("role", "status");
  box.textContent = "Conferindo visitas da Agenda…";
  try {
    const data = await request("agenda");
    if (!box.isConnected || !dialog.open) return;
    for (const item of list) refs.set(item.id, recent(data, item));
  } catch (err) {
    if (box.isConnected && dialog.open) {
      box.innerHTML = `<p>${safe(explain(err))}</p><button type="button">Tentar novamente</button>`;
      box.querySelector("button").onclick = () => linkProfile(ctx, person);
    }
    return;
  }
  const clean = (text) =>
    text
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");
  function update() {
    const matches = list.filter((p) =>
      clean(describe(p)).includes(clean(search.value.trim())),
    );
    box.innerHTML =
      matches
        .map((p) => `<button type="button">${safe(describe(p))}</button>`)
        .join("") || "<p>Nenhuma ficha disponível com esses dados.</p>";
    box
      .querySelectorAll("button")
      .forEach((button, i) => (button.onclick = () => verify(matches[i])));
  }
  function verify(target) {
    panel(
      ctx,
      "Conferir vínculo",
      `
      <div class="wide"><small>Conversa</small><p>${safe(describe(person))}</p></div>
      <div class="wide"><small>Ficha da Agenda</small><p>${safe(describe(target))}</p></div>
      <p class="wide">Quem escreve poderá consultar e alterar os horários dessa ficha. As memórias provisórias ficarão inativas.</p>
      <div class="wide">${check("verified", "Confirmei que a conversa é da titular da ficha", false, "required autofocus")}</div>
    `,
      "Vincular ficha",
      (data) => ({
        payload: {
          op: "link",
          ...(person.threadRevision ? {
            threadRevision: person.threadRevision, verified: data.has("verified"),
          } : {}),
          sourceId: person.id,
          sourceVersion: person.version,
          id: target.id,
          version: target.version,
          conversation: person.conversation,
        },
        selectId: target.id,
        saved: "Conversa vinculada",
      }),
      () => linkProfile(ctx, person),
    );
  }
  search.oninput = update;
  update();
}
