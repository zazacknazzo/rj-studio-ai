# Handoff · Lívia comum · issue 22

- Origin https://github.com/zazacknazzo/rj-studio-ai.git
- Branch exclusiva codex/livia-piloto-s0-s1. Proprietário confirmou escritor
  único nesta sessão. Reconfirmar na troca de conta. Não sobrescrever WIP.
- Base remota conferida codex/livia-continuity-20261209 em
  f78977f0945ed8e4d037880afb45ead6f80efa6c. Inclui main, WAHA e YCloud.
  Revisão final diverge a partir de 6a1ba2b somente em documentação do lado
  dela. A continuidade adiciona recuperação e testes. Sem merge.
- Limite local e sintético. Sem Acer, produção, dados privados, mensagens,
  chamadas comerciais, deploy, ajuste de saldo, merge, force push ou S2.

## CP0 · 18/12

Mac arm64, origin, status limpo, worktrees e ausência da branch verificados.
Guia PR 21 fb17f4e e specs lidos. Contrato e critérios em docs/specs/LIVIA-S0-S1.md.
Conferidos git rev-list --left-right --count, merge-base e diff --stat.
Base remota verificada acima. Instalação e comparação de testes em andamento.
Próximo comando na raiz após instalação limpa
` .venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests --ignore=tests/test_waha_cloudflare_integration.py `.
