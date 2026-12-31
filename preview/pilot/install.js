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
    ["iPhone e iPad", "Abra esta página no Safari. Toque em <strong>Compartilhar</strong>, escolha <strong>Adicionar à Tela de Início</strong> e confirme em <strong>Adicionar</strong>."],
    ["Android", "Abra esta página no Chrome. No menu de três pontos, escolha <strong>Adicionar à tela inicial</strong> e depois <strong>Instalar</strong> ou <strong>Criar atalho</strong>."],
    ["Computador", "No Chrome ou no Edge, procure o ícone de instalação na barra de endereço ou a opção de instalar no menu do navegador. No Safari do Mac, use <strong>Arquivo</strong> e <strong>Adicionar ao Dock</strong>."],
  ];
  const current = apple ? 0 : android ? 1 : 2;
  modal("Instalar a Lívia", '<div data-install-guide><p>Abra a agenda direto pelo ícone da Lívia. Você ainda precisará de internet e da sua conta.</p>' +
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
