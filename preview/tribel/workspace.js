import {
  main,
  nav,
  scope,
  icon,
  request,
  mark,
  brand,
  action,
  $,
  $$,
  safe as s,
  modal,
  dialog,
  role,
  state,
  logout,
  move,
  header,
  empty,
} from "./ui.js";
import { install } from "./login.js";
import { calendar } from "./agenda.js";
import { messages } from "./messages.js";
import { reports } from "./reports.js";
import { tasks } from "./tasks.js";
import { people, pipeline } from "./people.js";

import {
  overview,
  assistant,
  knowledge,
  catalogue,
  team,
  simulation,
  subscription,
  connection,
} from "./setup.js";
let agenda;
const screens = {
  inicio: overview,
  clientes: people,
  funil: pipeline,
  pendencias: tasks,
  conversas: messages,
  relatorios: reports,
  assistente: assistant,
  conhecimento: knowledge,
  servicos: catalogue,
  equipe: team,
  ensaio: simulation,
  assinatura: subscription,
  whatsapp: connection,
};
const sections = {
  inicio: ["Visão geral", "inicio"],
  agenda: ["Agenda", "agenda", "agenda"],
  conversas: ["Conversas", "conversas", "inbox"],
  pendencias: ["Pendências", "pendencias", "tasks"],
  clientes: ["Clientes", "clientes", "crm"],
  funil: ["Funil", "chart", "pipeline"],
  relatorios: ["Relatórios", "chart", "reports"],
  assistente: ["Assistente", "personalidade"],
  servicos: ["Catálogo", "servicos"],
  conhecimento: ["Conhecimento", "conhecimento"],
  equipe: ["Acessos", "usuarios", "owner"],
  ensaio: ["Simulação", "sim", "owner"],
  whatsapp: ["WhatsApp", "conexoes", "owner"],
  assinatura: ["Assinatura", "wallet", "owner"],
};
const portal = {
  inicio: ["Visão geral", "inicio"],
  empresas: ["Empresas", "empresas"],
  financeiro: ["Financeiro", "wallet"],
  consumo: ["Uso de IA", "chart"],
  incidentes: ["Incidentes", "alert"],
  planos: ["Planos", "servicos"],
  segmentos: ["Segmentos", "conexoes"],
  eventos: ["Histórico", "history"],
};
function menu(entries, active, admin, ctx) {
  const tab = ([id, [label, glyph]]) =>
    `<a class="nav-link" href="#${id}" ${id === active ? 'aria-current="page"' : ""}>${icon(glyph)}${s(label)}</a>`;
  const first = entries[0][0];
  const options =
    () => `<div class="account-info"><strong>${s(admin ? "Tribel" : ctx.company)}</strong><small>${s(admin ? "Administração da plataforma" : role[ctx.role])}</small></div>
      <div class="stack account-options">${admin ? "" : `<button data-switch>${icon("repeat")}Trocar de empresa</button>`}
      <button data-install>${icon("download")}Instalar aplicativo</button>
      <button data-exit>${icon("exit")}Sair da conta</button></div>`;
  const open = (all) => {
    modal(
      all ? "Menu" : "Minha conta",
      `${all ? `<div class="menu-all">${entries.map(tab).join("")}</div>` : ""}${options()}`,
    );
    for (const a of $$("a", dialog)) a.onclick = () => dialog.close();
    action("[data-exit]", logout, dialog);
    action("[data-install]", install, dialog);
    action("[data-switch]", async () => move(await request("leave", {}), "empresas"), dialog);
  };
  nav.innerHTML = `<div class="nav-upper"><a class="logo" href="#${first}" aria-label="Início">${admin ? brand : mark + "Lívia"}</a>
        <small class="company-name">${s(admin ? "Administração" : ctx.company)}</small></div>
        <div class="nav-list">${entries.map((e, i) => (e[0] === "assistente" || e[0] === "planos" ? '<small class="group-label">Configuração</small>' : "") + tab(e)).join("")}</div>
        <button type="button" class="nav-link account" data-account>${icon("usuarios")}Minha conta</button>
        <div class="mobile-nav">${entries.slice(0, 4).map(tab).join("")}
        <button class="nav-link" data-menu>${icon(entries.length > 4 ? "menu" : "usuarios")}${entries.length > 4 ? "Menu" : "Conta"}</button></div>`;
  nav.hidden = false;
  $("[data-account]").onclick = () => open(false);
  $("[data-menu]").onclick = () => open(entries.length > 4);
}

function allowed(ctx) {
  if (ctx.role === "agenda") return [["agenda", sections.agenda]];
  return Object.entries(sections).filter(([id, [, , access]]) => {
    if (id === "ensaio" && !ctx.modules.includes("inbox")) return false;
    return !access || ctx.modules.includes(access) || (access === "owner" && ctx.role === "owner");
  });
}

export async function workplace(ctx, live) {
  const admin = scope === "tribel";
  const entries = admin ? Object.entries(portal) : allowed(ctx);
  const [route, ref] = location.hash.slice(1).split("/");
  const [page, [label]] = entries.find(([name]) => name === route) || entries[0];

  const solo = ctx.role === "agenda";
  document.body.className = "work" + (solo ? " solo" : "") + (admin ? " admin" : "");
  document.title = label + " · " + (admin ? "Tribel" : "Lívia");
  menu(entries, page, admin, ctx);
  if (page === "agenda") {
    agenda ??= calendar(
      () => [],
      () => ({ team: true }),
    );
    agenda.open();
    return () => agenda.leave();
  }
  if (!admin && Object.hasOwn(screens, page)) return screens[page](ctx, live, ref);
  const html = admin
    ? `${header("Tribel", "Visão geral")}<section class="panel">${ctx.companies.length} empresas</section>`
    : `${header(ctx.segment, ctx.company)}<section class="panel">${s(role[ctx.role])} · ${s(state[ctx.state])}</section>`;
  if (live()) main.innerHTML = html;
}
