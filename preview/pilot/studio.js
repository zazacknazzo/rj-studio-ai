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
} from "./ui.js";

const labels = {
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
  // Conversation polling and hash navigation must not replace an editor in use.
  if (main.querySelector(".studio")?.id === key) {
    if (!busy && state && revision > state.revision) {
      if (!writable && !dialog.open) {
        main.replaceChildren();
        return studio(key, allowed, revision);
      }
      conflict = true;
      main.querySelector("#conflict").hidden = false;
    }
    return;
  }
  writable = allowed;
  if (!state || (!busy && !dirty() && !conflict)) {
    main.innerHTML = '<p role="status">Carregando conteúdo…</p>';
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
  state = result;
  draft = structuredClone(result.draft);
  conflict = false;
}

function render() {
  if (!visible()) return;
  const page = route();
  const persona = page === "personalidade";
  main.innerHTML = `<div class="studio" id="${page}">
    <div class="heading"><h1>${labels[page]}</h1>
      <button data-action="versions">${icon("time")} Versões</button>
    </div>
    <div class="versions">
      <span class="tag">Versão ativa · ${state.active}</span>
      <span id="draft-status" role="status"></span>
    </div>
    <div class="error" role="alert"></div>
    <div id="conflict" ${conflict ? "" : "hidden"} class="hint">Outra pessoa alterou o conteúdo. Seu texto continua nesta aba. Confira as mudanças antes de carregar o novo rascunho.
      <button data-action="compare">Comparar alterações</button></div>
    <div class="studio-columns">
      <section>${persona ? personality() : knowledge()}</section>
      <aside class="panel stack tools">
        <h2>${writable ? "Publicação" : "Somente leitura"}</h2>
        <p>Personalidade e Conhecimento compartilham a mesma versão. A Lívia só usa o que foi publicado.</p>
        <div class="context">
          <b>${safe(tones[draft.personality.tone])}</b><span id="summary"></span>
        </div>
        <a href="#${persona ? "conhecimento" : "personalidade"}">Ver ${persona ? "Conhecimento" : "Personalidade"} ${icon("right")}</a>
        ${
          writable
            ? `<div class="actions">
          <button data-action="save">Salvar rascunho</button>
          <button data-action="preview">Prévia</button>
          <button data-action="publish" class="primary">Publicar</button>
        </div>`
            : ""
        }
      </aside>
    </div>
  </div>`;
  if (!persona) showItems();
  sync();
  main.querySelector(".studio").inert = !!busy;
}

function sync() {
  const status = main.querySelector("#draft-status");
  if (!status) return;
  const unpublished = different(draft, active());
  status.textContent = dirty()
    ? "Rascunho não salvo"
    : unpublished
      ? "Rascunho salvo"
      : "Sem mudanças pendentes";
  status.className = "tag" + (unpublished || dirty() ? " caution" : " neutral");
  main.querySelector(".context b").textContent = tones[draft.personality.tone];
  main.querySelector("#summary").textContent =
    draft.items.length + (draft.items.length === 1 ? " item" : " itens");
}

function personality() {
  const p = draft.personality;
  if (!writable)
    return `<div class="panel review">
    <div><h2>Jeito de conversar</h2><p>${tones[p.tone]} · Resposta ${lengths[p.length].toLowerCase()} · Emojis · ${emojis[p.emojis]}</p></div>
    <div><h2>Como conduzir o atendimento</h2><p>${safe(p.strategy) || "Sem orientações adicionais."}</p></div>
    <div><h2>Expressões</h2><p>${safe(p.expressions) || "Sem preferências."}</p></div>
    <div><h2>Exemplos</h2>${p.examples.map((e) => `<p>${safe(e.customer)} → ${safe(e.response)}</p>`).join("") || "<p>Sem exemplos.</p>"}</div>
  </div>`;
  return `<fieldset class="panel stack">
    <div><h2>Jeito de conversar</h2>
    <p>Ajuste a voz da Lívia para a sua empresa.</p></div>
    <div class="fields">
      ${optionsField("tone", "Tom de voz", tones, p.tone)}
      ${optionsField("length", "Resposta", lengths, p.length)}
      ${optionsField("emojis", "Emojis", emojis, p.emojis)}
    </div>
    ${textField(
      "strategy",
      "Como conduzir o atendimento",
      p.strategy,
      1800,
      "Faça uma pergunta por vez. Se faltar informação, consulte a equipe.",
      4,
    )}
    ${textField(
      "expressions",
      "Expressões para usar ou evitar",
      p.expressions,
      600,
      "Prefira palavras simples. Evite apresentações espontâneas.",
      2,
    )}
  </fieldset>
  <div class="section-title">
    <h2>Exemplos de conversa</h2>
    ${writable ? `<button data-action="example-new" ${p.examples.length >= 12 ? "disabled" : ""}>${icon("add")} Exemplo</button>` : ""}
  </div>
  <div class="panel">
    ${
      p.examples
        .map(
          (example, i) => `<article class="record">
      <div><small>Cliente</small><p>${safe(example.customer)}</p>
      <small>Lívia</small><p>${safe(example.response)}</p></div>
      ${writable ? `<button data-example="${i}">Editar</button>` : ""}
    </article>`,
        )
        .join("") ||
      '<p class="blank">Adicione exemplos de tom e linguagem. Cadastre os fatos e preços em Conhecimento.</p>'
    }
  </div>`;
}

function knowledge() {
  return `<div class="panel library">
    <div class="section-title"><h2>Informações da empresa</h2>
      ${writable ? `<button class="tint" data-action="item-new" ${draft.items.length >= 100 ? "disabled" : ""}>${icon("add")} Novo item</button>` : ""}
    </div>
    <div class="filters">
      <label class="search">${icon("search")}<input id="search" type="search" placeholder="Buscar no conhecimento" aria-label="Buscar no conhecimento" value="${safe(search)}"></label>
      <select id="filter" aria-label="Categoria"><option value="">Todas as categorias</option>${options(categories, group)}</select>
    </div>
    <div id="records"></div>
  </div>`;
}

function showItems() {
  const normalize = (text) =>
    text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  main.querySelector("#records").innerHTML =
    draft.items
      .map((item, i) => {
        if (
          (group && item.category !== group) ||
          !normalize(
            [item.topic, item.statement, categories[item.category]].join(" "),
          ).includes(normalize(search.trim()))
        )
          return "";
        return `<article class="record"><div><small>${categories[item.category]}</small>
      <h3>${safe(item.topic)}</h3><p>${safe(item.statement)}</p></div>
      ${writable ? `<button data-item="${i}" aria-label="Editar ${safe(item.topic)}">Editar</button>` : ""}
    </article>`;
      })
      .join("") ||
    (draft.items.length
      ? '<p class="blank">Nenhum item corresponde à busca.</p>'
      : `<div class="empty">${icon("conhecimento")}<h2>Comece com um fato</h2>
     <p>Registre os horários, os serviços e as condições de preço que a equipe já confirmou.</p></div>`);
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
        ? "Editar item"
        : "Novo item",
    `<form id="${example ? "example" : "item"}" class="stack" method="post">
      ${
        example
          ? `
        ${textField("customerExample", "Mensagem do cliente", record?.customer, 600, "Queria tirar uma dúvida", 2)}
        ${textField("response", "Resposta da Lívia", record?.response, 800, "Claro! O que você gostaria de saber?")}`
          : `${optionsField("category", "Categoria", categories, record?.category)}
        <label>Título<input id="topic" name="topic" value="${safe(record?.topic)}" maxlength="100"
          placeholder="Ex. Entrega expressa" required></label>
        ${textField(
          "statement",
          "Informação aprovada",
          record?.statement,
          500,
          "Inclua os detalhes e as condições que a Lívia pode compartilhar.",
          5,
        )}`
      }
      <small>Esta alteração fica no rascunho. Salve ou publique ao terminar.</small>
      <button class="primary">${record ? (example ? "Salvar exemplo" : "Salvar item") : "Adicionar"}</button>
      ${record ? '<button type="button" class="danger" data-action="remove">Remover do rascunho</button>' : ""}
    </form>`,
  );
  const form = dialog.querySelector("form");
  form.querySelectorAll("textarea").forEach((input) => (input.required = true));
  form.onsubmit = (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    for (const name in values) {
      values[name] = values[name].trim();
      if (!values[name]) return feedback("Preencha todos os campos.", dialog);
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
    )
      return feedback(
        "Esse título já existe na categoria. Edite o item existente ou escolha outro título.",
        dialog,
      );
    if (record) list[index] = next;
    else list.unshift(next);
    search = group = "";
    dialog.close();
    render();
    announce("Alteração no rascunho. Salve ao terminar.");
  };
  if (record)
    form.querySelector("[data-action=remove]").onclick = () => {
      list.splice(index, 1);
      dialog.close();
      render();
      announce("Removido do rascunho.");
    };
}

function inspect(doc) {
  const p = doc.personality;
  return `<div class="inspect"><h3>Personalidade</h3>
    <p>${tones[p.tone]} · Resposta ${lengths[p.length].toLowerCase()} · Emojis · ${emojis[p.emojis]}</p>
    <p>${safe(p.strategy)}</p><p>${safe(p.expressions)}</p>
    ${p.examples.map((e) => `<p>${safe(e.customer)} → ${safe(e.response)}</p>`).join("")}
    <h3>Conhecimento</h3>
    ${doc.items.map((item) => `<p><small>${categories[item.category]}</small> · <b>${safe(item.topic)}</b><br>${safe(item.statement)}</p>`).join("") || "<p>Sem itens.</p>"}
  </div>`;
}

function versions() {
  modal(
    "Histórico de versões",
    [...state.versions]
      .sort((a, b) => b.version - a.version)
      .map(
        (v) =>
          `<div class="version"><details><summary>Versão ${v.version}${v.version === state.active ? " · Ativa" : ""}<br>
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
            ? "Versão publicada."
            : "Versão restaurada.",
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
  if (!writable) return;
  if (action === "item-new" || item !== undefined)
    return editRecord(false, item);
  if (action === "example-new" || example !== undefined)
    return editRecord(true, example);
  if (action === "save" || action === "preview") return save(action);
  if (action === "compare") return compare();
  if (action === "publish" || version) {
    const target = version
      ? state.versions.find((v) => v.version === Number(version)).document
      : draft;
    modal(
      version ? "Restaurar versão " + version + "?" : "Publicar alterações?",
      `<p>${
        version
          ? "A versão escolhida será publicada com um novo número. Ela substituirá também o rascunho."
          : "A personalidade e o conhecimento abaixo serão usados nas próximas conversas."
      }</p>
      ${inspect(target)}
      <button class="primary" id="apply">${version ? "Confirmar restauração" : "Confirmar publicação"}</button>
      <button data-action="close">Cancelar</button>`,
    );
    dialog.querySelector("#apply").onclick = () =>
      save(version ? "restore" : "publish", Number(version));
  }
});
