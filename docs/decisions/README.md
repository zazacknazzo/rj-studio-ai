# Architecture Decision Records

Read an ADR only when a task touches its decision.

| ADR | Decision |
| --- | --- |
| [0001](0001-provider-independent-whatsapp-core.md) | Keep WhatsApp behavior provider-independent; amended by ADR 0006 |
| [0002](0002-single-business-before-saas.md) | Prove RJ Studio through V6 before building SaaS infrastructure |
| [0003](0003-durable-webhook-idempotency.md) | Preserve inbound/reply idempotency; amended by ADR 0006 |
| [0004](0004-message-retention.md) | Retain raw Messages for 90 days and purge only through explicit maintenance |
| [0005](0005-durable-llm-generation-claims.md) | Coordinate slow LLM generation; amended by ADR 0006 |
| [0006](0006-separate-messaging-ingress-processing-delivery.md) | Separate durable ingress, AI processing, and outbound delivery |
| [0007](0007-trusted-reply-rendering.md) | Render factual replies from approved statements and controlled conversational phrases |
| [0008](0008-durable-human-handoff.md) | Persist Conversation handoff atomically and fence delivery submission/manual release |
| [0009](0009-agentic-conversation-boundary.md) | **Proposed:** return conversational initiative to the model while retaining trusted fact/action/state authority; does not amend accepted ADRs |
| [0010](0010-operational-observation-journal.md) | Journal scoped operational observations independently of Messages and future effects |
| [0011](0011-operational-generation-pause.md) | Persist operational pause and fence generation independently of Human Handoff and outbound |
| [0012](0012-operational-outbound-pause.md) | Cancel proven-unsubmitted deliveries and fence authorization under operational pause |

Add an ADR only for a hard-to-reverse choice that would be surprising without its trade-off. Keep it concise and update this index.

- [0013](0013-authenticated-automation-operations.md): authenticated operations and future-only resume.
- [0016](0016-scoped-delivery-status-evidence.md): scoped delivery receipts and explicit success/failure conflicts for Telnyx.

- [0017: Durable channel lifecycle](0017-durable-channel-lifecycle.md) — explicit WABA binding, blocked defaults and replay-safe lifecycle effects.

- [0018: Eligibility and submission identity](0018-whatsapp-eligibility-and-submission-identity.md) — strict source-time window, separate consent and conservative retry evidence.

- [0019 — Deterministic offline Telnyx sender](0019-deterministic-offline-telnyx-sender.md)

- [0020 — offline Telnyx ASGI composition](0020-offline-telnyx-asgi-composition.md)

- [0014 — Telnyx authentication](0014-telnyx-webhook-authentication.md).
- [0015 — Durable Telnyx ingress](0015-durable-telnyx-message-ingress.md).
- [0021 — Recovery offline e gates](0021-offline-recovery-authority-and-release-gates.md): authority/witness separados; simulation_ready jamais concede egress.
- [0022 — WAHA privado](0022-private-waha-inference-quarantine.md): isolamento da inferência privada.
- [0023 — Autoridade WAHA](0023-cloudflare-waha-authority-and-independent-witness.md): testemunha independente e evidência causal de envio.
- [0024 — Exceção WAHA supervisionada](0024-temporary-supervised-waha.md): aceite específico do proprietário, limites acumulados e risco de restauração conjunta ainda aberto.
- [0025 — Reserva mensal em reais](0025-local-monthly-brl-reservation.md): teto adicional deR$50, conversão conservadora, data autenticada e consumo preservado.
- [0026 — Autorização YCloud obrigatória](0026-ycloud-mandatory-submission-authority.md): AR-02 fechado no transporte estrito; AUD-01 tecnicamente aberto com aceite do proprietário.
- [0027 — Política YCloud contínua](0027-ycloud-continuous-monthly-policy.md): reserva mensal de R$50 local/externa, carry verificado entre provedores e migração sem apagar o escopo histórico.
- [0028 — Turnos e estado operacional compartilhados](0028-shared-turns-and-observed-operational-state.md): agrupamento neutro, contexto da equipe, evidência de avaliação e limites da redação livre.
- [0031 — Áudio recebido](0031-inbound-audio-shared-budget.md): transcrição antes da resposta, autorização adicional e o mesmo teto mensal de R$50.
- [0028 — Usage confirmado e wire nativo compacto](0028-ycloud-confirmed-usage-and-native-wire.md): crédito idempotente da sobra e eficiência sem cortar contexto aprovado.

- [0030 — Relógio do envelope YCloud](0030-ycloud-bounded-envelope-clock-skew.md): tolerância limitada somente no envelope; fonte original, retomada e janela preservadas.
- [0033 · Isolamento local S3](0033-livia-local-isolation.md)
- [0034 · Recuperação e consumo S3](0034-livia-local-recovery.md)
- [0043 · Agenda própria no piloto da Lívia](0043-agenda.md)
- [0044 · Memória no atendimento da Lívia](0044-memoria.md)
- [0050 · Agenda autônoma e sessão pessoal](0050-agenda-e-sessao.md)
- [0051 · Prova de compromissos na conversa](0051-auditoria-de-compromissos.md)
- [0052 · Uma identificação por leitura e uma visita por autorização](0052-reserva-e-identificacao.md)
- [0054 · Uma visita da conversa ao balcão](0054-agenda-compartilhada.md)
- [0056 · Sessão do titular na Agenda vinculada](0056-sessao-supervisionada-na-agenda.md)
- [0057 · Proposta de isolamento entre instalações do piloto](0057-planejar-instalacoes.md)
- [0058 · Google ou código por e-mail para a Agenda online](0058-acesso-online.md)
- [0059 · Controle compartilhado e operação isolada na V7](0059-fundacao-v7.md)
- [0060 · Assinaturas e acessos](0060-assinaturas-e-acessos.md)
- [0061 · Autoridade independente](0061-autoridade-v7.md)
- [0062 · Ensaio e confirmação](0062-ensaio-e-confirmacao.md)
- [0063 · Distribuição do atendimento e medição](0063-distribuicao-e-medicao.md)
- [0064 · Aplicativo instalável e operação conectada](0064-aplicativo-instalavel.md)
- [0065 · Custódia por empresa](0065-custodia-por-empresa.md)
- [0066 · Capacidade de atendimento](0066-capacidade-de-atendimento.md)
- [0067 · Migração da Agenda](0067-migracao-da-agenda.md)
- [0068 · Atualização com o atendimento em pausa](0068-manutencao-da-plataforma.md)
- [0069 · Retorno antes da primeira escrita](0069-retorno-a-frio.md)
- [0070 · Supervisão e avisos de operação](0070-supervisao-da-plataforma.md)
- [0071 · Pacote Linux da plataforma](0071-pacote-linux-v7.md)
- [0072 · Conferência da origem](0072-conferencia-da-origem.md)
- [0073 · Contexto do atendimento](0073-contexto-do-atendimento.md)

- [0074 · Primeiro acesso antes de existir empresa](0074-primeiro-acesso.md)
