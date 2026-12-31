import { safe, icon } from "./ui.js";
import { canSequence, sequence } from "./agenda-sequence.js";
import { team } from "./agenda-team.js";
import { openings } from "./agenda-openings.js";
import { label, linkConversation } from "./agenda-link.js";
import { time, minutes, format, status, offset } from "./agenda-grid.js";
import { changes, collision, contactPhone, phoneCheck } from "./agenda-review.js";
import { duration, visitTime, visitStatus } from "./visit-summary.js";
const amount = (n) =>
  (n / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const total = (items) =>
  items.every((i) => i.cents != null)
    ? amount(items.reduce((a, i) => a + i.cents, 0))
    : "Valor variável";
const clean = (s) =>
  s
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "");
const option = (id, label, v) =>
  `<option value="${safe(id)}" ${id === v ? "selected" : ""}>${safe(label)}</option>`;
const row = (title, note, attr = "") =>
  `<button type="button" class="ag-row" ${attr}><span>${safe(title)}<small>${safe(note)}</small></span>${icon("right")}</button>`;
const summary = (day, start, end) =>
  `${format(day)} · ${time(start)} às ${time(end)}`;
const editable = (v) => ({
  id: v.id,
  version: v.version,
  customer: v.customer,
  day: v.day,
  sender: v.sender,
  status: v.status,
  note: v.note,
  fit: !!v.fit,
  items: v.items.map(({ staff, service, start }) => ({
    staff,
    service,
    start,
  })),
});
function reception(ctx) {
  const { root, show, save } = ctx;
  const $ = (s) => root.querySelector(s);
  const on = (s, f) => {
    const el = $(s);
    if (el) el.onclick = f;
  };
  const person = (id) => ctx.data.staff.find((p) => p.id === id);
  const client = (id) => ctx.data.customers.find((c) => c.id === id);
  const visit = (id) => ctx.data.visits.find((v) => v.id === id);
  const writable = () => ctx.data.staff.filter((p) => p.write);
  const changeable = (v) =>
    !v.partial &&
    v.status !== "cancelled" &&
    v.items.every((i) => person(i.staff)?.write);
  function contact(c = {}) {
    return `<label>Nome completo<input name="name" required maxlength="120" autocomplete="off" value="${safe(c.name)}"></label><label>Telefone com DDD<input name="phone" type="tel" required minlength="8" maxlength="32" value="${safe(contactPhone(c.phone))}"></label><label ${ctx.data.scheduleOnly ? "hidden" : ""}>Preferências informadas<input name="preferences" maxlength="1000" value="${safe(c.preferences)}"></label>`;
  }
  function lookup(choose, create, full = false) {
    const el = $("#ag-find");
    const results = $("#ag-results");
    let generation = 0;
    async function render() {
      const ticket = ++generation;
      const q = clean(el.value);
      results.replaceChildren();
      const limited = ctx.data.scheduleOnly;
      if (limited && q.length < 4) {
        results.textContent = "Digite ao menos quatro letras do nome ou os quatro últimos dígitos do telefone.";
        return;
      }
      if (!q && !full) return;
      let matches;
      if (limited) {
        await new Promise((resolve) => setTimeout(resolve, 250));
        if (ticket !== generation || !el.isConnected) return;
        try {
          matches = await ctx.lookup(q);
        } catch {
          if (ticket === generation) results.textContent = "Busca indisponível. Tente novamente.";
          return;
        }
        if (ticket !== generation || !el.isConnected) return;
        if (matches.length === 8) results.textContent = "Mostrando oito resultados. Refine o nome se necessário.";
      } else matches = ctx.data.customers.filter(
        (c) => clean(c.name).includes(q) || clean(c.phone).includes(q),
      );
      if (!matches.length) {
        results.innerHTML = q
          ? "<p>Nenhuma cliente encontrada. Confira o nome ou o telefone.</p>"
          : "<p>Nenhuma cliente cadastrada.</p>";
        return;
      }
      let index = 0;
      function more() {
        const first = index;
        results.querySelector("[data-more]")?.remove();
        for (const c of matches.slice(index, index + 30)) {
          results.insertAdjacentHTML("beforeend", row(c.name, label(ctx.data, c), `data-client="${safe(c.id)}"`));
          results.lastElementChild.onclick = () => {
            if (limited && !client(c.id)) ctx.data.customers.push(c);
            choose(c.id);
          };
          index++;
        }
        if (index < matches.length) {
          results.insertAdjacentHTML("beforeend", '<button class="ag-link" type="button" data-more>Mostrar mais clientes</button>');
          results.lastElementChild.onclick = more;
        }
        if (first) results.children[first].focus();
      }
      more();
    }
    el.oninput = render;
    el.onkeydown = (e) => {
      if (["Enter", "ArrowDown"].includes(e.key)) {
        e.preventDefault();
        results.querySelector("button")?.focus();
      }
    };
    on("#ag-register", () => create(el.value));
    render();
  }
  const finder = () =>
    `<label>Cliente<input autofocus id="ag-find" placeholder="Nome ou telefone" autocomplete="off"></label><div id="ag-results"></div>${writable().length ? '<button type="button" class="ag-link" id="ag-register">+ Cadastrar cliente</button>' : ""}`;
  function search() {
    show("Buscar cliente", finder());
    lookup(profile, (s) => editCustomer(/\d/.test(s) ? { phone: s } : { name: s }), true);
  }
  function editCustomer(c) {
    show(
      c.id ? "Editar ficha" : "Nova cliente",
      `<form class="ag-flow" id="ag-contact">${contact(c)}</form>`,
      `<button id="ag-back">Voltar</button><button class="primary" form="ag-contact">Salvar ficha</button>`,
    );
    on("#ag-back", () => (c.id ? profile(c.id) : search()));
    const verify = phoneCheck($("#ag-contact"), ctx.data.customers, c.id ? c : null,
      c.id ? null : (id) => profile(id));
    $("#ag-contact").onsubmit = (e) => {
      e.preventDefault();
      if (!verify()) return;
      const values = Object.fromEntries(new FormData(e.target));
      if (c.phone && values.phone === contactPhone(c.phone)) values.phone = c.phone;
      save({
        op: "customer",
        id: c.id,
        version: c.version,
        ...values,
      });
    };
  }
  function conversation(c, id) {
    return (ctx.data.manager || ctx.data.reception) && c?.conversation
      ? `<a class="ag-link" data-chat="${id || ""}" href="#conversas/${encodeURIComponent(c.conversation)}">${icon("conversas")} Abrir conversa</a>`
      : "";
  }
  function profile(id, from) {
    const c = client(id);
    if (!c) return ctx.close();
    const visits = ctx.data.visits
      .filter((v) => v.customer === id)
      .sort((a, b) => a.day.localeCompare(b.day) || a.start - b.start);
    const future = (v) =>
      !["cancelled", "missed", "done"].includes(v.status) &&
      (v.day > ctx.data.today ||
        (v.day === ctx.data.today && v.end > ctx.data.now));
    function group(title, list) {
      return `<section><h3>${title}</h3>${list.map((v) => row(summary(v.day, v.start, v.end), v.items.map((i) => i.name).join(" + ") + " · " + status[v.status], `data-history="${v.id}"`)).join("") || "<p>Nenhuma visita.</p>"}</section>`;
    }
    show(
      "Ficha da cliente",
      `<div class="ag-flow"><div class="ag-summary"><strong>${safe(c.name)}</strong><p>${safe(contactPhone(c.phone))}</p>${conversation(c, from)}${ctx.data.manager || ctx.data.reception ? `<a class="ag-link" id="ag-crm" href="#clientes/${c.id}">${icon("clientes")} Ficha completa</a>` : ""}${(ctx.data.manager || ctx.data.reception) && !ctx.manualOnly && !c.conversation ? `<button class="ag-link" id="ag-link-chat">${icon("conversas")} Vincular conversa</button>` : ""}</div><div><h3>Preferências</h3><p>${safe(c.preferences || "Nenhuma preferência informada.")}</p>${ctx.data.manager || ctx.data.reception ? '<button class="ag-link" id="ag-update">Editar ficha</button>' : ""}</div>${group("Próximos horários", visits.filter(future))}${group("Histórico", visits.filter((v) => !future(v)).reverse())}</div>`,
      `<button id="ag-back">Voltar</button>${writable().length ? '<button class="primary" id="ag-book">Agendar</button>' : ""}`,
    );
    on("#ag-update", () => editCustomer(c));
    on("#ag-link-chat", () =>
      linkConversation(ctx, c, () => profile(id, from)),
    );
    on("#ag-back", () => (from ? details(from) : search()));
    on("[data-chat]", () => ctx.remember({ customer: id }));
    on("#ag-crm", () => ctx.remember({ customer: id }));
    on("#ag-book", () => ctx.newBooking(id));
    root
      .querySelectorAll("[data-history]")
      .forEach((b) => (b.onclick = () => details(b.dataset.history)));
  }
  function detailItems(items) {
    return items
      .map(
        (i) =>
          `<div class="ag-detail"><div><b>${safe(i.name)}</b><span>${safe(i.price)}</span></div><small>${safe(person(i.staff)?.name)} · ${time(i.start)} às ${time(i.end)} · ${duration(i.end - i.start)}</small>${i.waitEnd ? `<small>Tempo de ação liberado de ${time(i.start + i.waitStart)} a ${time(i.start + i.waitEnd)}</small>` : ""}</div>`,
      )
      .join("");
  }
  function itinerary(v) {
    return `<section class="ag-itinerary" aria-label="Serviços">
      ${[...v.items].sort((a, b) => a.start - b.start).map((item) => `
        <div class="ag-stop">
          <div class="ag-times"><time>${time(item.start)}</time><small>${time(item.end)}</small></div>
          <div class="ag-stop-service"><b>${safe(item.name)}</b>
            <small>${safe(person(item.staff)?.name)} · ${duration(item.end - item.start)}</small>
            ${item.waitEnd ? `<small>Tempo de ação liberado de ${time(item.start + item.waitStart)} a ${time(item.start + item.waitEnd)}</small>` : ""}
          </div>
          <span>${safe(item.price)}</span>
        </div>`).join("")}
      <div class="ag-cost"><span>Total · ${duration(v.end - v.start)}</span><b>${v.partial ? "Visita compartilhada" : total(v.items)}</b></div>
    </section>`;
  }
  function details(id) {
    const v = visit(id);
    if (!v) return;
    const c = client(v.customer),
      sender = client(v.sender);
    const summaryText = summary(v.day, v.start, v.end);
    const can = changeable(v);
    const repeat = !v.partial && v.items.every((i) => person(i.staff)?.write);
    const actions = Object.entries(status).filter(
      ([k]) =>
        k !== "cancelled" &&
        k !== v.status &&
        (!["done", "missed", "active"].includes(k) ||
          v.day < ctx.data.today ||
          (v.day === ctx.data.today &&
            ctx.data.now >= (k === "done" ? v.end : v.start))),
    );
    show(
      "Agendamento",
      `<div class="ag-flow ag-visit">
 <div class="ag-when">${visitTime(v)}<div>${visitStatus(v)}<small>${safe(v.origin)}${v.fit ? " · Encaixe" : ""}</small></div></div>
 <div class="ag-who">${ctx.data.scheduleOnly ? `<strong>${safe(c.name)}</strong><small>${safe(c.phone)}</small>` : row(c.name, label(ctx.data, c), 'id="ag-profile"')}${conversation(sender || c, id)}
 ${sender ? `<small>Agendado por ${safe(sender.name)}</small>` : ""}</div>
 ${itinerary(v)}
 ${v.note ? `<div class="ag-private"><h3>Observação interna</h3><p>${safe(v.note)}</p></div>` : ""}
 ${can ? `<div class="ag-progress"><label for="ag-status">Situação</label><select id="ag-status">${option(v.status, status[v.status], v.status)}${actions.map(([k, v]) => option(k, v)).join("")}</select><button id="ag-apply" class="primary" hidden>Atualizar</button></div>` : ""}
 <div class="ag-utilities">
 ${can && !["done", "missed", "active"].includes(v.status) && v.day >= ctx.data.today ? `<button id="ag-delay">${icon("time")}Ajustar por atraso</button>` : ""}
 ${repeat ? `<button id="ag-repeat" aria-label="Repetir visita em outra data">${icon("repeat")}Repetir visita</button>` : ""}
 </div>
 ${v.history.length ? `<details><summary>${icon("history")}Histórico de alterações${icon("right")}</summary>${v.history.map((h) => `<p>${safe(h.text)}<small>${safe(h.actor)} · ${new Date(h.at).toLocaleString("pt-BR")}</small></p>`).join("")}</details>` : ""}
 </div>`,
      can
        ? `<button id="ag-cancel">Cancelar visita</button><button class="primary" id="ag-edit">${icon("edit")}Editar / remarcar</button>`
        : '<button id="ag-back">Fechar</button>',
    );
    on("#ag-profile", () => profile(c.id, id));
    on("[data-chat]", () => ctx.remember(id));
    on("#ag-back", ctx.close);
    on("#ag-repeat", () => {
      // Keep the service plan, never a past status, note, sender or exceptional override.
      const d = {
        day: offset(v.day, 7),
        customer: c.id,
        status: "booked",
        note: "",
        items: editable(v).items,
      };
      if (d.day < ctx.data.today) d.day = ctx.data.today;
      editor(d);
      $("#ag-editor [name=day]").focus();
    });
    if (!can) return;
    const change = (status) =>
      save({ op: "status", id, version: v.version, status });
    $("#ag-status").onchange = (e) =>
      ($("#ag-apply").hidden = e.target.value === v.status);
    on("#ag-apply", () => change($("#ag-status").value));
    on("#ag-edit", () => editor(editable(v), v));
    on("#ag-delay", () => {
      show(
        "Ajustar por atraso",
        `<form id="ag-delay-form" class="ag-flow">
        <p>${safe(c.name)} · ${summaryText}</p>
        <label>Atraso em minutos<input required autofocus type="number" min="1" max="${1440 - v.end}" value="15" name="delay"></label>
        <p>Todos os serviços serão deslocados juntos. Confira o novo horário antes de confirmar.</p></form>`,
        '<button id="ag-back">Voltar</button><button class="primary" form="ag-delay-form">Revisar</button>',
      );
      on("#ag-back", () => details(id));
      $("#ag-delay-form").onsubmit = (e) => {
        e.preventDefault();
        const d = editable(v);
        const delta = Number(e.target.elements.delay.value);
        d.items.forEach((i) => (i.start += delta));
        editor(d, v, true);
      };
    });
    on("#ag-cancel", () => {
      show(
        "Cancelar visita?",
        `<p>${safe(c.name)} · ${summaryText}</p><p>Todos os horários desta visita voltarão a ficar disponíveis. A ficha manterá o histórico.</p>`,
        `<button id="ag-back">Manter visita</button><button class="danger">Cancelar visita</button>`,
      );
      on("#ag-back", () => details(id));
      on(".danger", () => change("cancelled"));
    });
  }
  function create(
    staff,
    start,
    customer,
    service = "",
    day = ctx.day,
    fit = false,
  ) {
    editor({
      day,
      fit,
      customer,
      status: "booked",
      note: "",
      items: [{ staff, start, service }],
    });
  }
  function move(id, indices, to) {
    const [index] = indices;
    const v = visit(id);
    if (!v || !changeable(v)) return;
    const d = editable(v),
      delta = to.start - d.items[index].start;
    function applyMove(all) {
      d.items.forEach((i, n) => {
        if (all || indices.includes(n)) i.start += delta;
        if (indices.includes(n)) i.staff = to.staff;
      });
      if (d.items.some(i => i.start < 0 || i.start >= 1440)) {
        details(id);
        $(".ag-error").textContent = "A visita precisa terminar no mesmo dia.";
        return;
      }
      editor(d, v, true);
    }
    if (d.items.length === indices.length || !delta) return applyMove(true);
    show(
      "Remarcar visita",
      `<div class="ag-flow"><section class="ag-summary">
      <strong>${safe(indices.map(n => v.items[n].name).join(" + "))}</strong><p>${safe(person(to.staff).name)} · ${time(to.start)}</p></section>
      <p>Quais horários deseja mudar?</p>
      <button class="ag-row" id="ag-part">${indices.length > 1 ? "Só este bloco" : "Só este serviço"}</button>
      <button class="ag-row" id="ag-all">Toda a visita, mantendo os intervalos</button></div>`,
    );
    on("#ag-part", () => applyMove(false));
    on("#ag-all", () => applyMove(true));
  }
  const detailed = new WeakSet();
  function editor(d, original, review = false, linked = true) {
    const publication = ctx.data.publication;
    const versions = new Map(ctx.data.staff.map((p) => [p.id, p.version]));
    const newClient = !!d.customer && typeof d.customer === "object";
    const c = newClient ? null : client(d.customer);

    const statusOptions = Object.entries(status)
      .filter(([k]) => ["booked", "pending", "confirmed"].includes(k))
      .map(([k, v]) => option(k, v, d.status))
      .join("");
    show(
      original ? "Editar visita" : "Novo agendamento",
      `<form id="ag-editor" class="ag-flow">
 <div class="ag-pair"><label>Data<input type="date" name="day" min="${ctx.data.today}" value="${d.day}" required></label><label>Situação<select name="status">${statusOptions}</select></label></div>
 <section id="ag-customer">${c ? row(c.name, label(ctx.data, c), 'id="ag-other" aria-label="Trocar cliente"') : newClient ? `${contact(d.customer)}<button id="ag-other" type="button" class="ag-link">Buscar existente</button>` : finder()}</section>
 <button type="button" class="ag-link" id="ag-mode"></button>
 <label class="ag-check" id="ag-linked" hidden><input type="checkbox" ${linked ? "checked" : ""}> Mover todos os serviços com o primeiro horário</label>
 <div id="ag-items"></div>
 <div class="ag-adjustments">
 <button class="ag-link" id="ag-add" type="button">${icon("add")} Adicionar serviço</button>
 <button class="ag-link" id="ag-open" type="button">${icon("search")} Buscar vaga</button></div>

 <label ${ctx.data.scheduleOnly ? "hidden" : ""}>Observação interna<textarea name="note" rows="2" maxlength="1000" placeholder="Só a equipe vê esta nota">${safe(d.note)}</textarea></label>
 <details ${ctx.data.scheduleOnly ? "hidden" : ""} ${d.sender || d.fit ? "open" : ""}><summary>Outras opções</summary>
 <label>Quem pediu o horário<select name="sender"><option value="">A própria cliente</option>${ctx.data.customers.map((x) => option(x.id, x.name + " · " + contactPhone(x.phone), d.sender)).join("")}</select></label>
 ${writable().some((p) => p.fit) ? `<label class="ag-check"><input type="checkbox" name="fit" ${d.fit ? "checked" : ""}> Autorizar encaixe excepcional com meu nome</label>` : ""}
 ${!original && writable().some((p) => p.block) ? '<button class="ag-link" type="button" id="ag-instead">Bloquear este horário</button>' : ""}</details></form>`,
      `<div role="status" class="ag-mismatch" id="ag-conflict" hidden></div><div class="ag-cost" id="ag-total"></div><button id="ag-back">${original ? "Voltar" : "Fechar"}</button><button class="primary" form="ag-editor">${original ? "Revisar" : "Salvar agendamento"}</button>`,
    );
    const form = $("#ag-editor");
    $("#ag-linked input").onchange = (e) => { linked = e.target.checked; };
    const verifyPhone = newClient
      ? phoneCheck(form, ctx.data.customers, null, (id) => pick(id))
      : () => true;
    if (d.note || newClient || (original && review)) {
      if (!original || review || d.note !== original.note) form.dataset.agDirty = "true";
    }
    form.addEventListener("input", () => $(".ag-error").replaceChildren(), true);
    function sync() {
      const values = Object.fromEntries(new FormData(form));
      Object.assign(d, {
        day: values.day,
        status: values.status,
        note: values.note,
        sender: values.sender || null,
        fit: !!values.fit,
      });
      if (newClient)
        d.customer = {
          name: values.name,
          phone: values.phone,
          preferences: values.preferences,
        };
    }
    function pick(value) {
      sync();
      d.customer = value;
      editor(d, original, false, linked);
      $("#ag-editor").dataset.agDirty = "true";
    }
    if (!c && !newClient)
      lookup(pick, (s) =>
        pick({ name: /\d/.test(s) ? "" : s, phone: /\d/.test(s) ? s : "" }),
      );
    on("#ag-other", () => pick(undefined));
    on("#ag-back", () => (original ? details(original.id) : ctx.close()));
    on("#ag-instead", () =>
      team(ctx, "block", {
        staff: d.items[0].staff,
        day: form.elements.day.value,
        start: d.items[0].start,
        end: d.items[0].start + 30,
      }),
    );
    function compute() {
      return d.items.map((i) => {
        const offer = ctx.data.services.find((s) => s.id === i.service);
        const skill = person(i.staff)?.skills.find(
          (s) => s.service === i.service,
        );
        return {
          ...i,
          ...offer,
          ...skill,
          end: i.start + (skill?.minutes || 0),
        };
      });
    }
    const compact = () => canSequence(d.items, writable(), ctx.data.services);
    let simple = !detailed.has(d) && compact();
    function chooseMode() {
      $("#ag-mode").textContent = simple ? "Ajustar por etapa ou profissional" : "Usar sequência automática";
      $("#ag-add").hidden = simple;
      if (simple) sequence($("#ag-items"), d, writable(), ctx.data.services, update);
      else renderItems();
    }
    on("#ag-mode", () => {
      simple = !simple;
      if (simple) detailed.delete(d);
      else detailed.add(d);
      chooseMode();
      form.elements.pro0.focus();
    });
    function renderItems() {
      $("#ag-items").innerHTML = d.items
        .map((item, j) => {
          const offers = ctx.data.services.filter((s) => writable().some((p) =>
            p.skills.some((k) => k.service === s.id),
          ));
          const available = writable().filter((p) => !item.service ||
            p.skills.some((k) => k.service === item.service));
          return `<section class="ag-item">
 <label>Serviço<select required name="service${j}"><option value="">${offers.length ? "Escolha um serviço" : "Sem serviços habilitados"}</option>${offers.map((x) => option(x.id, x.name, item.service)).join("")}</select></label>
 <div class="ag-pair"><label>Profissional<select name="pro${j}" required>
 ${available.some((x) => x.id === item.staff) ? "" : '<option value="">Escolha quem atende</option>'}
 ${available.map((x) => option(x.id, x.name, item.staff)).join("")}</select></label>
 <label>Início<input type="time" required value="${time(item.start)}" name="start${j}"></label></div>
 <div class="ag-meta"><span></span>${d.items.length > 1 ? '<button type="button">Remover</button>' : ""}</div></section>`;
        })
        .join("");
      root.querySelectorAll(".ag-item").forEach((el, j) => {
        const item = d.items[j];
        const [svc, pro] = el.querySelectorAll("select");
        pro.onchange = () => {
          item.staff = pro.value;
          update();
        };
        svc.onchange = () => {
          item.service = svc.value;
          const candidates = writable().filter((p) => p.skills.some((s) => s.service === item.service));
          if (item.service && !candidates.some((p) => p.id === item.staff))
            item.staff = candidates.length === 1 ? candidates[0].id : "";
          renderItems();
          form.elements[(item.staff ? "service" : "pro") + j].focus({preventScroll:true});
        };
        el.querySelector("input").oninput = (e) => {
          if (!e.target.value) return;
          const start = minutes(e.target.value);
          const delta = start - item.start;
          if (j === 0 && $("#ag-linked input").checked && d.items.length > 1) {
            const others = d.items.slice(1);
            if (others.some((i) => i.start + delta < 0 || i.start + delta >= 1440)) {
              e.target.value = time(item.start);
              $(".ag-error").textContent = "A visita precisa terminar no mesmo dia. Escolha outro horário.";
              return;
            }
            others.forEach((i, index) => {
              i.start += delta;
              form.elements["start" + (index + 1)].value = time(i.start);
            });
          }
          item.start = start;
          update();
        };
        const remove = el.querySelector("button");
        if (remove)
          remove.onclick = () => {
            d.items.splice(j, 1);
            renderItems();
          };
      });
      update();
    }
    function update() {
      const items = compute();
      if (form.elements.fit) {
        const permitted = items.every((i) => person(i.staff)?.fit);
        form.elements.fit.disabled = !permitted;
        form.elements.fit.closest("label").hidden = !permitted;
        if (!permitted) d.fit = form.elements.fit.checked = false;
      }
      if ($("#ag-instead"))
        $("#ag-instead").hidden = !person(d.items[0].staff)?.block;
      root.querySelectorAll(".ag-meta span").forEach((el, j) => {
        const i = items[j];
        el.textContent = i.minutes
          ? `${duration(i.minutes)} · até ${time(i.end)} · ${i.price}`
          : "";
      });
      const complete = items.every((i) => i.minutes);
      const start = Math.min(...items.map((i) => i.start)),
        end = Math.max(...items.map((i) => i.end));
      $("#ag-linked").hidden = simple || items.length < 2;
      $("#ag-mode").hidden = !simple && !compact();
      $("#ag-mode").disabled = simple && end > 1440;
      const overlap = collision(items, ctx.data.pairs || []);
      items.forEach((item, i) => {
        const input = form.elements["start" + i];
        if (!input) return;
        const invalid = i === overlap || item.end > 1440;
        input.setAttribute("aria-invalid", String(invalid));
        if (invalid) input.setAttribute("aria-describedby", "ag-conflict");
        else input.removeAttribute("aria-describedby");
      });
      const warning = $(".ag-mismatch");
      warning.hidden = true;
      warning.replaceChildren();
      if (overlap >= 0 || end > 1440) {
        warning.hidden = false;
        warning.textContent = end > 1440 ? "A visita precisa terminar no mesmo dia."
          : `Conflito de horário em ${items[overlap].name}. Ajuste o início.`;
        const focus = form.querySelector(":focus");
        if (focus) requestAnimationFrame(() => {
          if (focus.isConnected && focus === document.activeElement)
            focus.scrollIntoView({ block: "nearest" });
        });
        if (complete && overlap >= 0 && items.reduce((n, i) => n + (i.minutes || 0), items[0].start) <= 1440) {
          const fix = document.createElement("button");
          fix.type = "button";
          fix.className = "ag-link";
          fix.textContent = "Colocar em sequência";
          fix.onclick = () => {
            let next = d.items[0].start;
            d.items.forEach((item, j) => {
              item.start = next;
              next += items[j].minutes || 0;
            });
            renderItems();
            form.elements["start" + overlap].focus();
          };
          warning.append(fix);
        }
      }
      $("#ag-total").hidden = !complete || !warning.hidden;
      $("#ag-total").innerHTML =
        `<b>${time(start)} – ${time(end)} · ${duration(end - start)}</b><b>${total(items)}</b>`;
      $("#ag-add").disabled =
        !warning.hidden || !complete || items.length >= 20 || items.at(-1).end >= 1440;
      $("#ag-open").disabled = !warning.hidden || ((!!original || items.length > 1) && !complete);
      root.querySelector('[form="ag-editor"]').disabled = !warning.hidden || !complete;
    }
    chooseMode();
    on("#ag-add", () => {
      const last = compute().at(-1);
      d.items.push({ staff: last.staff, start: last.end, service: "" });
      renderItems();
      form.elements["service" + (d.items.length - 1)].focus();
    });
    on("#ag-open", () => {
      sync();
      const query = $("#ag-find")?.value;
      const modified = root.hasAttribute("data-unsaved");
      function resume(selected = false) {
        editor(d, original, false, linked);
        if (modified || selected === true) $("#ag-editor").dataset.agDirty = "true";
        if (query && $("#ag-find")) {
          $("#ag-find").value = query;
          $("#ag-find").oninput();
        }
      }
      openings(
        ctx,
        d,
        (slot) => {
          if (!slot.staff) return alternative(slot);
          d.day = slot.day;
          d.fit = !!slot.fit;
          d.items = [
            { staff: slot.staff, start: slot.start, service: slot.service },
          ];
          resume(true);
        },
        resume,
      );
      // While searching from a draft, Esc and the close button must also
      // protect that draft. Voltar returns to the editor without discarding it.
      if (modified) $("#ag-openings").classList.add("ag-review");
    });
    function alternative(a) {
      const delta = a.start - Math.min(...d.items.map((i) => i.start));
      d.day = a.day;
      d.fit = false;
      d.items.forEach((i) => (i.start += delta));
      editor(d, original, false, linked);
      $("#ag-editor").dataset.agDirty = "true";
    }
    function submit() {
      if (!verifyPhone() || !$(".ag-mismatch").hidden) return;
      const items = compute();
      const changeset = original && changes(original, d, items, person, client);
      if (original && !changeset) {
        details(original.id);
        $(".ag-error").textContent = "Nenhuma alteração. A visita foi mantida.";
        return;
      }
      const saveDraft = () =>
        save(
          {
            op: "visit",
            ...d,
            publication,
            items: d.items.map((i) => ({
              ...i,
              staffVersion: versions.get(i.staff),
            })),
          },
          alternative,
          (latest) => {
            if (!latest) return editor(d, original, false, linked);
            const candidate = { ...d, version: latest.version };
            if (candidate.note === original.note) candidate.note = latest.note;
            if (candidate.status === original.status) candidate.status = latest.status;
            if (candidate.day === original.day) candidate.day = latest.day;
            if (JSON.stringify(candidate.items) === JSON.stringify(editable(original).items))
              candidate.items = editable(latest).items;
            editor(candidate, latest, true, linked);
          },
        );
      if (!original && !d.fit) return saveDraft();
      show(
        original ? "Confirmar alteração" : "Confirmar encaixe",
        `<div class="ag-flow ag-review">
 <section class="ag-summary"><h3>${safe(client(d.customer)?.name || d.customer.name)}</h3>
 <p>${summary(d.day, Math.min(...items.map((i) => i.start)), Math.max(...items.map((i) => i.end)))} · ${status[d.status]}</p>
 ${changeset || detailItems(items)}
 <b class="ag-cost">Total · ${total(items)}</b>
 ${!original && d.note ? `<small>${safe(d.note)}</small>` : ""}</section>
 ${original ? `<details><summary>Conferir a visita completa</summary>
 <h3>Na agenda</h3><p>${summary(original.day, original.start, original.end)} · ${status[original.status]}</p>${detailItems(original.items)}
 <h3>Após salvar</h3>${detailItems(items)}</details>` : ""}
 ${d.fit ? "<p>O encaixe permite sobreposição e ficará registrado em seu nome.</p>" : ""}</div>`,
        `<button id="ag-back">Voltar</button><button class="primary">${original && (original.day !== d.day || original.start !== Math.min(...items.map((i) => i.start))) ? "Confirmar remarcação" : "Confirmar"}</button>`,
      );
      on("#ag-back", () => {
        editor(d, original, false, linked);
        $("#ag-editor").dataset.agDirty = "true";
      });
      on(".primary", saveDraft);
    }
    form.onsubmit = (e) => {
      e.preventDefault();
      sync();
      if (!d.customer) {
        $("#ag-find").focus();
        $(".ag-error").textContent =
          "Selecione uma cliente ou cadastre uma nova.";
        return;
      }
      if (
        d.day < ctx.data.today ||
        (d.day === ctx.data.today &&
          d.items.some((i) => i.start <= ctx.data.now))
      ) {
        $(".ag-error").textContent =
          "Este horário já passou. Escolha uma vaga futura.";
        return;
      }
      submit();
    };
    if (review && form.checkValidity()) submit();
    else if (review)
      $(".ag-error").textContent =
        "Confira a habilitação e o horário de cada serviço antes de remarcar.";
  }
  return { search, create, details, move, profile };
}
export { reception };
