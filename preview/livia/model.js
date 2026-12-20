// Minutes before the start of this local session. No transport or storage.
export function example(now = Date.now()) {
  function chat(id, name, messages, issue) {
    return {
      id,
      name,
      control: issue ? "waiting" : "auto",
      messages: messages.map(([minutes, author, text]) => ({
        at: now - minutes * 60000,
        author,
        text,
      })),
      issue: issue && {
        reason: issue[0],
        next: issue[1],
        since: now - issue[2] * 60000,
        resolved: false,
      },
    };
  }
  return [
    chat(
      "ana",
      "Ana Lima",
      [
        [26, "Ana", "Oi! Preciso mudar uma informação que passei ontem."],
        [25, "Lívia", "Claro. Qual informação você quer alterar?"],
        [24, "Ana", "Prefiro explicar para alguém da equipe. Pode me chamar?"],
      ],
      ["Pediu atendimento humano", "Confirme com Ana o que precisa mudar.", 24],
    ),
    chat(
      "bruno",
      "Bruno Reis",
      [
        [16, "Bruno", "Vocês atendem no sábado?"],
        [15, "Lívia", "O atendimento regular é de segunda a sexta."],
        [12, "Bruno", "E neste sábado, vai ter algum horário especial?"],
      ],
      ["Horário sem confirmação", "Verifique a exceção antes de responder.", 12],
    ),
    chat(
      "clara",
      "Clara Dias",
      [
        [8, "Clara", "Fiquei de receber uma resposta ontem."],
        [6, "Clara", "Conseguem verificar o que aconteceu?"],
      ],
      ["Retorno em atraso", "Confira o histórico e combine um retorno.", 6],
    ),
    chat("davi", "Davi Melo", [
      [4, "Davi", "Até que horas vocês atendem nos dias úteis?"],
      [3, "Lívia", "De segunda a sexta, das 9h às 18h."],
    ]),
    chat("elisa", "Elisa Luz", [
      [37, "Elisa", "Posso continuar por aqui?"],
      [36, "Lívia", "Pode sim. Em que posso ajudar?"],
    ]),
  ];
}

export const pending = (chat) => Boolean(chat.issue && !chat.issue.resolved);
export const queue = (chats) => chats.filter(pending).sort((a, b) => a.issue.since - b.issue.since);
export function nextAction(chat) {
  if (chat.control !== "human") return "take";
  return pending(chat) ? "resolve" : "release";
}

export function change(chat, action) {
  if (action !== nextAction(chat)) return chat;
  switch (action) {
    case "take":
      return { ...chat, control: "human" };
    case "resolve":
      return { ...chat, issue: { ...chat.issue, resolved: true } };
    case "release":
      return { ...chat, control: "auto" };
  }
}
