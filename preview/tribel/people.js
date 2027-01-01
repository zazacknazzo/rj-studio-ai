import {
  main,
  $,
  action,
  request,
  header,
  icon,
  link,
  empty,
  pill,
  safe as s,
  go,
  refresh,
  notice,
  match,
  money,
  date,
  stat,
  rows,
  cmd,
  bind,
  avatar,
  listing,
  pageList,
  back,
  inputSearch,
  modal,
  dialog,
  select,
  clock,
} from "./ui.js";
import { editProfile, editLead, editField, linkProfile } from "./crm-forms.js";
import { contactPhone } from "./agenda-review.js";

const kinds = { customer: "Cliente", supplier: "Fornecedor", personal: "Pessoal", spam: "Spam" };
const stages = {
  interest: "Interesse",
  quoted: "Orçamento",
  requested: "Retorno",
  maintenance: "Manutenção",
  lost: "Encerrada",
  booked: "Agendada",
  done: "Concluída",
  missed: "Falta",
  cancelled: "Cancelada",
};
const display = (p) => p.name || "Contato sem nome";
const find = (p, q) =>
  match([p.name, p.phone, p.origin].join(" "), q) ||
  (/^[0-9 +()-]+$/.test(q) && p.phone.replace(/\D/g, "").includes(q.replace(/\D/g, "")));
const ref = (p) => `#clientes/${encodeURIComponent(p.id)}`;
const has = (ctx, m) => ctx.modules.includes(m);
const sorted = (crm) =>
  [...crm.customers].sort((a, b) =>
    display(a).localeCompare(display(b), "pt-BR", { sensitivity: "base" }),
  );
const active = (p) => p.leads.filter((x) => !x.withdrawn && !x.superseded);
const open = (x) => !x.visit && x.stage !== "lost";
const targetLabel = (p) =>
  p.contactStopped
    ? p.destinationStopped
      ? "Número com restrição"
      : "Contato recusado"
    : p.identityReview
      ? "Conferir identidade"
      : p.provisional
        ? "Conferir cadastro"
        : kinds[p.kind];
const token = (p) =>
  pill(
    targetLabel(p),
    p.contactStopped ? "danger" : p.identityReview || p.provisional ? "gold" : "",
  );
function row(p) {
  return `<a class="item contact" href="${ref(p)}">${avatar(p.name)}<span><strong>${s(display(p))}</strong><small>${s(contactPhone(p.phone))}</small></span>
     <span class="optional">${s(p.origin)}</span>${token(p)}${icon("right")}</a>`;
}
function editor(crm, keep = false) {
  return {
    crm,
    contactPath: "contacts",
    get query() {
      return $(".search-field input", main)?.value?.trim() || "";
    },
    reload: (id) => (id && !keep ? go("clientes/" + encodeURIComponent(id)) : refresh()),
  };
}
function fields(crm, p) {
  const set = crm.fields.filter((f) => p.values[f.id]);
  if (!set.length) return "";
  return `<section class="panel stack"><h2>Dados adicionais</h2>
      ${set
        .map(
          (
            f,
          ) => `<div><small>${s(f.name)}${f.visibility === "internal" ? " · Somente equipe" : ""}</small>
        <p class="multiline">${s(p.values[f.id])}${f.unit ? " " + s(f.unit) : ""}</p></div>`,
        )
        .join("")}</section>`;
}

function leadItem(x, i) {
  const status = pill(stages[x.stage], x.visit ? "success" : x.stage === "requested" ? "gold" : "");
  const due = x.due ? " · " + date(x.due) : "";
  const text = `<span><strong>${s(x.name)}</strong>
     <small>${s(x.action || x.priority)}${s(due)}</small></span>
     <span class="trailing">${x.cents != null ? money(x.cents) : ""}${status}</span>`;
  if (x.visit)
    return `<a class="item" href="#agenda/visita/${encodeURIComponent(x.visit)}">${text}${icon("agenda")}</a>`;
  return `<button type="button" class="item" data-lead="${i}">${text}${icon("edit")}</button>`;
}

function linkFromThread(access, p) {
  // This is only a shortlist. The API rechecks the committed number, the
  // current record versions and the identity of this WhatsApp conversation.
  const number = (value) => {
    const digits = (value || "").replace(/\D/g, "");
    return [10, 11].includes(digits.length) && !value.startsWith("+") ? "55" + digits : digits;
  };
  const from = number(p.phone);
  const choices = access.crm.customers.filter(
    (c) => from && !c.provisional && number(c.phone) === from,
  );
  const [match] = choices;
  if (
    choices.length === 1 &&
    !match.conversation &&
    !match.identityReview &&
    match.kind === "customer"
  )
    return linkProfile({ ...access, crm: { ...access.crm, customers: choices } }, p);
  const message = !choices.length
    ? "Não há ficha da Agenda com este número. Se for uma nova cliente, confirme os dados em Editar ficha."
    : choices.length > 1
      ? "Há mais de uma ficha com este número. Confira a identidade e os cadastros com a equipe antes de vincular."
      : "Esta ficha já tem uma conversa ou precisa de revisão. Confira os dados com a equipe.";
  return modal("Confira o cadastro", notice(message, "alert") + choices.map(row).join(""));
}

function detail(ctx, crm, p) {
  const access = editor(crm);
  const lead = has(ctx, "pipeline") && p.kind === "customer";
  const series = active(p);
  const book =
    crm.canBook &&
    has(ctx, "agenda") &&
    !p.provisional &&
    !p.identityReview &&
    p.kind === "customer";
  const thread = has(ctx, "inbox") && p.conversation;
  const dateInfo = p.nextVisit || p.cancelledVisit;
  const canLink =
    thread &&
    p.kind === "customer" &&
    p.provisional &&
    !p.contactStopped &&
    !p.identityReview &&
    has(ctx, "agenda");
  main.innerHTML =
    back("clientes", "Todos os clientes") +
    header(
      "Ficha de contato",
      display(p),
      cmd("edit", "Editar ficha") +
        (book ? link("agenda/marcar/" + p.id, "Agendar", "agenda", "primary") : ""),
    ) +
    `
      ${p.destinationStopped ? notice("Não entre em contato por este número. A restrição vale para o telefone e não identifica a titular da ficha.", "hand") : p.contactStopped ? notice("Este contato recusou mensagens. A preferência de não receber contato continua ativa.", "hand") : p.identityReview ? notice("Confira a identidade na ficha antes de liberar o atendimento.", "alert") : p.provisional ? notice("Contato provisório. Confira o nome e o telefone antes de confirmar o cadastro.", "usuarios") : ""}
      <div class="split rev">
        <div class="stack">
         <section class="panel stack"><div class="section-title"><h2>Contato</h2>${token(p)}</div>
          ${rows({ Telefone: contactPhone(p.phone), Origem: p.origin || "—", Tipo: kinds[p.kind] })}
          <div class="actions">
           ${thread ? link("conversas/" + p.conversation, "Abrir conversa", "conversas") : ""}
           ${canLink ? cmd("link", "Vincular ficha", "conexoes") : ""}
           ${has(ctx, "tasks") && p.kind === "customer" ? link("pendencias/" + p.id, "Nova pendência", "add", "text-link") : ""}
          </div>
         </section>
         ${fields(crm, p)}
        </div>
        <div class="stack">
         ${
           dateInfo
             ? `<section class="panel"><div class="section-title"><h2>${p.nextVisit ? "Próxima visita" : "Último cancelamento"}</h2>${p.nextVisit ? link("agenda/visita/" + dateInfo.id, "Ver visita", "arrow", "text-link") : ""}</div>
           <p>${date(dateInfo.day)} às ${clock(dateInfo.start)}</p></section>`
             : ""
         }
         <section class="panel stack"><h2>Atendimento</h2>
          ${[
            ["Preferências", p.preferences],
            ["Resumo", p.summary],
            ["Anotações internas", p.note],
          ]
            .map(
              ([title, value]) =>
                `<div><small>${title}</small><p class="multiline">${s(value || "—")}</p></div>`,
            )
            .join("")}
         </section>
         ${
           lead
             ? `<section class="panel"><div class="section-title"><h2>Oportunidades</h2>${crm.services.length ? cmd("lead", "Nova oportunidade", "add", "text-link") : link("servicos", "Definir serviços", "arrow", "text-link")}</div>
             <div class="row-list">${series.map(leadItem).join("") || empty("Nenhuma oportunidade", "Registre um interesse ou orçamento para a equipe acompanhar.")}</div>
         </section>`
             : ""
         }
        </div>
      </div>`;
  bind({
    edit: () => editProfile(access, p),
    link: () => linkFromThread(access, p),
    lead: () => editLead(access, p),
  });
  action("[data-lead]", (btn) => editLead(access, p, series[Number(btn.dataset.lead)]));
}
export async function people(ctx, live, id) {
  const crm = await request("crm");
  if (!live()) return;
  if (id) {
    const p = crm.customers.find((x) => encodeURIComponent(x.id) === id);
    if (p) return detail(ctx, crm, p);
    main.innerHTML = empty(
      "Cadastro indisponível",
      "Confira se a ficha foi vinculada a outro cadastro.",
      link("clientes", "Ver clientes"),
    );
    return;
  }
  const list = sorted(crm),
    access = editor(crm);
  main.innerHTML =
    header(
      "Relacionamento",
      "Clientes",
      (has(ctx, "pipeline") ? link("funil", "Funil", "funnel") : "") +
        cmd("fields", "Campos da ficha", "tune") +
        cmd("new", "Novo contato", "add", "primary"),
    ) +
    `
      <div class="filters searchbar">
        ${inputSearch("Pesquisar por nome, telefone ou origem")}
        ${select("mode", "Exibir", { "": "Todos os contatos", ...kinds, review: "Para conferir", stopped: "Com restrição de contato" })}
      </div>
      ${listing("customers", "Contatos")}`;
  const input = $(".search-field input"),
    mode = $("[name=mode]");
  function draw() {
    const selected = mode.value;
    const matches = list.filter(
      (p) =>
        (!selected ||
          p.kind === selected ||
          (selected === "review" && (p.identityReview || p.provisional)) ||
          (selected === "stopped" && p.contactStopped)) &&
        find(p, input.value),
    );
    pageList(
      $("#customers"),
      matches,
      row,
      list.length
        ? empty("Nenhum resultado", "Confira os filtros ou procure por parte do nome.")
        : empty(
            "Seu primeiro contato",
            "Cadastre o nome e o telefone. Clientes registrados na Agenda também aparecem aqui.",
          ),
    );
  }
  bind({ fields: () => editField(access), new: () => editProfile(access) });
  input.oninput = mode.onchange = draw;
  draw();
}

export function chooseCustomer(crm, title, accept) {
  const list = sorted(crm).filter((p) => p.kind === "customer");
  modal(
    title,
    `<div class="stack">${inputSearch("Nome ou telefone")}
          ${listing("picker", "Selecione o contato")}</div>`,
  );
  const q = $(".search-field input", dialog);
  function draw() {
    const subset = list.filter((p) => find(p, q.value));
    const show = (p, i) => `<button type="button" class="item" data-choice="${i}">${avatar(p.name)}
         <span><strong>${s(display(p))}</strong><small>${s(contactPhone(p.phone))}</small></span>${icon("right")}</button>`;
    pageList(
      $("#picker", dialog),
      subset,
      show,
      empty(
        "Nenhum cliente encontrado",
        "Confira a busca ou faça um novo cadastro.",
        link("clientes", "Ver clientes"),
      ),
      () => action("[data-choice]", (btn) => accept(subset[Number(btn.dataset.choice)]), dialog),
      12,
    );
  }
  q.oninput = draw;
  draw();
  q.focus();
}
const columns = [
  ["Interesse", ["interest"]],
  ["Orçamento", ["quoted"]],
  ["Acompanhar", ["requested", "maintenance"]],
  ["Agenda", ["booked", "done", "missed", "cancelled"]],
  ["Encerradas", ["lost"]],
];
export async function pipeline(ctx, live) {
  const crm = await request("crm");
  if (!live()) return;
  const list = sorted(crm).flatMap((p) => active(p).map((x) => ({ p, x })));
  list.sort(
    (a, b) => (a.x.due || "9999").localeCompare(b.x.due || "9999") || b.x.at.localeCompare(a.x.at),
  );
  const leads = list.filter(({ x }) => open(x));
  const due = leads.filter(({ x, p }) => x.due && x.due <= crm.today && !p.contactStopped);
  const valued = leads.filter(({ x }) => x.cents != null),
    value = valued.reduce((n, { x }) => n + Number(x.cents), 0);
  const access = editor(crm, true);
  main.innerHTML =
    header(
      "Relacionamento",
      "Funil",
      crm.services.length
        ? cmd("add", "Nova oportunidade", "add", "primary")
        : link("servicos", "Definir serviços"),
    ) +
    `
      <div class="kpis money">
        ${stat("Em aberto", leads.length, "chart")}
        ${stat("Com valor", money(value), "wallet", valued.length + (valued.length === 1 ? " oportunidade" : " oportunidades") + ", sem somar vendas")}
        ${stat("Até hoje", due.length, "time", "Retornos e ações de acompanhamento")}
      </div>
      <div class="filters searchbar">${inputSearch("Buscar cliente ou serviço")}
        ${select("mode", "Etapa", Object.fromEntries([["all", "Todas as etapas"], ...columns.map(([title], i) => ["c" + i, title])]), "all")}
      </div><div class="board"></div>`;
  const input = $(".search-field input"),
    mode = $("[name=mode]");
  function draw() {
    const q = input.value.trim(),
      matchList = list.filter(({ p, x }) => find(p, q) || match(x.name, q));
    const shown = columns.filter((_, i) => mode.value === "all" || mode.value === "c" + i);
    const board = $(".board");
    board.innerHTML = shown
      .map(
        ([name, states], i) => `<section class="lane index-list">
         <div class="section-title"><h3>${name}</h3><small data-count></small></div>
         <div class="lead-list" id="lane-${i}"></div><div class="actions" data-more></div></section>`,
      )
      .join("");
    shown.forEach(([name, states], i) => {
      const data = matchList.filter(({ x }) => states.includes(x.stage));
      const card = ({ p, x }, j) => `<article class="lead-card">
                  <a class="item" href="${ref(p)}">${avatar(p.name)}<strong>${s(display(p))}</strong>${icon("right")}</a>
                  <p>${s(x.name)}</p><div class="section-title"><b>${x.cents != null ? money(x.cents) : "Sem valor"}</b>${pill(stages[x.stage])}</div>
                  ${x.action ? `<small>${s(x.action)}</small>` : ""}
                  ${p.contactStopped ? token(p) : x.due ? pill(date(x.due), x.due <= crm.today ? "gold" : "") : ""}
                  ${x.visit ? link("agenda/visita/" + x.visit, "Ver visita", "agenda", "text-link") : `<button type="button" class="text-link" data-edit="${j}">${icon("edit")}Editar oportunidade</button>`}
                 </article>`;
      const zone = $("#lane-" + i);
      pageList(
        zone,
        data,
        card,
        '<small class="empty">Sem oportunidades</small>',
        () => {
          action(
            "[data-edit]",
            (btn) => {
              const { p, x } = data[Number(btn.dataset.edit)];
              editLead(access, p, x);
            },
            zone,
          );
        },
        15,
      );
    });
  }
  bind({ add: () => chooseCustomer(crm, "Nova oportunidade", (p) => editLead(access, p)) });
  input.oninput = mode.onchange = draw;
  draw();
}
