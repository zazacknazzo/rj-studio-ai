# Continuidade da Lívia — correção autorizada em 09/12/2026

O proprietário autorizou preparar e validar uma correção isolada para as
interrupções, com a meta de atendimento contínuo. Implantação permanece uma
etapa separada, depois de apresentar resultados e preservar o estado privado.
Branch exclusiva deste chat: `codex/livia-continuity-20261209`.
Baseline de produção: `6a1ba2b052f9e19806f5a96596d718caae3fc86a`.

## Problemas observados

- Um timeout de modelo sem usage confirmado conserva `unresolved=true` e
  impede todas as próximas chamadas, mesmo depois de a tentativa ter terminado.
- O prazo de dez segundos inclui construção de contexto, reservas externas e
  conciliação financeira. Duas respostas terminaram em `generation_deadline`.
- Falhas transitórias geram Human Handoff durável sem recuperação automática.
- O Windows está configurado para suspensão após 30 minutos na tomada.
- Boot/restart começa pausado por decisão anterior; continuidade após reboot
  exige uma autorização explícita e revogável, nunca inferida de saldo positivo.

## Alteração proposta e limites

Somente na composição YCloud contínua, encerrar uma tentativa de modelo cuja
saída local já terminou com consumo incerto mediante evento adicional auditável,
vinculado à reserva original. Conservar integralmente dinheiro, counters,
deduplicação e a incerteza de usage. Nunca repetir aquela geração, liberar crédito
sem prova, aceitar resposta tardia ou rearmar envio. Reserva sem settlement
permanece bloqueante: não inferir término de processo somente pela passagem do tempo.

Separar conciliação financeira remota da janela de geração/finalização e descontar
o tempo das reservas do orçamento passado ao modelo. Usar prazo de processamento
YCloud de 25 segundos, inferior à lease de 30 segundos. Outras composições
conservam seus contratos. Falha transitória conhecida produz uma confirmação
breve de indisponibilidade, sem Human Handoff permanente; nova mensagem pode
prosseguir. Pedidos de atendimento humano, risco, Knowledge, pausas e opt-out
continuam prevalecendo. Não reprocessar mensagens historicamente suprimidas.

Preparar separadamente a retomada opt-in após restart e os ajustes de energia,
com suspensão de intenção em pausa manual/emergência e validação de conta,
política, orçamento, witness e executores antes de qualquer retomada. Não
alterar configuração de produção nem energia nesta etapa de preparação.

## Aceite

Reprodutor antes/depois com timeout seguido de nova mensagem; mesma mensagem
deduplicada; reserva integral conservada após refresh/restart; nenhuma liberação
de usage incerto; crash sem settlement continua bloqueado; travas de orçamento,
handoff, opt-out, pausa e entregas ambíguas preservadas. Testar orçamento de tempo
com relógio sintético, conciliação fora da finalização e falha do witness.
Executar suites offline pertinentes e checks locais, sem credenciais, inferência
paga nem mensagens reais. Entregar patch, evidências, limites e plano de aplicação.
