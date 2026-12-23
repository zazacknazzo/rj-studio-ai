# RJ Studio AI

## Orquestração e continuidade da Lívia

Para assumir a orquestração, planejar uma missão, auditar uma entrega ou
retomar por outra conta, comece por [docs/orquestracao](docs/orquestracao/README.md)
e pelo [estado atual](docs/orquestracao/estado.md). Confira a versão de
[`main`](https://github.com/zazacknazzo/rj-studio-ai/tree/main/docs/orquestracao)
e as pontas dos PRs, especialmente em branches anteriores à documentação.
Carregue as demais páginas conforme a tarefa.

Registre decisões materiais, substituições, ressalvas e próximos passos
conforme o [protocolo](docs/orquestracao/protocolo.md). Preserve a separação
entre direção do produto, código, homologação e operação real. A pasta liga
as especificações, ADRs e handoffs e não amplia autorizações operacionais.
No papel de orquestrador, deixe a implementação para o executor, salvo pedido
explícito do responsável pelo produto.

## Agent skills

- Local issue workflow: `docs/agents/issue-tracker.md`.
- Domain documentation rules: `docs/agents/domain.md`.

## Load context on demand

Read only the documents needed for the task:

- Product behavior or scope: `docs/PRODUCT.md` and the relevant part of `docs/ROADMAP.md`.
- Domain language: `docs/CONTEXT.md`.
- Code, data, or integrations: `docs/ARCHITECTURE.md` and only the relevant ADR from `docs/decisions/`.
- Version work: the matching file in `docs/specs/`.
- LLM behavior: the matching specification plus `docs/evals/README.md` and its version suite.

Do not preload the whole `docs/` tree.

## Invariants

- V0–V6 serve one business: RJ Studio. Multi-business SaaS begins at V7.
- Do not build tenant infrastructure before V7. Keep schemas and interfaces migratable to a future `tenant_id`.
- Keep RJ Studio facts, tone, offers, and commercial policies out of generic orchestration logic.
- Put external systems behind adapters/providers. Twilio must remain replaceable by Meta Cloud API.
- Add a seam only when variation or critical testing justifies it. Avoid generic repositories and speculative layers.
- Build complete vertical slices. Test observable behavior at critical seams.
- Record hard-to-reverse, non-obvious trade-offs as concise ADRs in `docs/decisions/`.
- Never commit secrets or real customer data.
- A version requires an approved spec before implementation.

## Git discipline

- GitHub is the remote source of truth.
- Never commit secrets, `.env`, real customer data, or local databases containing real data.
- Work should be committed in small, coherent changes.
- Non-trivial version work should occur on a feature branch.
- Keep `main` in a known-good state.
- Do not rewrite published history without explicit approval.

## Working loop

1. Read the relevant spec, code, glossary terms, and ADRs.
2. Confirm the highest useful test seam before changing behavior.
3. Implement one vertical slice and keep tests green.
4. Update durable docs only when product, architecture, vocabulary, or a stable decision changed.
5. Run all checks before completion.

## Commands

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -e '.[dev]'
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/uvicorn rj_studio_ai.main:app --reload --port 8000
```

Environment variables and Twilio Sandbox setup live in `README.md` and `.env.example`.

## Continuity between accounts

Before writing, obtain human-exclusive branch ownership; Markdown is not a distributed lock.
Read this file, fetch origin, verify repository/origin/status/branch and exact baseline,
compare local and remote commits, then read `docs/handoffs/TICKET-<NN>.md`.
Never discard another account's WIP or rewrite published history. Stop concurrent writing
and reconcile divergence without force push/rebase/reset. At each coherent checkpoint run
relevant checks, update completed/WIP/pending work, failures, risks and the exact next
command in the handoff, commit normally, push only the authorized branch and verify its
remote SHA. Obtain the current SHA from origin; never predict a commit's own hash.
Use `docs/handoffs/TEMPLATE.md`. A new account must reproduce a focused test and record
what it actually executed; prior reports are evidence to inspect, not its own test run.

## Exceção autorizada para Lívia (#26)
Somente a linha do piloto antecipa isolamento e configuração multiempresa.
Antes de decisões estruturais, seguir o [guia permanente de decisões](https://github.com/zazacknazzo/rj-studio-ai/blob/docs/livia-piloto-modular/docs/piloto/decisoes.md)
e registrar alternativas, custos, fontes, saída e riscos em português.
A [ordem #26](https://github.com/zazacknazzo/rj-studio-ai/issues/26) rege os
checkpoints. Ler docs/handoffs/TICKET-26.md. AUD-01 aberto, AR-02 restrito.
