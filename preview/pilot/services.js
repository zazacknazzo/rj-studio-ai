import { safe, icon, modal, dialog, feedback, main } from "./ui.js";
import { duration } from "./visit-summary.js";

const status = { active: "Ativo", inactive: "Inativo", archived: "Arquivado" };
const availability = {
  "": "Não informada",
  available: "Oferecido",
  unavailable: "Indisponível",
  consult: "Sob consulta",
};
function offerHelp(state, offer) {
  if (state !== "active")
    return "A Lívia não oferece este serviço. Ele fica fora de novos agendamentos.";
  return ({
    available: "A Lívia pode oferecer o serviço. Para agendar, ainda precisa conferir a profissional e a vaga.",
    consult: "A Lívia pode orientar a cliente a consultar a equipe. O serviço fica fora da busca de vagas.",
    unavailable: "A Lívia pode informar que o serviço está indisponível. Ele fica fora da busca de vagas.",
  })[offer] || "Para manter o cadastro ativo, escolha a oferta e o tipo de preço.";
}
const durations = { "": "Não informada", fixed: "Fixa", variable: "Variável" };
const prices = {
  "": "Não informado",
  fixed: "Fixo",
  minimum: "A partir de",
  range: "Faixa",
  variant: "Por variação",
  evaluation: "Sob avaliação",
  free: "Gratuito",
};
const notes = {
  description: "Descrição",
  synonyms: "Sinônimos",
  professional: "Profissional",
  inclusions: "Inclusões",
  exclusions: "Exclusões",
  conditions: "Condições",
  restrictions: "Restrições",
  guidance: "Orientação comercial",
};
const money = (cents) =>
  (cents / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const price = (p) => {
  if (!p) return "Preço não informado";
  switch (p.kind) {
    case "fixed":
      return money(p.cents);
    case "minimum":
      return "A partir de " + money(p.cents);
    case "range":
      return money(p.cents) + " a " + money(p.max_cents);
    case "variant":
      return p.variants
        .map(
          (v) =>
            `${v.name} · ${money(v.cents)}${v.conditions ? " (" + v.conditions + ")" : ""}`,
        )
        .join("\n");
    default:
      return prices[p.kind];
  }
};
export const describe = (s) =>
  s
    ? [
        s.name,
        "Cadastro · " + status[s.status],
        s.category,
        price(s.price),
        "Oferta · " + availability[s.availability || ""],
        offerHelp(s.status, s.availability),
        "Duração · " +
          (s.minutes ? duration(s.minutes) : durations[s.duration || ""]),
        ...Object.entries(notes).map(
          ([key, label]) => s[key] && label + " · " + s[key],
        ),
      ]
        .filter(Boolean)
        .join("\n")
    : "";
const input = (key, label, value, max = 120, attrs = "") =>
  `<label>${label}<input name="${key}" value="${safe(value)}" maxlength="${max}" ${attrs}></label>`;
const select = (key, label, options, value) =>
  `<label>${label}<select name="${key}">${Object.entries(options)
    .map(
      ([k, t]) =>
        `<option value="${safe(k)}" ${k === value ? "selected" : ""}>${safe(t)}</option>`,
    )
    .join("")}</select></label>`;
const decimal = (key, label, cents) =>
  input(
    key,
    label,
    cents ? (cents / 100).toFixed(2).replace(".", ",") : "",
    10,
    'inputmode="decimal" pattern="[0-9]{1,7}([,.][0-9]{1,2})?" title="Em reais, sem separador de milhar. Use até duas casas decimais." required',
  );
const cents = (value) => {
  const [integer, fraction = ""] = value.replace(",", ".").split(".");
  return Number(integer + fraction.padEnd(2, "0"));
};
const normalize = (s) =>
  s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const categories = (services) =>
  [...new Set(services.map((s) => s.category).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b, "pt-BR"),
  );
const historical = (item) =>
  item.category === "price" || item.category === "service";

function suggestions(items) {
  const proposals = new Map();
  items.forEach((item, index) => {
    if (!historical(item)) return;
    const key = item.topic.toLowerCase();
    if (!proposals.has(key))
      proposals.set(key, { index, name: item.topic, rows: [] });
    proposals.get(key).rows.push(item);
  });
  return [...proposals.values()];
}
export function catalog(draft, writable) {
  const list = draft.services || [];
  const proposals = suggestions(draft.items);
  return `<section class="panel library">
 <div class="section-title"><h2>Catálogo</h2>${writable ? `<button class="primary" data-catalog="new" ${list.length >= 150 ? "disabled" : ""}>${icon("add")} Novo serviço</button>` : ""}</div>
 ${list.length >= 150 ? "<p>O catálogo atingiu o limite de 150 serviços.</p>" : ""}
 ${draft.services == null ? `<p class="hint">Ao publicar o catálogo, somente os serviços ativos aqui cadastrados serão usados. Serviços e preços antigos ficarão disponíveis para revisão.</p>` : ""}
 <div class="filters">
 <label class="search">${icon("search")}<input id="search" type="search" placeholder="Buscar serviço" aria-label="Buscar serviço"></label>
 <select id="service-category" aria-label="Categoria"><option value="">Todas as categorias</option>${categories(
   list,
 )
   .map((c) => `<option>${safe(c)}</option>`)
   .join("")}</select>
 <select id="service-status" aria-label="Situação"><option value="">Todas as situações</option><option value="active">Ativos</option><option value="inactive">Inativos</option><option value="archived">Arquivados</option><option value="draft">Rascunhos</option></select>
 </div><div id="service-list"></div>
 ${
   proposals.length
     ? `<details class="proposals" ${list.length ? "" : "open"}><summary>Revisar registros antigos (${proposals.length})</summary><p>Confira os dados antes de cadastrar cada serviço. O texto original fica em Conhecimento para consulta.</p>
 ${proposals.map((p) => `<article class="record"><div><h3>${safe(p.name)}</h3>${p.rows.map((r) => `<p>${safe(r.statement)}</p>`).join("")}</div>${writable && list.length < 150 ? `<button data-catalog="review" data-index="${p.index}">Revisar</button>` : ""}</article>`).join("")}</details>`
     : ""
 }
 </section>`;
}

// Keep searches in memory for this tab only, without storing names in the URL.
let filters = {};
export function mountCatalog(draft, active, writable, apply, guard) {
  const list = draft.services || [];
  const search = main.querySelector("#search"),
    category = main.querySelector("#service-category"),
    filter = main.querySelector("#service-status");
  search.value = filters.search || "";
  filter.value = filters.status || "";
  if (filters.category && list.some((s) => s.category === filters.category))
    category.value = filters.category;
  const published = new Map(active.services?.map((item) => [item.id, item]));
  const index = list.map((s) => ({
    pending: JSON.stringify(s) !== JSON.stringify(published.get(s.id)),
    text: normalize(describe(s)),
  }));
  let timeout;
  const show = () => {
    clearTimeout(timeout);
    if (!search.isConnected) return;
    filters = { search: search.value, category: category.value, status: filter.value };
    const words = normalize(search.value.trim()).split(/\s+/);
    main.querySelector("#service-list").innerHTML =
      list
        .map((s, i) => {
          const { pending, text } = index[i];
          if (
            (category.value && category.value !== s.category) ||
            (filter.value &&
              (filter.value === "draft"
                ? !pending
                : filter.value !== s.status)) ||
            !words.every((w) => text.includes(w))
          )
            return "";
          const action = (key, label) =>
            `<button data-catalog="${key}" data-index="${i}" aria-label="${label} · ${safe(s.name)}">${label}</button>`;
          return `<article class="topic"><div><h3>${safe(s.name)}</h3><small>${safe(s.category)}</small></div>
   <div class="fact"><div><small>${status[s.status]}</small>${pending ? '<span class="pending-label">Rascunho</span>' : ""}
   <p>${safe(price(s.price))}</p>
   <small>${safe([s.status === "active" && availability[s.availability || ""], s.professional, s.minutes ? duration(s.minutes) : durations[s.duration]].filter(Boolean).join(" · "))}</small></div>
   ${action("edit", writable ? "Editar" : "Ver")}</div>
   ${
     writable
       ? `<details class="service-more"><summary aria-label="Mais opções · ${safe(s.name)}">Mais opções</summary>
   <div class="service-actions">${list.length < 150 ? action("duplicate", "Duplicar") : ""}
   ${s.status === "active" ? action("inactive", "Desativar") : action("active", "Ativar")}
   ${s.status === "archived" ? action("inactive", "Desarquivar") : action("archived", "Arquivar")}</div></details>`
       : ""
   }</article>`;
        })
        .join("") ||
      (list.length
        ? '<div class="empty"><h3>Nenhum resultado</h3><p>Revise o nome, a categoria ou a situação.</p><button data-catalog="reset">Limpar filtros</button></div>'
        : `<div class="empty">${icon("servicos")}<h3>Seu catálogo está vazio</h3><p>${writable ? "Em Novo serviço, defina o nome, a oferta e o preço. Revise o rascunho antes de publicar." : "Os serviços da empresa aparecerão aqui."}</p></div>`);
  };
  show();
  filter.oninput = category.oninput = show;
  search.oninput = () => {
    if (list.length < 50) return show();
    filters.search = search.value;
    clearTimeout(timeout);
    timeout = setTimeout(show, 100);
  };
  main.querySelector(".library").onclick = (event) => {
    const button = event.target.closest("[data-catalog]");
    if (!button || event.detail > 1) return;
    const action = button.dataset.catalog;
    if (action === "reset") {
      search.value = category.value = filter.value = "";
      show();
      search.focus();
      return;
    }
    const i = Number(button.dataset.index),
      item = list[i];
    if (!writable)
      return modal(
        "Serviço",
        `<div class="inspect"><p>${safe(describe(item))}</p></div>`,
      );
    if (
      Object.hasOwn(status, action) &&
      (action !== "active" || (item.availability && item.price))
    )
      return apply(i, { ...item, status: action });
    const proposal =
      action === "review"
        ? suggestions(draft.items).find((p) => p.index === i)
        : null;
    const copy = action === "duplicate";
    const original = copy || proposal ? null : item;
    const seed = proposal
      ? { name: proposal.name, status: "inactive" }
      : copy
        ? {
            ...structuredClone(item),
            name: item.name.slice(0, 110) + " (cópia)",
            status: "inactive",
          }
        : action === "active"
          ? { ...item, status: "active" }
          : item || { status: "active" };
    if (copy && seed.price)
      seed.price.variants.forEach((v) => (v.id = crypto.randomUUID()));
    edit(
      seed,
      original,
      proposal,
      list,
      (service) => apply(original ? i : null, service),
      guard,
    );
  };
}

function edit(s, original, proposal, list, apply, guard) {
  const note = (key) =>
    `<label>${notes[key]}<textarea rows="2" name="${key}" maxlength="600">${safe(s[key])}</textarea></label>`;
  const section = (title, keys) =>
    `<details ${keys.some((k) => s[k]) ? "open" : ""}><summary>${title}</summary><div class="stack">${keys.map(note).join("")}</div></details>`;
  const p = s.price || {};
  modal(
    original ? "Editar serviço" : "Novo serviço",
    `<form id="service-form" class="stack">
 ${proposal ? `<div class="hint"><strong>Registro anterior</strong>${proposal.rows.map((row) => `<p>${safe(row.statement)}</p>`).join("")}</div>` : ""}
 ${input("name", "Nome do serviço", s.name, 120, "required autofocus")}
 ${input("category", "Categoria", s.category, 80, 'list="groups"')}
 <datalist id="groups">${categories(list)
   .map((c) => `<option value="${safe(c)}"></option>`)
   .join("")}</datalist>
 <div class="service-offer">
 <div class="service-pair">${select("status", "Cadastro no catálogo", status, s.status)}
 ${select("availability", "Oferta à cliente", availability, s.availability)}</div>
 <small id="offer-help" role="status"></small></div>
 ${select("kind", "Tipo de preço", prices, p.kind)}
 <div class="service-pair" id="amounts">${decimal("cents", "Valor (R$)", p.cents)}${decimal("max_cents", "Máximo (R$)", p.max_cents)}</div>
 <div id="variants" class="stack"><button type="button" id="add-variant">${icon("add")} Adicionar variação</button></div>
 <div class="service-pair">${select("duration", "Duração", durations, s.duration)}
 ${input("minutes", "Minutos", s.minutes, 5, 'type="number" min="1" max="10080" required')}</div>
 ${section("Descrição, sinônimos e profissional", ["description", "synonyms", "professional"])}
 ${section("Inclusões, exclusões e condições", ["inclusions", "exclusions", "conditions", "restrictions"])}
 <details ${s.guidance ? "open" : ""}><summary>Como apresentar o serviço</summary>
 <small>Oriente a conversa aqui. Cadastre os fatos e preços nos campos acima.</small>${note("guidance")}</details>
 <small>As alterações só entram em uso após a publicação.</small>
 <button class="primary">Aplicar ao rascunho</button></form>`,
  );
  const form = dialog.querySelector("form"),
    f = form.elements;
  const variants = form.querySelector("#variants"),
    add = form.querySelector("#add-variant");
  function variant(v = {}) {
    const line = document.createElement("fieldset");
    line.className = "stack";
    line.dataset.id = v.id || crypto.randomUUID();
    line.innerHTML = `<legend>Variação</legend><div class="service-pair">${input("variant", "Nome da variação", v.name, 120, "required")}${decimal("amount", "Preço (R$)", v.cents)}</div>
   ${input("condition", "Condições da variação", v.conditions, 600)}
   <button type="button" class="danger">Remover variação</button>`;
    variants.insertBefore(line, add);
    line.querySelector("button").onclick = () => {
      line.remove();
      add.disabled = false;
      add.focus();
      form.dispatchEvent(new Event("input"));
    };
    add.disabled = variants.querySelectorAll("fieldset").length >= 30;
    return line;
  }
  add.onclick = () => {
    variant().querySelector("input").focus();
    form.dispatchEvent(new Event("input"));
  };
  p.variants?.forEach(variant);
  function toggle() {
    const kind = f.kind.value;
    const help = form.querySelector("#offer-help");
    const text = offerHelp(f.status.value, f.availability.value);
    if (help.textContent !== text) help.textContent = text;
    f.availability.required = f.kind.required = f.status.value === "active";
    const show = (field, enabled) => {
      field.closest("label").hidden = field.disabled = !enabled;
    };
    show(f.minutes, f.duration.value === "fixed");
    show(f.cents, ["fixed", "minimum", "range"].includes(kind));
    show(f.max_cents, kind === "range");
    form.querySelector("#amounts").hidden = f.cents.disabled;
    f.cents.closest("label").firstChild.textContent =
      kind === "range" ? "Mínimo (R$)" : "Valor (R$)";
    variants.hidden = kind !== "variant";
    if (!variants.hidden && !variants.querySelector("fieldset")) variant();
    variants
      .querySelectorAll("fieldset")
      .forEach((row) => (row.disabled = variants.hidden));
  }
  toggle();
  form.onchange = toggle;
  guard(form);
  form.onsubmit = (event) => {
    event.preventDefault();
    const value = (key) => f[key].value.trim(),
      kind = value("kind");
    const rows =
      kind === "variant"
        ? [...variants.querySelectorAll("fieldset")].map((row) => ({
            id: row.dataset.id,
            name: row.elements.variant.value.trim(),
            cents: cents(row.elements.amount.value),
            conditions: row.elements.condition.value.trim(),
          }))
        : [];
    const reject = (msg) => feedback(msg, dialog);
    const name = value("name");
    if (
      !name ||
      list.some(
        (other) =>
          other !== original && other.name.toLowerCase() === name.toLowerCase(),
      )
    )
      return reject("Escolha um nome único para este serviço.");
    if (
      kind === "variant" &&
      (!rows.length ||
        rows.some((v) => !v.name || !v.cents) ||
        new Set(rows.map((v) => v.name.toLowerCase())).size !== rows.length)
    )
      return reject(
        "Inclua pelo menos uma variação. Use nomes diferentes e valores positivos.",
      );
    const amount = f.cents.disabled ? null : cents(value("cents")),
      max = f.max_cents.disabled ? null : cents(value("max_cents"));
    if (amount === 0 || (max !== null && max <= amount))
      return reject(
        "Informe valores positivos e um máximo maior que o mínimo.",
      );
    const service = {
      id: original?.id || crypto.randomUUID(),
      name,
      category: value("category"),
      status: value("status"),
      availability: value("availability") || null,
      duration: value("duration") || null,
      minutes: f.minutes.disabled ? null : Number(value("minutes")),
      price: kind
        ? { kind, cents: amount, max_cents: max, variants: rows }
        : null,
      ...Object.fromEntries(Object.keys(notes).map((k) => [k, value(k)])),
    };
    dialog.close();
    apply(service);
  };
}
