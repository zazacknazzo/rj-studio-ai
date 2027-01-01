import {
  main,
  $,
  safe as s,
  action,
  header,
  link,
  pill,
  money,
  priceValue,
  cents,
  invalid,
  rows,
  field,
  area,
  cmd,
  bind,
  update,
  uid,
  modalForm,
  notice,
  select,
  date,
  request,
  empty,
  explain,
  refresh,
  stat,
  icon,
} from "./ui.js";
import { invoiceState } from "./setup.js";

const modules = {
  crm: "Clientes",
  inbox: "Conversas",
  agenda: "Agenda",
  pipeline: "Funil",
  tasks: "Pendências",
  reports: "Relatórios",
};
export const lookup = (items, code) => items.find((x) => x.code === code)?.name || code;
export const label = (row) => row.name + " · " + row.id.slice(0, 8);
export const company = (d, key) => {
  const x = d.companies.find((x) => x.id === key);
  return x ? label(x) : key ? "Empresa indisponível" : "Plataforma";
};
const micro = (v) => Number(v) / 1000000;
export const precision = (v) =>
  micro(v).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
    minimumFractionDigits: 2,
    maximumFractionDigits: 6,
  });
const confirmRow = (label) =>
  `<label class="inline"><input type="checkbox" required>${s(label)}</label>`;
const eligible = (d, x) =>
  d.plans.filter(
    (p) =>
      x.plan !== "piloto-rj" &&
      p.enabled &&
      p.monthly_cents &&
      p.code !== x.plan &&
      p.code !== x.next_plan,
  );
function edit(d, plans, item) {
  const op = uid();
  const editing = !!item;
  const segment = !plans;
  const title = plans
    ? editing
      ? "Editar plano"
      : "Novo plano"
    : editing
      ? "Editar segmento"
      : "Novo segmento";
  const current = item?.modules || Object.keys(modules);
  const checks = Object.entries(modules)
    .filter(([k]) => d.modules.includes(k))
    .map(
      ([k, v]) =>
        `<label class="inline"><input type="checkbox" name="module" value="${s(k)}" ${current.includes(k) ? "checked" : ""} ${k === "crm" ? "disabled" : ""}>${s(v)}</label>`,
    )
    .join("");
  const impacted =
    segment && editing ? d.companies.filter((x) => x.vertical === item.code).length : 0;
  modalForm(
    title,
    (editing
      ? rows({ Código: item.code, Versão: item.revision })
      : field(
          "code",
          "Código permanente",
          "",
          "required pattern='[a-z][a-z0-9_\\-]{1,38}' placeholder='Letras minúsculas, algarismos, hífen ou sublinhado'",
        )) +
      field("name", "Nome", item?.name, 'required minlength="2" maxlength="90"') +
      (plans
        ? field(
            "monthly",
            "Mensalidade em reais",
            priceValue(item?.monthly_cents),
            'required inputmode="decimal" placeholder="0,00"',
          ) +
          field(
            "cap",
            "Limite mensal de IA em reais",
            item ? String(micro(item.cap_microbrl)).replace(".", ",") : "0",
            'required inputmode="decimal"',
          ) +
          "<small>O limite zero mantém o envio automático bloqueado.</small>"
        : area(
            "guidance",
            "Orientação de atendimento",
            item?.guidance || "",
            'required minlength="10" maxlength="1800" rows="5"',
          )) +
      `<fieldset class="module-options"><legend>Módulos</legend>${checks}</fieldset>
       <label class="inline"><input type="checkbox" name="enabled" ${(item?.enabled ?? plans) ? "checked" : ""}>Oferecer em novos cadastros</label>` +
      (impacted
        ? notice(
            "Esta mudança pausa o WhatsApp de até " +
              impacted +
              " empresa(s) para uma nova validação.",
            "alert",
          ) + confirmRow("Entendi a pausa dos canais e conferi a orientação.")
        : segment
          ? notice(
              "Revise o conteúdo e as permissões antes de habilitar um segmento para novas empresas.",
            )
          : ""),
    "Salvar",
    async (v, data) => {
      const form = {
        name: v.name,
        code: item?.code || v.code,
        operation: op,
        revision: item?.revision ?? null,
        enabled: !!v.enabled,
        modules: [
          ...new Set([
            "crm",
            ...data.getAll("module"),
            ...current.filter((k) => !Object.hasOwn(modules, k)),
          ]),
        ],
      };
      if (plans) {
        form.monthly_cents = cents(v.monthly);
        if (!/^\d{1,6}([,.]\d{1,6})?$/.test(v.cap.trim()))
          invalid("Informe o limite em reais, com até seis casas decimais.");
        form.cap_microbrl = Math.round(Number(v.cap.replace(",", ".")) * 1e6);
        if (form.cap_microbrl > 1e11) invalid("O limite mensal máximo é de R$ 100.000,00.");
      } else {
        form.guidance = v.guidance;
        form.safeguards = item?.safeguards || [];
      }
      await request("tribel/" + (plans ? "plan" : "vertical"), form);
      update(plans ? "Plano salvo." : "Segmento salvo.");
    },
    true,
  );
}
export function catalogue(d, plans) {
  // Only show available or administrator-created templates, never the disabled lab examples.
  const list = plans
    ? d.plans
    : d.verticals.filter(
        (x) => x.enabled || x.revision > 1 || x.code === "beleza" || !x.safeguards.length,
      );
  const count = (x) =>
    d.companies.filter((c) =>
      plans ? c.plan === x.code || c.next_plan === x.code : c.vertical === x.code,
    ).length;
  const card = (x, i) => {
    const blocked = plans && (x.code === "sandbox" || count(x) > 0);
    const info = plans
      ? {
          Mensalidade: x.monthly_cents ? money(x.monthly_cents) : "Sem cobrança",
          "Limite de IA": precision(x.cap_microbrl),
        }
      : { Versão: x.revision };
    return `<section class="panel contract"><div class="section-title">
            <h2>${s(x.name)}</h2>${pill(x.enabled ? "Disponível" : "Desativado", x.enabled ? "success" : "")}
            </div><small>${s(x.code)}</small>${rows({ ...info, "Empresas vinculadas": count(x) })}
            ${plans ? "" : `<details><summary>Orientação</summary><p class="multiline">${s(x.guidance)}</p></details>`}
            <div class="actions">${x.modules
              .filter((k) => Object.hasOwn(modules, k))
              .map((k) => pill(modules[k]))
              .join("")}</div>
            ${
              blocked
                ? notice(
                    x.code === "sandbox"
                      ? "Plano de demonstração sem cobrança."
                      : "Crie outro plano para manter as condições das assinaturas em vigor.",
                  )
                : `<button type="button" data-offer="${i}">${icon("edit")}Editar</button>`
            }</section>`;
  };
  main.innerHTML =
    header(
      "Configuração",
      plans ? "Planos" : "Segmentos",
      cmd("new", plans ? "Novo plano" : "Novo segmento", "add", "primary"),
    ) +
    `<p>${plans ? "A assinatura tem mensalidade fixa. Cada empresa recebe os módulos comuns ao plano e ao seu segmento." : "Defina a orientação e os módulos disponíveis para as empresas. A configuração se aplica a todas as empresas do segmento."}</p>
       <div class="report-grid">${list.map(card).join("")}</div>`;
  bind({ new: () => edit(d, plans) });
  action("[data-offer]", (btn) => edit(d, plans, list[Number(btn.dataset.offer)]));
}
export function subscribe(d, x, action) {
  const operation = uid();
  const plans = eligible(d, x);
  const choose = ["activate", "plan"].includes(action);
  const [title, message, button] = {
    activate: [
      "Ativar assinatura",
      "A primeira mensalidade será registrada com vencimento hoje. O registro não faz débito automático.",
      "Ativar assinatura",
    ],
    plan: [
      "Trocar plano",
      "A alteração terá efeito no próximo ciclo. A cobrança atual fica como está.",
      "Agendar troca",
    ],
    cancel_change: ["Cancelar troca", "Manter o plano atual no próximo ciclo.", "Cancelar troca"],
    suspend: [
      "Suspender empresa",
      "Encerra os acessos e pausa o canal agora. O sistema mantém faturas e dados. Novas mensalidades ficam suspensas.",
      "Suspender empresa",
    ],
    resume: [
      "Retomar empresa",
      "Libera novos acessos. Se o ciclo contratado já tiver terminado, uma nova mensalidade será registrada hoje. O canal exige nova autorização.",
      "Retomar empresa",
    ],
  }[action];
  if (choose && !plans.length) {
    return modalForm(
      title,
      empty(
        "Sem outro plano disponível",
        "Cadastre um plano comercial antes de continuar.",
        link("planos", "Ver planos"),
      ),
      "Fechar",
      async () => {},
    );
  }
  const prices = Object.fromEntries(
    plans.map((p) => [p.code, p.name + " · " + money(p.monthly_cents) + " / mês · " + p.code]),
  );
  modalForm(
    title,
    rows({
      Empresa: label(x),
      "Plano atual": lookup(d.plans, x.plan),
      ...(x.next_plan ? { "Próximo plano": lookup(d.plans, x.next_plan) } : {}),
    }) +
      (choose ? select("plan", "Plano", prices, plans[0].code) : "") +
      notice(message, action === "suspend" ? "alert" : "wallet") +
      confirmRow("Conferi a empresa e autorizo esta alteração."),
    button,
    async (values) => {
      await request("tribel/subscription", {
        company: x.id,
        action,
        revision: x.revision,
        operation,
        ...(choose
          ? { plan: values.plan, plan_revision: plans.find((p) => p.code === values.plan).revision }
          : {}),
      });
      update("Assinatura atualizada.");
    },
  );
}
export function subscriptionOptions(x) {
  if (!x.provisioned_at) return "";
  if (x.state === "suspended") return cmd("resume", "Retomar empresa", "repeat");
  if (!["trial", "active"].includes(x.state)) return "";
  const primary =
    x.state === "trial"
      ? cmd("activate", "Ativar assinatura", "wallet", "primary")
      : cmd("plan", "Trocar plano", "repeat");
  return (
    primary +
    (x.next_plan ? cmd("cancel_change", "Cancelar troca", "close") : "") +
    cmd("suspend", "Suspender empresa", "hand")
  );
}

function reconcile(d, x) {
  const paid = !x.paid_at;
  const op = uid();
  const title = paid ? "Registrar pagamento" : "Reabrir fatura";
  modalForm(
    title,
    rows({
      Empresa: company(d, x.tenant),
      Referência: x.id.slice(0, 8),
      Vencimento: date(x.due),
      "Valor integral": money(x.monthly_cents),
    }) +
      notice(
        paid
          ? "Registre apenas o pagamento integral conferido no extrato. A Tribel não realiza a transferência."
          : "Esta ação corrige os registros internos. Não há estorno financeiro.",
        "wallet",
      ) +
      field("amount", "Confirme o valor em reais", "", "required inputmode=decimal") +
      confirmRow("Conferi o lançamento e a empresa."),
    title,
    async ({ amount }) => {
      const value = cents(amount);
      if (value !== x.monthly_cents) invalid("O valor precisa coincidir com o total da fatura.");
      await request("tribel/reconcile", {
        invoice: x.id,
        operation: op,
        revision: x.revision,
        paid,
        cents: value,
      });
      update(paid ? "Pagamento registrado." : "Fatura reaberta.");
    },
  );
}

export function finances(d) {
  const f = d.finance;
  return `<div class="kpis money">${[
    ["Receita mensal recorrente", f.monthly_recurring, "Assinaturas ativas"],
    ["Recebido no mês", f.receipts_this_month, "Pagamentos conferidos"],
    ["Em aberto", f.outstanding, "Inclui faturas vencidas"],
    ["Em atraso", f.overdue, "Vencimentos anteriores a hoje"],
  ]
    .map(([name, value, info]) => stat(name, money(value), "wallet", info))
    .join("")}</div>`;
}

export async function ledger(d, live, ref) {
  const all = Object.fromEntries([["all", "Todas"], ...d.companies.map((x) => [x.id, label(x)])]);
  main.innerHTML =
    header("Assinaturas", "Financeiro", cmd("refresh", "Atualizar", "repeat")) +
    finances(d) +
    `<div class="filters searchbar bill-filters">
         ${select("company", "Faturas por empresa", all, ref || "all")}${select("status", "Situação", { all: "Todas", unpaid: "Em aberto ou vencidas" }, "all")}
       </div><section class="panel index-list"><div class="section-title"><h2>Faturas</h2><small role="status"></small></div>
       <div id="bills" class="row-list"></div><div id="next" class="actions"></div></section>
       <small>Indicadores de todas as empresas. A lista abaixo dos filtros usa vencimentos e recebimentos no horário de Brasília.</small>`;
  const input = $("[name=company]"),
    status = $("[name=status]"),
    box = $("#bills"),
    more = $("#next"),
    info = $(".index-list [role=status]");
  let seq = 0,
    after,
    items = [];
  const result = (x, i) => `<button class="item bill" type="button" data-bill="${i}">
        <span><strong>${s(company(d, x.tenant))}</strong><small>${s(lookup(d.plans, x.plan))} · ${s(x.id.slice(0, 8))}</small></span>
        <span><strong>${money(x.monthly_cents)}</strong><small>Vencimento em ${date(x.due)}</small>${x.paid_at ? `<small>Pagamento em ${date(x.paid_at)}</small>` : ""}</span>
        ${pill(invoiceState[x.status], x.status === "paid" ? "success" : x.status === "overdue" ? "danger" : "")}${icon("right")}
       </button>`;
  async function load(extend = false) {
    const v = ++seq;
    info.textContent = "Consultando…";
    if (!extend) {
      box.replaceChildren();
      more.replaceChildren();
      items = [];
    }
    try {
      const part = await request("tribel/invoices", {
        company: input.value === "all" ? null : input.value,
        unpaid: status.value === "unpaid",
        after: extend ? after : null,
      });
      if (!live() || v !== seq) return;
      after = part.after;
      items.push(...part.invoices);
      box.innerHTML =
        items.map(result).join("") ||
        empty(
          "Nenhuma fatura",
          "Assim que uma mensalidade for registrada, você poderá conferir o pagamento aqui.",
        );
      more.innerHTML = after ? cmd("more", "Mostrar anteriores", "history") : "";
      action("[data-bill]", (btn) => reconcile(d, items[Number(btn.dataset.bill)]), box);
      bind({ more: () => load(true) }, more);
      info.textContent = items.length ? items.length + " na tela" : "";
    } catch (err) {
      if (live() && v === seq) info.textContent = explain(err);
    }
  }
  bind({ refresh });
  input.onchange = () => {
    history.replaceState(
      null,
      "",
      "#financeiro" + (input.value === "all" ? "" : "/" + input.value),
    );
    load();
  };
  status.onchange = () => load();
  await load();
}
