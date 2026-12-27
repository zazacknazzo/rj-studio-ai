import { safe } from "./ui.js";
import { contactPhone } from "./agenda-review.js";
import { format, time } from "./agenda-grid.js";

export function recent(data, c) {
  const staff = (v) =>
    data.staff.find((s) => s.id === v.items[0].staff)?.name || "";
  const last = data.visits
    .filter((v) => v.customer === c.id && v.status !== "cancelled")
    .sort(
      (a, b) =>
        a.day.localeCompare(b.day) ||
        a.start - b.start ||
        (staff(a) > staff(b) ? 1 : staff(a) < staff(b) ? -1 : 0),
    )
    .at(-1);
  if (!last) return "Sem visitas registradas";
  return `${format(last.day, { day: "numeric", month: "short", year: "numeric" })} · ${time(last.start)} · ${staff(last)}`;
}

export function label(data, c) {
  const duplicate = data.customers.some(
    (other) =>
      other.id !== c.id &&
      other.name.trim().toLowerCase() === c.name.trim().toLowerCase(),
  );
  return duplicate ? `${contactPhone(c.phone)} · ${recent(data, c)}` : contactPhone(c.phone);
}

export function linkConversation(ctx, c, back) {
  const { data, root, show, save } = ctx;
  if (!(data.manager || data.reception) || c.conversation) return;
  const contact = `<section class="ag-summary"><strong>${safe(c.name)}</strong>
    <p>${safe(contactPhone(c.phone))}</p><small>${safe(recent(data, c))}</small></section>`;
  const linked = new Set(data.customers.map((x) => x.conversation));
  const chats = ctx
    .chats()
    .filter((chat) => !linked.has(chat.id) && chat.messages.length);
  const last = (chat) => chat.messages.at(-1);
  const recentFirst = (a, b) => last(b).at - last(a).at;
  const stamp = (message) => new Date(message.at).toLocaleString("pt-BR");
  const conflict = data.customers.some(
    (other) =>
      other.id !== c.id &&
      other.name.trim().toLowerCase() === c.name.trim().toLowerCase() &&
      other.phone.replace(/\D/g, "") === c.phone.replace(/\D/g, "") &&
      recent(data, c) === recent(data, other),
  );
  show(
    "Vincular conversa",
    `<div class="ag-flow">${contact}
    ${
      conflict
        ? "<p>Há fichas com o mesmo nome, telefone e referência de visita. Confira e diferencie os cadastros antes de vincular.</p>"
        : `<label>Conversa sem vínculo<input autofocus type="search" placeholder="Buscar por nome" autocomplete="off"></label><div id="ag-chats"></div>`
    }
    </div>`,
    '<button id="ag-back">Voltar à ficha</button>',
  );
  root.querySelector("#ag-back").onclick = back;
  if (conflict) return;
  const find = root.querySelector("input");
  const list = root.querySelector("#ag-chats");
  function render() {
    const matches = chats
      .filter((chat) =>
        chat.name.toLowerCase().includes(find.value.trim().toLowerCase()),
      )
      .sort(recentFirst);
    list.innerHTML =
      matches
        .map(
          (
            chat,
          ) => `<button type="button" class="ag-row"><span>${safe(chat.name)}
      <small>${stamp(last(chat))} · ${safe(last(chat).text.slice(0, 100))}</small></span></button>`,
        )
        .join("") || "<p>Nenhuma conversa sem vínculo encontrada.</p>";
    list
      .querySelectorAll("button")
      .forEach((button, i) => (button.onclick = () => review(matches[i])));
  }
  find.oninput = render;
  render();
  function review(chat) {
    show(
      "Conferir vínculo",
      `<div class="ag-flow">${contact}
      <section><h3>Conversa de ${safe(chat.name)}</h3>
      ${chat.messages
        .slice(-3)
        .map(
          (m) =>
            `<p class="ag-detail"><small>${safe(m.author)} · ${stamp(m)}</small>${safe(m.text)}</p>`,
        )
        .join("")}
      </section>
      <p>A Lívia poderá consultar e alterar os horários desta ficha a pedido de quem escreve. Confirme a identidade antes de continuar.</p>
      <label class="ag-check"><input type="checkbox">Verifiquei que a conversa pertence à titular da ficha.</label>
      </div>`,
      '<button id="ag-back">Voltar</button><button disabled class="primary">Vincular conversa</button>',
    );
    root.querySelector("#ag-back").onclick = () =>
      linkConversation(ctx, c, back);
    const button = root.querySelector(".primary");
    root.querySelector("input").onchange = (e) =>
      (button.disabled = !e.target.checked);
    button.onclick = async () => {
      if (
        await save({
          op: "link",
          id: c.id,
          version: c.version,
          conversation: chat.id,
          sourceId: chat.customer,
          sourceVersion: chat.customerVersion,
        })
      )
        back();
    };
  }
}
