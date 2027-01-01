# Fundação Tribel · V7

Repositório zazacknazzo/rj-studio-ai. Escritor exclusivo deste chat na branch
`codex/tribel-fundacao`, atribuído pelo titular. Não confundir o registro com
um bloqueio entre contas. [Escopo, aceite e limites](../specs/V7.md).
Sem alteração da main, de outras branches ou da instalação ativa.
Base conferida em origin/codex/livia-login-ux e no serviço implantado
`e5a670a9acbeb0fd316431ea3edbb47e87885ab3`. Remoto da nova branch
ausente antes do primeiro envio. Verificar a ponta em cada retomada.

## CP0 · contrato e linha de base

Em cópia isolada sobre a base acima, 9 testes de produto e implantação
passaram em PostgreSQL 17.12 com pgvector 0.8.2. Worker local 37/37.
Verificação de dependências Python passou. Suítes ampliadas em execução.
Uma falha marcada na regressão offline aguarda diagnóstico. Recuperação
externa e monitoramento exigem evidência de campo. Manter fechada a etapa 2.

Próximos comandos em cópia limpa após conferir exclusividade e divergência,
com ambiente de testes descartável e variáveis preparadas conforme
[procedimento](../operations/infra87.md).

```sh
git fetch origin && git status -sb && git rev-parse HEAD '@{u}'
LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_pg_product.py tests/test_agenda_deploy87.py
npm test --prefix infra/waha-authority
```

## CP1 · concorrência e falhas operacionais

Sobre 357772b, teste em banco descartável com dez cadastros disputando uma
vaga. Uma reserva, nove conflitos e uma cliente. Dez repetições e a retomada
depois do reinício recuperaram o mesmo recibo, com uma alteração no histórico.
Sessão antiga recusada. Mesma chave com outros dados recusada.

A sonda de partida rejeitava o contexto atual com Google. Agora exige a
correspondência exata com o arquivo instalado. O monitor integrado nunca
solicita reinício e continua verificando os demais sinais se faltar a cópia.
O recibo do Restic deixa de ser escrito na árvore capturada e passa a exigir
correspondência da identificação e da etiqueta. A idade só é atualizada ao
fim. O teste de restauração Linux agora inclui a opção Google. Nada instalado.

- Ensaios de contrato, implantação e simulação offline 17/17. Ruff passou
  incluindo o ajuste de formatação no ensaio de sequência.
- Na cópia inicial sem histórico, 6189 passaram e 560 foram pulados.
  As duas falhas eram a revisão ausente para simulação e a falta de
  `prlimit` Linux para áudio. A primeira passou em checkout. A segunda
  permanece para o ambiente Linux, sem relaxar o limite de recursos.
- Navegadores e memória com modelo local 54 passaram. Os cinco testes
  pulados pelo seletor do navegador foram repetidos com ele ativo, 5/5.
  Em andamento as demais regressões e a prova do cofre em quarentena.

Próximos comandos após comparar HEAD com a ponta remota.

```sh
gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao
LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_agenda_stability_v7.py tests/test_agenda_monitor_v7.py
```
