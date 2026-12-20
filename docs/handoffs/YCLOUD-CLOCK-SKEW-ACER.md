# Handoff — mensagem nova descartada após retomada no Acer

- Repositório: `zazacknazzo/rj-studio-ai`; origin HTTPS GitHub.
- Branch e escritor exclusivo: `codex/ycloud-live-20261205`, chat Acer autorizado.
- Baseline local/remota limpa: `973c863bfc82f145de7762fdf7d9fc01838e4321`.
- Escopo autorizado: investigar/corrigir os testes reais sem resposta após o
  pedido de retomada; preservar dados, orçamento, controles humanos e público.
- Não escrever nas branches Mac/revisão/main; não reenviar mensagens suprimidas,
  fazer inferência sintética paga ou remover o takeover humano do produto.

## Evidência e correção

A retomada global estava ativa e saudável. Um handoff antigo por
`generation_unavailable` foi liberado especificamente no contato de teste.
A primeira mensagem nova posterior ainda foi suprimida sem tentativa/modelo:
`sendTime` era anterior ao recebimento local, mas `createTime` autenticado do
envelope YCloud estava227ms à frente. A cadeia estrita de horários descartava
esse caso na admissão após resume e na elegibilidade de envio. O relógio WSL
estava sincronizado/NTP ativo; não se alterou o relógio para contornar o dado.

Depois houve atividade humana autenticada pelo WhatsApp Business, confirmada
pelo proprietário no chat; pausou corretamente a conversa novamente. Isso é
independente da falha de horário. A retomada individual final deve usar o
controle CAS existente, somente no contato do teste, para próximas mensagens.
Não reprocessar as mensagens já suprimidas nem liberar outros handoffs/opt-outs.

O Store YCloud permite no máximo1s de avanço apenas do horário do envelope.
O horário ORIGINAL da mensagem deve continuar <= recebimento local, posterior
ao cutoff de retomada e <= horário do envelope. Envelope além de1s, fonte
futura/ausente/antiga ou incoerente continuam inelegíveis. Recibos e horários
persistidos permanecem literais. Somente a evidência derivada de janela usa
`min(event_at, received_at)` após validação. Não estende a janela de24h, que usa
o horário original. Outros provedores conservam tolerância0 e o contrato estrito.

## Verificações executadas

- Reprodutor limpo com o código ORIGINAL, `pytest -c`/pythonpath explícitos:
  a mensagem válida com227ms foi suprimida, falhando na admissão esperada.
- Snapshot corrigido:12 testes passaram em71,83s, cobrindo retomadas global e
  individual,227ms/1s, deduplicação, geração e envio HTTP mock; rejeições de
  envelope1001ms, fonte futura, pré-cutoff e ausente.
- Recorte ampliado de controles, handoff, batching, transporte, reservas,
  conciliação e janela WhatsApp em andamento neste checkpoint; conferir resultado
  e CI integral da SHA exata na entrega.
- Ruff passou na cópia corrigida; nenhum teste acessou modelo/provedor real.

## Manutenção e preservação

Pausa explícita pelo endpoint existente, witness inativo, backend/console
parados e backup privado integral anterior ao código.79 arquivos conferidos por
SHA256; integridade/FK dos dois SQLite limpas. Snapshot lógico de todas as tabelas,
configuração e prefixo do journal guardado na evidência privada `clock-fix-20261206`.
Tunnel, namespace, bindings, segredos, Windows/WSL e serviços não reinstalados.

Publicação v11/40 fatos e modelo gpt-6.1-sol/low/1024 preservados. Reservas ainda
10 locais/9 remotas;6 submissões, compromisso local32184348microBRL e remoto
31108068microBRL. Nenhum reset, crédito legado ou expansão de público/orçamento.

## Comandos e continuidade

Os recortes passaram pelo runner `scripts/check_telnyx_offline.py`, Python da
`.venv`, sem credenciais e com bloqueio de sockets IP. Diretórios novos em
`work/ycloud-clock-*`; a produção não recebeu eventos sintéticos.

Publicar apenas esta branch, verificar CI da SHA exata, iniciar os serviços
existentes pausados e conferir preservação. Retomar global e individualmente
o contato de teste pelo endpoint CAS existente, conforme o pedido vigente do
proprietário. Só uma NOVA mensagem pelo lado do cliente pode validar atendimento
real; envio pelo salão torna a pausar a conversa. Não afirmar entrega real sem
observação correspondente. Registrar resultado da implantação e do teste no
relatório de entrega, sem dados de clientes ou segredos no Git.
