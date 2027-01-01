import {
  main,
  $,
  action,
  request,
  header,
  link,
  empty,
  pill,
  icon,
  bind,
  uid,
  safe as s,
  field,
  area,
  modalForm,
  dialog,
  modal,
  update,
  match,
  cents,
  date,
  stat,
  rows,
  cmd,
  listing,
  pageList,
  inputSearch,
  select,
  notice,
} from "./ui.js";
import { chooseCustomer } from "./people.js";
import { contactPhone } from "./agenda-review.js";

const types = {
  manual: "Tarefa",
  technical: "Orientação",
  lead: "Oportunidade",
  return: "Retorno",
  chat: "Conversa",
  identity: "Identidade",
  review: "Conferência",
  photo: "Imagem",
  intake: "Pedido",
};
const name = (p) => p?.name || p?.phone || "Contato em revisão";
const describe = (p, task) => task.reason || types[task.kind] || "Tarefa";
const owner = (x) => x.owner || "Equipe";
const moment = (x, today) =>
  x.status === "open"
    ? x.due < today
      ? "Atrasada"
      : x.due === today
        ? "Hoje"
        : date(x.due)
    : x.status === "cancelled"
      ? "Cancelada"
      : "Resolvida";
function choose(data, row) {
  const options = row?.kind === "technical" ? data.operators : ["", ...data.owners];
  return select(
    "owner",
    "Responsável",
    Object.fromEntries(options.map((v) => [v, v || "Equipe"])),
    row?.owner || "",
  );
}
function create(data, p) {
  const key = uid();
  modalForm(
    "Nova pendência",
    `
      <div><strong>${s(name(p))}</strong><small>${s(contactPhone(p.phone))}</small></div>
      ${p.contactStopped ? notice("Não contate este número. Registre apenas tarefas internas.", "hand") : ""}
      ${field("reason", "O que a equipe precisa fazer?", "", 'required maxlength="240"')}
      ${field("due", "Para quando?", data.today, `type="date" min="${s(data.today)}" required`)}
      ${choose(data)}
      <label class="inline"><input type="checkbox" name="urgent">Marcar como urgente</label>
      <small>A tarefa é interna e não envia mensagens.</small>`,
    "Criar pendência",
    async (v) => {
      await request("tasks", { ...v, op: "create", customer: p.id, key, urgent: !!v.urgent });
      update("Pendência criada.");
    },
  );
}
function detail(data, row, p) {
  const canEdit = row.status === "open" && row.canManage !== false;
  const canEnd =
    canEdit &&
    !row.source.startsWith("chat:") &&
    !row.source.startsWith("case:") &&
    row.kind !== "identity";
  const links = p
    ? link("clientes/" + p.id, "Ver ficha", "clientes", "text-link") +
      (p.conversation
        ? link("conversas/" + p.conversation, "Ver conversa", "conversas", "text-link")
        : "")
    : "";
  modal(
    describe(p, row),
    `<div class="stack">
      <strong>${s(name(p))}</strong>${row.status === "cancelled" ? "" : `<p class="multiline">${s(row.action)}</p>`}
      ${p?.contactStopped ? notice("Este número tem uma restrição de contato. Não envie mensagens.", "hand") : ""}
      ${rows({ Situação: moment(row, data.today), Data: date(row.due), Responsável: owner(row), Urgente: row.urgent ? "Sim" : "Não" })}
      <div class="actions">${links}</div>
      <details><summary>Histórico</summary>${row.status === "cancelled" && row.action ? `<p class="multiline">Ação cancelada · ${s(row.action)}</p>` : ""}<div class="row-list">${row.history
        .slice()
        .reverse()
        .map(
          (h) =>
            `<div class="item"><span><strong>${s(h.event)}</strong><small>${date(h.at, true)} · ${s(h.actor)}</small></span></div>`,
        )
        .join("")}</div></details>
      ${
        !canEdit
          ? ""
          : `<div class="actions">
         ${cmd("assign", "Atribuir", "usuarios")}
         ${cmd("later", "Mudar data", "time")}
         ${row.canAnswer ? cmd("answer", "Responder à equipe", "conversas", "primary") : ""}
         ${canEnd ? cmd("done", "Resolver", "check", "primary") : ""}
      </div>${!canEnd ? notice(row.kind === "identity" ? "Confirme a identidade na ficha." : "Confira o atendimento na origem para concluir.", "alert") : ""}`
      }
      </div>`,
  );
  function edit(op) {
    const title = {
      done: "Resolver pendência",
      assign: "Alterar responsável",
      later: "Mudar data",
      answer: "Orientação da equipe",
    }[op];
    const key = uid();
    const html = {
      assign: choose(data, row),
      later: field(
        "due",
        "Nova data",
        row.due < data.today ? data.today : row.due,
        `type="date" required min="${s(data.today)}"`,
      ),
      done: "<p>Confirme que o trabalho foi concluído. A equipe poderá consultar o histórico.</p>",
      answer:
        area("answer", "Resposta para a equipe", "", 'required maxlength="360"') +
        field("amount", "Valor em reais, se confirmado", "", "inputmode=decimal") +
        notice(
          "Somente informações aprovadas para o atendimento. Esta decisão não envia uma mensagem.",
        ),
    }[op];
    modalForm(
      title,
      `<div><strong>${s(name(p))}</strong><p>${s(row.action)}</p></div>${html}`,
      op === "done" ? "Confirmar resolução" : "Salvar",
      async ({ amount, ...values }) => {
        await request("tasks", {
          op,
          id: row.id,
          version: row.version,
          key,
          ...values,
          ...(amount ? { cents: cents(amount) } : {}),
        });
        update(op === "done" ? "Pendência resolvida." : "Pendência atualizada.");
      },
    );
  }
  bind(
    {
      assign: () => edit("assign"),
      later: () => edit("later"),
      done: () => edit("done"),
      answer: () => edit("answer"),
    },
    dialog,
  );
}
export async function tasks(ctx, live, id) {
  const data = await request("tasks");
  if (!live()) return;
  const { items, crm, today } = data;
  document.dispatchEvent(new CustomEvent("tribel:due", { detail: data.count }));
  const byId = new Map(crm.customers.map((x) => [x.id, x]));
  const open = items.filter((x) => x.status === "open");
  const review = ctx.modules.includes("inbox")
    ? link("conversas/equipe", "Com a equipe", "conversas")
    : "";
  main.innerHTML =
    header(
      "Rotina da equipe",
      "Pendências",
      review + cmd("create", "Nova pendência", "add", "primary"),
    ) +
    `
       <div class="kpis">${stat("Em aberto", open.length, "pendencias")}
         ${stat("Até hoje", data.count, "clientes", "Contatos com tarefa")}
         ${stat("Urgentes", open.filter((x) => x.urgent).length, "alert")}
         ${stat("Comigo", open.filter((x) => x.owner === data.me).length, "usuarios")}</div>
       <div class="filters searchbar">
        ${inputSearch("Buscar contato ou tarefa")}
        ${select("status", "Fila", { open: "Em aberto", today: "Até hoje", future: "Futuras", urgent: "Urgentes", done: "Resolvidas", cancelled: "Canceladas" }, "open")}
        ${select("who", "Responsável", Object.fromEntries([["all", "Todos"], ["mine", "Comigo"], ["none", "Sem atribuição"], ...data.owners.map((o) => ["o:" + o, o])]), "all")}
       </div>${listing("queue", "Tarefas")}`;
  const q = $(".search-field input"),
    status = $("[name=status]"),
    who = $("[name=who]");
  function draw() {
    const subset = items.filter((x) => {
      const p = byId.get(x.customer);
      if (!match([p?.name, p?.phone, x.reason, x.action, x.owner].join(" "), q.value)) return false;
      if (
        !["all", x.owner ? "o:" + x.owner : "none", x.owner === data.me ? "mine" : ""].includes(
          who.value,
        )
      )
        return false;
      if (["done", "cancelled"].includes(status.value)) return x.status === status.value;
      return (
        x.status === "open" &&
        (status.value === "open" ||
          (status.value === "urgent" && x.urgent) ||
          (status.value === "today" && x.due <= today) ||
          (status.value === "future" && x.due > today))
      );
    });
    const render = (x, i) => {
      const p = byId.get(x.customer);
      const tone =
        x.status === "cancelled"
          ? ""
          : x.status !== "open"
            ? "success"
            : x.due < today
              ? "danger"
              : x.urgent
                ? "gold"
                : "";
      return `<button class="item" data-task="${i}" type="button">
            <span class="bullet ${x.urgent && x.status === "open" ? "priority" : ""}">${icon(x.status === "cancelled" ? "close" : x.status !== "open" ? "check" : x.urgent ? "alert" : "pendencias")}</span>
            <span><strong>${s(describe(p, x))}</strong><small>${s(name(p))} · ${s(owner(x))}</small>
              ${x.action && x.kind !== "manual" && x.status !== "cancelled" ? `<small>${s(x.action)}</small>` : ""}</span>
            ${pill(moment(x, today), tone)}${icon("right")}</button>`;
    };
    pageList(
      $("#queue"),
      subset,
      render,
      empty(
        items.length ? "Nenhum resultado" : "Tudo em dia",
        items.length
          ? "Escolha outros filtros para ver mais tarefas."
          : "Crie uma tarefa para lembrar ou delegar um retorno.",
      ),
      () => {
        action("[data-task]", (btn) => {
          const row = subset[Number(btn.dataset.task)];
          detail(data, row, byId.get(row.customer));
        });
      },
    );
  }
  draw();
  bind({ create: () => chooseCustomer(crm, "Nova pendência", (p) => create(data, p)) });
  q.oninput = status.onchange = who.onchange = draw;
  if (id) {
    history.replaceState(null, "", "#pendencias");
    if (id.startsWith("tarefa-")) {
      const item = items.find((x) => "tarefa-" + encodeURIComponent(x.id) === id);
      if (item && item.status === "open") detail(data, item, byId.get(item.customer));
      else update("Esta pendência não está mais aberta.");
      return;
    }
    const p = crm.customers.find((x) => encodeURIComponent(x.id) === id && x.kind === "customer");
    if (p) create(data, p);
  }
}
