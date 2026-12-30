// These are personal check marks, never permission grants or progress from another login.
import { dialog, icon, modal, route, safe } from "./ui.js";

let guide;
const steps = {
  catalog: ["Revisar os serviços", "Confira preço, duração e oferta. Salve o rascunho e revise a publicação antes de colocar as mudanças em uso.", "servicos", "Serviços"],
  staff: ["Configurar a equipe", "Em Equipe, cadastre cada profissional com seus horários, intervalos e serviços. O cadastro cria uma coluna na Agenda.", "agenda", "Agenda"],
  access: ["Liberar o acesso de cada pessoa", "Em Equipe, abra Acessos individuais. Confira quem pode consultar ou alterar cada agenda.", "agenda", "Agenda"],
  shift: ["Conferir o dia", "Selecione a data e a profissional. Abra uma visita para conferir os horários de cada serviço.", "agenda", "Agenda"],
  customer: ["Localizar a cliente", "Busque pelo nome ou telefone e confira a ficha antes de começar um agendamento.", "clientes", "Clientes"],
  tasks: ["Revisar os retornos", "Comece pelas pendências em atraso. Confira o prazo e quem ficou responsável.", "pendencias", "Pendências"],
  chat: ["Acompanhar uma conversa", "Veja quem está atendendo. Ao assumir, revise a resposta antes de enviar. Ao devolver, confira qual mensagem a Lívia vai atender.", "conversas", "Conversas"],
  voice: ["Ajustar a conversa", "Compare os tons e revise os exemplos antes de publicar.", "personalidade", "Personalidade"],
  knowledge: ["Conferir as informações", "Confira horários de funcionamento e regras de atendimento.", "conhecimento", "Conhecimento"],
  invite: ["Convidar a equipe", "Use o e-mail individual de cada pessoa. Para quem vai gerenciar a agenda, escolha Operação."],
  linked: ["Convidar a gerência", "Confira o e-mail indicado em Usuários. Prepare o convite e revise o endereço. Essa conta recebe a gerência ao concluir o primeiro acesso com a permissão de Operação."],
  enroll: ["Conferir os primeiros acessos", "Depois que a pessoa criar a senha e configurar o autenticador, atualize a lista de contas."],
  appoint: ["Definir a gerência", "Na conta ativa, use Definir como gerente da agenda. A gerência libera as colunas para a equipe."],
  account: ["Conferir a conta", "Se faltar uma agenda ou uma permissão, fale com a gerência. Saia da conta ao terminar o turno."],
};

export function setGuideContext(context) {
  const { admin, online, restricted, manager, reception, team, connectedCare, agenda, queue, writable } = context;
  let next;
  if (admin) {
    if (context.linked) next = ["linked", "Acesso da equipe", ["linked", "invite", "enroll"]];
    else if (online) next = ["admin", "Acesso da equipe", ["invite", "enroll", "appoint"]];
  } else if (agenda) {
    if (restricted) next = ["staff", "Minha agenda", ["shift", "account"]];
    else if (team && connectedCare && manager)
      next = ["managerLinked", "Configurar a agenda", ["staff", "access", "shift", "chat"]];
    else if (manager && !reception)
      next = ["manager", "Configurar a agenda", ["catalog", "staff", "access", "shift"]];
    else if ((reception || connectedCare) && queue)
      next = ["desk", "Começar o turno", ["shift", "customer", ...(connectedCare ? ["chat"] : []), "tasks"]];
    else if (writable && !reception)
      next = ["studio", "Preparar o atendimento", ["catalog", "knowledge", "voice", "shift"]];
    else next = ["viewer", "Consultar a agenda", ["shift", "account"]];
  }
  if (guide?.[0] !== next?.[0] && dialog.querySelector(".start-guide")) dialog.close();
  guide = next;
}

export function guideButton() {
  return guide
    ? `<button type="button" data-start-guide class="start-link">${icon("conhecimento")}Guia de primeiros passos ${icon("right")}</button>`
    : "";
}

function example(admin) {
  return `<details class="start-example"><summary>Ver exemplo fictício</summary>
    ${admin
      ? "<b>Convite para uma gerente</b><p>Joana recebe o código por e-mail e ativa a conta. Após a atualização da lista, a administração vê a conta ativa e pode definir Joana como gerente.</p>"
      : `<b>Visita de Joana</b><p>Dois serviços na mesma visita.</p>
        <div><time>14h</time> Corte · 45 min</div>
        <div><time>14h45</time> Manicure · 30 min</div>
        <div><time>15h15</time> Fim previsto</div>`}
    <small>Exemplo para consulta. Nada é salvo ou enviado.</small>
  </details>`;
}

function open() {
  const [profile, title, list] = guide;
  modal(
    title,
    `<section class="start-guide">
      <p>Marque o que você já conferiu. Retome o guia em Minha conta durante esta sessão.</p>
      <div class="start-progress">
        <progress max="${list.length}" value="0" aria-label="Progresso dos primeiros passos"></progress>
        <span role="status"></span>
      </div>
      ${list.map((id) => {
        const [task, detail, page, name] = steps[id];
        return `<div class="start-step">
          <label><input type="checkbox" value="${id}"><span>${safe(task)}</span></label>
          <p>${safe(detail)}</p>
          ${page && route() !== page
            ? `<a href="#${page}">Abrir ${safe(name)}${icon("right")}</a>` : ""}
        </div>`;
      }).join("")}
      ${profile === "linked" ? "" : example(profile === "admin")}
      <button type="button" data-action="close" class="primary">Continuar depois</button>
    </section>`,
  );
  const root = dialog.querySelector(".start-guide");
  const controls = [...root.querySelectorAll("input")];
  const progress = root.querySelector("progress");
  function update() {
    const count = controls.filter((box) => box.checked).length;
    progress.value = count;
    root.querySelector('[role="status"]').textContent = `${count} de ${list.length}`;
    root.querySelector("button").textContent = count === list.length ? "Concluir guia" : "Continuar depois";
  }
  for (const box of controls) {
    const key = "livia.guide." + profile + "." + box.value;
    box.checked = sessionStorage.getItem(key) === "1";
    box.onchange = () => {
      if (box.checked) sessionStorage.setItem(key, "1");
      else sessionStorage.removeItem(key);
      update();
    };
  }
  update();
  // Opening the guide from the account dialog replaces the prior focus target.
  const heading = dialog.querySelector("#dialog-title");
  heading.tabIndex = -1;
  heading.focus({ preventScroll: true });
  dialog.scrollTop = 0;
}

document.addEventListener("click", (event) => {
  if (guide && event.target.closest("[data-start-guide]")) open();
});
