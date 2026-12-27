import {
  main,
  skeleton,
  dialog,
  modal,
  feedback,
  request,
  explain,
  safe as s,
  icon,
  announce,
} from "./ui.js";
import { duration, visitTime, visitStatus } from "./visit-summary.js";
import { contactPhone as phone } from "./agenda-review.js";

const money = (v) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(
    v / 100,
  );
const day = (val) => val?.slice(0, 10).split("-").reverse().join("/") || "";
const text = (title, msg) =>
  msg
    ? `<div class="care-fact"><dt>${s(title)}</dt><dd>${s(msg)}</dd></div>`
    : "";
const kind = {
  customer: "Cliente",
  supplier: "Fornecedor",
  spam: "Spam",
  personal: "Pessoal",
};
let viewed;
function memoryRows(items) {
  return (
    items
      .map(
        (
          m,
        ) => `<button class="care-record" data-care="memory" data-key="${m.id}">
    <span><small>${s(m.title)} · ${m.visit?.day ? "Visita realizada em " + day(m.visit.day) : day(m.recorded_at)}</small><b>${s(m.value)}</b><small>${s(m.confidence)} · ${m.state === "inactive" ? "Desativada" : m.allowed ? "Disponível para a Lívia" : "Somente equipe"}</small></span>${icon("right")}</button>`,
      )
      .join("") || "<p>Nenhuma memória disponível.</p>"
  );
}
function memories(target, p, data, current) {
  viewed = { id: p.id, rows: data.memories };
  target.innerHTML = `<h3>Memórias</h3><form class="care-lookup"><label class="care-find">${icon("search")}<input required type="search" maxlength="220" aria-label="Buscar no histórico" placeholder="Ex. Antes do casamento"></label><button>Buscar</button></form>
   <p role="status">${data.semantic ? "" : "Busca por significado indisponível. Você ainda pode consultar o histórico."}</p><div class="care-results">${memoryRows(data.memories)}</div>`;
  const form = target.querySelector("form"),
    input = form.querySelector("input"),
    out = target.querySelector(".care-results"),
    note = target.querySelector("[role=status]");
  const submit = form.querySelector("button");
  let seq = 0;
  input.oninput = () => {
    seq++;
    submit.disabled = false;
    if (!input.value)
      request("memory/" + encodeURIComponent(p.id))
        .then((next) => {
          if (current() && !input.value) memories(target, p, next, current);
        })
        .catch((err) => (note.textContent = explain(err)));
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    const term = input.value.trim(),
      ticket = ++seq;
    if (!term) return;
    submit.disabled = true;
    note.textContent = "Buscando no histórico…";
    try {
      const r = await request("memory/search", { customer: p.id, query: term });
      if (!current() || ticket !== seq) return;
      note.textContent = r.ambiguous
        ? "Há mais de uma possibilidade. Confirme com a cliente."
        : r.semantic
          ? "Resultados para a conversa"
          : "Busca apenas por texto.";
      viewed = { id: p.id, rows: r.results };
      out.innerHTML = r.results.length
        ? memoryRows(r.results)
        : "<p>Nenhum resultado. Tente outro termo ou limpe a busca para ver o histórico.</p>";
    } catch (err) {
      if (current() && ticket === seq) note.textContent = explain(err);
    } finally {
      if (current() && ticket === seq) submit.disabled = false;
    }
  };
}
export function memoryAction(person, key, reload) {
  const m = viewed?.id === person.id && viewed.rows.find((x) => x.id === key);
  if (!m) return;
  const active = m.state !== "inactive";
  function show(confirm) {
    modal(
      confirm ? "Excluir memória?" : m.title,
      confirm
        ? `<p>O texto e o índice desta memória serão removidos. A conversa e a visita de origem serão preservadas.</p>
        <div class="decision"><button data-back autofocus>Voltar</button><button class="danger" data-change="delete">Excluir memória</button></div>`
        : `<form class="stack"><label>Informação<textarea required maxlength="240" rows="3" ${active ? "" : "readonly"}>${s(m.value)}</textarea></label>
        <dl class="care-facts">${text("Origem", m.source)}${text("Registrada em", day(m.recorded_at))}${text("Validade", day(m.expires_at))}${text("Confiança", m.confidence)}</dl>
        ${m.visit?.id ? `<a class="care-link" href="#agenda/visita/${encodeURIComponent(m.visit.id)}" data-visit>${icon("agenda")}Ver visita de ${day(m.visit.day)}</a>` : ""}
        <div class="care-choices">${
          active
            ? `<button type="button" data-change="${m.allowed ? "restrict" : "allow"}">${m.allowed ? "Restringir à equipe" : "Permitir uso pela Lívia"}</button>
        <button type="button" data-change="deactivate">Desativar</button>`
            : ""
        }
        <button type="button" class="danger" data-remove>Excluir</button></div>
        <div class="decision"><button type="button" data-action="close">Fechar</button>${active ? '<button type="submit" class="primary">Salvar correção</button>' : ""}</div></form>`,
    );
    dialog
      .querySelector("[data-visit]")
      ?.addEventListener("click", () => dialog.close());
    const change = async (action) => {
      const box = dialog.querySelector("textarea");
      const payload = {
        id: key,
        customer: person.id,
        version: m.version,
        action,
      };
      if (action === "correct") payload.value = box.value.trim();
      const buttons = [...dialog.querySelectorAll("button")];
      buttons.forEach((b) => (b.disabled = true));
      try {
        await request("memory", payload);
        if (buttons[0].isConnected) {
          dialog.close();
          announce("Memória atualizada.");
          await reload();
        }
      } catch (err) {
        if (buttons[0].isConnected)
          feedback(err.detail || explain(err), dialog);
      } finally {
        buttons.forEach((b) => (b.disabled = false));
      }
    };
    dialog
      .querySelector("[data-back]")
      ?.addEventListener("click", () => show(false));
    dialog
      .querySelector("[data-remove]")
      ?.addEventListener("click", () => show(true));
    dialog
      .querySelectorAll("[data-change]")
      .forEach((b) => (b.onclick = () => change(b.dataset.change)));
    dialog.querySelector("form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      change("correct");
    });
  }
  show(false);
}

export function customerDetail({
  p,
  badge,
  q,
  tab,
  act,
  link,
  chat,
  owner,
  tasks,
  canBook,
  current,
  restore,
}) {
  const tabs = ["Resumo", "Visitas", "Oportunidades", "Memórias"];
  const grid = `<div class="care-person care-customer">
   <div class="care-id">${badge(p, "big")}<div><h2>${s(p.name || "Contato sem nome")}</h2><small class="care-contact">${p.phone ? `<span>${s(phone(p.phone))}<button type="button" data-copy="${s(p.phone)}" aria-label="Copiar telefone">${icon("copy")}</button></span>` : ""}${s([p.provisional ? "Cadastro incompleto" : kind[p.kind], p.origin].filter(Boolean).join(" · "))}</small></div></div>
   <div class="care-tools">${act("profile", "Editar", "edit", 'class="care-outline"')}
   ${p.conversation ? link("#conversas/" + p.conversation, "Conversa", "conversas") : ""}
   ${p.provisional ? act("link", "Vincular ficha", "conexoes") : canBook && p.kind === "customer" ? link("#agenda/marcar/" + p.id, "Agendar", "agenda", "care-primary") : ""}</div></div>
   <div class="care-tabs">${tabs.map((t) => act("tab", t, "", `data-key="${t}" aria-pressed="${tab === t}"`)).join("")}</div>`;
  // Booked items already belong to their visit. Keep the complete ledger on its tab.
  const leads = p.leads
    .filter((l) => tab === "Oportunidades" || (!l.visit && l.stage !== "lost"))
    .map(
      (l) => `<div class="care-record"><span>
    <small>${s(l.priority)} · ${s(l.origin)}</small><b>${s(l.name)}${l.cents !== null ? " · " + money(l.cents) : ""}</b>
    ${l.objection ? `<p>${s(l.objection)}</p>` : ""}
    ${l.action ? `<p>${s(l.action)} ${l.due ? "· " + day(l.due) : ""}</p>` : ""}</span>
    ${l.visit ? link("#agenda/visita/" + l.visit, "Ver visita", "agenda") : act("lead", "Editar", "edit", `data-key="${l.id}"`)}</div>`,
    )
    .join("");
  const info = text("Resumo", p.summary) + text("Preferências", p.preferences) +
    q.crm.fields
      .filter((f) => f.visibility === "care")
      .map((f) => text(f.name, p.values[f.id]))
      .join("");
  const practical = owner || info || tasks.length || p.kind === "customer" ? `<section class="care-follow">
     <div class="care-between"><div><h3>Atendimento</h3>${owner || ""}</div>${p.kind === "customer" ? act("create", "Nova tarefa", "add", 'class="care-outline"') : ""}</div>
     ${tasks.length ? link("#pendencias/" + p.id, s(tasks[0].reason), "pendencias") : ""}
     ${info ? `<dl class="care-facts">${info}</dl>` : ""}
   </section>` : "";
  const internal = q.crm.fields
    .filter((f) => f.visibility === "internal")
    .map((f) => text(f.name, p.values[f.id]))
    .join("");
  const last = chat?.messages.at(-1);
  const body =
    tab === "Resumo"
      ? `${p.identityReview ? '<p class="care-warning">A conversa trouxe outro nome. Confira a titular em Editar.</p>' : ""}
    <section data-visits><h3>Próxima visita</h3><p>Buscando horários…</p></section>
    ${practical}
    ${leads ? `<section><h3>Oportunidades</h3>${leads}</section>` : ""}
    ${p.note || internal ? `<section class="care-private"><h3>Somente equipe</h3><p>${s(p.note)}</p><dl class="care-facts">${internal}</dl></section>` : ""}
    ${last ? `<section class="care-latest"><div class="care-between"><h3>Última mensagem</h3>${link("#conversas/" + chat.id, "Ver conversa", "right")}</div>
      <div><small>${s(last.author)} · ${new Date(last.at).toLocaleString("pt-BR", {timeZone:q.zone, dateStyle:"short",timeStyle:"short"})}</small><p>${s(last.text)}</p></div></section>` : ""}`
      : tab === "Oportunidades"
        ? `<section><div class="care-between"><h3>Interesses</h3>${p.kind === "customer" ? act("lead", "Nova oportunidade", "add") : ""}</div>${leads || "<p>Nenhum interesse registrado.</p>"}</section>`
        : tab === "Memórias"
          ? "<section data-memory><p>Buscando memórias…</p></section>"
          : "<section data-visits><p>Buscando visitas…</p></section>";
  async function load() {
    if (!current()) return;
    const target = main.querySelector("[data-visits],[data-memory]");
    if (!target) return;
    const panel = target.closest(".care-profile"), initial = panel.scrollTop;
    target.innerHTML = skeleton(tab === "Memórias" ? "Buscando memórias…" : "Buscando visitas…");
    try {
      if (tab === "Memórias") {
        const data = await request("memory/" + encodeURIComponent(p.id));
        if (current()) memories(target, p, data, current);
      } else {
        const data = await request("agenda");
        if (!current()) return;
        const visits = data.visits
          .filter((v) => v.customer === p.id)
          .sort((a, b) => a.day.localeCompare(b.day) || a.start - b.start);
        const upcoming = (v) =>
          !["cancelled", "missed", "done"].includes(v.status) &&
          (v.day > data.today || (v.day === data.today && v.end > data.now));
        const staff = new Map(data.staff.map((st) => [st.id, st.name]));
        const cards = (list) =>
          list.map((v) => {
            const names = [...new Set(v.items.map((x) => x.staff))]
              .map((id) => staff.get(id)).filter(Boolean);
            const price = v.partial ? "Visita compartilhada"
              : v.items.every((item) => Number.isInteger(item.cents))
                ? money(v.items.reduce((sum, item) => sum + item.cents, 0))
                : "Valor variável";
            return `<a class="care-visit" href="#agenda/visita/${encodeURIComponent(v.id)}">
              <div>${visitTime(v)}${visitStatus(v)}</div>
              <div><span><b>${v.items.map((x) => s(x.name)).join(" + ")}</b>
              <small>${s([...names, duration(v.end - v.start), price].join(" · "))}</small></span>${icon("right")}</div>
            </a>`;
          }).join("") || "<p>Nenhuma visita nas agendas visíveis.</p>";
        target.innerHTML =
          tab === "Resumo"
            ? `<h3>Próxima visita</h3>${cards(visits.filter(upcoming).slice(0, 1))}`
            : `<h3>Próximas visitas</h3>${cards(visits.filter(upcoming))}<h3>Histórico</h3>${cards(visits.filter((v) => !upcoming(v)).reverse())}`;
      }
      if (current()) restore(panel, initial);
    } catch (e) {
      if (!current()) return;
      target.innerHTML = `<p role="alert">${s(explain(e))}</p><button>Tentar novamente</button>`;
      target.querySelector("button").onclick = load;
    }
  }
  queueMicrotask(load);
  return (
    grid +
    `<div class="care-profile" ${tab === "Resumo" ? "data-summary" : ""} data-scroll="profile-${p.id}-${tab}">${body}</div>`
  );
}
