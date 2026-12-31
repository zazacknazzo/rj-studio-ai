import { dialog, modal } from "./ui.js";

let prompt;
const installed = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone;
window.addEventListener("beforeinstallprompt", event => {
  event.preventDefault();
  prompt = event;
  if (dialog.open && dialog.querySelector("[data-install-guide]")) install();
});
window.addEventListener("appinstalled", () => {
  prompt = null;
  if (dialog.open && dialog.querySelector("[data-install-guide]"))
    modal("Agenda instalada", "<p>Procure o ícone da Lívia nos seus aplicativos.</p>");
});

export function install() {
  if (installed()) return modal("Agenda da Lívia", "<p>Você já está usando o aplicativo.</p>");
  const apple = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const android = /Android/.test(navigator.userAgent);
  const steps = [
    ["iPhone e iPad", "Abra esta página no Safari. Toque em Compartilhar, escolha Adicionar à Tela de Início e confirme em Adicionar."],
    ["Android", "Abra esta página no Chrome. No menu de três pontos, escolha Adicionar à tela inicial e depois Instalar ou Criar atalho."],
    ["Computador", "No Chrome ou no Edge, procure o ícone de instalação na barra de endereço ou a opção de instalar no menu do navegador. No Safari recente do Mac, use Arquivo e Adicionar ao Dock."],
  ];
  const current = apple ? 0 : android ? 1 : 2;
  modal("Instalar a Agenda", '<div data-install-guide><img src="/livia.svg" alt="" width="58" height="58"><p>Acesse a Lívia pelo ícone no seu dispositivo. Você vai precisar de internet e de uma conta da equipe.</p>' +
    (prompt ? '<button class="primary" data-install-now>Instalar neste dispositivo</button>' : "") +
    [current, ...[0,1,2].filter(i => i !== current)].map(i =>
      '<details ' + (i === current ? "open" : "") + '><summary>' + steps[i][0] +
      '</summary><p>' + steps[i][1] + '</p></details>').join("") + '</div>');
  const button = dialog.querySelector("[data-install-now]");
  if (button) button.onclick = async () => {
    const request = prompt;
    prompt = null;
    button.remove();
    try { await request.prompt(); } catch { /* Manual instructions remain visible. */ }
  };
}
