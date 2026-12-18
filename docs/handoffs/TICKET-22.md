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

## CP1 · S0

CP0 conferido no origin em 976f95091cb1fd0a987c562fa2111b67cf4855a1.
Instalação limpa com requirements/ci.lock e editable sem dependências.
Comparação em docs/operations/livia-s0-s1.md. Corrigida a regressão de
ordenação. Passaram 21 testes focados e o caso adicional de proveniência,
29 testes Worker e 20 da ponte local. Ruff, formatação, compileall, pip check,
pip-audit e npm audit passaram. A primeira comparação iniciou antes de pip
terminar e foi repetida após a instalação. Sem Git, o dry-run do avaliador
falhou nos arquivos exportados. Passou em checkout real. No Mac não há
prlimit. Validar em Linux isolado. AUD-01 permanece aberto e AR-02 limitado.
Próximo comando
`.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_ycloud_batching.py tests/test_independent_review_regressions.py tests/test_waha_intake_supersession.py`.

## CP2 · S1

CP1 conferido no origin em 5a356b2736265d609dbee21f919dd64e732f3348.
Implementadas seis telas estáticas em preview/livia. Dois testes de modelo
e três percursos Chrome passaram. Axe sem violações no recorte executado.
Navegação sobrepunha o botão de simulação. Corrigida e testada novamente.
Evidências sintéticas e limites em docs/operations/livia-s0-s1.md.
Aguardando conclusão dos testes integrais de S0 e avaliação do proprietário.
Próximo comando para abrir a prévia na raiz
`python3 -m http.server 4182 --bind 127.0.0.1 --directory preview/livia`.

## CP3 · verificação e entrega

CP2 remoto verificado em 62339305ea80ee9935c7a0fe2268da6776cdb082.
Escopo da issue 22 relido e inalterado. A suíte de 2.878 testes passou
no checkout Linux de CP1. Conferido diff vazio em src, tests e scripts
desde CP1. No Mac, 116 testes focados passaram em CP2. Sem falha nova.
Falhas das exportações sem Git e limitação nativa de prlimit registradas.
Docker com rede desativada, somente lo ativa e nenhuma rota. A asserção
exata de interfaces da CI rejeita túneis inativos do Docker Desktop.
Sem CI remoto nesta branch. Pareceres, comandos e evidências em
[relatório S0 e S1](../operations/livia-s0-s1.md). AUD-01 aberto,
AR-02 restrito, isolamento e canal real fora deste aceite.

Aguardar proprietário. Na retomada, conferir a SHA atual no origin e obter
exclusividade humana antes de escrever. Próximo comando na raiz

```sh
git fetch origin codex/livia-piloto-s0-s1 && git status -sb && git rev-list --left-right --count HEAD...FETCH_HEAD && git rev-parse HEAD FETCH_HEAD
```

Com divergência zero, reler este handoff e reproduzir o teste focado de
CP1. Não integrar, ativar canal ou avançar para S2 sem aprovação.
