# Diagnóstico e reconciliação YCloud

O painel lista `sending`, `unknown` e `failed`, mesmo sem recibo conhecido.
Nenhuma dessas linhas oferece reenvio. `sending` pode ser HTTP em andamento;
aguarde seu resultado ou a expiração da lease. Nunca altere estados no SQLite.

Para `unknown` com marcador de submissão, pause a operação local e externa.
Localize na YCloud o **ID da mensagem original** e informe-o em Conversas →
Pendências de entrega → Consultar evidência do envio original. O painel faz
somente leitura; não envia outra mensagem. A API de leitura é o contrato oficial
[Retrieve a message](https://nndocs.ycloud.com/reference/whatsapp_message-retrieve).

O backend exige pausa durável atual por revisão, nenhuma chamada do modelo
sem resultado conhecido e witness externo pausado. Consulta autenticada
`GET /v2/whatsapp/messages/{id}` deve confirmar simultaneamente o ID informado,
`externalId` igual à chave original, WABA, remetente, destinatário, tipo texto,
corpo exato e status `accepted`, `sent`, `delivered` ou `read`. Repete as
pré-condições após a rede, antes de gravar. O ID ou o relato de um operador,
isoladamente, não são prova de aceite.

Envios novos registram o SHA-256 dos bytes exatos na transação que marca a
submissão, antes do witness/HTTP. Uma entrega histórica sem esse digest não
recebe evidência retroativa inventada: permanece bloqueada para diagnóstico
privado e suporte, mesmo que tenha ID informado. O painel não oferece
reconciliação automática para esse caso.

Essa prova gera somente um digest e referências na evidência imutável selada.
A mesma transação resolve a tentativa original e o aceite; aplica também status
pendentes, conservando falha conflitante como bloqueio. Não recria intenção,
não incrementa tentativa, não remove tombstone, não estorna reserva, não consome
o witness novamente e não retoma atendimento. A retomada é uma ação separada.

Se faltar ID, `externalId`, corpo ou correspondência exata, se a leitura falhar,
ou se o provedor reportar `failed`, preserve o bloqueio e leve a identificação
do envio ao suporte YCloud/equipe responsável em canal privado. Ausência de
resultado não prova ausência de envio. Não use outra chave para contornar isso.
Não publique números, textos, IDs, credenciais ou bancos no GitHub.

## Estados e coexistência

`/ready.paused` significa exclusivamente pausa durável do operador/boot.
`generation_in_progress` observa uma chamada em execução neste processo;
uma reserva sem conclusão e sem chamada local permanece falha operacional.
`egress` continua sendo o gate real de saída, que pode ficar fechado enquanto
uma geração saudável está em andamento. Não interprete essa situação como pausa.
Flags e contagens mantêm visíveis entregas incertas e conversas com a equipe
mesmo quando o estado global é pausa manual.

`Testar conexão` verifica a conta/número e registra uma observação com validade
de 60 segundos. Backend disponível não comprova conta conectada. A interface
mostra separadamente o que foi observado e o que não foi verificado (webhook
público, Cloudflare e disponibilidade atual da OpenAI). Configuração não é prova
de conectividade e uma geração em andamento não é confirmação de sucesso da API.

Ecos humanos autenticados pausam apenas sua conversa. Textos da equipe ficam
em histórico privado separado de AI Replies/outbox e do journal operacional,
identificados como equipe no contexto e no painel. Retomada individual por
revisão só admite inbounds futuros com proveniência temporal válida; não revive
mensagens suprimidas. A pausa não pode recolher HTTP que já cruzou a fronteira
de submissão; esse resultado deve ser preservado e diagnosticado.
