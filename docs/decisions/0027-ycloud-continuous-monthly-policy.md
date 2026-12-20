# Política YCloud contínua com teto mensal e carry entre provedores

Aceito em 05/12/2026: o proprietário pediu os itens 2/3, política contínua e
teto adicional de R$50/mês, mantendo a lista atual. Após avanço do Acer na
branch original, confirmou posse exclusiva do Mac na branch separada
`codex/ycloud-continuous-budget-20261205`. Não altera main nem a posse do Acer.

A política YCloud substitui explicitamente as cercas do teste de uma hora/20
chamadas por orçamento obrigatório e travas mensais de1000 reservas de modelo
e1000 submissões. Esses são limites de segurança da composição YCloud, não
franquias ou prova de capacidade. Counters históricos, escopo do journal e
identidade do Durable Object não mudam. A exceção de ADR0025 que conservava
caps cumulativos continua válida para WAHA; esta nova autorização aplica-se
somente ao upgrade YCloud.

O operador configura pausado com CAS. O witness confere counters anteriores e
retira as intenções antigas também pela identidade lógica do inbound, preservando
as chaves UUID originais. A política inclui a lista de contatos somente como
hash de escopo, sem enviar telefones ou mensagens ao witness. Perda de resposta
não concede nova política: consultar a aprovação existente e adotar o mesmo ID.
O mês do carry é o da aprovação original, mesmo ao reparar em outro mês.

Reaproveitar o journal selado e o perfil financeiro de ADR0025. Reserva local e
externa precedem OpenAI; o witness calcula o valor a partir dos limites de tokens
e usa seu próprio relógio no mês America/Sao_Paulo. Não há estorno automático.
Uma resposta financiada ainda pode ser entregue quando o saldo restante já não
permite outra inferência. Relógio não verificado, retrocesso, modelo/limites não
previstos, perfil vencido ou orçamento insuficiente bloqueiam novas chamadas.

O carry inclui reservas YCloud existentes e, separadamente, as reservas anteriores
de outro provedor verificadas no journal/witness/seal preservados. Esses valores
e o hash da evidência integram a aprovação, sem alterar os counters YCloud. A
mesma política não pode ser substituída para apagar esse carry. Cada mês mantém
seu histórico. O teto cobre esta composição sob conversão conservadora R$10/US$
+20%; não controla outros usos da chave, tarifas WhatsApp ou a fatura efetiva.

O perfil versionado de02/12 continua válido somente até01/01/2027 às21h de São Paulo (02/01 UTC); esse prazo de
revisão não é prorrogado por configuração. A autorização não expira por hora,
mas os preços precisam de revisão versionada para continuar após esse limite.
Preços padrão consultados novamente em05/12 na
[documentação oficial](https://developers.openai.com/api/docs/pricing).

AR-02 permanece obrigatório: store/sender/runner estritos, owner/lease, bytes
exatos, permissão efêmera e consumo único. Intenções contínuas usam o ID canônico
do inbound e exigem reserva de modelo externa. Boot/configuração ficam pausados;
emergência revoga a política. AUD-01 continua tecnicamente aberto com aceite.
Este incremento não migra dados ao Acer, instala supervisão do host ou comprova
24/7. O corte continua exigindo um único emissor e validação no equipamento.
