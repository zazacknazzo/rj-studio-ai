import { absences } from "./agenda-absences.js";
import { icon, safe } from "./ui.js";

const checked = (yes) => (yes ? " checked" : "");
const selected = (yes) => (yes ? " selected" : "");
const options = (people, id) =>
  people
    .map(
      (p) =>
        `<option value="${safe(p.id)}"${selected(id === p.id)}>${safe(p.name)}</option>`,
    )
    .join("");
const action = (name, text, svg = "add") =>
  `<button type="button" class="at-action" data-at="${name}">${icon(svg)}${text}</button>`;
const check = (name, text, on = false) =>
  `<label class="at-check"><input type="checkbox" name="${name}"${checked(on)}>${text}</label>`;
const pair = (a, b) => `<div class="at-pair">${a}${b}</div>`;
const number = (label, name, value, min = 1, max = 1440) =>
  `<label>${label}<input type="number" inputmode="numeric" required name="${name}" min="${min}" max="${max}" value="${safe(value)}"></label>`;
const timeInput = (label, name, value) =>
  `<label>${label}<input type="time" name="${name}" required value="${safe(value === "24:00" ? "00:00" : value)}"></label>`;

function editor(ctx, title, body, submit, back) {
  const { root, show } = ctx;
  show(
    title,
    `<form id="at-edit" class="at-flow">${body}</form>`,
    `<button type="button" data-at="return">${back ? "Voltar" : "Cancelar"}</button>
    <button class="primary" type="submit" form="at-edit">${submit}</button>`,
  );
  root.querySelector('[data-at="return"]').onclick =
    back || (() => ctx.close());
  const form = root.querySelector("#at-edit");

  root.querySelector(".ag-body").scrollTop = 0;
  return form;
}

function warn(input, message) {
  input.setCustomValidity(message);
  input.reportValidity();
  input.setCustomValidity("");
}

export function team(ctx, mode = "team", defaults = {}) {
  const { data, root, show, time } = ctx;
  if (mode === "block") return block(ctx, defaults);
  if (!data.manager) return;
  if (mode === "new") return professional(ctx);
  const people = data.staff
    .map((person, i) => {
      const names = person.name.trim().split(/\s+/);
      const initials = names[0][0] + (names.length > 1 ? names.at(-1)[0] : "");
      return `<button type="button" class="at-person" data-person="${i}">
       <span aria-hidden="true">${safe(initials.toUpperCase())}</span>
       <span>${safe(person.name)}<small>${safe(person.title) || "Profissional"} · ${time(person.start)} às ${time(person.end)}</small></span>
       ${icon("right")}</button>`;
    })
    .join("");
  show(
    "Equipe",
    `<div class="at-flow">
    <div>${people || "<p>Cadastre a primeira profissional para abrir a agenda.</p>"}</div>
    <div class="at-links">
      ${people ? action("block", "Ausências e feriados", "time") : ""}
      ${action("pairs", "Serviços simultâneos", "conexoes")}
      ${action("grant", "Acessos individuais", "usuarios")}
    </div></div>`,
    `<button type="button" data-at="new" class="primary">${icon("add")} Nova profissional</button>`,
  );
  root.querySelectorAll("[data-person]").forEach((btn) => {
    btn.onclick = () => professional(ctx, data.staff[btn.dataset.person]);
  });
  root.querySelector('[data-at="new"]').onclick = () => professional(ctx);
  root.querySelector('[data-at="grant"]').onclick = () => access(ctx);
  root.querySelector('[data-at="pairs"]').onclick = () => combinations(ctx);
  if (people)
    root.querySelector('[data-at="block"]').onclick = () =>
      absences(ctx, block, () => team(ctx));
}

function combinations(ctx) {
  const { data, root, save } = ctx;
  const services = data.services;
  const labels = new Map(services.map((s) => [s.id, s.name]));
  const pairs = [...data.pairs];
  const form = editor(
    ctx,
    "Serviços simultâneos",
    `<p>Para a mesma cliente, só as combinações abaixo podem coincidir. Confira também a agenda de cada profissional.</p>
     <div data-pairs></div>
     ${
       services.length > 1
         ? `<div class="at-group">
      <label>Primeiro serviço<select name="first">${options(services)}</select></label>
      <label>Segundo serviço<select name="second"></select></label>
      ${action("allow", "Permitir combinação")}
     </div>`
         : "<p>Publique dois serviços para criar uma combinação.</p>"
     }`,
    "Salvar combinações",
    () => team(ctx),
  );
  const list = form.querySelector("[data-pairs]");
  const { first, second } = form.elements;
  const submit = root.querySelector('[form="at-edit"]');
  function refresh() {
    submit.disabled = JSON.stringify(data.pairs) === JSON.stringify(pairs);
    list.innerHTML =
      pairs
        .map(([a, b]) => {
          const label =
            (labels.get(a) || "Fora do catálogo") +
            " + " +
            (labels.get(b) || "Fora do catálogo");
          return `<div class="at-interval"><span>${safe(label)}</span>
        <button type="button" aria-label="Remover ${safe(label)}">${icon("close")}</button></div>`;
        })
        .join("") || "<small>Nenhuma combinação permitida.</small>";
    list.querySelectorAll("button").forEach((button, i) => {
      button.onclick = () => {
        pairs.splice(i, 1);
        refresh();
        (list.querySelector("button") || first || submit).focus();
      };
    });
    if (!first) return;
    const used = new Set([
      first.value,
      ...pairs.filter((p) => p.includes(first.value)).flat(),
    ]);
    second.innerHTML = options(services.filter((s) => !used.has(s.id)));
    second.disabled = form.querySelector('[data-at="allow"]').disabled =
      !second.options.length;
    if (second.disabled)
      second.innerHTML = "<option>Sem novas combinações</option>";
  }
  if (first) {
    first.onchange = refresh;
    form.querySelector('[data-at="allow"]').onclick = () => {
      pairs.push([first.value, second.value]);
      refresh();
      first.focus();
    };
  }
  refresh();
  form.onsubmit = (e) => {
    e.preventDefault();
    save({ op: "pairs", version: data.pairsVersion, pairs });
  };
}

function block(ctx, defaults, back) {
  const { data, time, minutes, save } = ctx;
  const people = data.staff.filter((p) => p.block);
  const day = defaults.day || ctx.day;
  const start = defaults.start ?? 540;
  const end = defaults.end ?? Math.min(1440, start + 60);
  const person = people.find((p) => p.id === defaults.staff);
  if (defaults.id) {
    if (!person || (defaults.all && !data.manager)) return;
    const days = [
      ...new Set(
        data.blocks
          .filter((b) => defaults.series && b.series === defaults.series)
          .map((b) => b.day),
      ),
    ].sort();
    const stamp = (day) => day.split("-").reverse().join("/");
    const form = editor(
      ctx,
      "Horário bloqueado",
      `<div class="at-note">
      <strong>${safe(defaults.reason)}</strong>
      <small>${defaults.all ? "Toda a equipe" : safe(person.name)} · ${safe(stamp(day))} · ${start === 0 && end === 1440 ? "Dia inteiro" : time(start) + " às " + time(end)}</small>
      </div>
      ${days.length > 1 ? check("series", `Liberar também as outras datas deste bloqueio (${days.length} dias entre ${stamp(days[0])} e ${stamp(days.at(-1))})`) : ""}
      <small>${defaults.all ? "A liberação vale para toda a equipe." : "A liberação vale para esta profissional."}</small>`,
      "Liberar horário",
      back,
    );
    form.onsubmit = (e) => {
      e.preventDefault();
      save({
        op: "unblock",
        id: defaults.id,
        series: !!form.elements.series?.checked,
      });
    };
    return;
  }
  const all = defaults.all && data.manager;
  if (!people.length) return;
  const form = editor(
    ctx,
    all ? "Fechar no feriado" : "Bloquear agenda",
    `
    ${
      all
        ? '<div class="at-note"><strong>Toda a equipe</strong><small>Se houver atendimento marcado, nenhuma agenda será fechada.</small></div>'
        : `<label>Profissional<select name="staff">${options(people, defaults.staff)}</select></label>
      <label>Tipo<select name="kind">
        ${["Bloqueio", "Ausência", "Pausa", "Folga", "Férias"].map((k) => `<option ${selected(k === defaults.kind)}>${k}</option>`).join("")}
      </select></label>`
    }
    <div class="at-dates">
      <label>De<input name="day" type="date" required value="${safe(day)}"></label>
      <label>Até (inclusive)<input name="until" type="date" required value="${safe(day)}"></label>
    </div>
    ${check("full", "O dia inteiro", start === 0 && end === 1440)}
    <div data-range>${pair(timeInput("Das", "start", time(start)), timeInput("Às", "end", time(end)))}</div>
    <label>Motivo (opcional)<input name="reason" maxlength="200" placeholder="Ex. Curso de colorimetria"></label>
    <small>O horário se repete em todas as datas do período.</small>
    ${back ? "" : action("list", "Consultar ausências e feriados", "agenda")}`,
    all ? "Fechar para toda a equipe" : "Bloquear",
    back,
  );
  const f = form.elements;
  function range() {
    const row = form.querySelector("[data-range]");
    row.hidden = f.full.checked;
    f.start.disabled = f.end.disabled = f.full.checked;
  }
  range();
  if (!back)
    form.querySelector('[data-at="list"]').onclick = () =>
      absences(ctx, block, () => block(ctx, defaults), {
        staff: defaults.staff || "",
      });
  if (f.kind)
    f.kind.onchange = () => {
      f.full.checked = ["Folga", "Férias"].includes(f.kind.value);
      range();
    };
  f.full.onchange = range;
  f.day.onchange = () => {
    if (f.until.value < f.day.value || f.until.value === f.until.min)
      f.until.value = f.day.value;
    f.until.min = f.day.value;
  };
  f.until.min = day;
  form.onsubmit = (e) => {
    e.preventDefault();
    const start = f.full.checked ? 0 : minutes(f.start.value);
    const end =
      f.full.checked || f.end.value === "00:00" ? 1440 : minutes(f.end.value);
    if (end <= start) return warn(f.end, "O fim deve ser depois do início.");
    save({
      op: "block",
      staff: all ? undefined : f.staff.value,
      all: !!all,
      kind: all ? "Feriado" : f.kind.value,
      reason: f.reason.value.trim() || (all ? "Feriado" : f.kind.value),
      day: f.day.value,
      until: f.until.value,
      start,
      end,
    });
  };
}

const permissions = {
  read: "Consultar",
  write: "Alterar",
  block: "Bloquear",
  fit: "Encaixar",
};
function access(ctx) {
  const { data, save } = ctx;
  const accounts = data.accounts || [];
  const form = editor(
    ctx,
    "Acessos individuais",
    accounts.length
      ? `
      <label>Conta<select name="account">${accounts
        .map((a, i) => `<option value="${i}">${safe(a.email)}</option>`)
        .join("")}</select></label>
      <div data-rights class="at-flow"></div>
      <small>Encaixar permite sobreposição excepcional. O acesso à recepção é separado das permissões de agenda.</small>`
      : "<p>Cadastre uma conta de operação ou leitura na Administração. Depois, escolha aqui as agendas que ela poderá acessar.</p>",
    "Salvar acessos",
    () => team(ctx),
  );
  const submit = ctx.root.querySelector('[form="at-edit"]');
  submit.hidden = !accounts.length;
  if (!accounts.length) return;
  const account = form.elements.account;
  const panel = form.querySelector("[data-rights]");
  const groups = () => Array.from(panel.querySelectorAll("fieldset"));
  let grant;
  function refresh() {
    const { email, role } = accounts[account.value];
    grant = data.grants.find((g) => g.email === email);
    const reader = role === "reader";
    panel.innerHTML = `
      ${reader ? "" : check("reception", "Recepção · conversas, tarefas e fichas da empresa", grant?.reception)}
      ${reader ? "" : check("scheduleOnly", "Somente Agenda · sem fichas, notas ou conversas", grant?.scheduleOnly)}
      <label>Agenda inicial<select name="home">
        <option value="">Todas as permitidas</option>${options(data.staff, grant?.home)}
      </select></label>
      <small>${reader ? "Somente leitura. Esta conta pode consultar horários." : "Escolha o que a pessoa pode fazer em cada agenda."}</small>
      ${data.staff
        .map((p) => {
          const rights = grant?.rights.find((r) => r.staff === p.id);
          return `<fieldset class="at-rights"><legend>${safe(p.name)}</legend>
          ${Object.entries(permissions)
            .filter(([key]) => !reader || key === "read")
            .map(([key, label]) => check(key, label, rights?.[key]))
            .join("")}</fieldset>`;
        })
        .join("")}`;
    const home = form.elements.home;
    home.onchange = () => {
      const i = home.selectedIndex - 1;
      if (i >= 0) groups()[i].elements.read.checked = true;
    };
    groups().forEach((group, i) => {
      const f = group.elements;
      group.onchange = (e) => {
        if (e.target === f.read && !f.read.checked) {
          if (i === home.selectedIndex - 1) home.value = "";
          for (const el of f) el.checked = false;
        } else {
          if (e.target === f.write && !f.write.checked) f.fit.checked = false;
          if (f.fit?.checked) f.write.checked = true;
          if (e.target.checked) f.read.checked = true;
        }
      };
    });
  }
  account.onchange = refresh;
  refresh();
  form.onsubmit = (e) => {
    e.preventDefault();
    const rights = groups().map((group, i) => ({
      staff: data.staff[i].id,
      ...Object.fromEntries(
        Object.keys(permissions).map((key) => [
          key,
          Boolean(group.elements[key]?.checked),
        ]),
      ),
    }));
    save({
      op: "grant",
      reception: Boolean(form.elements.reception?.checked),
      scheduleOnly: Boolean(form.elements.scheduleOnly?.checked),
      version: grant?.version,
      email: accounts[account.value].email,
      home: form.elements.home.value || null,
      rights,
    });
  };
}

function professional(ctx, person = {}) {
  const { data, time, minutes, save } = ctx;
  const days = person.days || [1, 2, 3, 4, 5, 6];
  const form = editor(
    ctx,
    person.id ? "Editar profissional" : "Nova profissional",
    `
    <label>Nome<input name="person" required maxlength="120" autocomplete="off" value="${safe(person.name)}"></label>
    ${person.id ? "" : "<small>Este cadastro abre uma coluna na agenda. Para dar acesso à pessoa, use Acessos individuais.</small>"}
    <label>Especialidade<input name="specialty" maxlength="80" placeholder="Ex. Cabeleireira" value="${safe(person.title)}"></label>
    <div class="at-group">
      <h3>Expediente</h3>
      ${data.businessHours ? `<small>Horário informado aos clientes<br><strong>${safe(data.businessHours)}</strong></small>
      <small>Confira os dias e horários abaixo. Eles definem quando esta profissional pode receber reservas.</small>` : ""}
      <div class="at-days">${["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        .map(
          (d, i) =>
            `<label><input name="weekday" value="${i + 1}" type="checkbox"${checked(days.includes(i + 1))}><span>${d}</span></label>`,
        )
        .join("")}</div>
      ${pair(timeInput("Entrada", "start", time(person.start ?? 480)), timeInput("Saída", "end", time(person.end ?? 1140)))}
      <div data-breaks></div>${action("break", "Adicionar intervalo")}
    </div>
    <div class="at-group">
      <h3>Serviços habilitados</h3>
      <small>Escolha os serviços e ajuste a duração desta profissional.</small>
      ${action("service", "Criar serviço")}
      <small data-publish hidden>Ao salvar, os novos serviços serão publicados para toda a equipe.</small>
      <div data-skills></div>
    </div>`,
    "Salvar profissional",
    () => team(ctx),
  );
  const breaks = form.querySelector("[data-breaks]");
  function addBreak(start, end) {
    const row = document.createElement("div");
    row.className = "at-interval";
    row.innerHTML =
      timeInput("Pausa", "from", time(start)) +
      timeInput("Retorno", "to", time(end)) +
      `<button type="button" aria-label="Remover intervalo">${icon("close")}</button>`;
    row.querySelector("button").onclick = () => row.remove();
    breaks.append(row);
    return row;
  }
  person.breaks?.forEach((b) => addBreak(b.start, b.end));
  form.querySelector('[data-at="break"]').onclick = () =>
    addBreak(720, 780).querySelector("input").focus();
  const services = skills(form, data.services, person.skills || []);
  const f = form.elements;
  form.onsubmit = (e) => {
    e.preventDefault();
    const start = minutes(f.start.value),
      end = minutes(f.end.value) || 1440;
    if (!f.person.value.trim()) return warn(f.person, "Informe o nome.");
    if (end <= start) return warn(f.end, "A saída deve ser depois da entrada.");
    const intervals = [];
    for (const row of breaks.children) {
      const [from, to] = row.querySelectorAll("input");
      const a = minutes(from.value),
        b = minutes(to.value) || 1440;
      if (
        a < start ||
        a >= b ||
        b > end ||
        intervals.some((item) => a < item.end && b > item.start)
      )
        return warn(
          from,
          "Confira o intervalo. Use o horário de expediente e evite sobreposições.",
        );
      intervals.push({ start: a, end: b });
    }
    const catalog = services();
    if (!catalog) return;
    save({
      op: "staff",
      id: person.id,
      version: person.version,
      name: f.person.value.trim(),
      title: f.specialty.value.trim(),
      days: Array.from(f.weekday)
        .filter((d) => d.checked)
        .map((d) => Number(d.value)),
      start,
      end,
      breaks: intervals,
      ...catalog,
    });
  };
}

function skills(form, catalog, enabled) {
  const list = form.querySelector("[data-skills]");
  const notice = form.querySelector("[data-publish]");
  function add(service, skill) {
    const isNew = !service;
    const row = document.createElement("div");
    row.className = "at-skill";
    row.dataset.service = service?.id || crypto.randomUUID();
    row.innerHTML = isNew
      ? `<div class="at-interval"><label>Novo serviço<input name="newName" required maxlength="120"></label>
          <button type="button" aria-label="Descartar serviço">${icon("close")}</button></div>`
      : check(
          "enabled",
          `<span>${safe(service.name)}<small>${safe(service.price)}</small></span>`,
          Boolean(skill),
        );
    row.insertAdjacentHTML(
      "beforeend",
      `<fieldset>
       ${pair(
         number(
           "Duração (min)",
           "duration",
           skill?.minutes ?? service?.minutes ?? "",
         ),
         isNew
           ? `<label>Preço (R$)<input required type="number" inputmode="decimal" name="price" min="0.01" max="9999999.99" step="0.01"></label>`
           : "",
       )}
       ${check("wait", "Liberar tempo de ação", skill?.waitEnd > 0)}
       <fieldset>
         <small>Minutos após o início em que a profissional pode atender outra cliente.</small>
         ${pair(number("A partir de", "waitStart", skill?.waitStart || ""), number("Até", "waitEnd", skill?.waitEnd || ""))}
       </fieldset></fieldset>`,
    );
    if (isNew) list.prepend(row);
    else list.append(row);
    const [settings, wait] = row.querySelectorAll("fieldset");
    let details;
    if (!isNew) {
      details = document.createElement("details");
      details.innerHTML = "<summary></summary>";
      details.open = !skill;
      row.append(details);
      details.append(settings);
    }
    function toggle(event) {
      if (details) {
        const enabled = row.querySelector('[name="enabled"]');
        details.hidden = settings.disabled = !enabled.checked;
        if (event?.target === enabled) details.open = enabled.checked;
        const f = settings.elements;
        const duration = f.duration.value
          ? f.duration.value + " min"
          : "Definir duração";
        const pause = f.wait.checked ? " · tempo de ação" : "";
        details.querySelector("summary").textContent =
          duration + pause + " · Ajustar";
      }
      wait.hidden = wait.disabled = !settings.elements.wait.checked;
    }
    row.onchange = toggle;
    toggle();
    if (isNew) {
      notice.hidden = false;
      form.ownerDocument.querySelector('[form="at-edit"]').textContent =
        "Salvar e publicar";
      row.querySelector("button").onclick = () => {
        row.remove();
        notice.hidden = !list.querySelector('[name="newName"]');
        if (notice.hidden)
          form.ownerDocument.querySelector('[form="at-edit"]').textContent =
            "Salvar profissional";
      };
      row.querySelector("input").focus();
    }
  }
  catalog.forEach((s) =>
    add(
      s,
      enabled.find((v) => v.service === s.id),
    ),
  );
  form.querySelector('[data-at="service"]').onclick = () => add();
  return () => {
    const newServices = [],
      skills = [];
    for (const row of list.children) {
      const settings = row.querySelector("fieldset");
      if (settings.disabled) continue;
      const f = settings.elements;
      const service = row.dataset.service;
      const minutes = Number(f.duration.value);
      const waitStart = f.wait.checked ? Number(f.waitStart.value) : 0;
      const waitEnd = f.wait.checked ? Number(f.waitEnd.value) : 0;
      if (f.wait.checked && (waitStart >= waitEnd || waitEnd >= minutes)) {
        const details = row.querySelector("details");
        if (details) details.open = true;
        return warn(
          f.waitEnd,
          "A espera deve terminar após começar e antes do fim do serviço.",
        );
      }
      const name = row.querySelector('[name="newName"]');
      if (name)
        newServices.push({
          id: service,
          name: name.value.trim(),
          minutes,
          cents: Math.round(Number(f.price.value) * 100),
        });
      skills.push({ service, minutes, waitStart, waitEnd });
    }
    return { skills, newServices };
  };
}
