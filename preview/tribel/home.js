import { main, icon, avatar, request, safe as s, link, queueBanner } from "./ui.js";

const chevron = icon("right");
const minute = (n) =>
  String(Math.floor(n / 60)).padStart(2, "0") + ":" + String(n % 60).padStart(2, "0");
const stamp = (at, zone) =>
  new Date(at).toLocaleTimeString("pt-BR", { timeZone: zone, hour: "2-digit", minute: "2-digit" });
const section = (text, path, label = "Ver todas") =>
  `<div class="lineTitle"><h2>${text}</h2><a href="#${path}">${label}${chevron}</a></div>`;
const empty = (text) => `<p class="routine-empty">${text}</p>`;
const offline = () => empty("Não foi possível atualizar. <button data-reload>Recarregar</button>");

function entries(tasks, box, zone) {
  let html = "";
  const seen = new Set();
  if (tasks) {
    const rows = tasks.items
      ?.map((x) => {
        seen.add(x.customer);
        const priority = x.urgent ? "Urgente · " : x.late ? "Em atraso · " : "";
        return `<a class="entry" href="#pendencias/tarefa-${s(x.id)}">${avatar(x.name)}
       <div class="lines"><strong>${s(x.name)}</strong><span><em>${priority}</em>${s(x.reason || "Revisar pedido")}${x.extra ? " · +" + x.extra : ""}</span></div>
       <span class="opt"><span>Ver pedido</span>${chevron}</span></a>`;
      })
      .join("");
    html +=
      section("Pendências de hoje" + (tasks.count ? ` <b>${tasks.count}</b>` : ""), "pendencias") +
      `<div class="rows">${tasks.failed ? offline() : rows || empty("Tudo em dia. Nenhuma pendência para hoje.")}</div>`;
  }
  if (box) {
    const chats = box.items?.filter((c) => !seen.has(c.customer)).slice(0, 4) || [];
    const rows = chats
      .map((c) => {
        const preview = c.state === "draft" ? "Sugestão interna" : c.preview || "Abrir conversa";
        return `<a class="entry" href="#conversas/${s(c.id)}">${avatar(c.name)}
       <div class="lines"><strong>${s(c.name)}</strong><span dir="auto">${s(preview)}</span></div>
       <time>${s(stamp(c.updated_at, zone))}</time></a>`;
      })
      .join("");
    html +=
      section(seen.size ? "Outras conversas" : "Conversas recentes", "conversas") +
      `<div class="rows">${box.failed ? offline() : rows || empty(seen.size ? "Nenhuma outra conversa recente." : "As conversas do WhatsApp aparecerão aqui.")}</div>`;
  }
  return html ? `<div class="lists">${html}</div>` : "";
}

function appointments(day) {
  if (!day) return "";
  const title = section(
    "Agenda de hoje",
    day.today ? "agenda/dia/" + day.today : "agenda",
    "Abrir agenda",
  );
  const [first, ...rest] = day.visits || [];
  if (!first)
    return `<div class="agenda quiet">${title}${day.failed ? offline() : empty("Nenhum outro atendimento previsto para hoje.")}</div>`;
  const service = (x) => s([x.service, x.staff].filter(Boolean).join(" · "));
  const href = (x) => "#agenda/visita/" + s(x.id);
  const wait = first.start - day.now;
  const soon = `<a class="soon" href="${href(first)}"><div class="when"><strong>${minute(first.start)}</strong><span>${wait ? "Em " + wait + " min" : "Agora"}</span></div>
   <div class="who"><span>Próximo atendimento</span><strong>${s(first.name || "Cliente")}</strong><span>${service(first)}</span></div>${chevron}</a>`;
  for (const [start, end] of day.breaks)
    if (
      start > first.start &&
      rest.some((x) => x.start >= end) &&
      !rest.some((x) => x.start >= start && x.start < end)
    )
      rest.push({ start, end });
  const later = rest
    .sort((a, b) => a.start - b.start)
    .slice(0, 5)
    .map((x) => {
      const tag = x.id ? "a" : "div";
      return `<${tag} class="slot ${x.id ? "" : "rest"}" ${x.id ? 'href="' + href(x) + '"' : ""}>
     <time>${minute(x.start)}</time><i></i><div><strong>${x.id ? s(x.name || "Cliente") : "Intervalo"}</strong>
     <span>${x.id ? service(x) : "Até " + minute(x.end)}</span></div></${tag}>`;
    })
    .join("");
  return `<div class="agenda">${title}<div class="timeline">${soon}${later ? '<div class="later">' + later + "</div>" : ""}</div></div>`;
}

function connection(ctx, state, assistant) {
  if (!state) return "";
  const active = state.state === "active" && ctx.state === "active";
  const labels = {
    paused: "WhatsApp pausado",
    empty: "WhatsApp sem conexão",
    expired: "Autorização expirada",
    verified: "WhatsApp verificado",
    awaiting: "Aguardando verificação",
    requested: "Ativação solicitada",
  };
  const text =
    ctx.state === "trial"
      ? "Demonstração · sem envios"
      : active
        ? assistant + " ativa no WhatsApp"
        : labels[state.state] || "Verificar WhatsApp";
  return `<a href="#${ctx.role === "owner" ? "whatsapp" : "conversas"}" class="live"><i class="${active ? "on" : "off"}"></i>${s(text)}</a>`;
}

export async function dashboard(ctx, b, live) {
  const has = (k) => ctx.modules.includes(k);
  const zone = b.details.timezone || "America/Sao_Paulo";
  const read = (key, path, body) =>
    has(key) ? request(path, body).catch(() => ({ failed: true })) : null;
  let loading = false;
  async function load() {
    if (loading || !live() || document.hidden) return;
    loading = true;
    const [day, tasks, box, line] = await Promise.all([
      read("agenda", "agenda/day"),
      has("crm") ? read("tasks", "tasks/today") : null,
      read("inbox", "inbox/search", { mode: "all", term: "", limit: 12 }),
      read("inbox", "channel/state"),
    ]);
    loading = false;
    if (!live() || document.hidden) return;
    if (tasks) document.dispatchEvent(new CustomEvent("tribel:due", { detail: tasks.count }));
    const stampDate = day?.today ? new Date(day.today + "T12:00Z") : new Date();
    const civil = stampDate.toLocaleDateString("pt-BR", {
      timeZone: day?.today ? "UTC" : zone,
      weekday: "long",
      day: "numeric",
      month: "long",
    });
    const status = connection(ctx, line, b.details.assistant);
    const html = `<div class="care-heading"><h1>Início</h1>${status}${has("reports") ? link("relatorios", "Relatórios", "chart", "report") : ""}</div>
    <div class="study"><div class="sub">${status}<span class="dateline">${icon("sun")}${s(civil[0].toUpperCase() + civil.slice(1))}</span></div>
    ${queueBanner(box?.queue, link("conversas/fila", "Ver fila", "right", "text-link"))}
    <div class="routine-cols">${entries(tasks, box, zone)}${appointments(day)}</div></div>`;
    const focused =
      main.contains(document.activeElement) && document.activeElement.getAttribute("href");
    main.innerHTML = '<section class="routine">' + html + "</section>";
    if (focused)
      Array.from(main.querySelectorAll("a"))
        .find((a) => a.getAttribute("href") === focused)
        ?.focus({ preventScroll: true });
    main.querySelectorAll("[data-reload]").forEach((btn) => (btn.onclick = load));
  }
  await load();
  if (!live()) return;
  const timer = setInterval(load, 60000);
  document.addEventListener("visibilitychange", load);
  return () => {
    clearInterval(timer);
    document.removeEventListener("visibilitychange", load);
  };
}
