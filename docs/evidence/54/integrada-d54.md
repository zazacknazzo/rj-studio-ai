# Segunda auditoria da Agenda e da recepção

27/12/2026 · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) sobre
o #65 em `770dab1`. Código avaliado em [01ab022](https://github.com/zazacknazzo/rj-studio-ai/commit/01ab02265abe772737c657c23894c7554ec255bd).
Dados fictícios. A [decisão de arquitetura](../../decisions/0054-agenda-compartilhada.md)
explica o vínculo entre a conversa e a Agenda. Salon Soft permanece oficial.

## Três riscos antes da integração

- Confirmações em sequência podiam atribuir o nome antigo à mensagem nova.
  Exigir a apresentação original e uma decisão independente sobre a titular
  em cada nova mensagem. O nome anterior por si só não autoriza uma reserva.
- Um teto de gasto podia ser confundido com o preço de uma alternativa.
  Separar o limite vigente da cesta cotada. Mudança de limite, intervalo ou
  alternativa ambígua não dão suporte a uma comparação exata.
- Uma opção de Agenda correta podia acompanhar uma hora errada na resposta.
  Conferir datas, início, ordem e etapas. Inserir os horários a partir da
  opção antes de o segundo Luna ver a fala quando o autor usar o marcador.
  A etapa seguinte e o fim da visita não são novas chegadas.

## Contraprovas após a integração

| Risco exercitado | Comportamento observado após os ajustes |
| --- | --- |
| Três sessões, bloqueio manual e reserva de dois serviços | Bloquear 14h impede o encaixe. Oferta às 15h. Mesma ficha e visita para a gestão e a recepção. |
| Remarcação no balcão, reinício e repetição de evento assinado | A consulta devolve etapas às 16h e 16h45. O identificador da visita e a tarefa são preservados. Sem duplicação da entrega. |
| Duas transações disputam a mesma vaga | Bloqueio real da segunda escrita até o desfecho da primeira. Uma visita e um recibo em cada ordem. Recepção recebe conflito se perde. Canal não confirma se perde. |
| Troca de operador e revogação | A resposta manual tem efeito único. A perda de acesso retira o atalho e impede nova escrita. Profissional sem acesso ao CRM não recebe os dados da conversa. |
| Resposta incorreta após gravar | Relato das 18h para visita das 15h suprimido. Reserva preservada, revisão humana requerida. |
| Alteração entre reserva e envio | A auditoria encontrou uma tentativa presa que poderia impedir a retomada. A correção encerra a tentativa comprovadamente não iniciada. Testados cancelamento, correção cadastral, reinício e envio manual. Tentativa iniciada continua protegida. |
| Cancelamento durante a edição | O aviso agora informa a data e a hora da visita cancelada. Rascunho preservado, envio bloqueado até revisão. |

Essas provas usam PostgreSQL 17 descartável, Worker local, entradas assinadas,
HTTP capturado e respostas programadas. Testes no Chromium e WebKit com
larguras de 320 a 1440 px incluem busca, rascunhos e permissões. O fluxo de
conversa ligada à visita foi verificado no Chromium a 390 e 1440 px.
Uma espera de navegador e uma verificação de troca de serviço falharam sob
carga e passaram na repetição. A causa dos dois eventos não foi demonstrada.
No Mac, o ensaio de áudio depende de prlimit. As 55 verificações de G0,
áudio e resposta após ferramenta passaram em Linux sem rede.

## Evidência de modelos e limites

O laboratório separado [R06](https://github.com/zazacknazzo/rj-studio-ai/commit/75a92fcd3204f37708d4684292c6e3bbb756c08c)
passou em 136 testes locais, 15 casos assinados e controle de transporte.
A tentativa de desenvolvimento da #60 parou na primeira requisição por
autenticação. Uma reserva de R$ 0,104448 sem uso informado. Sem resposta,
visita, recibo ou envio. Não repetir essa rodada. Resultados posteriores e
saldo ficam no [registro da orquestração](https://github.com/zazacknazzo/rj-studio-ai/tree/docs/orquestracao-54-pessoal-02d9314/docs/orquestracao).
Não atribuir a esta versão os resultados de conversa da R05.

A cobertura de literais não prova o sentido de toda fala. Faltam avaliação
independente, teclado e zoom em aparelho físico, conciliação das reservas
existentes e ensaio de corte com restauração antes de ativar. A amostra B
e as 237 chamadas independentes permanecem separadas. Sem comunicação com
clientes, alteração do salão, migração ou liberação de produção.

## R07 e correções posteriores

O titular aprovou uma nova rodada limitada ao saldo, mantendo a reserva da
tentativa 329. [Laboratório isolado](https://github.com/zazacknazzo/rj-studio-ai/commit/3e97ddede59040e7d1b7e11120d0f3d98b3ad263)
com o código 01ab022, sete jornadas inéditas e dois Lunas reais. Passaram
137 testes de preparação, 15 contraprovas assinadas e o controle de transporte.
Das 71 chamadas autorizadas foram usadas 53, todas medidas. Na R07, reserva
de R$ 5,535744 e custo estimado de R$ 0,346164. Somadas R06 e R07, reserva
de R$ 5,640192. Das 400 chamadas de desenvolvimento restam 18 sem ordem
de consumo. Nenhum envio para clientes, canal pessoal ou amostra B.

Dos 17 turnos previstos, 16 executados, 13 respondidos. Duas reservas, dois
recibos de visita e dois de cadastro. Nenhum cancelamento concluído. T03
reservou os dois serviços com a mesma titular. T05 recalculou a composição
dentro do limite revisto e respeitou a pausa. T10 ofereceu alternativas
verificadas quando o horário foi ocupado. Ainda faltou fechar o atendimento.

T01, T02 e T08 apresentaram o identificador de publicação no lugar do código
interno. A consulta ficou sem catálogo. Houve silêncio no segundo turno de
T02 e no primeiro de T08, cuja interrupção não chegou a ser exercitada.
Em T07 o pedido de cancelar foi confundido com a possibilidade de remarcar.
A proposta posterior alegou cancelamento sem recibo e foi vetada. A visita
permaneceu ativa e não houve resposta. **Reprovação para uso real.**

Após a rodada, no [código revisado](https://github.com/zazacknazzo/rj-studio-ai/commit/c45fba2778a673d21ec92048e5b12390dc8c86e3):

- O vínculo de catálogo só aceita uma correspondência publicada inequívoca.
  Com as três leituras e grades congeladas, a resolução local devolveu as
  chegadas esperadas das 16h, das 14h às 14h30 em três opções, e das 16h.
  Uma prova assinada de duas etapas com confirmação interrompida falhou
  antes do ajuste e passou depois, com uma única reserva e ficha.
- A pergunta de autorização de cancelamento ou presença exige ID da ação
  pendente, hora compatível quando citada e segunda leitura independente da
  pergunta. Um recibo anterior não serve para concluir a nova operação.
  Treze contraprovas dirigidas e o fluxo até o cancelamento passaram.
- A primeira CI encontrou três falhas de Agenda, reproduzidas no Mac.
  A pergunta de identificação pode retomar a escolha revalidada sem
  anunciar o horário novamente. A confirmação programada por extenso foi
  atualizada para a notação numérica do contrato. Os três casos passaram
  localmente após os ajustes. Ainda pode haver bloqueio de grafias ambíguas.
- Não houve nova rodada real nessas correções. O controle de horários não
  garante a interpretação da intenção. Não atribuir à versão posterior
  resultados de geração nem autorizar uma nova rodada pelo saldo.
