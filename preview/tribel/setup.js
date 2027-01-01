import { aurora } from "./aurora.js";
import {
  main,
  $,
  $$,
  role,
  confirm,
  submit,
  action,
  go,
  refresh,
  request,
  header,
  link,
  empty,
  pill,
  icon,
  uid,
  state,
  safe as s,
  mark,
  queueBanner,
  field,
  area,
  select,
  footer,
  notice,
  announce,
  modalForm,
  update,
  match,
  invalid,
  cents,
  priceValue,
  add,
  money,
  date,
  stat,
  rows,
} from "./ui.js";

const channelState = {
  empty: "Sem conexão",
  awaiting: "Verificação pendente",
  verified: "Número verificado",
  requested: "Aguardando autorização",
  active: "Atendimento ativo",
  paused: "Em pausa",
};
const safety =
  "Ao salvar, o WhatsApp em atendimento será pausado até uma nova simulação e autorização.";
const aut = {
  draft: "Sugerir respostas para a equipe",
  answer: "Responder e encaminhar alterações",
  confirm: "Agir após a confirmação do cliente",
};
const baseDone = (b) => Boolean(b.details.summary && b.details.hours && b.details.fallback);
const hasOffer = (b) =>
  (b.document.services || []).some((x) => x.status === "active" && x.availability === "available");
const suggestion = (ctx) =>
  ctx.modules.includes("projects")
    ? "Briefings, projetos e mudanças de escopo."
    : ctx.modules.includes("intake")
      ? "Primeiro atendimento e orientação para a equipe."
      : "Serviços, disponibilidade e agendamentos.";
const has = (ctx, id) => ctx.modules.includes(id);

function steps(ctx, b) {
  const list = [
    [
      "assistente",
      "Personalize sua assistente",
      "Escolha o nome, o tom de voz e as regras do atendimento.",
      baseDone(b),
    ],
  ];
  if (has(ctx, "agenda")) {
    list.push([
      "servicos",
      "Defina os serviços",
      "Adicione um serviço, o preço e a duração.",
      hasOffer(b),
    ]);
    list.push([
      "agenda",
      "Monte a agenda",
      "Defina quem atende, em quais horários e quais serviços oferece.",
      b.staffReady,
    ]);
  }
  if (ctx.role === "owner" && has(ctx, "inbox")) {
    list.push([
      "ensaio",
      "Simule um atendimento",
      "Teste uma conversa antes de ativar o WhatsApp.",
      b.simulated,
    ]);
  }
  return list;
}
function checklist(ctx, b) {
  const items = steps(ctx, b);
  const count = items.filter((x) => x[3]).length;
  const current = items.findIndex((x) => !x[3]);
  return `<section class="panel checklist">
    <div class="section-title"><h2>Primeiros passos</h2><span class="completion">${count} de ${items.length}</span></div>
    <progress aria-label="Configuração concluída" value="${count}" max="${items.length}"></progress>
    <div class="row-list">${items
      .map(
        ([path, title, copy, ok], i) =>
          `<a href="#${path}" class="item" ${i === current ? 'aria-current="step"' : ""}>
        <span class="bullet ${ok ? "done" : ""}">${ok ? icon("check") + '<span class="sr">Concluído</span>' : i + 1}</span>
        <span><strong>${title}</strong><small>${copy}</small></span>${icon("right")}</a>`,
      )
      .join("")}</div>
  </section>`;
}

function volume(rep) {
  if (!rep) return "";
  const values = [
    [
      "Visitas hoje",
      rep.visits_by_day ? (rep.visits_by_day[rep.today] ?? 0) : undefined,
      "agenda",
      "agenda/dia/" + rep.today,
    ],
    ["Visitas no mês", rep.visits, "chart", "relatorios"],
    ["Conversas", rep.conversations, "conversas", "conversas"],
    ["Contatos", rep.contacts, "clientes", "clientes"],
  ].filter((v) => v[1] !== undefined);
  return `<div class="kpis home-summary">${values.map(([label, n, glyph, to]) => `<a href="#${s(to)}">${stat(label, n, glyph)}${icon("arrowup")}</a>`).join("")}</div>`;
}

function followUp(ctx, rep) {
  const actions = [
    ["tasks", "pendencias", "Pendências em aberto", rep?.open_tasks],
    ["inbox", "conversas/equipe", "Conversas com a equipe", rep?.service?.human],
    ["pipeline", "funil", "Oportunidades", rep?.opportunities],
    ["agenda", "agenda", "Ver agenda", null],
  ];
  return `<section class="panel follow-up"><div class="section-title"><h2>Para acompanhar</h2>${has(ctx, "reports") ? link("relatorios", "Relatórios", "arrowup", "text-link") : ""}</div>
    <div class="row-list">${actions
      .filter(([m]) => has(ctx, m))
      .map(
        ([, id, label, v]) =>
          `<a class="item" href="#${id}"><span class="bullet">${icon(id === "funil" ? "funnel" : id.split("/")[0])}</span><strong>${label}</strong><b>${s(v)}</b>${icon("right")}</a>`,
      )
      .join("")}</div></section>`;
}

export async function overview(ctx, live) {
  const [b, line, rep] = await Promise.all([
    request("business"),
    ctx.role === "owner" && has(ctx, "inbox") ? request("channel") : null,
    has(ctx, "reports") ? request("reports") : null,
  ]);
  if (!live()) return;
  const next = steps(ctx, b).find((x) => !x[3]);
  const calendar = has(ctx, "agenda");
  const to = next ? next[0] : calendar ? "agenda" : "clientes";
  const name = s(b.details.assistant);
  const title = next ? `Vamos configurar a ${name}` : `${name} e sua equipe`;
  const primaryAction = next ? next[1] : calendar ? "Abrir agenda" : "Abrir clientes";
  const fg = line?.state === "active";
  const dateHere = rep?.today ? new Date(rep.today + "T12:00Z") : new Date();
  const today = dateHere.toLocaleDateString("pt-BR", {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone: rep?.today ? "UTC" : b.details.timezone,
  });
  const pending = rep?.open_tasks;
  const summary = pending
    ? pending === 1
      ? "Você tem uma pendência em aberto."
      : `Você tem ${pending} pendências em aberto.`
    : calendar
      ? "Consulte os horários e organize os próximos atendimentos."
      : suggestion(ctx);
  main.innerHTML = `<div class="section-title space-name">
    <div><strong>${s(ctx.company)}</strong>${pill(state[ctx.state], ctx.state === "active" ? "success" : "")}</div>
    <span class="today-stamp">${icon("agenda")}${s(today[0].toUpperCase() + today.slice(1))}</span>
    </div>
    <section class="hero">
      <div class="hero-art">${aurora()}</div>
      <div class="hero-info"><span class="eyebrow">${icon("beauty")}${next ? "Configuração inicial" : "Visão geral"}</span>
        <h1>${title}</h1><p>${s(next ? next[2] : summary)}</p>
        <div class="actions">${link(to, primaryAction, "arrow", "primary")}${!next && pending && has(ctx, "tasks") ? link("pendencias", "Ver pendências", "right", "text-link") : ""}</div>
      </div>
    </section>
    ${has(ctx, "inbox") ? queueBanner(rep?.service, link("conversas/fila", "Ver fila", "right", "text-link")) : ""}
    ${next ? "" : volume(rep)}
    <div class="split home-grid">
      ${next ? checklist(ctx, b) : followUp(ctx, rep)}
      <aside class="stack">
        <section class="panel assistant-card">
          <div class="home-id">${mark}<div><small>Assistente</small><h2>${name}</h2></div></div>
          <p>${s(aut[b.details.autonomy])}</p>
          ${b.details.hours ? `<small class="hours">${icon("time")}${s(b.details.hours)}</small>` : ""}
          ${link("assistente", "Editar perfil", "edit", "text-link")}
        </section>
        ${
          line
            ? `<section class="panel channel-card">
          <div class="home-id"><div class="chat-icon">${icon("chat")}</div><div><h2>WhatsApp</h2>
            <small><span class="dot ${fg ? "on" : ""}"></span>${s(channelState[line.state])}${line.suffix ? " · Final " + s(line.suffix) : ""}</small></div></div>
          <p>${ctx.state === "trial" ? "A demonstração não envia mensagens." : fg ? "Autorizado até " + date(line.expires, true) + "." : "O envio depende de conexão e autorização."}</p>
          ${link("whatsapp", line.state === "empty" ? "Ver conexão" : "Gerenciar canal", "arrow", "text-link")}</section>`
            : ""
        }
      </aside>
    </div>`;
}

function publish(b, changes, op = uid()) {
  return request("business", {
    revision: b.revision,
    publication: b.publication,
    operation: op,
    details: b.details,
    document: { ...b.document, services: b.document.services || [] },
    ...changes,
  });
}

export async function assistant(ctx, live) {
  const b = await request("business");
  if (!live()) return;
  const cfg = b.details,
    voice = b.document.personality;
  const zones = {
    "America/Sao_Paulo": "Brasília",
    "America/Manaus": "Manaus",
    "America/Recife": "Recife",
    "America/Fortaleza": "Fortaleza",
    "America/Rio_Branco": "Rio Branco",
    "America/Noronha": "Fernando de Noronha",
  };
  if (!Object.hasOwn(zones, cfg.timezone)) zones[cfg.timezone] = cfg.timezone;
  main.innerHTML =
    header(ctx.segment, "Sua assistente") +
    `
    <form class="split editor" id="assistant">
    <div class="stack">
     <section class="panel fields"><h2>${icon("empresas")}O negócio</h2>
       ${field("assistant", "Nome da assistente", cfg.assistant, 'required minlength="2" maxlength="90"')}
       ${area("summary", "O que sua empresa faz?", cfg.summary, 'required maxlength="1000" placeholder="Ex. Salão especializado em cortes e coloração"')}
       ${field("address", "Endereço ou atendimento online", cfg.address, 'maxlength="350"')}
       ${area("hours", "Dias e horários de atendimento", cfg.hours, 'required maxlength="500" placeholder="Ex. De terça a sábado, das 9h às 18h"')}
       ${select("timezone", "Fuso horário", zones, cfg.timezone)}
       <small>Os horários disponíveis para reserva dependem da grade de cada profissional.</small>
     </section>
     <section class="panel fields"><h2>${icon("conversas")}Voz e estilo</h2>
       <div class="cols">${select("formality", "Linguagem", { informal: "Informal", neutra: "Neutra", formal: "Formal" }, cfg.formality)}
       ${select("tone", "Tom de voz", { acolhedor: "Acolhedor", elegante: "Elegante", direto: "Direto", adaptavel: "Adaptável" }, voice.tone)}
       ${select("length", "Tamanho das respostas", { curta: "Curtas", adaptavel: "Adaptável", detalhada: "Detalhadas" }, voice.length)}
       ${select("emojis", "Emojis", { nenhum: "Nenhum", poucos: "Poucos", adaptavel: "Conforme o contexto" }, voice.emojis)}</div>
       ${area("expressions", "Expressões da sua equipe", voice.expressions, 'maxlength="600"')}
       ${area("strategy", "Como conduzir a conversa", voice.strategy, 'maxlength="1800"')}
     </section>
    </div>
    <aside class="stack">
     <section class="panel fields">
       <h2>${icon("tune")}Autonomia</h2><p>${s(b.guidance)}</p>
       ${select("autonomy", "O que a assistente pode fazer?", aut, cfg.autonomy)}
       ${area("fallback", "O que a equipe deve fazer ao assumir a conversa?", cfg.fallback, 'required maxlength="600" placeholder="Ex. Conferir o pedido com a gerência antes de oferecer desconto"')}
       ${area("rules", "Quando chamar a equipe? Escreva uma regra por linha", cfg.rules.join("\n"), 'maxlength="5600"')}
       <small>Até 16 regras de 350 caracteres. Mantenha aqui apenas informações úteis para o atendimento.</small>
     </section>
     ${b.revision > 1 ? notice(safety) : notice("A personalização não liga a automação. Você pode testar antes de ativar o WhatsApp.")}
     ${footer("Salvar perfil")}
    </aside></form>`;
  const op = uid();
  submit($("#assistant"), async (data) => {
    const { tone, length, emojis, expressions, strategy, rules, ...details } = data;
    const list = rules
      .split("\n")
      .map((x) => x.trim())
      .filter(Boolean);
    if (list.length > 16 || list.some((x) => x.length > 350))
      invalid("Revise o tamanho das regras.");
    await publish(
      b,
      {
        details: { ...details, rules: list },
        document: {
          ...b.document,
          services: b.document.services || [],
          personality: { ...voice, tone, length, emojis, expressions, strategy },
        },
      },
      op,
    );
    announce("Perfil salvo.");
    go("inicio");
  });
}

const priceLabels = {
  fixed: "Preço fixo",
  minimum: "A partir de",
  range: "Faixa de preço",
  evaluation: "Sob avaliação",
  free: "Gratuito",
  variant: "Variações",
};
const publication = { active: "Ativo", inactive: "Inativo", archived: "Arquivado" };
const availability = {
  available: "Disponível",
  consult: "Consultar equipe",
  unavailable: "Indisponível",
};
function price(p) {
  if (!p) return "Preço pendente";
  if (p.kind === "fixed") return money(p.cents);
  if (p.kind === "minimum") return "A partir de " + money(p.cents);
  if (p.kind === "range") return money(p.cents) + " a " + money(p.max_cents);
  return p.kind === "variant" ? p.variants.length + " variações" : priceLabels[p.kind];
}

function editService(b, list, index) {
  const original = list[index] || { id: uid() };
  const op = uid(),
    p = original.price || { kind: "fixed" },
    variants = p.variants || [];
  const form = modalForm(
    index < 0 ? "Novo serviço" : "Editar serviço",
    `
       ${field("name", "Nome", original.name, 'required maxlength="120"')}
       <div class="cols">
          ${field("category", "Categoria", original.category, 'maxlength="80"')}
          ${field("minutes", "Duração em minutos", original.minutes, 'type="number" min="1" max="10080" placeholder="Variável"')}
          ${select("kind", "Como cobrar", priceLabels, p.kind)}
          ${field("value", "Valor em reais", priceValue(p.cents), 'inputmode="decimal" placeholder="0,00"')}
          ${field("max", "Valor máximo em reais", priceValue(p.max_cents), 'inputmode="decimal" placeholder="0,00"')}
       </div>
       <div class="stack" data-variants><strong>Variações do serviço</strong><div class="stack" data-items></div><button type="button" data-variant class="secondary">Adicionar variação</button></div>
       <div class="cols">${select("availability", "Disponibilidade", availability, original.availability || "available")}
       ${select("status", "Situação", publication, original.status || "active")}</div>
       ${area("synonyms", "Outros nomes, separados por vírgula", original.synonyms, 'maxlength="600"')}
       ${area("description", "Descrição para a cliente", original.description, 'maxlength="600"')}
       <details class="service-terms">
        <summary>O que está incluído e em quais condições</summary>
        <div class="stack">
          <small>Estas informações poderão ser compartilhadas no atendimento. Para serviços que exigem análise, selecione Consultar equipe.</small>
          ${area("inclusions", "O que está incluído", original.inclusions, 'maxlength="600"')}
          ${area("exclusions", "O que não está incluído", original.exclusions, 'maxlength="600"')}
          ${area("conditions", "Condições para o valor informado", original.conditions, 'maxlength="600"')}
          ${area("restrictions", "Restrições", original.restrictions, 'maxlength="600"')}
        </div>
       </details>
       ${notice(safety)}`,
    "Salvar serviço",
    async (v) => {
      let itemPrice = { kind: v.kind };
      if (["fixed", "minimum", "range"].includes(v.kind)) itemPrice.cents = cents(v.value);
      if (v.kind === "range") {
        itemPrice.max_cents = cents(v.max);
        if (itemPrice.max_cents <= itemPrice.cents)
          invalid("Escolha um valor máximo maior que o mínimo.");
      }
      if (v.kind === "variant") {
        itemPrice.variants = $$("[data-part]", form).map((el) => {
          const id = el.dataset.part,
            prior = variants.find((x) => x.id === id);
          return {
            ...prior,
            id,
            name: $("[name=vname]", el).value.trim(),
            cents: cents($("[name=vprice]", el).value),
            conditions: $("[name=vterms]", el).value.trim(),
          };
        });
        if (!itemPrice.variants.length || itemPrice.variants.length > 30)
          invalid("Adicione entre 1 e 30 variações.");
      }
      const edited = {
        ...original,
        name: v.name.trim(),
        category: v.category.trim(),
        status: v.status,
        description: v.description,
        inclusions: v.inclusions,
        exclusions: v.exclusions,
        conditions: v.conditions,
        restrictions: v.restrictions,
        synonyms: v.synonyms,
        duration: v.minutes ? "fixed" : "variable",
        minutes: v.minutes ? Number(v.minutes) : null,
        availability: v.availability,
        price: itemPrice,
      };
      if (
        list.some((x) => x.id !== edited.id && x.name.toLowerCase() === edited.name.toLowerCase())
      )
        invalid("Já existe um serviço com esse nome. Edite a ficha dele.");
      const services =
        index < 0 ? [...list, edited] : list.map((x, i) => (i === index ? edited : x));
      await publish(b, { document: { ...b.document, services } }, op);
      update("Serviço salvo.");
    },
    true,
  );
  const part = (v = { id: uid() }) => {
    const el = document.createElement("div");
    el.dataset.part = v.id;
    el.className = "variant-row";
    el.innerHTML =
      field("vname", "Nome", v.name, 'maxlength="120"') +
      field("vprice", "Valor (R$)", priceValue(v.cents), 'inputmode="decimal"') +
      `<button type="button" class="icon-btn" aria-label="Excluir variação">${icon("delete")}</button>` +
      area("vterms", "Quando este valor se aplica", v.conditions, 'maxlength="600"');
    $("button", el).onclick = () => el.remove();
    $("[data-items]", form).append(el);
  };
  variants.forEach(part);
  $("[data-variant]", form).onclick = () => part();
  const display = () => {
    const kind = form.elements.kind.value;
    for (const [input, on] of [
      [form.elements.value, ["fixed", "minimum", "range"].includes(kind)],
      [form.elements.max, kind === "range"],
    ]) {
      input.closest("label").hidden = !on;
      input.required = on;
    }
    $("[data-variants]", form).hidden = kind !== "variant";
    if (kind === "variant" && !$("[data-part]", form)) part();
  };
  form.elements.kind.onchange = display;
  display();
}

export async function catalogue(ctx, live) {
  const b = await request("business");
  if (!live()) return;
  const list = b.document.services || [];
  main.innerHTML =
    header("Atendimento", "Catálogo", add("Novo serviço")) +
    `
      ${has(ctx, "agenda") && hasOffer(b) ? `<div class="note">${icon("agenda")}<span>Para abrir horários, vincule cada serviço a um profissional em Equipe na Agenda.</span>${link("agenda", "Abrir agenda", "right", "text-link")}</div>` : ""}
      <section class="panel">
      <div class="section-title"><h2>Serviços (${list.length})</h2>
       <input type="search" class="filter-input" aria-label="Buscar serviço" placeholder="Buscar serviço"></div>
      <div class="row-list" id="services"></div></section>`;
  const draw = (q) => {
    $("#services").innerHTML =
      list
        .map((x, i) =>
          match(x.name + " " + x.category + " " + x.synonyms, q)
            ? `<button type="button" class="item" data-edit="${i}"><span><strong>${s(x.name)}</strong><small>${s(x.category)}${x.category ? " · " : ""}${x.minutes ? s(x.minutes) + " min" : "Duração variável"} · ${s(availability[x.availability] || "A definir")}</small></span><span class="trailing">${s(price(x.price))}${pill(publication[x.status], x.status === "active" ? "success" : "")}</span>${icon("edit")}</button>`
            : "",
        )
        .join("") ||
      empty(
        list.length ? "Nenhum serviço encontrado" : "Seu primeiro serviço",
        list.length
          ? "Experimente outro termo."
          : "Comece com o nome, a duração e o valor que a assistente pode informar.",
      );
    action("[data-edit]", (btn) => editService(b, list, Number(btn.dataset.edit)));
  };
  draw("");
  $(".filter-input").oninput = (e) => draw(e.target.value);
  action("[data-add]", () => editService(b, list, -1));
}
export async function knowledge(ctx, live) {
  const b = await request("business");
  if (!live()) return;
  const items = b.document.items;
  const categories = { other: "Dúvida frequente", hours: "Horário", policy: "Política da empresa" };
  main.innerHTML =
    header("Atendimento", "Conhecimento", add("Adicionar informação")) +
    `
       <div class="split"><section class="panel"><div class="section-title"><h2>O que a assistente sabe</h2>${pill(items.length + " de 100")}</div>
       <div class="row-list">${items.map((x, i) => `<button class="item" type="button" data-edit="${i}"><span><small>${s(categories[x.category])}</small><strong>${s(x.topic)}</strong><small class="multiline">${s(x.statement)}</small></span>${icon("edit")}</button>`).join("") || empty("Nenhuma informação adicionada", "Inclua respostas sobre como chegar, formas de pagamento ou políticas de atendimento.")}</div></section>
       <aside class="panel"><h2>De onde vêm os preços?</h2><p>O catálogo reúne os valores oficiais. Mantenha aqui as demais informações que podem ser compartilhadas com o público.</p>${link("servicos", "Ver catálogo", "arrow", "text-link")}</aside></div>`;
  const open = (i) => {
    const x = items[i] || {};
    const op = uid();
    modalForm(
      i < 0 ? "Adicionar informação" : "Editar informação",
      `
           ${select("category", "Tipo", categories, x.category)}
           ${field("topic", "Assunto", x.topic, 'required maxlength="100"')}
           ${area("statement", "Informação pública", x.statement, 'required maxlength="500"')}
           ${i >= 0 ? '<label class="inline"><input type="checkbox" name="remove"> Remover esta informação ao salvar</label>' : ""}
           ${notice(safety)}`,
      "Salvar informação",
      async (v) => {
        const { remove, ...entry } = v;
        const updated = items.slice();
        if (i < 0) updated.push(entry);
        else if (remove) updated.splice(i, 1);
        else updated[i] = entry;
        await publish(b, { document: { ...b.document, items: updated } }, op);
        update("Conhecimento atualizado.");
      },
    );
  };
  action("[data-add]", () => open(-1));
  action("[data-edit]", (btn) => open(Number(btn.dataset.edit)));
}

function result(data) {
  const { assistant: who, steps } = data;
  return `<div class="section-title"><h2>Atendimento de exemplo</h2>${pill("Simulação")}</div>
    <div class="bubbles">${steps
      .map(
        (x) => `<div class="bubble"><small>Cliente</small>${s(x.customer)}</div>
     ${x.body && x.route === "send" ? `<div class="bubble mine"><small>${s(who)}</small>${s(x.body)}</div>` : ""}
     ${x.route === "draft" ? `<div class="bubble internal"><small>Sugestão interna · sem envio</small>${s(x.body)}</div>` : ""}
     ${x.route === "handoff" ? notice("A equipe assume daqui em diante. Sem resposta automática.", "hand") : ""}`,
      )
      .join("")}</div>
     ${
       data.canReview
         ? `<form id="review" class="fields">
       <label class="inline"><input type="checkbox" name="review" required>Revisei as ações e a passagem para a equipe.</label>
       <small>A aprovação vale para esta configuração. Você tem até 30 minutos para concluir a revisão.</small>
       ${footer("Aprovar simulação")}
     </form>`
         : notice("Para aprovar sua configuração, faça a simulação principal.", "sim")
     }`;
}
export async function simulation(ctx, live) {
  const b = await request("business");
  if (!live()) return;
  const mainLabel = has(ctx, "agenda")
    ? "Agendamento"
    : has(ctx, "projects")
      ? "Briefing de projeto"
      : has(ctx, "intake")
        ? "Primeiro contato"
        : "Atendimento";
  const choices = {
    standard: mainLabel + " · principal",
    information: "Informações de atendimento",
  };
  if (has(ctx, "agenda") && has(ctx, "intake")) choices.intake = "Primeiro contato";
  const next = steps(ctx, b).find((x) => !x[3]);
  main.innerHTML =
    header("Antes de ligar o canal", "Simulação") +
    `
     <div class="split rev">
      <aside class="stack">
       <section class="panel stack">
         <h2>Teste as regras</h2><p>Um roteiro de exemplo usa os dados da sua empresa. Veja quais ações precisam de confirmação e em que momento a equipe entra.</p>
         ${notice("Este ensaio não chama a IA, envia mensagens nem salva reservas ou pedidos.", "sim")}
         ${b.simulated ? `<small>Configuração aprovada em ${date(b.testDate, true)}.</small>${link("whatsapp", "Ver conexão", "arrow", "text-link")}` : ""}
       </section>
       ${
         b.configured
           ? `<form class="panel fields" id="scenario">
        ${select("scenario", "Exemplo", choices, "standard")}${footer("Simular atendimento")}</form>`
           : ""
       }
      </aside>
      <section class="panel stack" id="transcript" aria-live="polite">
         ${b.configured ? empty("Veja o fluxo por aqui", "Escolha um exemplo e toque em Simular atendimento.") : empty("Falta configurar a empresa", "Preencha os dados pendentes para testar o atendimento.", next ? link(next[0], next[1]) : link("inicio", "Ver primeiros passos"))}
      </section>
     </div>`;
  if (!b.configured) return;
  submit($("#scenario"), async ({ scenario }) => {
    const data = await request("simulation", { scenario, operation: uid(), revision: b.revision });
    if (!live()) return;
    const transcript = $("#transcript");
    transcript.innerHTML = result(data);
    transcript.scrollIntoView({ block: "nearest" });
    if (!data.canReview) return;
    const { id, fingerprint, revision } = data,
      operation = uid();
    submit($("#review"), async () => {
      await request("simulation/approve", { id, fingerprint, revision, operation, reviewed: true });
      if (!live()) return;
      announce("Simulação aprovada. O canal continua como estava.");
      go("inicio");
    });
  });
}
export async function team(ctx, live) {
  const users = await request("team");
  if (!live()) return;
  const roles = { manager: role.manager };
  if (has(ctx, "agenda")) roles.agenda = role.agenda;
  main.innerHTML =
    header("Minha empresa", "Acessos", add("Dar acesso")) +
    `
      <div class="split"><section class="panel"><h2>Quem pode entrar</h2><div class="row-list">${users
        .map((u, i) => {
          const html = `<span><strong>${s(u.email)}</strong><small>${s(role[u.role])}</small></span>
        ${pill(u.enabled ? "Ativo" : "Revogado", u.enabled ? "success" : "")}`;
          return u.role === "owner"
            ? `<div class="item">${html}</div>`
            : `<button type="button" class="item" data-edit="${i}">${html}${icon("edit")}</button>`;
        })
        .join("")}</div></section>
       <aside class="panel stack"><h2>Permissões</h2>
        <div><strong>Titular</strong><p>Gerencia a empresa, os acessos, o WhatsApp e a assinatura.</p></div>
        <div><strong>Gerência</strong><p>Cuida da operação, dos dados dos clientes e da configuração da assistente.</p></div>
        ${roles.agenda ? `<div><strong>Somente Agenda</strong><p>Consulta a grade e cuida das reservas. Vê apenas os dados necessários para marcar horários.</p></div>${link("agenda", "Gerenciar profissionais", "arrow", "text-link")}` : ""}
       </aside>
      </div>`;
  function edit(u) {
    const editing = Boolean(u);
    const opts = u?.role === "agenda" ? { ...roles, agenda: role.agenda } : roles;
    modalForm(
      editing ? "Editar acesso" : "Dar acesso",
      `
            ${field("email", "E-mail individual", u?.email, 'type="email" maxlength="254" required autocomplete="off" ' + (editing ? "readonly" : ""))}
            ${select("role", "Permissão", opts, u?.role || (roles.agenda ? "agenda" : "manager"))}
            ${editing ? select("enabled", "Situação", { yes: "Ativo", no: "Revogado" }, u.enabled ? "yes" : "no") : ""}
            ${notice("A permissão vale assim que você salvar. A pessoa entra com o próprio e-mail. Nenhum convite será enviado.")}
            ${editing ? "" : '<label class="inline"><input type="checkbox" required> Conferi o endereço e o nível de acesso.</label>'}`,
      "Salvar acesso",
      async (v) => {
        await request("team", {
          ...v,
          email: v.email.trim(),
          enabled: v.enabled !== "no",
          revision: u?.revision,
        });
        update("Acesso atualizado.");
      },
    );
  }
  action("[data-add]", () => edit());
  action("[data-edit]", (btn) => edit(users[Number(btn.dataset.edit)]));
}
const controlCopy = {
  cancel: [
    "Cancelar solicitação",
    "O número continua conectado e o atendimento fica em pausa. Para ativar depois, faça uma nova solicitação.",
    "Cancelar solicitação",
  ],
  pause: [
    "Pausar atendimento",
    "A automação para neste canal. Confira as conversas antes de pedir nova autorização.",
    "Pausar",
  ],
  disconnect: [
    "Desconectar número",
    "A ligação com esta empresa será desfeita. Antes de trocar a linha, confira pendências, remova o endereço antigo na YCloud e revogue as credenciais que deixou de usar.",
    "Desconectar",
  ],
  request: [
    "Pedir ativação",
    "Após autorização operacional, as novas mensagens poderão gerar respostas, consumo de IA e ações reais conforme as permissões da assistente. A aprovação do número, sozinha, não libera o envio.",
    "Solicitar ativação",
  ],
};
function wireInstructions(line) {
  return `<section class="panel stack"><h2>Verifique seu número</h2>
       <p>Na YCloud, use o endereço abaixo para receber mensagens, atualizações de entrega e mensagens enviadas pelo aplicativo do WhatsApp.</p>
       <div class="fields">${field("url", "Endereço do webhook", line.url, 'readonly autocomplete="off"')}</div>
       <details><summary>Eventos necessários</summary><div class="code-lines">whatsapp.inbound_message.received<br>whatsapp.message.updated<br>whatsapp.smb.message.created<br><small>Para integrações antigas, o último evento também é aceito como whatsapp.smb.message.echoes.</small></div></details>
       ${line.challenge ? `<p>Do segundo telefone que você cadastrou, envie este código para o número da empresa até ${date(line.challengeUntil, true)}.</p><code data-check>${s(line.challenge)}</code><small>O código aparece apenas agora. Se precisar de outro, refaça a conexão.</small>` : `<p>Se enviou o código, atualize para conferir. Se perdeu o código ou ele venceu, refaça a conexão. O endereço também será renovado.</p>`}
       <div class="actions"><button type="button" class="primary" data-check-state>Conferir agora ${icon("repeat")}</button></div>
       </section>`;
}
export async function connection(ctx, live) {
  const [line, b] = await Promise.all([
    request("channel"),
    has(ctx, "inbox") ? request("business") : null,
  ]);
  if (!live()) return;
  function draw(line) {
    const { state: status, enabled } = line;
    const emptyLine = status === "empty",
      registered = status === "awaiting",
      working = ["active", "requested"].includes(status);
    const stop = status === "requested" ? "cancel" : working ? "pause" : "disconnect";
    const ask =
      enabled &&
      ["verified", "paused"].includes(status) &&
      ctx.state === "active" &&
      line.budget &&
      b?.simulated;
    main.innerHTML =
      header(
        "WhatsApp empresarial",
        "Conexão",
        `<button class="secondary" type="button" data-refresh>${icon("repeat")}Atualizar</button>`,
      ) +
      `
          <div class="split"><div class="stack"><section class="panel stack">
           <div class="section-title"><h2>${emptyLine ? "Seu número" : "Final " + s(line.suffix)}</h2>${pill(channelState[status], status === "active" ? "success" : "")}</div>
           ${emptyLine ? "<p>Conecte uma linha empresarial própria com coexistência ativa na YCloud. Você vai precisar de outro telefone para confirmar a conexão.</p>" : rows({ Provedor: line.provider, Verificação: date(line.confirmed, true), ...(status === "active" ? { "Autorização até": date(line.expires, true) } : {}) })}
           ${!enabled ? notice("A conferência de números está indisponível. Fale com a Tribel antes de cadastrar sua linha.") : ""}
           ${enabled && ctx.state === "active" && line.budget === false ? notice("Este plano não tem limite de IA disponível para ativação.", "wallet") : ""}
           ${status === "requested" ? notice("Aguardando a autorização operacional da Tribel. O atendimento ainda está em pausa.", "time") : ""}
           <div class="actions">
           ${enabled && (emptyLine || registered) ? `<button type="button" class="${registered ? "secondary" : "primary"}" data-register>${registered ? "Refazer conexão" : "Conectar número"} ${icon("conexoes")}</button>` : ""}
           ${ask ? '<button class="primary" type="button" data-control="request">Pedir ativação</button>' : ""}
           ${!emptyLine ? `<button type="button" class="secondary warning" data-control="${working ? "pause" : "disconnect"}">${controlCopy[stop][0]}</button>` : ""}
           </div></section>
           ${registered && enabled ? wireInstructions(line) : ""}
           </div>
           <aside class="panel stack"><h2>Antes de atender</h2>
           <p>Após a verificação, a empresa solicita a ativação. A Tribel confere os limites e autoriza a operação separadamente.</p>
           ${link("assinatura", ctx.state === "active" ? "Ver assinatura" : "Conferir assinatura e limite", "right", "text-link")}
           ${b ? link("ensaio", b.simulated ? "Rever simulação" : "Simular atendimento", "right", "text-link") : ""}
           <small>Cada empresa usa o próprio número. Se trocar as credenciais ou remover o webhook, pause a linha primeiro.</small></aside>
          </div>`;
    action("[data-refresh]", refresh);
    action("[data-check-state]", async () => {
      const fresh = await request("channel");
      if (!live()) return;
      if (fresh.state === status && fresh.revision === line.revision)
        announce("Ainda aguardamos a verificação. Confira o webhook e a mensagem.");
      else draw(fresh);
    });
    action("[data-control]", (btn) => {
      const code = btn.dataset.control;
      const copy = code === "pause" ? controlCopy[stop] : controlCopy[code];
      confirm(...copy, async () => {
        await request("channel/control", { revision: line.revision, action: code });
        update("Estado da conexão atualizado.");
      });
    });
    action("[data-register]", () => {
      const tel =
        'type="tel" required maxlength="16" pattern="\\+[1-9][0-9]{7,14}" placeholder="+55DDDNÚMERO" autocomplete="off"';
      const privateEntry =
        'required type="password" autocomplete="new-password" minlength="16" maxlength="500" spellcheck="false"';
      modalForm(
        registered ? "Refazer conexão" : "Conectar número",
        `
             <p>Use os telefones com +, código do país e DDD, sem espaços. As chaves devem pertencer a esta empresa.</p>
             ${field("number", "WhatsApp da empresa", "", tel)}
             ${field("verifier", "Segundo telefone para conferência", "", tel)}
             ${field("waba", "ID da conta WhatsApp Business (WABA)", "", 'inputmode="numeric" pattern="[0-9]{5,30}" required autocomplete="off"')}
             ${field("api", "Chave de API da YCloud", "", privateEntry)}
             ${field("secret", "Segredo de assinatura do webhook", "", privateEntry)}
             ${notice(registered ? "A nova conexão substituirá o endereço e o código anteriores." : "As chaves serão armazenadas de forma protegida para atender por este número.")}`,
        "Conferir na YCloud",
        async (v) => {
          if (v.number === v.verifier) invalid("Use um segundo número para verificar a ligação.");
          const fresh = await request("channel/register", { ...v, revision: line.revision });
          if (live()) draw(fresh);
        },
      );
    });
  }
  draw(line);
}
export const invoiceState = { paid: "Paga", open: "Em aberto", overdue: "Vencida" };
export async function subscription(ctx, live) {
  const { subscription: sub, invoices, usage } = await request("subscription");
  if (!live()) return;
  const sum = (k) => usage.reduce((v, row) => v + Number(row[k]), 0);
  const cost = sum("committed_microbrl"),
    cap = Number(sub.cap_microbrl);
  main.innerHTML =
    header("Minha empresa", "Assinatura") +
    `
      <div class="split">
      <section class="panel stack"><div class="section-title"><h2>${s(sub.name)}</h2>${pill(state[sub.state], sub.state === "active" ? "success" : "")}</div>
       ${rows({ Mensalidade: sub.state === "trial" ? "Demonstração gratuita" : money(sub.monthly_cents), "Data-base da assinatura": date(sub.billing_anchor), ...(sub.next_plan ? { "Próximo plano": sub.next_plan } : {}) })}
       <small>Os pagamentos são conferidos pela Tribel. Para alterar seu plano ou tirar dúvidas, fale com a equipe.</small>
      </section>
      <section class="panel stack"><h2>Uso de IA no mês</h2>
       ${
         cap
           ? `<progress max="${cap}" value="${Math.min(cost, cap)}"></progress>${rows({ Limite: money(cap, 1e6), Comprometido: money(cost, 1e6), Confirmado: money(sum("settled_microbrl"), 1e6), "A conferir": sum("waiting") })}
        <small>Valores operacionais, incluindo reservas de segurança. A mensalidade é fixa.</small>`
           : "<p>O atendimento com IA está desabilitado neste plano.</p>"
       }
      </section>
      </div>
      <section class="panel"><div class="section-title"><h2>Faturas</h2>${pill(invoices.length)}</div>
       <div class="row-list">${invoices.map((x) => `<div class="item"><span><strong>${money(x.monthly_cents)}</strong><small>Vencimento em ${date(x.due)}</small></span>${x.paid_at ? `<small>Pagamento em ${date(x.paid_at)}</small>` : ""}${pill(invoiceState[x.status], x.status === "paid" ? "success" : x.status === "overdue" ? "danger" : "")}</div>`).join("") || empty("Sem faturas", "As faturas aparecerão aqui assim que forem emitidas.")}</div></section>`;
}
