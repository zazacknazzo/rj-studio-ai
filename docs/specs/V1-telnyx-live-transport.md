# Transporte Telnyx explícito — 29/11/2026

Escopo autorizado pela missão humana de validação e conclusão Telnyx em
29/11/2026. A atualização humana posterior autoriza responder somente a quem
iniciar uma conversa direta com o canal indicado privadamente. Não autoriza
disparos nem merge na main. Personalidade, Knowledge e contratos de inteligência
permanecem congelados.

Esta fatia resolve a ausência de transporte HTTP real, sem ativar um canal nem
transformar o laboratório G0 em deploy. A conta observada continua Pretrial /
Pending Review; WABAs e chave pública têm acesso negado. Não há credencial
Telnyx disponível no backend nem na listagem de API keys do portal.

## Contrato

- Novo transporte de baixo nível, construído explicitamente com credencial e
  signer; nenhuma leitura automática de ambiente, seleção no main ou worker.
- Somente POST HTTPS `https://api.telnyx.com/v2/messages/whatsapp`, com os bytes
  e Idempotency-Key exatos do request validado pelo signer existente.
- TLS verificado, sem redirects, retries, proxies/netrc de ambiente; deadline
  total cobre conexão, envio, leitura limitada a 1 MiB e cleanup do cliente.
- Não logar credencial, conteúdo, resposta remota ou exceção de transporte.
- Falha após uma possível submissão continua unknown pelo sender existente.
  Nenhuma repetição automática, nova chave ou presunção de não submissão.
- O transporte **não concede autorização**. Composição operacional deve antes
  persistir autorização exata, usar autoridade/ledger/fence atuais, exclusão
  entre provedores, identidade/canal/consentimento/janela e limites. Não montar
  esse transporte na factory offline nem remover sua quarentena.

## Aceite desta fatia

Testes sem rede comprovam URL/bytes/headers exatos; rejeição antes de HTTP para
request adulterado ou configuração inválida; uma chamada para erro/redirect;
deadline de leitura total; limite da resposta; exceções redigidas; propagação de
acceptance e unknown pelo sender existente. Regressões de store, idempotência e
isolamento permanecem verdes. Não chamar teste interceptado de conversa real.

Referência: [API WhatsApp Telnyx](https://developers.telnyx.com/api-reference/whatsapp-messaging/send-a-whatsapp-message).
AUD-01/AR-02 e o aceite conversacional WhatsApp permanecem abertos. Esta fatia
não implementa sozinha a composição operacional nem os comandos de ativação.
