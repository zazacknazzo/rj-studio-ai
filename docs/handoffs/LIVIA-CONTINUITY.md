# Handoff — continuidade da Lívia no Acer, 09/12/2026

Branch exclusiva deste chat: `codex/livia-continuity-20261209`.
Origem: `https://github.com/zazacknazzo/rj-studio-ai.git`.
Baseline real de produção: `6a1ba2b052f9e19806f5a96596d718caae3fc86a`.
As evoluções remotas até`cdcfb30` inspecionadas são somente documentação de
instalação/aceite do áudio; nenhum código posterior foi importado implicitamente.

O proprietário autorizou a correção isolada, preservando histórico/orçamento,
com validação antes de qualquer aplicação, e pediu resolver as interrupções
para operação contínua. Não ampliar público ou teto, editar Knowledge/persona,
enviar testes pagos/sintéticos em produção, rearmar Messages ou remover pausas
humanas de outras Conversations. Foi solicitada confirmação separada para
retomar somente o contato de teste; sem resposta, preservar sua pausa.

## Diagnóstico confirmado

- Windows: suspensão registrada na noite08/12 e retorno09/12 às11h14; plano
  ativo com suspensão AC1800s e tampa configurada para suspender.
- Serviços ativos, `NRestarts=0`. Backend egress bloqueado por última chamada
  `provider_timeout` às11h16 de09/12, com settlement incerto persistido.
- Duas falhas anteriores `generation_deadline` e Human Handoff técnico durável.
- Intervenções humanas autenticadas também pausaram Conversations individuais.
- YCloud/conta/coexistência validadas; Cloudflare com4 conexões e ingresso
  público alcançando a validação de assinatura. Não confundir403 sem assinatura
  com teste de atendimento pago ou prova de entrega real.

## Implementação isolada

Spec: `docs/specs/LIVIA-CONTINUITY.md`; ADR0032; runbook em
`docs/operations/livia-continuity.md`. Encerramento auditável de tentativa
terminada sem usage, sem crédito; isolamento da falha transitória; janela25s
com tempo de reservas descontado e conciliação fora da finalização; opt-in de
recuperação local após boot; supervisor de worker morto; comparação dos bytes
completos já autenticados para evitar revalidar HMAC em toda consulta ociosa.
Scripts Windows preparados com diagnóstico como default; produção/energia
conservadas durante a preparação.

## Evidências executadas

- Reprodutor no código ORIGINAL falhou: após timeout o processamento não
  conclui e a geração seguinte fica bloqueada. XML privado preservado.
- Primeiro recorte corrigido:24 testes passaram.
- Recorte amplo:358 passaram,1 falhou no decoder real sob o processo completo.
- Recorte final inicial:47 passaram,2 falharam: a fixture nova tentou alterar
  estado terminal imutável (corrigida para apenas observar); decoder novamente
  falhou no processo composto. Não afrouxar o decoder para fazer o teste passar.
- Probe sintético direto do decoder de produção passou (1000ms), e probe com
  mesmos bytes em pytest passou. Teste ORIGINAL do decoder isolado passou
  (9,65s). Falha do processo composto é registrada, sem atribuir causa não provada.
- Recuperação de timeout legado após boot e probe diagnóstico:2 passaram.
- Ruff global e sintaxe dos dois helpers PowerShell passaram. Nenhuma inferência
  paga, submissão WhatsApp sintética, mudança de publicação ou crédito incerto.

Conferir o recorte final e os checks da SHA efetivamente entregue; não usar
estes números como prova de execução de código modificado depois deles.
Recorte final do candidato:66/66 passaram em47,41s, incluindo decoder real,
recuperação legada sem crédito, opt-in/CAS/pausa após boot, budget de tempo,
geração compartilhada e conciliação. Ruff global, format515 arquivos e
compileall de src/tests/scripts passaram. Não houve nova alteração de código
depois desse recorte; fonte formatada sincronizada de volta para o checkout Git.
Os diretórios de testes contêm somente dados sintéticos. Evidências privadas
e backups reais ficam fora de Git. Nenhuma implantação foi feita até este
checkpoint documental; registrar aplicação e verificação no seguimento.
