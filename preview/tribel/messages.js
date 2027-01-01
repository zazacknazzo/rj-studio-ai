import {
  main,
  $,
  safe as s,
  request,
  header,
  link,
  cmd,
  bind,
  refresh,
  pill,
  avatar,
  elapsed,
  queueBanner,
  icon,
  inputSearch,
  select,
  empty,
  back,
  action,
  date,
  explain,
  rows,
  modalForm,
  area,
  notice,
  uid,
  update,
  confirm,
  dialog,
} from "./ui.js";

const modeNames = { auto: "Automático", human: "Com a equipe", stopped: "Contato interrompido" };
const states = {
  queued: "Na fila",
  working: "Em análise",
  held: "Retida",
  answered: "Respondida",
  observed: "Pelo aplicativo",
  draft: "Sugestão interna",
  prepared: "Aguardando envio",
  submitting: "Envio em andamento",
  unknown: "Entrega incerta",
  rejected: "Envio recusado",
  accepted: "Aceita pelo provedor",
  sent: "Enviada",
  delivered: "Entregue",
  read: "Lida",
  failed: "Falha na entrega",
};
const reasons = {
  operator: "Atendimento assumido pela equipe.",
  stop: "O contato pediu para interromper as mensagens.",
  late: "A mensagem chegou fora da janela de resposta.",
  out_of_order: "As mensagens chegaram fora de ordem.",
  media: "Recebemos uma mídia. Confira no WhatsApp.",
  draft: "Há uma sugestão para sua equipe revisar.",
  identity_conflict: "Confira a identidade do contato.",
  "model.context":
    "O histórico e os dados da empresa excederam o limite da assistente. Continue pela equipe.",
  "job.context": "Há muitas mensagens juntas para uma resposta automática. Continue pela equipe.",
  "delivery.failed": "Houve uma falha de entrega.",
  "delivery.changed": "Os dados mudaram antes do envio. Confira a agenda e responda à pessoa.",
  "delivery.not_started": "A resposta ficou retida antes do envio. Confira a conversa e a agenda.",
  "delivery.conflict": "Os recibos de entrega são incompatíveis.",
  "delivery.unknown": "Confira se houve entrega antes de prosseguir.",
  "delivery.reviewed": "A entrega foi conferida. Revise a conversa antes de retomar.",
};
const authors = {
  peer: "Cliente",
  assistant: "Assistente",
  team: "Equipe",
  human: "Equipe pelo WhatsApp",
};
const badge = (mode) =>
  pill(modeNames[mode], mode === "auto" ? "success" : mode === "human" ? "gold" : "danger");
function watch(live, read, failed) {
  let checking = false;
  async function check() {
    if (document.hidden || checking || !live()) return;
    checking = true;
    try {
      await read();
    } catch {
      if (live()) failed();
    } finally {
      checking = false;
    }
  }
  const timer = setInterval(check, 15000);
  document.addEventListener("visibilitychange", check);
  return () => {
    clearInterval(timer);
    document.removeEventListener("visibilitychange", check);
  };
}
const face = (name) =>
  /^\+?\d+$/.test(name)
    ? '<span class="avatar" aria-hidden="true">' + icon("clientes") + "</span>"
    : avatar(name);
function line(x) {
  const tag =
    x.state === "draft"
      ? "Sugestão interna · "
      : x.actor === "peer"
        ? ""
        : (authors[x.actor] || "Equipe") + " · ";
  return `<a href="#conversas/${s(x.id)}" class="item thread-item">${face(x.name)}
    <span><strong>${s(x.name)}</strong><small dir="auto">${s(tag + (x.preview || ""))}</small></span>
    <div>${badge(x.mode)}<small>${s(x.wait_ms == null ? date(x.updated_at, true) : "Na fila · " + elapsed(x.wait_ms))}</small></div>${icon("right")}</a>`;
}
const failure = () => "Conexão interrompida. Atualize para conferir as novidades.";
export async function messages(ctx, live, id) {
  if (id && /^[0-9a-f]{32}$/.test(id)) return detail(ctx, live, id);
  const initial = id === "equipe" ? "human" : id === "fila" ? "waiting" : "all";
  main.innerHTML =
    header("WhatsApp", "Conversas", cmd("refresh", "Atualizar", "repeat")) +
    `<div class="filters searchbar">${inputSearch("Nome ou telefone")}
           ${select("mode", "Atendimento", { all: "Todos", waiting: "Na fila", ...modeNames }, initial)}</div>
         <div id="queue" hidden></div>
         <section class="panel index-list"><div class="section-title"><h2 id="thread-title" tabindex="-1">Recentes</h2>
         <small data-status role="status"></small></div>
         <div id="threads" class="row-list"></div>
         <div id="next" class="actions"></div></section>`;
  const q = $(".search-field input"),
    mode = $("[name=mode]"),
    box = $("#threads"),
    queue = $("#queue"),
    more = $("#next"),
    info = $("[data-status]");
  q.maxLength = 90;
  const pageSize = 40;
  let trail = [],
    seq = 0,
    timer,
    active = false;
  function setError(m) {
    info.textContent = m;
  }
  async function load(cursors = [], poll = false, changePage = false) {
    const v = ++seq;
    if (!poll) setError("Buscando…");
    active = true;
    try {
      const read = (before) =>
        request("inbox/search", { term: q.value, mode: mode.value, before, limit: pageSize });
      let page = await read(cursors.at(-1) || null);
      if (!live() || v !== seq) return;
      // The tail may disappear between pages. Return to a fresh first page
      // so that the banner and every row refer to the same database snapshot.
      if (
        cursors.length &&
        (!page.items.length ||
          (mode.value === "waiting" && page.queue.waiting_threads <= cursors.length * pageSize))
      ) {
        page = await read(null);
        if (!live() || v !== seq) return;
        cursors = [];
      }
      trail = cursors;
      const waiting = mode.value === "waiting";
      $("#thread-title").textContent = waiting ? "Maior espera primeiro" : "Recentes";
      queue.innerHTML = queueBanner(
        page.queue,
        waiting ? "" : cmd("show-queue", "Ver fila", "right", "text-link"),
      );
      queue.hidden = !queue.children.length;
      bind(
        {
          "show-queue": () => {
            q.value = "";
            mode.value = "waiting";
            mode.focus();
            filter({ target: mode });
          },
        },
        queue,
      );
      box.innerHTML = page.items.map(line).join("");
      if (!box.children.length)
        box.innerHTML = empty(
          waiting && !q.value ? "Fila em dia" : "Nenhuma conversa",
          waiting && !q.value
            ? "Nenhuma mensagem aguardando atendimento."
            : q.value || mode.value !== "all"
              ? "Experimente outro filtro."
              : "As novas mensagens recebidas aparecerão aqui.",
        );
      more.innerHTML =
        (trail.length ? cmd("previous", "Anterior", "back") : "") +
        (page.more ? cmd("older", "Próxima", "right") : "");
      bind(
        {
          previous: () => load(trail.slice(0, -1), false, true),
          older: () => load([...trail, page.more], false, true),
        },
        more,
      );
      setError(
        (trail.length ? "Página " + (trail.length + 1) + " · " : "") +
          page.items.length +
          " na tela",
      );
      if (changePage) {
        window.scrollTo(0, 0);
        $("#thread-title").focus({ preventScroll: true });
      }
    } catch (err) {
      if (live() && v === seq) setError(explain(err));
    } finally {
      if (v === seq) active = false;
    }
  }
  function filter(e) {
    clearTimeout(timer);
    ++seq;
    active = true;
    trail = [];
    box.replaceChildren();
    queue.hidden = true;
    more.replaceChildren();
    setError("Buscando…");
    timer = setTimeout(() => load(), e.target === mode ? 0 : 280);
  }
  q.oninput = mode.onchange = filter;
  bind({ refresh: () => load() });
  await load();
  if (!live()) return;
  const cancel = watch(
    live,
    async () => {
      if (
        !active &&
        !dialog.open &&
        !more.contains(document.activeElement) &&
        !box.contains(document.activeElement) &&
        !queue.contains(document.activeElement) &&
        window.scrollY < 60
      )
        await load(trail, true);
    },
    () => setError(failure()),
  );
  return () => {
    cancel();
    clearTimeout(timer);
  };
}

function message(x) {
  const draft = x.state === "draft";
  const held = x.state === "held" && x.actor !== "peer";
  const bad = ["unknown", "failed", "rejected"].includes(x.state);
  const label = held ? "Retida sem envio" : states[x.state] || "A conferir";
  return `<article class="chat-bubble ${draft ? "internal" : x.actor === "peer" ? "incoming" : "outgoing"}" data-entry="${Number(x.id)}">
        <div><strong>${s(draft ? "Sugestão interna · sem envio" : authors[x.actor])}</strong>
        <time>${s(date(x.happened_at, true))}</time></div>
        <p dir="auto">${s(x.body)}</p><small class="${bad ? "warn-text" : ""}">${s(label)}</small>
        </article>`;
}
function resolution(t, x) {
  const operation = uid();
  modalForm(
    "Conferir recibos",
    notice(
      "Compare este envio com o histórico no WhatsApp e com os recibos do provedor. A conferência ficará registrada.",
      "alert",
    ) +
      rows({
        Mensagem: "#" + x.entry,
        Quando: date(x.happened_at, true),
        "Referência no provedor": x.provider_reference || "A conferir",
        Estado: states[x.state] || "A conferir",
        Divergência:
          {
            "echo.peer": "O contato no aplicativo difere do destino.",
            "read.failed": "Há confirmação de leitura e registro de falha.",
            "delivered.failed": "Há confirmação de entrega e registro de falha.",
          }[x.evidence] || "Recibos incompatíveis",
      }) +
      `<p class="multiline">${s(x.excerpt)}</p>` +
      area(
        "resolution",
        "Resultado da conferência",
        "",
        'minlength="12" maxlength="300" required',
      ) +
      '<label class="inline"><input type="checkbox" required>Conferi os registros de entrega.</label>',
    "Registrar conferência",
    async ({ resolution }) => {
      await request("inbox/reconcile", {
        thread: t.id,
        revision: t.revision,
        id: x.id,
        operation,
        resolution,
      });
      update("Conferência registrada.");
    },
  );
}
function createContact(t) {
  const operation = uid();
  modalForm(
    "Criar ficha provisória",
    `<div><strong>${s(t.peer)}</strong></div>` +
      notice(
        "A ficha terá só o telefone. Confira a identidade antes de vinculá-la a um cadastro da Agenda. A conversa continuará com a equipe.",
        "usuarios",
      ) +
      '<label class="inline"><input type="checkbox" required>Conferi o número e o histórico da conversa.</label>',
    "Criar ficha",
    async () => {
      await request("inbox/contact", {
        operation,
        thread: t.id,
        revision: t.revision,
        reviewed: true,
      });
      update("Ficha provisória criada. O atendimento permanece com a equipe.");
    },
  );
}

function control(t, resume) {
  const operation = uid();
  const doChange = async () => {
    await request("inbox/control", {
      thread: t.id,
      revision: t.revision,
      resume,
      reviewed: resume,
      operation,
    });
    update(
      resume
        ? "Atendimento devolvido para as próximas mensagens."
        : "Sua equipe assumiu o atendimento.",
    );
  };
  if (!resume)
    return confirm(
      "Assumir atendimento?",
      "As respostas automáticas para este contato ficarão pausadas. Um envio já em andamento pode ser concluído.",
      "Assumir conversa",
      doChange,
    );
  modalForm(
    "Retomar a automação",
    notice(
      "Ao receber uma nova mensagem, a assistente seguirá as regras da empresa. Mensagens anteriores ficam sem reenvio.",
      "repeat",
    ) +
      '<label class="inline"><input type="checkbox" required>Revisei a conversa e as entregas anteriores.</label>',
    "Retomar",
    doChange,
  );
}
function reply(t) {
  const operation = uid();
  const last = t.messages.at(-1);
  const draft = last?.state === "draft" ? last.body : "";
  modalForm(
    "Responder pelo WhatsApp",
    `<div><strong>${s(t.name)}</strong><small>${s(t.peer)}</small></div>` +
      (draft ? notice("Revise a sugestão antes de enviar em nome da empresa.", "edit") : "") +
      area("body", "Sua mensagem", draft, 'required maxlength="3500" autocomplete="off"') +
      '<label class="inline"><input type="checkbox" required>Conferi o contato e o texto.</label>',
    "Enviar pelo WhatsApp",
    async ({ body }) => {
      await request("inbox/reply", { thread: t.id, revision: t.revision, body, operation });
      update("Mensagem na fila. Acompanhe o recibo de entrega.");
    },
  );
}

async function detail(ctx, live, id) {
  const path = "inbox/" + id;
  const t = await request(path);
  if (!live()) return;
  const human = t.mode === "human";
  const ready = human && !t.conflicts.length && !t.busy;
  const checkIdentity = human && t.identityReview;
  const guidance = t.canCreateContact
    ? "Esta conversa veio da agenda anterior sem uma ficha. Confira o número para criar um contato provisório."
    : !t.customer
      ? "Confira a identidade com a gerência antes de retomar a automação."
      : t.provisional && ctx.modules.includes("agenda")
        ? "Confira a identidade em Ver ficha. Se o cadastro já existir, use Vincular ficha."
        : "Abra a ficha e confira o telefone, a titularidade e possíveis cadastros duplicados antes de retomar.";
  const blocked = {
    window: "A janela de resposta está encerrada. Aguarde uma nova mensagem.",
    channel: "Este canal está pausado ou sem autorização para responder.",
    pending: "Confira as pendências do contato antes de responder.",
  };
  const changed = () => {
    const out = $("#pulse");
    if (out) {
      out.textContent = "A conversa mudou. Atualize para conferir.";
      out.hidden = false;
    }
  };
  main.innerHTML = `<div class="section-title">${back("conversas", "Conversas")}${cmd("refresh", "Atualizar", "repeat")}</div>
      <section class="panel thread-detail">
      <div class="contact-head">${face(t.name)}
        <div><h1>${t.name === t.peer ? "Conversa" : s(t.name)}</h1><small>${s(t.peer)}</small></div>
        ${t.customer ? link("clientes/" + t.customer, "Ver ficha", "clientes", "text-link") : ""}
      </div>
      <div class="section-title">${badge(t.mode)}<small>${s(t.mode === "stopped" ? reasons.stop : checkIdentity ? "Identidade a conferir" : reasons[t.reason] || (human ? "Revise o histórico antes de prosseguir." : ""))}</small></div>
      ${checkIdentity ? `<div data-identity>${notice(guidance, "alert")}</div>` : ""}
      ${t.conflicts
        .map(
          (x, i) => `<div class="incident">
        ${notice("Recibos incompatíveis na mensagem " + Number(x.entry) + ". O titular precisa conferir o envio.", "alert")}
        ${ctx.role === "owner" ? `<button data-conflict="${i}">Conferir</button>` : ""}
      </div>`,
        )
        .join("")}
      ${human && t.busy ? notice("Confira o estado do envio ou do processamento antes de continuar.", "time") : ""}
      ${ready && !t.canReply ? notice(blocked[t.replyBlock] || "Confira o canal.", "alert") : ""}
      <div class="transcript" role="region" aria-label="Histórico de mensagens" tabindex="0">
        <div class="actions" id="earlier"></div>
        <div id="entries">${t.messages.map(message).join("")}</div>
      </div>
      <p role="status" id="pulse" hidden></p>
      <div class="actions" id="thread-actions">
         ${t.mode === "auto" ? cmd("take", "Assumir atendimento", "hand") : ""}
         ${ready && t.canCreateContact ? cmd("contact", "Criar ficha provisória", "usuarios", "primary") : ""}
         ${ready && !checkIdentity ? cmd("resume", "Retomar automação", "repeat") : ""}
         ${ready && t.canReply ? cmd("reply", "Responder", "send", "primary") : ""}
      </div></section>
      <small>Horários do dispositivo. A leitura desta conversa fica registrada.</small>`;
  const transcript = $(".transcript");
  const older = $("#earlier");
  function earlier(before) {
    older.innerHTML = before ? cmd("history", "Carregar anteriores", "history", "text-link") : "";
    bind(
      {
        history: async () => {
          const page = await request(path + "/earlier/" + before);
          if (!live()) return;
          const top = transcript.scrollTop,
            height = transcript.scrollHeight;
          $("#entries").insertAdjacentHTML("afterbegin", page.messages.map(message).join(""));
          earlier(page.earlier);
          transcript.scrollTop = top + transcript.scrollHeight - height;
        },
      },
      older,
    );
  }
  bind({
    refresh,
    take: () => control(t, false),
    contact: () => createContact(t),
    resume: () => control(t, true),
    reply: () => reply(t),
  });
  // Bind the dynamically replaced pagination button separately.
  earlier(t.earlier);
  transcript.scrollTop = transcript.scrollHeight;
  action("[data-conflict]", (btn) => resolution(t, t.conflicts[Number(btn.dataset.conflict)]));
  return watch(
    live,
    async () => {
      const { stamp } = await request(path + "/pulse");
      if (!live() || stamp === t.stamp) return;
      if (
        dialog.open ||
        !document.hasFocus() ||
        transcript.scrollHeight - transcript.clientHeight - transcript.scrollTop > 60 ||
        $("#entries").children.length > 100
      )
        return changed();
      refresh();
    },
    () => {
      $("#pulse").textContent = failure();
      $("#pulse").hidden = false;
    },
  );
}
