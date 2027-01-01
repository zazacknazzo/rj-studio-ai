import { main, icon, safe, request, announce, explain, skeleton } from "./ui.js";
import {
  grid,
  format,
  offset,
  time,
  minutes,
  entries,
} from "./agenda-grid.js";
import { matches, filters, display, preferences } from "./agenda-display.js";
import { openings } from "./agenda-openings.js";
import { team } from "./agenda-team.js";
import { reception } from "./agenda-visit.js";
import { dayIndex, navigateGrid, nextBlock } from "./agenda-day.js";
function calendar(chats, scope = () => ({})) {
  let view = preferences();
  const memory = "livia.agenda.d52";
  const media = matchMedia("(max-width:759px)");
  const root = document.createElement("dialog");
  root.className = "ag-dialog";
  root.setAttribute("aria-labelledby", "ag-title");
  document.body.append(root);
  let active = false,
    data,
    frozen = false,
    tag,
    day,
    filter,
    week = false,
    list = false,
    compact = false,
    top = 0,
    left = 0,
    drag,
    busy = false,
    online = false,
    pending,
    gen = 0,
    selected,
    back,
    loading = 0,
    focusKey;
  const $ = (s) => main.querySelector(s);
  const frozenNote = "Agenda em consulta. Alterações pela equipe estão em pausa.";
  function visible() {
    if (!frozen || !data) return data;
    return {
      ...data,
      manager: false,
      reception: false,
      staff: data.staff.map((p) => ({ ...p, write: false, block: false, fit: false })),
    };
  }
  const ctx = {
    root,
    async lookup(query) {
      return (await request("agenda", { op: "lookup", query, key: crypto.randomUUID() })).matches;
    },
    chats,
    get manualOnly() {
      return scope().team && !scope().capture && !scope().connectedCare;
    },
    show,
    close: () => root.close(),
    time,
    minutes,
    safe,
    save,
    get data() {
      return visible();
    },
    get day() {
      return day;
    },
    newBooking,
    remember(id) {
      back = id;
    },
  };
  const desk = reception(ctx);
  function show(title, body, footer = "") {
    root.innerHTML = `<div class="ag-heading"><h2 id="ag-title">${safe(title)}</h2><button aria-label="Fechar">${icon("close")}</button></div><div class="ag-body">${body}</div><div role="alert" class="ag-error"></div><div class="ag-footer">${footer}</div>`;
    root.querySelector(".ag-heading button").onclick = () => root.close();
    if (!root.open) root.showModal();
    const viewport = window.visualViewport;
    if (viewport && media.matches) {
      const resize = () => {
        root.style.height = viewport.height + "px";
        root.style.top = viewport.offsetTop + "px";
        root.querySelector(":focus")?.scrollIntoView({ block: "nearest" });
      };
      resize();
      viewport.onresize = resize;
      viewport.onscroll = resize;
    }
    root
      .querySelector("[autofocus],.ag-heading button")
      ?.focus({ preventScroll: true });
    root.querySelector("[autofocus]")?.focus();
  }
  root.oncancel = (e) => {
    if (busy) e.preventDefault();
  };
  root.onclose = () => {
    if (!root.open) {
      if (window.visualViewport) {
        window.visualViewport.onresize = window.visualViewport.onscroll = null;
        root.style.removeProperty("height");
        root.style.removeProperty("top");
      }
      root.replaceChildren();
      pending = null;
      restoreFocus();
    }
  };
  root.onclick = (e) => {
    if (
      !busy &&
      e.target === root &&
      e.clientX < root.getBoundingClientRect().left
    )
      root.close();
  };
  function notice(message, alternatives = [], choose) {
    const box = root.querySelector(".ag-error");
    if (!box) return;
    box.innerHTML = safe(message);
    if (choose && alternatives.length) {
      box.insertAdjacentHTML(
        "beforeend",
        `<div>${alternatives.map((a) => `<button>${format(a.day)} · ${time(a.start)}</button>`).join("")}</div>`,
      );
      box
        .querySelectorAll("button")
        .forEach((b, i) => (b.onclick = () => choose(alternatives[i])));
    }
  }
  async function save(payload, choose, revise) {
    if (busy) return false;
    if (frozen) {
      notice(frozenNote);
      return false;
    }
    const hash = JSON.stringify(payload);
    if (pending?.hash !== hash) pending = { hash, key: crypto.randomUUID() };
    busy = true;
    gen++;
    loading = 0;
    root.inert = true;
    root.setAttribute("aria-busy", "true");
    try {
      const update = await request("agenda", { ...payload, key: pending.key });
      if (!active) return true;
      tag = null;
      data = update;
      online = true;
      const current = ["visit", "status"].includes(payload.op)
        ? update.visits.find((v) => v.id === update.result.id)
        : null;
      if (current) selectVisit(current);
      root.close();
      pending = null;
      if (active) {
        draw();
        if (current) reveal(selected);
      }
      // Replaying a key confirms the original action, not the latest state.
      if (current && current.version > (payload.version || 0) + 1) {
        desk.details(current.id);
        notice("A equipe alterou esta visita depois da sua solicitação. Confira a versão atual.");
        return true;
      }
      announce(
        {
          visit: current
            ? `${update.result.unchanged ? "Visita mantida" : payload.id ? "Visita atualizada" : "Agendamento salvo"} · ${data.customers.find((c) => c.id === current.customer)?.name || "Cliente"} · ${format(current.day)} às ${time(current.start)}`
            : "Confira a visita na agenda.",
          status: payload.status === "cancelled" ? "Visita cancelada. Histórico mantido." : "Situação atualizada.",
          block: "Horário bloqueado.",
          unblock: "Horário liberado.",
          customer: "Ficha salva.",
          link: "Conversa vinculada à ficha.",
          pairs: "Combinações salvas.",
        }[payload.op] || "Alterações salvas.",
      );
      return true;
    } catch (e) {
      if (!active || !root.open) return false;
      if (["403", "409"].includes(e.message)) {
        // Refresh the grid now, keeping the human draft in its own dialog.
        await refresh(true);
        if (!active || !root.open) return false;
      }
      const previous = payload.op === "visit" && payload.id && online &&
        data.visits.find((v) => v.id === payload.id && v.version === payload.version);
      const choices = e.conflict?.alternatives || [];
      const fresh = choices.filter((a) => a.day !== previous?.day || a.start !== previous?.start);
      notice(e.conflict?.message || e.detail || explain(e), fresh, choose);
      const box = root.querySelector(".ag-error");
      const editor = root.querySelector("#ag-editor");
      if (choices.length && choose && payload.op === "visit" && editor) {
        const submit = root.querySelector('[form="ag-editor"]');
        box.firstChild?.after(" Escolha outro horário ou ajuste a visita.");
        if (submit) {
          submit.disabled = true;
          editor.addEventListener("input", () => {
            submit.disabled = false;
          }, { once: true, capture: true });
        }
      }
      const offer = (label, fn) => {
        const button = document.createElement("button");
        button.textContent = label;
        button.onclick = fn;
        box.append(button);
      };
      if (previous && choices.length)
        offer(`Manter horário atual · ${format(previous.day)} às ${time(previous.start)}`, () => {
          desk.details(previous.id);
          announce("Visita mantida. Nenhuma alteração foi salva.");
        });
      if (e.message === "409" && online && payload.op === "block") {
        const slot = nextBlock(data, payload);
        const form = root.querySelector("#at-edit");
        if (slot && form) {
          form.addEventListener("input", () => box.replaceChildren(), { once: true });
          offer(`Usar intervalo livre · ${slot.start} às ${slot.end}`, () => {
            form.elements.start.value = slot.start;
            form.elements.end.value = slot.end;
            form.elements.start.dispatchEvent(new Event("input", { bubbles: true }));
            form.elements.start.focus();
          });
        }
      }
      if (e.message === "409" && online && !choices.length) {
        const current = data.visits.find((v) => v.id === payload.id);
        if (current && current.version !== payload.version) {
          if (revise && !current.partial &&
              current.customer === payload.customer && current.sender === payload.sender &&
              ["confirmed", "booked", "pending"].includes(current.status))
            offer("Comparar com meu rascunho", () => revise(current));
          offer("Ver visita atual", () => desk.details(current.id));
        } else if (revise)
          offer("Atualizar valores e horários", revise);
      } else if (!/^4\d\d$/.test(e.message)) {
        // A response lost after commit is ambiguous. Retry the exact same
        // command and key, never a silently altered form or an automatic POST.
        root.querySelector(".ag-body").inert = true;
        root.querySelector(".ag-footer").inert = true;
        box.textContent = "Não recebemos a confirmação. Reenvie a mesma solicitação para conferir o resultado sem duplicar a operação.";
        offer("Conferir e tentar de novo", () => {
          root.querySelector(".ag-body").inert = false;
          root.querySelector(".ag-footer").inert = false;
          save(payload, choose, revise);
        });
      }
      box.tabIndex = -1;
      queueMicrotask(() => box.focus());
      return false;
    } finally {
      root.removeAttribute("aria-busy");
      root.inert = false;
      busy = false;
    }
  }
  let scrollTimer;
  function rememberGrid() {
    clearTimeout(scrollTimer);
    const el = $(".ag-scroll");
    if (!active || !el?.isConnected) return;
    top = el.scrollTop;
    left = el.scrollLeft;
    try {
      sessionStorage.setItem(memory, JSON.stringify({ day, filter, week, list, compact, top, left }));
    } catch { /* Storage can be disabled. In-memory navigation still works. */ }
  }
  function capture() {
    rememberGrid();
    if (main.contains(document.activeElement))
      focusKey = document.activeElement.dataset.focus;
  }
  function restoreFocus() {
    if (active && focusKey && !root.open)
      main
        .querySelector(`[data-focus="${CSS.escape(focusKey)}"]`)
        ?.focus({ preventScroll: true });
  }
  function newBooking(customer) {
    if (frozen) return announce(frozenNote);
    if (!data.staff.some((p) => p.write)) {
      announce("Esta conta não pode agendar. Consulte a gerência.");
      return;
    }
    openings(
      ctx,
      { customer, day: day < data.today ? data.today : day, items: [{ staff: filter, start: 0 }] },
      (slot) =>
        desk.create(
          slot.staff,
          slot.start,
          customer,
          slot.service,
          slot.day,
          slot.fit,
        ),
      customer ? () => desk.profile(customer) : null,
      true,
    );
  }
  function go(d, staff, retainWeek = false) {
    capture();
    day = d;
    if (!retainWeek) week = list = false;
    filter = staff || "";
    if (!retainWeek || !$(".ag-col")) top = 0;
    left = 0;
    root.close();
    draw(false);
    if (!week) showCurrentTime();
  }
  function selectVisit(current) {
    day = current.day;
    week = list = false;
    selected = current.id;
    if (
      filter &&
      !current.items.some((i) =>
        data.staff.some((p) => p.id === i.staff && matches(p, filter)),
      )
    )
      filter = current.items[0].staff;
  }
  function reveal(id) {
    const el = $(`[data-visit="${CSS.escape(id)}"]`);
    el?.scrollIntoView({ block: "center", inline: "nearest" });
    if (el) focusKey = el.dataset.focus;
  }
  async function refresh(forced = false) {
    if (!active || (forced !== true && (loading || busy || drag || document.hidden))) return;
    // A previous view can finish after this one. Only the latest GET
    // owns the right to redraw or allow another automatic poll.
    const seq = ++gen;
    loading = seq;
    try {
      // Only a currently displayed, successful GET can validate a poll.
      const poll = await request("agenda", undefined, {
        tag: online && data && forced !== true ? tag : null,
      });
      if (!active || seq !== gen || drag) return;
      if (poll.unchanged && (!data || poll.minute === undefined || poll.minute === data.now)) return;
      const next = poll.unchanged ? { ...data, now: poll.minute } : poll.data;
      if (
        data &&
        !next.manager &&
        (data.manager ||
          (data.reception && !next.reception) ||
          data.staff.some(
            (p) =>
              !next.staff.some(
                (s) =>
                  s.id === p.id &&
                  (!p.write || s.write) &&
                  (!p.block || s.block) &&
                  (!p.fit || s.fit),
              ),
          ))
      ) {
        root.close();
        back = selected = null;
      }
      if (
        !online ||
        forced === true ||
        (poll.tag && poll.tag !== tag) ||
        data?.revision !== next.revision ||
        data?.now !== next.now ||
        data?.publication !== next.publication ||
        JSON.stringify(data?.staff) !== JSON.stringify(next.staff) ||
        JSON.stringify(data?.accounts) !== JSON.stringify(next.accounts)
      ) {
        const initial = !day;
        let resumed = false;
        if (initial) {
          day = next.today;
          filter = next.home || "";
          try {
            const saved = JSON.parse(sessionStorage.getItem(memory));
            if (typeof saved?.filter === "string" && /^\d{4}-\d\d-\d\d$/.test(saved.day) &&
                saved.day >= "1900-01-01" && saved.day <= "9998-12-31" &&
                offset(saved.day, 0) === saved.day && next.staff.some((p) => matches(p, saved.filter))) {
              day = saved.day;
              filter = saved.filter;
              week = saved.week === true;
              list = !week && saved.list === true;
              compact = saved.compact === true;
              top = Number.isFinite(saved.top) ? saved.top : 0;
              left = Number.isFinite(saved.left) ? saved.left : 0;
              resumed = true;
            }
          } catch { /* Ignore expired or invalid preferences. */ }
        }
        if (filter && !next.staff.some((p) => matches(p, filter))) filter = "";
        tag = poll.tag;
        data = next;
        online = true;
        const [, target, ref] = location.hash.split("/");
        // An explicit date from the monthly summary opens the whole authorized day.
        if (scope().reportDays && target === "dia" && /^\d{4}-\d\d-\d\d$/.test(ref) &&
            ref >= "1900-01-01" && ref <= "9998-12-31" &&
            Number.isFinite(Date.parse(ref)) && offset(ref, 0) === ref) {
          history.replaceState(null, "", "#agenda");
          back = selected = null;
          go(ref, "");
          return;
        }
        const visit = ref && target === "visita" && next.visits.find((v) => v.id === ref);
        if (visit) selectVisit(visit);
        draw(!visit);
        if (visit) reveal(ref);
        else if (initial && !resumed) showCurrentTime();
        if (ref && ["visita", "marcar"].includes(target))
          history.replaceState(null, "", "#agenda");
        if (ref && target === "visita") {
          back = null;
          if (visit) desk.details(ref);
          else announce("A visita não está disponível nas suas agendas. Confira a ficha.");
        } else if (
          ref &&
          target === "marcar" &&
          next.customers.some((c) => c.id === ref)
        ) {
          back = null;
          newBooking(ref);
        } else if (back && !root.open) {
          const id = back;
          back = null;
          if (id.customer) desk.profile(id.customer);
          else desk.details(id);
        }
      }
    } catch (e) {
      if (!active || seq !== gen) return;
      online = false;
      if (e.message === "403") {
        root.close();
        data = back = selected = null;
      }
      if (data && $(".ag-note")) {
        $(".ag-note").textContent = "Sem conexão · tentando reconectar…";
        return;
      }
      main.innerHTML =
        '<div class="ag-loading">Não foi possível abrir a agenda. <button>Tentar novamente</button></div>';
      $("button").onclick = refresh;
    } finally {
      if (loading === seq) loading = 0;
    }
  }
  function showCurrentTime() {
    positionDay();
    rememberGrid();
  }
  function positionDay() {
    const col = $(".ag-col");
    if (!col || compact) return;
    // Keep the time label centered on its line clear of the sticky header.
    const align = (minute) => {
      const offset = (minute - Number(col.dataset.first)) * Number(col.dataset.unit);
      $(".ag-scroll").scrollTop = Math.max(0, offset - 18);
    };
    if (view.start !== null) {
      align(view.start);
      return;
    }
    if (day !== data.today) {
      const staff = new Set(Array.from(main.querySelectorAll(".ag-col"), (c) => c.dataset.staff));
      let first = Infinity;
      for (const visit of data.visits) {
        if (visit.day !== day || visit.status === "cancelled") continue;
        for (const item of visit.items)
          if (staff.has(item.staff)) first = Math.min(first, item.start);
      }
      $(".ag-scroll").scrollTop = Number.isFinite(first)
        ? Math.max(0, first - Number(col.dataset.first) - 15) * Number(col.dataset.unit)
        : 0;
      return;
    }
    const halfHour = Math.floor(data.now / 30) * 30;
    let anchor = halfHour - 30;
    if (media.matches) {
      const person = data.staff.find((p) => p.id === col.dataset.staff);
      const cutoff = data.now - 60;
      const events = entries(data, day, person);
      const current = events.find(
        (e) => e.start <= data.now && e.end > data.now,
      );
      const previous = events.filter((e) => e.end <= data.now).at(-1);
      anchor = current?.start >= cutoff ? current.start : halfHour;
      if (!current && previous?.end > anchor) anchor = previous.end;
    }
    align(anchor);
  }
  function draw(keep = true) {
    if (!active || !data) return;
    if (keep) capture();
    const mobile = media.matches;
    if (!data.staff.some((p) => matches(p, filter))) filter = "";
    if (data.staff.length === 1) filter = data.staff[0].id;
    const shown = visible();
    const members = shown.staff.filter((p) => matches(p, filter));
    const mode = week ? "week" : list ? "list" : compact ? "compact" : "day";
    const monday = offset(day, -((new Date(day + "T12:00Z").getUTCDay() + 6) % 7));
    const title = mobile ? format(day, { month: "long", year: "numeric" })
      : week ? `${format(monday)} – ${format(offset(monday, 6))}`
      : format(day, { weekday: "long", day: "numeric", month: "long" });
    const weekStrip = mobile ? `<div class="ag-weekstrip">${Array.from({ length: 7 }, (_, j) => {
      const d = offset(monday, j);
      const busy = shown.visits.some((v) => v.day === d && v.status !== "cancelled" &&
        v.items.some((i) => members.some((p) => p.id === i.staff)));
      return `<button data-date="${d}" aria-pressed="${day === d}" class="${busy ? "ag-has" : ""}"
        aria-label="${format(d, { weekday: "long", day: "numeric", month: "long" })}">
        <small>${["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"][j]}</small>
        <b>${Number(d.slice(-2))}</b></button>`;
    }).join("")}</div>` : "";
    const index = !week && !data.externalAgenda && dayIndex(ctx, members, (id) => {
      selected = id;
      reveal(id);
      desk.details(id);
    });
    const writable = members.find((p) => p.write);
    const blocking = members.find((p) => p.block);
    const block = blocking
      ? `<button id="ag-block" title="Bloquear horário" aria-label="Bloquear horário">
         <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m6 6 12 12"/></svg>
         ${mobile ? "" : "<span>Bloquear</span>"}</button>` : "";
    const filterTools = `<div class="ag-filters ag-people">
      <label class="ag-scope">${icon("usuarios")}
        <select aria-label="Filtrar equipe" id="ag-filter">${filters(data.staff, filter)}</select>
        ${icon("right")}</label>
      ${mobile ? "" : `<div class="ag-options" role="group" aria-label="Visualização">
        <div class="ag-switch">
          <button data-mode="day" aria-pressed="${!week && !list}">Dia</button>
          <button data-mode="week" aria-pressed="${week}">Semana</button>
        </div><button data-mode="list" aria-pressed="${list}">Lista</button></div>`}
      <button id="ag-view" aria-label="Exibição da agenda" title="Exibição da agenda">${mobile
        ? '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 9h18M9 3v18m6-18v18"/></svg>'
        : icon("tune")}</button>${mobile ? block : ""}
    </div>`;
    main.innerHTML = `<div class="ag-top"><h1>${data.externalAgenda ? "Salon Soft · confirmação humana" : "Agenda"}</h1>
 ${!data.scheduleOnly && (data.manager || data.reception || data.customers.length || writable) ? `<button id="ag-search" aria-label="Buscar cliente">${icon("search")}</button>` : ""}
 ${shown.manager ? `<button id="ag-team" aria-label="Gerenciar equipe" title="Gerenciar equipe">${icon("usuarios")}</button>` : ""}
 ${mobile ? "" : block}
 ${writable ? `<button class="primary" id="ag-new" aria-label="Novo agendamento">${icon("add")}<span>Agendar</span></button>` : ""}</div>
 <div class="ag-tools">
 <div class="ag-step"><button id="ag-prev" aria-label="Voltar">${icon("back")}</button><button id="ag-next" aria-label="Avançar">${icon("right")}</button></div>
 <button id="ag-date">${title[0].toUpperCase() + title.slice(1)}${icon("right")}</button>
 <button id="ag-today">Hoje</button>${mobile ? "" : filterTools}</div>
 ${mobile ? weekStrip + filterTools : ""}
 ${index ? index.html : ""}
 <div class="ag-note" role="status"></div>
 <div class="ag-stage"><div class="ag-scroll"></div>${index && !mobile ? index.beside : ""}</div>`;
    const sc = $(".ag-scroll");
    sc.onkeydown = navigateGrid;
    if (members.length)
      grid(sc, shown, day, members, week, mobile, list, view.columns, compact, filter);
    else
      sc.innerHTML = shown.manager
        ? `<section class="ag-loading ag-first"><h2>Vamos abrir a agenda?</h2>
          <p>Cadastre profissionais com seus serviços e horários de trabalho. O convite de acesso ao painel é separado.</p>
          <button type="button" class="primary" id="ag-first">Cadastrar primeira profissional</button>
          <button type="button" class="ag-link" data-start-guide>Ver guia de configuração</button></section>`
        : frozen ? '<p class="ag-loading">Nenhuma agenda disponível para consulta.</p>'
          : '<p class="ag-loading">Nenhuma agenda atribuída. Fale com a gerência.</p>';
    if (!online)
      $(".ag-note").textContent = "Sem conexão · tentando reconectar…";
    else if (frozen) $(".ag-note").textContent = frozenNote;
    sc.scrollTop = top;
    sc.scrollLeft = left;
    const more = $("#ag-more-staff");
    const showOverflow = () => {
      if (more) {
        const end = sc.scrollLeft + sc.clientWidth >= sc.scrollWidth - 4;
        more.ariaLabel = end ? "Profissionais anteriores" : "Mais profissionais";
        more.classList.toggle("ag-reverse", end);
      }
      sc.classList.toggle("ag-more", sc.scrollLeft + sc.clientWidth + 2 < sc.scrollWidth);
    };
    showOverflow();
    const press = (s, f) => {
      const b = $(s);
      if (b) b.onclick = f;
    };
    const move = (d) => {
      day = d;
      draw();
      if (!week) showCurrentTime();
    };
    press("#ag-more-staff", () => {
      const width = $(".ag-col").getBoundingClientRect().width;
      const count = Math.max(1, Math.floor((sc.clientWidth - $(".ag-ruler").offsetWidth + 1) / width));
      sc.scrollTo({
        left: more.classList.contains("ag-reverse") ? 0 : sc.scrollLeft + width * count,
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
    });
    main.querySelectorAll("[data-date]").forEach((b) => {
      b.onclick = () => {
        week = false;
        move(b.dataset.date);
      };
    });
    press("#ag-prev", () => move(offset(day, week ? -7 : -1)));
    press("#ag-next", () => move(offset(day, week ? 7 : 1)));
    press("#ag-today", () => move(data.today));
    press("#ag-date", () => {
      show(
        "Escolher data",
        `<label>Data<input type="date" min="1900-01-01" max="9998-12-31" value="${day}" required></label>`,
        '<button class="primary">Ver agenda</button>',
      );
      const el = root.querySelector("input");
      root.querySelector(".primary").onclick = () => {
        if (el.reportValidity()) {
          root.close();
          move(el.value);
        }
      };
      el.showPicker?.();
    });
    $("#ag-filter").onchange = (e) => go(day, e.target.value, true);
    main
      .querySelectorAll("[data-p]")
      .forEach((b) => (b.onclick = () => go(day, b.dataset.p, true)));
    function selectMode(key) {
      if (key === mode) return;
      const retainColumns = !week && !list && ["day", "compact"].includes(key);
      week = key === "week";
      list = key === "list";
      if (!week && !list) compact = key === "compact";
      left = retainColumns ? sc.scrollLeft : 0;
      top = 0;
      draw(false);
      if (!week && !list) showCurrentTime();
    }
    main.querySelectorAll(".ag-options [data-mode]").forEach((b) => {
      b.onclick = () => selectMode(b.dataset.mode);
    });
    press("#ag-view", () =>
      display(ctx, view, filter, (prefs, scope, saved) => {
        view = prefs;
        go(day, scope, true);
        if (!saved)
          announce(
            "Ajustes aplicados apenas nesta sessão. O navegador bloqueou o armazenamento local.",
          );
      }, mode, selectMode),
    );
    if (index) {
      main.querySelectorAll("[data-jump]").forEach((b) => {
        b.onclick = () => index.open(b.dataset.jump);
      });
      press("#ag-daylist", index.all);
      press("#ag-pending", index.pending);
      press("#ag-coming", index.next);
    }
    press("#ag-search", () => desk.search());
    press("#ag-team", () => team(ctx));
    press("#ag-first", () => team(ctx, "new"));
    press("#ag-block", () =>
      team(ctx, "block", {
        staff: blocking.id,
        day,
        start: blocking.start,
        end: blocking.start + 60,
      }),
    );
    press("#ag-new", () => newBooking());
    sc.onclick = (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      const d = b.dataset;
      focusKey = d.focus;
      if (d.visit) {
        selected = d.visit;
        desk.details(d.visit);
      } else if (d.day) go(d.day, filter);
      else if (d.unblock)
        team(
          ctx,
          "block",
          data.blocks.find((x) => x.id === d.unblock),
        );
      else if (d.slot) {
        const p = members.find((x) => x.id === b.parentElement.dataset.staff);
        if (p.write) desk.create(p.id, +d.slot);
        else
          team(ctx, "block", {
            staff: p.id,
            day,
            start: +d.slot,
            end: +d.slot + 30,
          });
      }
    };
    main.querySelectorAll("button,select").forEach((b) => {
      const d = b.dataset;
      d.focus =
        b.id ||
        [
          d.visit,
          d.item,
          d.slot,
          b.parentElement.dataset.staff,
          d.day,
          d.unblock,
          d.p,
          b.textContent,
        ].join("/");
    });
    sc.ondragstart = (e) => {
      const b = e.target.closest("[data-visit]");
      if (!b) return;
      drag = { id: b.dataset.visit, indices: b.dataset.stages.split(",").map(Number) };
      e.dataTransfer.setData("text/plain", "Visita");
      e.dataTransfer.effectAllowed = "move";
    };
    function clear() {
      sc.querySelector(".ag-preview")?.remove();
    }
    sc.ondragend = () => {
      clear();
      drag = null;
    };
    sc.ondragover = (e) => {
      if (!drag) return;
      const col = e.target.closest(".ag-col");
      clear();
      drag.to = null;
      if (!col) return;
      const p = members.find((x) => x.id === col.dataset.staff);
      if (!p.write) return;
      e.preventDefault();
      const unit = +col.dataset.unit;
      const target = e.target.closest("[data-slot]");
      const t = target
        ? Number(target.dataset.slot)
        : Math.floor(
            (e.clientY - col.getBoundingClientRect().top) / unit / 15,
          ) *
            15 +
          Number(col.dataset.first);
      const ghost = document.createElement("div");
      ghost.className = "ag-preview";
      ghost.textContent = `${time(t)} · ${p.name}`;
      ghost.style.top = `${(t - col.dataset.first) * unit}px`;
      col.append(ghost);
      drag.to = { staff: p.id, start: t };
    };
    sc.ondrop = (e) => {
      e.preventDefault();
      clear();
      if (drag?.to) desk.move(drag.id, drag.indices, drag.to);
      drag = null;
    };
    if (selected)
      sc.querySelectorAll(`[data-visit="${CSS.escape(selected)}"]`).forEach(
        (el) => el.classList.add("chosen"),
      );
    restoreFocus();
    // Some mobile browsers can suspend a page without delivering pagehide.
    // Save the selection immediately and coalesce subsequent manual scrolling.
    rememberGrid();
    sc.onscroll = () => {
      showOverflow();
      clearTimeout(scrollTimer);
      scrollTimer = setTimeout(rememberGrid, 90);
    };
    document.dispatchEvent(new CustomEvent("livia:agenda-day", { detail: { day } }));
  }
  document.addEventListener("livia:agenda-select", (event) => {
    const d = event.detail?.day;
    if (active && data && typeof d === "string" && /^\d{4}-\d\d-\d\d$/.test(d) &&
        d >= "1900-01-01" && d <= "9998-12-31" && Number.isFinite(Date.parse(d)) &&
        offset(d, 0) === d && !root.open) go(d, filter, true);
  });
  let resizeFrame;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(() => {
      if (active && !drag) draw();
    });
  });
  setInterval(refresh, 3500);
  document.addEventListener("visibilitychange", refresh);
  document.addEventListener("livia:retry", refresh);
  window.addEventListener("pagehide", () => {
    if (active && main.isConnected) capture();
  }, { capture: true });
  return {
    open() {
      const changed = frozen !== Boolean(scope().frozen);
      frozen = Boolean(scope().frozen);
      if (active) {
        if (changed) {
          draw();
          if (frozen && root.open) notice(frozenNote);
        }
        return;
      }
      active = true;
      main.classList.add("ag-main");
      main.innerHTML = skeleton("Abrindo a agenda…");
      online = false;
      refresh();
    },
    leave() {
      if (!active) return;
      capture();
      gen++;
      loading = 0;
      active = false;
      root.close();
      main.classList.remove("ag-main");
    },
  };
}
export { calendar };
