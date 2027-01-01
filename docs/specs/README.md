# Version Specifications

- [V7 · Fundação Tribel](V7.md) · desenvolvimento autorizado em etapas, promoção condicionada à homologação.

- [V2 · Agenda, CRM e memória](V2.md) · approved · [Agenda #45](https://github.com/zazacknazzo/rj-studio-ai/issues/45) e [CRM, memória e Pendências #47](https://github.com/zazacknazzo/rj-studio-ai/issues/47) em homologação isolada.
- [Lívia · S2](LIVIA-S2.md) · integração local da issue 23.
- [Lívia · S0 e S1](LIVIA-S0-S1.md) · preparação local e prévia comum da issue 22.
- [V1 inbound audio](V1-inbound-audio.md): owner authorized on2026-12-07;
  bounded transcription, shared BRL50 budget, physical acceptance pending.

- [V1 final pre-production review](V1-final-review.md): complete within the owner's
  2026-12-06 scope; evidence and residual gates documented; no unrestricted activation or main merge.

- [Console e operação WAHA](WAHA-OPERATIONS.md): approved pela missão de
  02/12/2026; exceção comercial temporária e supervisionada no ADR 0024.
- [Preparação Acer Windows/WSL](ACER-WINDOWS10-PREPARATION.md): approved;
  execução física continua do TXT comprovado, sem reinstalação global.
- [Operação Acer e orçamento](ACER-OPERATIONS-BUDGET.md): approved pelo pedido
  explícito de continuidade; implantação e prova de reinício ainda pendentes.

Estado atual da série Telnyx em22/11/2026: Tickets01–12 aprovados somente OFFLINE;
Ticket13 autorizado somente para preparação/testes offline conforme issue11.
Restrições a tickets posteriores nos itens antigos abaixo são HISTÓRICAS, não o
estado atual. Piloto/produção/merge continuam NO-GO; inteligênciaV1 não é alterada.

Each version has one durable specification. Do not implement a version until its spec is approved.

| Version | Status | Specification |
| --- | --- | --- |
| V0 | Complete | [WhatsApp infrastructure](V0.md) |
| V0.1 | Complete | [Pre-V1 foundation hardening](V0.1.md) |
| V1 | Draft | [AI attendant](V1.md) |

A spec owns detailed scope, user stories, acceptance criteria, test seams, and explicit exclusions. Product purpose stays in `../PRODUCT.md`; sequencing stays in `../ROADMAP.md`; stable trade-offs stay in `../decisions/`.

Use exactly one lifecycle value in each spec: `Status: draft`, `Status: approved`, or `Status: complete`. Only explicit user confirmation changes `draft` to `approved`; creating or editing a spec is not implementation approval. Keep the status in this index synchronized.

- [V1 Conversational Polish](V1-conversational-polish.md) — approved product amendment.
- [V1 Agentic Surface — Phase 1](V1-agentic-surface-phase-1.md) — approved incremental experiment; ADR 0009 remains proposed.

- [V1 Agentic Surface Phase 1.1 — Commercial Steering](V1-agentic-surface-phase-1.1.md): approved incremental correction; human product review remains pending.
- [V1 Agentic Surface Phase 1.2 — Commercial Initiative + Generation Headroom](V1-agentic-surface-phase-1.2.md): approved incremental round; human approval and live gates remain separate.

- [Runtime reasoning-effort A/B](V1-runtime-reasoning-ab.md): approved eval-only paired experiment; US$0.30 incremental cap.

- [Coexistence Ticket 01 — neutral contracts](V1-telnyx-coexistence-ticket-01.md):
  approved contracts/classification only; subsequent tickets require separate authorization.

- [Coexistence Ticket 02 — operational journal](V1-telnyx-coexistence-ticket-02.md):
  approved persistence/deduplication only; subsequent tickets require separate authorization.

- [Coexistence Ticket 03 — generation pause](V1-telnyx-coexistence-ticket-03.md):
  approved pause and generation fencing only; Ticket 04 and live integration not authorized.

- [Coexistence Ticket 04 — outbound fencing](V1-telnyx-coexistence-ticket-04.md):
  approved cancellation/authorization only; Tickets 05–13 and live integration not authorized.

- [Ticket 05](V1-telnyx-coexistence-ticket-05.md): explicitly authorized authenticated operations.

- [Ticket 06](V1-telnyx-coexistence-ticket-06.md): approved dormant Telnyx webhook authentication/configuration only; Ticket 07 awaits direct GitHub audit and authorization.

- [Telnyx Coexistence Ticket 07](V1-telnyx-coexistence-ticket-07.md): authorized offline Message parsing and durable ACK.

- [Telnyx Coexistence Ticket 08](V1-telnyx-coexistence-ticket-08.md): authorized offline delivery status and scoped early correlation.

- [Telnyx Coexistence Ticket 09](V1-telnyx-coexistence-ticket-09.md): authorized offline account lifecycle and durable channel gate.

- [Telnyx Coexistence Ticket 10](V1-telnyx-coexistence-ticket-10.md): authorized offline WhatsApp eligibility and durable submission identity; no sender or activation.

- [Telnyx Coexistence Ticket11 — offline sender](V1-telnyx-coexistence-ticket-11.md)

- [Telnyx Ticket12 — offline ASGI composition](V1-telnyx-coexistence-ticket-12.md): authorized offline only; operational NO-GO.

- [Telnyx Ticket13 — readiness offline](V1-telnyx-coexistence-ticket-13.md): spec/ADR/recoverylab, gates/CI/runbooks; sem release operacional.

- [Sprint G0 — Lívia staging](V1-telnyx-g0-smoke-staging.md): approved;
  smoke sintético e preparação documental, sem conexão real.

- [Missão Telnyx live](TELNYX-LIVE.md): fase 1 autorizada em 27/11;
  diagnóstico somente leitura, conta aguardando avaliação externa.

- [Transporte Telnyx explícito](V1-telnyx-live-transport.md): continuação autorizada
  em 29/11; HTTP real disponível por construção explícita, sem ativação/runtime.
- [Lívia S3 · isolamento local](LIVIA-S3.md)

- [V6 Conversa da Lívia](LIVIA-CONVERSA.md)
