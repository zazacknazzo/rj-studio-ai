import { installMonth } from "./month.js";
import {
  nav,
  main,
  match,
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
  logout,
  confirm,
  update,
  move,
} from "./ui.js";
import { administration } from "./admin.js";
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
let agenda, frozen;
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
  inicio: ["Início", "inicio"],
  agenda: ["Agenda", "agenda", "agenda"],
  conversas: ["Conversas", "conversas", "inbox"],
  pendencias: ["Pendências", "pendencias", "tasks"],
  clientes: ["Clientes", "clientes", "crm"],
  funil: ["Funil", "funnel", "pipeline"],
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
// The directory only searches pages already authorized for this account.
const keywords = {
  inicio: "início painel resumo primeiros passos configurar",
  agenda: "agendar agendamento horários marcar reserva profissionais equipe bloqueios",
  clientes: "cadastro contatos ficha telefone",
  pendencias: "tarefas retornos lembretes",
  conversas: "mensagens atendimento fila caixa de entrada",
  relatorios: "visitas indicadores métricas estatísticas",
  funil: "vendas oportunidades orçamentos propostas",
  assistente: "personalizar perfil empresa regras voz estilo",
  servicos: "serviços preços duração valores",
  conhecimento: "perguntas respostas informações",
  equipe: "equipe usuários permissões convite",
  ensaio: "simular testar atendimento",
  assinatura: "plano pagamento mensalidade",
  whatsapp: "conectar número canal",
};
installMonth();
let compact = false;
let due = 0;
document.addEventListener("tribel:due", (e) => {
  due = Number.isSafeInteger(e.detail) ? e.detail : 0;
  for (const badge of $$("[data-due]", nav)) {
    badge.textContent = String(due);
    badge.hidden = !due;
  }
});

function menu(entries, active, admin, ctx) {
  const tab = ([id, [label, glyph]]) =>
    `<a class="nav-link" title="${s(label)}" aria-label="${s(label)}" href="#${id}" ${id === active ? 'aria-current="page"' : ""}>${icon(glyph)}<span>${s(label)}</span>${id === "pendencias" ? `<b data-due title="Contatos com pendências até hoje" ${due ? "" : "hidden"}>${due}</b>` : ""}</a>`;
  const first = entries[0][0];
  const primary = admin
    ? entries
    : entries.filter(([id]) =>
        ["inicio", "agenda", "conversas", "pendencias", "clientes"].includes(id),
      );
  const more = entries.filter((item) => !primary.includes(item));
  const company = admin ? "Tribel" : ctx.company;
  const description = admin ? "Administração" : role[ctx.role];
  const options = () =>
    `<div class="account-info"><strong>${s(company)}</strong><small>${s(description)}</small></div>
      <div class="stack account-options">${admin ? "" : `<button data-switch>${icon("repeat")}Trocar de empresa</button>`}
      ${admin ? `<button data-forget>${icon("lock")}Esquecer navegadores confiáveis</button>` : ""}
      <button data-install>${icon("download")}Instalar aplicativo</button>
      <button data-exit>${icon("exit")}Sair da conta</button></div>`;
  function open(all, searchOnly = false) {
    const directory = all
      ? `<div class="find-page">${icon("search")}<input type="search" autocomplete="off" placeholder="Buscar página" aria-label="Buscar página"></div>
      <div class="menu-all">${(searchOnly || admin ? entries : more).map(tab).join("")}</div><p data-no-match hidden>Nenhuma página encontrada.</p>`
      : "";
    modal(
      searchOnly ? "Ir para" : !admin && all ? "Configurações" : all ? "Menu" : "Minha conta",
      directory + (searchOnly ? "" : options()),
    );
    if (all) {
      const search = $("input", dialog);
      const links = $$("a", dialog);
      const terms = links.map((a) =>
        admin ? a.textContent : a.textContent + " " + (keywords[a.hash.slice(1)] || ""),
      );
      for (const a of links) {
        a.onclick = () => dialog.close();
        a.onkeydown = (e) => {
          if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
          e.preventDefault();
          const visible = links.filter((link) => !link.hidden);
          const next = visible.indexOf(a) + (e.key === "ArrowUp" ? -1 : 1);
          (visible[next] || search).focus();
        };
      }
      search.oninput = () => {
        const words = search.value.trim().split(/\s+/);
        links.forEach((a, i) => (a.hidden = !words.every((word) => match(terms[i], word))));
        $("[data-no-match]", dialog).hidden = links.some((a) => !a.hidden);
      };
      search.onkeydown = (e) => {
        if (e.isComposing) return;
        const first = links.find((a) => !a.hidden);
        if (e.key === "Enter" && first) {
          e.preventDefault();
          first.click();
        } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
          e.preventDefault();
          const last = links.filter((a) => !a.hidden).at(-1);
          (e.key === "ArrowDown" ? first : last)?.focus();
        }
      };
      if (searchOnly) search.focus();
    }
    action(
      "[data-forget]",
      () => {
        confirm(
          "Esquecer navegadores confiáveis?",
          "A chave voltará a ser pedida nos próximos acessos à Administração em todos os navegadores. As sessões abertas continuam até expirar.",
          "Esquecer",
          async () => {
            await request("tribel/forget", {});
            update("Navegadores esquecidos.");
          },
        );
      },
      dialog,
    );
    action("[data-exit]", logout, dialog);
    action("[data-install]", install, dialog);
    action("[data-switch]", async () => move(await request("leave", {}), "empresas"), dialog);
  }
  const many = entries.length > 1;
  const labels = admin ? { inicio: "Plataforma", planos: "Configurações" } : {};
  const mobile = admin ? entries.slice(0, 4) : primary;
  const initials = company
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((x) => Array.from(x)[0])
    .join("")
    .toLocaleUpperCase("pt-BR");
  const toggleTitle = compact ? "Expandir menu" : "Recolher menu";
  nav.innerHTML = `<div class="nav-upper">
        <a class="logo" href="#${first}" aria-label="Início">${admin ? brand : mark + "<span>Lívia</span>"}</a>
        ${many ? `<button class="rail-toggle" data-collapse title="${toggleTitle}" aria-label="${toggleTitle}">${icon("sidebar")}</button>` : ""}
        </div>
        ${many ? `<button data-find aria-label="Buscar página" title="Buscar página">${icon("search")}<span>Buscar página</span><kbd>${/Mac/.test(navigator.platform) ? "⌘ K" : "Ctrl K"}</kbd></button>` : ""}
        <div class="nav-list">${primary.map((e) => (many && labels[e[0]] ? `<small class="group-label">${labels[e[0]]}</small>` : "") + tab(e)).join("")}</div>
        <button type="button" class="nav-link account" data-account title="Minha conta" aria-label="Minha conta"><span class="initials">${s(initials)}</span><span class="company-name">${s(company)}<small>${s(description)}</small></span>${icon(admin ? "expand" : "tune")}</button>
        <div class="mobile-nav">${mobile.map(tab).join("")}
        ${admin ? `<button class="nav-link ${mobile.some((e) => e[0] === active) ? "" : "selected"}" data-menu>${icon(many ? "menu" : "usuarios")}<span>${many ? "Menu" : "Conta"}</span></button>` : ""}</div>
        ${admin ? "" : `<button class="mobile-profile" data-menu aria-label="Minha conta e configurações">${mark}</button>`}`;
  nav.hidden = false;
  $("[data-account]").onclick = () => open(!admin && many);
  $("[data-menu]").onclick = () => open(many);
  if (many) {
    $("[data-find]").onclick = () => open(true, true);
    $("[data-collapse]").onclick = () => {
      compact = !compact;
      document.body.classList.toggle("compact-rail", compact);
      const text = compact ? "Expandir menu" : "Recolher menu";
      const button = $("[data-collapse]");
      button.title = text;
      button.setAttribute("aria-label", text);
      window.dispatchEvent(new Event("resize"));
    };
  }
  const current = $(".nav-list [aria-current]", nav);
  if (current) current.scrollIntoView({ block: "nearest" });
}

document.addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || e.key.toLowerCase() !== "k") return;
  if (
    nav.hidden ||
    document.querySelector("dialog[open]") ||
    document.documentElement.classList.contains("covered")
  )
    return;
  const find = $("[data-find]", nav);
  if (find) {
    e.preventDefault();
    find.click();
  }
});
main.addEventListener("click", (e) => {
  if (e.target.closest("[data-start-guide]") && main.classList.contains("ag-main"))
    location.hash = "inicio";
});
function allowed(ctx) {
  if (ctx.role === "agenda" || ctx.preview) return [["agenda", sections.agenda]];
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

  const solo = ctx.role === "agenda" || ctx.preview;
  document.body.className = "work" + (solo ? " solo" : "") + (admin ? " admin" : "");
  document.title = label + " · " + (admin ? "Tribel" : "Lívia");
  document.body.dataset.page = page;
  document.body.classList.toggle("compact-rail", compact);
  menu(entries, page, admin, ctx);
  if (page === "agenda") {
    frozen = Boolean(ctx.preview);
    agenda ??= calendar(
      () => [],
      () => ({ team: true, frozen, reportDays: true }),
    );
    agenda.open();
    return () => agenda.leave();
  }
  if (admin) return administration(ctx, live, page, ref);
  return screens[page](ctx, live, ref);
}
