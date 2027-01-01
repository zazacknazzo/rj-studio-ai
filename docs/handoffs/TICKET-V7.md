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
