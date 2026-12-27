import {
  main,
  dialog,
  request,
  route,
  icon,
  modal,
  safe,
  explain,
  feedback,
  announce,
  skeleton,
} from "./ui.js";

import { catalog, describe, mountCatalog } from "./services.js";

const labels = {
  servicos: "Serviços",
  conhecimento: "Conhecimento",
  personalidade: "Personalidade",
};
const categories = {
  service: "Serviços",
  price: "Preços",
  hours: "Horários",
  policy: "Regras de atendimento",
  other: "Outras informações",
};
const tones = {
  acolhedor: "Acolhedor",
  elegante: "Elegante",
  direto: "Direto",
  adaptavel: "Adaptável",
};
const lengths = {
  curta: "Curta",
  adaptavel: "Adaptável",
  detalhada: "Detalhada",
};
const emojis = { nenhum: "Nenhum", poucos: "Poucos", adaptavel: "Adaptável" };
const options = (values, chosen) =>
  Object.entries(values)
    .map(
      ([key, label]) =>
        `<option value="${key}" ${chosen === key ? "selected" : ""}>${label}</option>`,
    )
    .join("");
const optionsField = (id, label, values, selected) =>
  `<label>${label}<select id="${id}" name="${id}">${options(values, selected)}</select></label>`;
const textField = (id, label, value, max, example, rows = 3) =>
  `<label>${label}<textarea id="${id}" name="${id}" rows="${rows}" maxlength="${max}"
    placeholder="${safe(example)}">${safe(value)}</textarea></label>`;

let state, draft, loading, busy, writable, conflict;
let search = "",
  group = "";
const visible = () => main.isConnected && Object.hasOwn(labels, route());
const active = () =>
  state.versions.find((v) => v.version === state.active)?.document;
const different = (a, b) => JSON.stringify(a) !== JSON.stringify(b);
const dirty = () => state && different(draft, state.draft);

export const hasChanges = () => Boolean(dirty() || busy);

export async function studio(key, allowed, revision) {
  if (state && writable !== allowed) {
    if (dialog.open && main.querySelector(".studio")) dialog.close();
    state = draft = conflict = undefined;
    main.replaceChildren();
  }
  // Conversation polling and hash navigation must not replace an editor in use.
  if (main.querySelector(".studio")?.id === key) {
    if (!busy && state && revision > state.revision) {
      if (!writable && dialog.open) return;
      if (!writable) {
        main.replaceChildren();
        return studio(key, allowed, revision);
      }
      conflict = true;
      main.querySelector("#conflict").hidden = false;
    }
    return;
  }
  writable = allowed;
  const cached = state && revision != null && state.revision === revision;
  if (!state || (!cached && !busy && !dirty() && !conflict)) {
    main.innerHTML = skeleton("Carregando " + labels[key].toLowerCase() + "…");
    if (loading) return;
    loading = true;
    try {
      adopt(await request("config"));
    } catch (error) {
      if (visible()) {
        main.innerHTML = `<h1>${labels[route()]}</h1><p role="alert">${safe(explain(error))}</p>
          <button>Tentar novamente</button>`;
        main.querySelector("button").onclick = () => studio(route(), writable);
      }
      return;
    } finally {
      loading = false;
    }
  }
  render();
}

function adopt(result) {
  if (
    !result?.draft?.personality ||
    !Array.isArray(result.draft.items) ||
    !result.versions?.some((v) => v.version === result.active && v.document)
  )
    throw new Error("unconfirmed");
  draft = structuredClone(result.draft);
  state = result;
  conflict = false;
}

const normalize = (value) =>
  value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const sameEntry = (a, b) =>
  a.category === b.category && a.topic.toLowerCase() === b.topic.toLowerCase();
const fieldNames = {
  tone: "Tom de voz",
  length: "Tamanho da resposta",
  emojis: "Emojis",
  strategy: "Orientações",
  expressions: "Expressões",
  examples: "Exemplos de conversa",
};
const examples = {
  acolhedor:
    "Claro! Vai ser um prazer ajudar. Qual dia seria melhor para você?",
  direto: "Qual dia você prefere?",
  elegante: "Com prazer. Poderia me dizer qual seria o melhor dia para você?",
  adaptavel: "Posso ajudar, sim. Você já tem algum dia em mente?",
};
const prompts = {
  service: [
    "Nome do serviço",
    "Ex. Consultoria de estilo",
    "O que está incluído?",
    "Conte para quem é o serviço, como funciona e quanto tempo dura.",
  ],
  price: [
    "Serviço ou produto",
    "Ex. Consultoria de estilo",
    "Preço e condições",
    "Ex. R$ 120 por pessoa. Inclui uma avaliação inicial.",
  ],
  hours: [
    "Assunto",
    "Ex. Atendimento aos sábados",
    "Dias e horários",
    "Ex. Aos sábados, das 9h às 13h, com hora marcada.",
  ],
  policy: [
    "Assunto",
    "Ex. Cancelamento",
    "Como funciona?",
    "Ex. Avise com pelo menos 24 horas de antecedência.",
  ],
  other: [
    "Assunto",
    "Ex. Formas de pagamento",
    "O que a Lívia deve informar?",
    "Ex. Aceitamos Pix e cartão de débito.",
  ],
};
const heading = (persona) =>
  persona
    ? "Ajuste a forma como a Lívia conversa com os clientes."
    : "Organize o que a Lívia pode informar sobre sua empresa.";
let focusAfter;
function render() {
  if (!visible()) return;
  const page = route();
  const persona = page === "personalidade";
  const services = page === "servicos";
  main.innerHTML = `<div class="studio" id="${page}">
    <div class="heading"><h1>${labels[page]}</h1>
      <button data-action="versions">${icon("time")} Histórico</button>
    </div>
    <p class="intro">${writable ? (services ? "Defina o que a Lívia pode oferecer e quanto cobrar." : heading(persona)) : "Somente leitura. Consulte o conteúdo em uso e as alterações salvas."}</p>
    <div class="versions">
      <span id="draft-status" role="status"></span>
      <button data-action="current">Ver conteúdo em uso</button>
      ${writable ? '<button data-action="preview">Prévia</button>' : ""}
    </div>
    <div class="error" role="alert"></div>
    <div id="conflict" ${conflict ? "" : "hidden"} class="hint" role="alert">O conteúdo mudou em outra sessão. Seu texto continua aqui. Compare as alterações antes de continuar.
      <button data-action="compare">Comparar alterações</button></div>
    <div class="${persona ? "studio-columns" : "knowledge"}">
      ${services ? catalog(draft, writable) : persona ? personality() : knowledge()}
    </div>
    <div class="publish-bar" hidden>
      <div><strong id="changed-areas"></strong>
      <p>Serviços, Personalidade e Conhecimento são publicados juntos.</p></div>
      <div class="publish-actions">
        ${writable ? '<button data-action="save">Salvar rascunho</button>' : ""}
        <button data-action="publish" class="primary">${writable ? "Revisar publicação" : "Ver alterações"}</button>
      </div>
    </div>
  </div>`;
  if (services)
    mountCatalog(
      draft,
      active(),
      writable,
      (index, service) => {
        draft.services ??= [];
        if (index === null) draft.services.unshift(service);
        else draft.services[index] = service;
        focusAfter = `[data-catalog="edit"][data-index="${index ?? 0}"]`;
        render();
        announce("Alteração no rascunho. Salve ao terminar.");
      },
      guardForm,
    );
  else if (!persona) showItems();
  else if (!writable) {
    const settings = main.querySelector("fieldset");
    settings.disabled = false;
    settings
      .querySelectorAll("select,textarea")
      .forEach((field) => (field.disabled = true));
  }
  sync();
  main.querySelector(".studio").inert = !!busy;
  if (focusAfter) {
    const target =
      main.querySelector(focusAfter) || main.querySelector("#search");
    focusAfter = null;
    if (target) {
      const details = target.closest("details");
      if (details) details.open = true;
      target.focus();
      target.scrollIntoView({ block: "center" });
    }
  }
}

// Tab can leave a field partially under the sticky review bar or a dialog edge.
function keepFieldVisible(field) {
  requestAnimationFrame(() => {
    if (!field.isConnected || field !== document.activeElement) return;
    const rect = field.getBoundingClientRect();
    const frame = field.closest("dialog")?.getBoundingClientRect();
    const bar = main.querySelector(".publish-bar:not([hidden])");
    const bottom =
      frame?.bottom ??
      Math.min(innerHeight, bar?.getBoundingClientRect().top ?? innerHeight);
    if (rect.bottom > bottom - 8 || rect.top < (frame?.top ?? 0) + 8)
      field.scrollIntoView({ block: "center" });
  });
}
document.addEventListener("focusin", ({ target }) => {
  if (visible() && target.matches("textarea, input, select"))
    keepFieldVisible(target);
});

function sync() {
  const status = main.querySelector("#draft-status");
  if (!status) return;
  const changedVoice = different(draft.personality, active().personality);
  const changedItems = different(draft.items, active().items);
  const changedServices = different(draft.services, active().services);
  const unpublished = changedVoice || changedItems || changedServices;
  const unsaved = dirty();
  const text = unsaved
    ? "Alterações não salvas"
    : unpublished
      ? "Rascunho salvo · ainda sem publicar"
      : "Em uso";
  if (status.textContent !== text) status.textContent = text;
  status.className = "tag" + (unpublished || unsaved ? " caution" : "");
  const bar = main.querySelector(".publish-bar");
  const wasHidden = bar.hidden;
  bar.hidden = !(unpublished || unsaved);
  main.querySelector("[data-action=current]").hidden = !unpublished;
  const focused = document.activeElement;
  if (wasHidden && !bar.hidden && focused?.closest(".studio"))
    keepFieldVisible(focused);
  bar.querySelector("#changed-areas").textContent = changedServices
    ? changedVoice || changedItems
      ? "Alterações em várias áreas"
      : "Serviços alterados"
    : changedVoice && changedItems
      ? "Mudanças nas duas áreas"
      : changedVoice
        ? "Personalidade alterada"
        : changedItems
          ? "Conhecimento alterado"
          : "Rascunho igual à publicação";
  bar.querySelector("[data-action=publish]").hidden = !unpublished;
  const save = bar.querySelector("[data-action=save]");
  if (save) save.hidden = !unsaved;
  const illustration = main.querySelector("#illustration");
  const tone = draft.personality.tone;
  if (illustration && illustration.dataset.tone !== tone) {
    illustration.dataset.tone = tone;
    illustration.innerHTML = `<h2>Como soa na conversa</h2>
      <p>Exemplo ilustrativo</p>
      <div class="question">Queria marcar uma visita. Pode me ajudar?</div>
      ${[tone, tone === "direto" ? "acolhedor" : "direto"].map((key, i) => `<div class="answer"><strong>${tones[key]}${i ? "" : " · sua escolha"}</strong><p>${examples[key]}</p></div>`).join("")}`;
  }
}

const turns = (e) => [e, ...(e.continuation || [])];
const conversation = (e) =>
  turns(e)
    .map((t) => t.customer + " → " + t.response)
    .join("\n");
function personality() {
  const p = draft.personality;
  return `<section class="panel voice-settings">
    <fieldset class="stack" ${writable ? "" : "disabled"}>
      <legend>Jeito de conversar</legend>
      <div class="fields">
        ${optionsField("tone", "Tom de voz", tones, p.tone)}
        ${optionsField("length", "Tamanho", lengths, p.length)}
        ${optionsField("emojis", "Emojis", emojis, p.emojis)}
      </div>
      <button class="tone-link" type="button" data-action="tones">Comparar tons ${icon("right")}</button>
      ${textField("strategy", "Como conduzir o atendimento", p.strategy, 1800, "Ex. Pergunte o que a pessoa procura antes de sugerir um serviço.", 4)}
      <details ${p.expressions ? "open" : ""}><summary>Expressões para usar ou evitar</summary>
      ${textField("expressions", "Preferências de linguagem", p.expressions, 600, "Ex. Prefira “você” e evite abreviações.", 3)}</details>
    </fieldset>
    <div class="section-title"><h2>Exemplos de conversa</h2>
      ${writable ? `<button id="add-example" data-action="example-new" ${p.examples.length >= 12 ? "disabled" : ""}>${icon("add")} Exemplo</button>` : ""}</div>
    ${
      p.examples
        .map(
          (pair, i) => `<article class="record"><div>${turns(pair)
            .map(
              (t) =>
                `<small>Cliente</small><p>${safe(t.customer)}</p><small>Lívia</small><p>${safe(t.response)}</p>`,
            )
            .join("")}</div>
    ${writable ? `<button data-example="${i}" aria-label="Editar exemplo ${i + 1}">Editar</button>` : ""}</article>`,
        )
        .join("") ||
      '<p>Mostre como responder a uma pergunta frequente. Guarde preços e condições em <a href="#servicos">Serviços</a>.</p>'
    }
    ${p.examples.length >= 12 ? "<p>Você já tem 12 exemplos. Edite ou remova um para incluir outro.</p>" : ""}
  </section><aside id="illustration"></aside>`;
}

function knowledge() {
  return `<section class="panel library">
    <div class="section-title"><h2>Informações da empresa</h2>
      ${writable ? `<button class="primary" data-action="item-new" ${draft.items.length >= 100 ? "disabled" : ""}>${icon("add")} Adicionar</button>` : ""}
    </div>
    ${draft.items.length >= 100 ? "<p>Limite de 100 informações. Edite ou remova uma para incluir outra.</p>" : ""}
    ${draft.services != null ? '<p>Edite preços e serviços em <a href="#servicos">Serviços</a>. Os registros antigos abaixo ficam apenas para revisão.</p>' : ""}
    <div class="filters">
      <label class="search">${icon("search")}<input id="search" type="search" placeholder="Buscar assunto ou preço" aria-label="Buscar no conhecimento" value="${safe(search)}"></label>
      <select id="filter" aria-label="Categoria"><option value="">Todas as categorias</option>${options(categories, group)}</select>
    </div>
    <div id="records"></div>
  </section>`;
}

function showItems() {
  const groups = new Map();
  const words = normalize(search.trim()).split(/\s+/);
  draft.items.forEach((item, i) => {
    const key = item.topic.toLowerCase();
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push({ item, i });
  });
  const renderRow = ({ item, i }) => {
    const current = active().items.find((a) => sameEntry(a, item));
    const changed = different(current, item);
    return `<div class="fact">
      <div><small>${categories[item.category]}</small>
      ${changed ? `<span class="pending-label">${current ? "Alteração" : "Inclusão"} no rascunho</span>` : ""}
      <p>${safe(item.statement)}</p></div>
      ${writable ? `<button data-item="${i}" aria-label="Editar ${categories[item.category]} · ${safe(item.topic)}">Editar</button>` : ""}
    </div>`;
  };
  main.querySelector("#records").innerHTML =
    [...groups.values()]
      .map((entries) => {
        const corpus = normalize(
          entries
            .map(({ item }) =>
              [item.topic, item.statement, categories[item.category]].join(" "),
            )
            .join(" "),
        );
        if (!words.every((word) => corpus.includes(word))) return "";
        const list = entries.filter(
          ({ item }) => !group || item.category === group,
        );
        if (!list.length) return "";
        return `<article class="topic"><h3>${safe(list[0].item.topic)}</h3>${list.map(renderRow).join("")}</article>`;
      })
      .join("") ||
    (draft.items.length
      ? '<div class="empty"><h3>Nenhum resultado</h3><p>Tente outra palavra ou escolha outra categoria.</p><button data-action="clear">Limpar filtros</button></div>'
      : `<div class="empty">${icon("conhecimento")}<h3>${writable ? "Adicione a primeira informação" : "Nenhuma informação cadastrada"}</h3>
     <p>${writable ? "Comece com algo que os clientes perguntam, como o horário de sábado." : "As informações da empresa aparecerão aqui."}</p></div>`);
}

function showChanges(target, version) {
  const base = active(),
    p = target.personality;
  const format = (field, value) =>
    field === "examples"
      ? value.map(conversation).join("\n")
      : ({ tone: tones, length: lengths, emojis }[field]?.[value] ?? value);
  const row = (name, from, to, selector) => `<section class="difference">
     <div><strong>${safe(name)}</strong>${selector && !version && writable ? `<button data-return="${selector}" aria-label="Alterar ${safe(name)}">Alterar</button>` : ""}</div>
     <p><small>Em uso</small>${safe(from) || "Sem conteúdo"}</p>
     <p><small>Após publicar</small>${safe(to) || "Sem conteúdo"}</p>
    </section>`;
  const voice = Object.keys(fieldNames)
    .map((field) =>
      different(p[field], base.personality[field])
        ? row(
            fieldNames[field],
            format(field, base.personality[field]),
            format(field, p[field]),
            field === "examples"
              ? p.examples.length
                ? "[data-example='0']"
                : "#add-example"
              : "#" + field,
          )
        : "",
    )
    .join("");
  const content =
    target.items
      .map((item, i) => {
        const old = base.items.find((a) => sameEntry(a, item));
        return different(item, old)
          ? row(
              categories[item.category] + " · " + item.topic,
              old?.statement,
              item.statement,
              `[data-item='${i}']`,
            )
          : "";
      })
      .join("") +
    base.items
      .filter((item) => !target.items.some((a) => sameEntry(a, item)))
      .map((item) =>
        row(
          "Remover · " + categories[item.category] + " · " + item.topic,
          item.statement,
          "Removido",
        ),
      )
      .join("");
  const services =
    (target.services || [])
      .map((s, i) => {
        const old = base.services?.find((o) => o.id === s.id);
        return different(s, old)
          ? row(
              s.name,
              describe(old),
              describe(s),
              `[data-catalog='edit'][data-index='${i}']`,
            )
          : "";
      })
      .join("") +
    (base.services || [])
      .filter((s) => !target.services?.some((t) => t.id === s.id))
      .map((s) => row(s.name, describe(s), "Removido"))
      .join("");
  const optionsChanged =
    p.price_style !== base.personality.price_style ||
    p.response_mode !== base.personality.response_mode;
  modal(
    version
      ? "Restaurar publicação?"
      : writable
        ? "Revisar publicação"
        : "Alterações no rascunho",
    `
    <p>Serviços, Personalidade e Conhecimento são publicados juntos. ${version ? "Essa publicação também substitui o rascunho atual." : "Até a publicação, a Lívia continua usando o conteúdo anterior."}</p>
    <div class="changes"><h3>Personalidade</h3>${voice || (!optionsChanged ? "<p>Sem alterações.</p>" : "")}
    ${optionsChanged ? "<p>O formato das respostas e dos preços pode mudar nesta publicação.</p>" : ""}
    <h3>Serviços</h3>
    ${base.services == null && target.services != null ? "<p>Somente os serviços ativos do catálogo serão usados. Os registros antigos de serviços e preços serão mantidos para revisão, fora das respostas.</p>" : ""}
    ${base.services != null && target.services == null ? "<p>Restaura a versão anterior ao catálogo e os preços do Conhecimento.</p>" : ""}
    ${services || "<p>Sem alterações nos serviços.</p>"}
    <h3>Conhecimento</h3>${content || (different(base.items, target.items) ? "<p>Ordem das informações alterada.</p>" : "<p>Sem alterações.</p>")}</div>
    <div class="decision"><button data-action="close" autofocus>${writable ? "Cancelar" : "Fechar revisão"}</button>
    ${writable ? `<button class="primary" id="apply">${version ? "Confirmar restauração" : "Confirmar publicação"}</button>` : ""}</div>`,
  );
  dialog.querySelectorAll("[data-return]").forEach(
    (button) =>
      (button.onclick = () => {
        dialog.close();
        focusAfter = button.dataset.return;
        const page = focusAfter.startsWith("[data-catalog")
          ? "servicos"
          : focusAfter.startsWith("[data-item")
            ? "conhecimento"
            : "personalidade";
        if (page === "conhecimento") search = group = "";
        if (route() === page) render();
        else location.hash = page;
      }),
  );
  if (writable)
    dialog.querySelector("#apply").onclick = () =>
      save(version ? "restore" : "publish", Number(version));
}

function guardForm(form) {
  let original;
  const changed = () => original !== JSON.stringify([...new FormData(form)]);
  form.addEventListener("input", () =>
    form.toggleAttribute("data-edited", changed()),
  );
  dialog.oncancel = (event) => {
    if (!form.isConnected || !changed()) return;
    event.preventDefault();
    if (dialog.querySelector("#undo-exit"))
      return dialog.querySelector("#undo-exit").click();
    const removal = dialog.querySelector("#removal");
    if (removal) removal.remove();
    form.hidden = true;
    form.insertAdjacentHTML(
      "afterend",
      `<section id="exit-edit"><p>Descartar as alterações desta edição?</p>
      <div class="decision"><button id="undo-exit">Continuar editando</button>
      <button id="discard-edit" class="danger">Descartar</button></div></section>`,
    );
    dialog.querySelector("#undo-exit").focus();
    dialog.querySelector("#undo-exit").onclick = () => {
      dialog.querySelector("#exit-edit").remove();
      form.hidden = false;
      form.querySelector("input,textarea").focus();
    };
    dialog.querySelector("#discard-edit").onclick = () => dialog.close();
  };
  dialog.addEventListener(
    "close",
    () => {
      dialog.oncancel = null;
    },
    { once: true },
  );
  original = JSON.stringify([...new FormData(form)]);
}

function editRecord(example, index) {
  const list = example ? draft.personality.examples : draft.items;
  const record = list[index];
  modal(
    example
      ? record
        ? "Editar exemplo"
        : "Novo exemplo"
      : record
        ? "Editar informação"
        : "Adicionar informação",
    `<form id="${example ? "example" : "item"}" class="stack" method="post">
      ${
        example
          ? `
        ${textField("customerExample", "Mensagem do cliente", record?.customer, 600, "Queria tirar uma dúvida", 2)}
        ${textField("response", "Resposta da Lívia", record?.response, 800, "Claro! O que você gostaria de saber?")}
        <button type="button" id="add-turn">${icon("add")} Continuar conversa</button>`
          : `${optionsField("category", "Categoria", draft.services == null || record ? categories : { hours: categories.hours, policy: categories.policy, other: categories.other }, record?.category)}
        <label>Título<input id="topic" name="topic" value="${safe(record?.topic)}" maxlength="100"
          placeholder="Ex. Entrega expressa" required></label>
        ${textField(
          "statement",
          "Informação",
          record?.statement,
          500,
          "Inclua os detalhes e as condições que a Lívia pode compartilhar.",
          5,
        )}`
      }
      <small>Esta alteração fica no rascunho. Salve ou publique ao terminar.</small>
      <button class="primary">${record ? "Aplicar ao rascunho" : "Adicionar"}</button>
      ${record ? '<button type="button" class="danger" data-action="remove">Remover do rascunho</button>' : ""}
    </form>`,
  );
  const form = dialog.querySelector("form");
  if (example) {
    const add = form.querySelector("#add-turn");
    let serial = 0;
    const update = () => {
      add.disabled = form.querySelectorAll(".extra-turn").length >= 12;
      form.dispatchEvent(new Event("input"));
    };
    const append = (t) => {
      serial++;
      const fieldset = document.createElement("fieldset");
      fieldset.className = "stack extra-turn";
      fieldset.innerHTML = `<legend>Continuação</legend>
        ${textField("customer" + serial, "Mensagem do cliente", t?.customer, 600, "", 2)}
        ${textField("response" + serial, "Resposta da Lívia", t?.response, 800, "", 2)}
        <button type="button" class="danger">Remover turno</button>`;
      fieldset
        .querySelectorAll("textarea")
        .forEach((el) => (el.required = true));
      fieldset.querySelector("button").onclick = () => {
        fieldset.remove();
        update();
        add.focus();
      };
      add.before(fieldset);
      return fieldset;
    };
    record?.continuation?.forEach(append);
    add.disabled = form.querySelectorAll(".extra-turn").length >= 12;
    add.onclick = () => {
      append().querySelector("textarea").focus();
      update();
    };
  }
  form.querySelectorAll("textarea").forEach((input) => (input.required = true));
  if (!example) {
    const { category, topic, statement } = form.elements;
    const update = () => {
      const [a, b, c, d] = prompts[category.value];
      topic.closest("label").firstChild.textContent = a;
      statement.closest("label").firstChild.textContent = c;
      topic.placeholder = b;
      statement.placeholder = d;
      const related = category.value === "price";
      const note = dialog.querySelector("#price-hint");
      note.hidden = !related;
    };
    form
      .querySelector("label")
      .insertAdjacentHTML(
        "afterend",
        '<small id="price-hint">Use o mesmo nome do serviço para mostrar o preço e as condições juntos.</small>',
      );
    if (
      !record &&
      group &&
      [...category.options].some((o) => o.value === group)
    )
      category.value = group;
    category.onchange = update;
    update();
  }
  guardForm(form);
  form.querySelector("input, textarea, select").focus();
  form.onsubmit = (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    for (const name in values) {
      values[name] = values[name].trim();
      if (!values[name]) {
        form.elements[name].focus();
        return feedback("Preencha este campo para continuar.", dialog);
      }
    }
    const next = example
      ? { customer: values.customerExample, response: values.response }
      : values;
    if (
      !example &&
      !/[a-z0-9]{3}/.test(
        next.topic.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, ""),
      )
    ) {
      form.elements.topic.focus();
      return feedback(
        "Inclua no título uma palavra com pelo menos três letras ou números.",
        dialog,
      );
    }
    if (
      !example &&
      list.some(
        (item) =>
          item !== record &&
          item.topic.toLowerCase() === next.topic.toLowerCase() &&
          item.category === next.category,
      )
    ) {
      form.elements.topic.focus();
      return feedback(
        "Esse título já existe na categoria. Edite o item existente ou escolha outro título.",
        dialog,
      );
    }
    if (example) {
      const extra = [...form.querySelectorAll(".extra-turn")].map((turn) => ({
        customer: turn.elements[0].value.trim(),
        response: turn.elements[1].value.trim(),
      }));
      if (extra.length) next.continuation = extra;
    }
    if (record) list[index] = next;
    else list.unshift(next);
    if (!record && !example) search = group = "";
    focusAfter = example
      ? `[data-example="${index ?? 0}"]`
      : `[data-item="${index ?? 0}"]`;
    dialog.close();
    render();
    announce("Alteração no rascunho. Salve ao terminar.");
  };
  if (record)
    form.querySelector("[data-action=remove]").onclick = () => {
      form.hidden = true;
      form.insertAdjacentHTML(
        "afterend",
        `<section id="removal"><p>Remover ${example ? "este exemplo" : safe(record.topic) + " (" + categories[record.category].toLowerCase() + ")"} do rascunho? A mudança só entra em uso após a publicação.</p>
        <div class="decision"><button type="button" id="keep">Voltar</button>
        <button type="button" class="danger" id="delete">Remover</button></div></section>`,
      );
      dialog.querySelector("#keep").focus();
      dialog.querySelector("#keep").onclick = () => {
        dialog.querySelector("#removal").remove();
        form.hidden = false;
        form.querySelector("[data-action=remove]").focus();
      };
      dialog.querySelector("#delete").onclick = () => {
        list.splice(index, 1);
        dialog.close();
        render();
        announce("Removido do rascunho.");
      };
    };
}

function inspect(doc) {
  const p = doc.personality;
  return `<div class="inspect"><h3>Personalidade</h3>
    <p>${tones[p.tone]} · Resposta ${lengths[p.length].toLowerCase()} · Emojis · ${emojis[p.emojis]}</p>
    <p>${safe(p.strategy)}</p><p>${safe(p.expressions)}</p>
    ${p.examples.map((e) => `<p>${safe(conversation(e))}</p>`).join("")}
    <h3>Serviços</h3>
    ${doc.services?.map((s) => `<p>${safe(describe(s))}</p>`).join("") || "<p>Sem serviços cadastrados.</p>"}
    <h3>Conhecimento</h3>
    ${doc.services != null ? "<p>Preços e serviços nesta seção são apenas registros antigos para revisão.</p>" : ""}
    ${doc.items.map((item) => `<p><small>${categories[item.category]}</small> · <b>${safe(item.topic)}</b><br>${safe(item.statement)}</p>`).join("") || "<p>Sem itens.</p>"}
  </div>`;
}

function versions() {
  modal(
    "Histórico de publicações",
    [...state.versions]
      .sort((a, b) => b.version - a.version)
      .map(
        (v) =>
          `<div class="version"><details><summary>${v.version === state.active ? "Em uso" : "Publicação anterior"}<br>
      <small>${new Date(v.at).toLocaleString("pt-BR")}</small></summary>${inspect(v.document)}</details>
      ${writable && v.version !== state.active ? `<button data-version="${v.version}">Restaurar</button>` : ""}
    </div>`,
      )
      .join("") || "<p>Nenhuma publicação.</p>",
  );
}

async function save(action, version) {
  if (busy || !writable) return;
  busy = true;
  dialog.close();
  const el = main.querySelector(".studio");
  el.inert = true;
  try {
    const status = main.querySelector("#draft-status");
    status.textContent =
      action === "publish"
        ? "Publicando…"
        : action === "preview"
          ? "Preparando prévia…"
          : "Salvando…";
    const payload = { revision: state.revision, action };
    if (action === "restore") payload.version = version;
    else payload.document = draft;
    const data = await request("config", payload);
    if (action === "preview") {
      if (visible())
        modal(
          "Prévia do rascunho",
          `<p class="sample">${safe(data.preview)}</p>${inspect(draft)}`,
        );
    } else {
      adopt(data);
      render();
      announce(
        action === "save"
          ? "Rascunho salvo."
          : action === "publish"
            ? "Serviços, Personalidade e Conhecimento publicados."
            : "Publicação restaurada.",
      );
    }
  } catch (error) {
    if (error.message === "409") conflict = true;
    if (visible()) {
      main.querySelector("#conflict").hidden = !conflict;
      feedback(
        error.message === "422"
          ? "Revise os itens e as preferências antes de publicar."
          : explain(error),
      );
    }
  } finally {
    busy = false;
    if (visible() && main.querySelector(".studio"))
      main.querySelector(".studio").inert = false;
    if (visible()) sync();
  }
}

async function compare() {
  const base = state;
  try {
    const latest = await request("config");
    if (!visible() || state !== base || busy || dialog.open) return;
    modal(
      "Comparar rascunhos",
      `<h3>Nesta aba</h3>${inspect(draft)}
      <h3>Versão mais recente</h3>${inspect(latest.draft)}
      <p>Carregar o novo rascunho substitui as mudanças não salvas nesta aba.</p>
      <button class="primary" id="replace">Descartar alterações e carregar</button>
      <button data-action="close">Manter minhas alterações</button>`,
    );
    dialog.querySelector("#replace").onclick = () => {
      adopt(latest);
      dialog.close();
      render();
    };
  } catch (error) {
    if (visible()) feedback(explain(error));
  }
}

main.addEventListener("input", (event) => {
  if (!visible() || !state || !event.target.closest(".studio")) return;
  if (route() === "servicos") return;
  const { id, value } = event.target;
  if (id === "search") {
    search = value;
    showItems();
  }
  if (id === "filter") {
    group = value;
    showItems();
  }
  if (
    writable &&
    ["strategy", "expressions", "tone", "length", "emojis"].includes(id)
  ) {
    draft.personality[id] = value;
    sync();
  }
});

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button || busy || !state || !visible() || event.detail > 1) return;
  const { action, item, example, version } = button.dataset;
  if (action === "versions") return versions();
  if (action === "tones")
    return modal(
      "Comparar tons",
      `<section class="tones">${main.querySelector("#illustration").innerHTML}</section>`,
    );
  if (action === "current") return modal("Conteúdo em uso", inspect(active()));
  if (action === "clear") {
    search = group = "";
    focusAfter = "#search";
    return render();
  }
  if (action === "publish") return showChanges(draft);
  if (action === "compare") return compare();
  if (!writable) return;
  if (action === "item-new" || item !== undefined)
    return editRecord(false, item);
  if (action === "example-new" || example !== undefined)
    return editRecord(true, example);
  if (action === "save" || action === "preview") return save(action);
  if (version)
    showChanges(
      state.versions.find((v) => v.version === Number(version)).document,
      version,
    );
});
window.addEventListener("beforeunload", (event) => {
  if (
    main.isConnected &&
    (hasChanges() || dialog.querySelector("form[data-edited]"))
  ) {
    event.preventDefault();
    event.returnValue = true;
  }
});
document.addEventListener("click", (event) => {
  const link = event.target.closest('a[href^="/inbox.html"]');
  if (!link || !hasChanges() || event.ctrlKey || event.metaKey) return;
  event.preventDefault();
  if (busy) return announce("Aguarde a conclusão antes de sair.");
  modal(
    "Sair sem salvar?",
    `<p>As alterações desta aba ainda não foram salvas. Salve o rascunho antes de abrir a conversa.</p>
    <div class="decision"><button data-action="close" autofocus>Voltar</button>
    <button id="discard" class="danger">Sair sem salvar</button></div>`,
  );
  dialog.querySelector("#discard").onclick = () => {
    if (busy) return;
    draft = structuredClone(state.draft);
    location.assign(link.href);
  };
});
