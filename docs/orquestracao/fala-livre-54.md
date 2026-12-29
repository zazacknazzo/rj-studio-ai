# D73 · Primeira redação livre dos dois Lunas

29/12/2026 · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho · [Revisão aa5de68](https://github.com/zazacknazzo/rj-studio-ai/commit/aa5de68df9005ab423b68844ad4863b0c46539e3). A pedido de Isaac, registrar o que acontece na primeira tentativa antes de corrigir qualquer erro. Rodada de desenvolvimento R74 encerrada. Nenhuma repetição ou correção posterior.

## Contrato observado

O laboratório injeta o módulo `free_reply` em `dialogue.converse` através do parâmetro opcional `reply_protocol`. A configuração padrão do produto continua inalterada. O plano do primeiro GPT-6 Luna não traz fala. O segundo GPT-6 Luna audita a operação. Após o resultado das ferramentas, o primeiro redige uma única mensagem completa e informa separadamente as vagas oferecidas. O segundo recebe a mesma conversa e os mesmos fatos, acrescidos da proposta. Pode vetar, sem campo para substituir o texto. No medidor, as etapas históricas de correção e nova auditoria identificam essa primeira redação e a única revisão de texto.

Sem montagem, troca de palavras, classificação do estilo ou nova tentativa. A voz da empresa e as instruções de atendimento ainda orientam os modelos. Continuam os controles de titularidade, concorrência, consentimento, preços estruturados, versões, recibos, capacidade do canal e custo. O texto livre não comprova que a operação aconteceu. O piloto depende do parecer do segundo Luna para relacionar a fala a esses dados. Um veto ao plano encerra o turno antes de pedir redação. A infraestrutura do canal simulado conserva os controles de entrega.

## Evidência

- Oito conversas fictícias inéditas. Quinze turnos executados de vinte possíveis, quatorze respostas escritas e onze entregues. Os onze textos conferem exatamente entre a redação original, a proposta avaliada, a saída do fluxo e a entrega local. Quatro silêncios, dos quais três após a redação. Quatro reservas confirmadas. O único pedido de cancelamento falhou.
- Três turnos posteriores não ocorreram por silêncio em L02 e L06. Em L05 a condição do próprio roteiro exigiu oferta da vaga antes de prosseguir e impediu duas mensagens, inclusive a informação de horário que a autora pediu. Não atribuir esses cinco turnos aos modelos. Mediana de 10,24 s nas entregas locais, entre 8,04 e 16,31 s.
- Oito aberturas com saudação e nome. Quatro das cinco primeiras ofertas de vaga terminaram com a mesma pergunta. Quatro emojis em quatorze respostas. Sem repetição de saudação ou emoji dentro de uma mesma conversa. A amostra não sustenta comparação de taxas com a [avaliação O](avaliacao-o-54.md).
- L01 acertou os preços e a duração da composição, sem insistência. L03 respeitou o teto e agendou só pedicure. No turno inicial a ficha mostrava apenas manicure orçada. L04 reservou corte seguido de manicure, numa visita com dois serviços.
- L02 trouxe boa orientação de preço e a revisão aprovou. A autora marcou identificadores de serviços no campo das vagas. O controle de disponibilidade reteve toda a mensagem. Em L06 a oferta da segunda visita estava certa e a lembrança da primeira também. O revisor marcou a reserva anterior como operação atual. Sem recibo novo, a oferta ficou retida.
- L05 perguntou pelo compromisso sem consultar a Agenda. A mensagem sugeriu dificuldade em verificar a vaga. O revisor marcou R$ 380 como citado e a ficha registrou orçamento sem preço comunicado. O mesmo tipo de erro de atribuição ocorreu nas confirmações de L04 e L06 com R$ 135 e R$ 40, respectivamente. Estes dois casos permaneceram agendados.
- L07 perdeu a vaga entre oferta e aceite. O plano registrava a escolha, sem ação de agenda. A revisão vetou o plano pela indisponibilidade. Sem reserva e sem explicação à cliente.
- L08 usou o nome do serviço onde a operação esperava o identificador. A Agenda retornou divergência de escopo. A autora informou corretamente a permanência da visita, mas o revisor alegou que o recibo comprovava o cancelamento e vetou. A visita continuou confirmada na primeira versão, sem comprovante de cancelamento.
- Resultado isolado. Nenhuma correção dos problemas observados, homologação independente ou ativação. Aguardar a leitura de Isaac. Manter Salon Soft oficial e produção suspensa.

## Execução e custo

R74 usou 58 chamadas medidas de até 80, registros 1945 a 2002 do livro de desenvolvimento. Estimativa de US$ 0,028585445, R$ 0,343404 na medição local. Sob a autorização de US$ 50, o acumulado aferido é de US$ 0,974812765 em 1.496 chamadas. Livro principal inalterado em 2.335. Sem nova ordem pelo simples fato de existir saldo. Nenhum acesso à amostra B.

Suíte local com 2.411 aprovações e 330 casos pulados. Seleção com PostgreSQL temporário com 59 aprovações. A validação remota do PostgreSQL ainda estava em andamento ao registrar o ensaio. Sem WhatsApp, integração na principal, instalação no salão ou produção. As conversas e os dados completos do laboratório permanecem locais.
