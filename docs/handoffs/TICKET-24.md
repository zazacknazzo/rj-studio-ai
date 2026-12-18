# Retomada #24 · Lívia S3

Origin https://github.com/zazacknazzo/rj-studio-ai.git
Base codex/livia-piloto-s2-integracao em 2651a2e0d6fd56b27fa8aa7a140cfb512ce93b1d.
Escritor exclusivo confirmado nesta sessão para codex/livia-piloto-s3-isolamento.
Somente simulação sintética no Mac. Sem Acer, S2.5, clientes, tráfego comercial,
deploy, merge, force push ou S4. Nunca transferir .local. AUD-01 aberto, AR-02
restrito. Na troca de conta confirmar exclusividade humana e ler AGENTS,
#24, [spec](../specs/LIVIA-S3.md), guia PR 21 e último checkpoint abaixo.

```sh
git fetch origin && git remote -v && git status -sb && git worktree list
git rev-parse HEAD origin/codex/livia-piloto-s3-isolamento
git rev-list --left-right --count HEAD...origin/codex/livia-piloto-s3-isolamento
```

Parar se houver divergência ou WIP concorrente. Consultar SHA atual no origin.
Em clone limpo preparar .venv conforme [S2](../operations/livia-s2.md).
Reproduzir e registrar antes de editar em nova sessão.

```sh
p=.venv/bin/python
"$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_livia_local.py
```

## CP0

18/12/2026. Origin, status limpo, worktree, base 0/0 e ausência de branch
confirmados antes da criação. Nova referência conferida na base. Mac arm64
Python 3.14.7, ci.lock e editable, pip check OK, 12 testes em 17,32 s.
Guia fb17f4e, mapa na spec e ADR 0033. Git HTTPS local sem login de escrita,
publicação pelo conector GitHub com pré-condição de SHA e verificação da árvore.
Implementação pendente. Próximo comando após conferência e reprodução acima
`cat src/rj_studio_ai/livia_local/__init__.py preview/livia/integrated.js` para CP1.
