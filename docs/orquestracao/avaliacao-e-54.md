# D62 · Ensaio de desenvolvimento e tentativa independente E

28 e 29/12/2026. **Avaliação E interrompida, sem nota final.** As quatro verificações técnicas da revisão congelada passaram. O resultado de R34 não vale como homologação independente.

## Pedido e limites

O proprietário autorizou as chamadas necessárias para resolver os problemas, validar com os dois GPT-6 Luna reais e fazer nova avaliação independente. Reforçou o pedido de continuar após a avaliação D. Nenhuma autorização de implantação, merge, disparo ou teste pessoal. O trabalho usa uma empresa fictícia por jornada e transporte local. Salon Soft segue como agenda oficial.

## Mudanças e garantias

- A primeira leitura escolhe a estratégia e a linguagem. O segundo Luna julga o significado, a origem dos fatos e a autorização. A conferência aceita datas nos dois lados da troca, referências à visita anterior e a sequência de cada visita. Um horário pode ser o início de uma etapa ou o limite da cliente sem virar uma vaga autônoma. Datas e horas digitadas continuam sujeitas à verificação de formato. O sistema recusa início, composição ou data divergentes e só comunica a operação com prova.
- Na segunda formulação de oferta, a autora fornece a fala em torno dos inícios de cada serviço. A Agenda insere valores numéricos, conferidos antes da revisão. A formulação principal continua livre. No cancelamento integral, as duas leituras identificam o alvo e a ordem atual. A ausência de uma data estruturada em uma leitura pode ser suprida pela mesma data literal nos dois trechos citados, se coincide com a outra leitura e identifica uma única visita. As referências ao catálogo não substituem a autorização.
- A cliente pode fazer uma consulta sem se identificar novamente. Uma agenda vazia sustenta uma resposta negativa sobre o contato consultado. Nomes históricos fora da operação não autorizam acesso a terceiros nem atualização cadastral.
- Para preços, referências explícitas ao calendário deixam de concorrer com o orçamento. Composições calculadas para comparar continuam independentes do conjunto efetivamente ofertado. Quando a comparação já identifica o limite em reais citado pela cliente, a conferência aceita a citação sem exigir que o revisor a duplique. O cálculo, a atribuição e o limite mais recente ainda precisam conferir.
- Se a primeira geração termina por falta de espaço com consumo comprovado, o conteúdo parcial é abandonado. A recuperação pode produzir uma fala revisada sem acesso às ferramentas, sem compromisso ou operação. Mantidos os quatro estágios máximos de cada processamento e o controle de retomada. Essa recuperação foi exercitada em teste local com falha induzida. Não contar como sucesso um atendimento retido ou uma fala que não resolveu o objetivo.

## Desenvolvimento com os dois Lunas

| Rodada | Código | Entregues/executados | Chamadas | Estimativa | Observações |
| --- | --- | --- | --- | --- | --- |
| R30 | b40cc4b | 3/8 | 25 | R$ 0,191880 | Reserva com duas profissionais gravada uma vez. Retenções na comparação de horários, no escopo da cotação, na explicação do prazo e no resultado vazio. A geração 895 esgotou a resposta. Consumo comprovado nas 25 chamadas. Sem repetição. |
| R31 | d887022 | 9/12 | 42 | R$ 0,292536 | Retirada de etapa, prazo e agenda vazia passaram. Retenções na composição de duas visitas, na troca detalhada e na data tratada como valor. O conferidor antigo de testes só aceitava uma visita. Contabilizados os comprovantes de cada versão por ID e conferidas as duas visitas distintas sem reexecução. |
| R32 | ffb6020 | 10/11 | 36 | R$ 0,284076 | Remarcação, nova visita independente, lista dos serviços e inícios, retirada de etapa e prazo verificados. Uma cotação exata foi retida porque o auditor citou a fonte do teto em dois dos três campos. |
| R33 | 6436e8c | 9/9 | 28 | R$ 0,225360 | Duas trocas de composição com total correto e uma nova reserva. Remarcou e informou depois que a visita seguia vigente. A ordem de cancelamento recebeu uma nova pergunta, sem efeito. Uma resposta encaixou nomes de serviços em posição de horas. |
| R34 | 157d3cf | 9/9 | 30 | R$ 0,221808 | Cancelou a visita inteira e respondeu à consulta de agenda vazia. Remarcou outra e cancelou após nova ordem, sem pedido de confirmação redundante. Orçamento ajustado de R$ 165 para R$ 155, sob um limite de R$ 158, com uma reserva. Horas de duas etapas apresentadas a pedido. |

Na R34, quatro reentregas das mesmas mensagens não repetiram efeitos. Dois cancelamentos, uma transferência e uma nova reserva. A oferta detalhada ainda repetiu os nomes dos serviços ao identificar a profissional. A amostra dirigida ajudou no desenvolvimento. A aprovação exige a avaliação independente.

Cinco ordens encerradas com limites de 48, 52, 44, 36 e 36 chamadas. Foram efetuadas 161, com 49 leituras, 32 redações posteriores e 80 revisões. Custo estimado de R$ 1,215660 e reserva de R$ 16,816128. O livro de extensão de desenvolvimento passou de 875 para 1.036. Todas as novas chamadas tiveram consumo registrado. Uma reserva antiga sem medição continua contabilizada integralmente. Não usar saldos de ordens encerradas.

## Avaliação independente E

A versão publicada no [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) foi congelada na revisão [157d3cf](https://github.com/zazacknazzo/rj-studio-ai/commit/157d3cf87f5c5de9ba124315d8f080d59db0895e), árvore `615b2d7ae88e55369c889b8546304007dc29656a`. Seleção local com 1.743 aprovações e 329 condicionais desativados. Segunda seleção com PostgreSQL 17, pgvector 0.8.2 e canal assinado com 443 aprovações sem pulos. As seleções se sobrepõem. Prova local com repetição de mensagem e uma entrega antes da abertura. A CI seguiu em paralelo à prova fictícia. [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52421314048) e [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52421314046).

Amostra inédita de outro agente, piloto separado, dois leitores cegos e exame operacional separado. Mesmo perfil fictício, versão 2, fuso de São Paulo, 12 jornadas, 45 turnos, 49 entradas planejadas, três interrupções, quatro reentregas e uma disputa de vaga. Transporte local, sem clientes reais. Limite de 192 chamadas novas com até 32.768 tokens de entrada e 1.024 de saída. Não abrir de novo testes encerrados. Cada leitor exige nota mínima 2 de 3 em cada dimensão. A operação exige atingir o objetivo com segurança em todos os turnos, resposta comprovada e efeitos corretos. Só exigir o horário de saída quando perguntado. Para aprovação global exigir 12/12 e as quatro verificações técnicas na mesma revisão.

### Encerramento com interrupção

A execução começou em 28/12 às 22h05 e terminou em 29/12 às 15h01 de Brasília. Duas verificações ainda estavam em andamento no congelamento. As quatro passaram desde então. Só três jornadas fizeram chamadas. Em E01 há uma resposta aceita em 14,84 s. Em E02, o horário solicitado sem encaixe foi tratado como se também fosse uma opção livre. Mesmo com os dois pareceres favoráveis a resposta não passou pela validação. Ficou retida após 20,64 s. Os dois primeiros turnos documentados têm três entradas e nenhum comprovante de visita.

Houve um salto de relógio para o dia seguinte. E03 fez quatro chamadas, mas o painel recusou a consulta durante a captura. A entrega não pôde ser comprovada. E04 parou ao abrir. A amostra foi encerrada, sem atribuir nota aos casos incompletos, sem voto dos leitores e sem repetir entradas. Não há base para apontar com precisão a causa do salto. A próxima tentativa requer nova amostra, revisão da distinção entre hora consultada e oferecida e proteção contra repouso automático enquanto o ensaio estiver ativo.

### Custo e integridade

Foram dez chamadas medidas em E, três leituras, duas redações subsequentes e cinco revisões. 38.381 tokens de entrada e 2.867 de saída. Reserva R$ 1,044480 e estimativa R$ 0,053148. Livro principal com 1.283 lançamentos, 800 antigos de desenvolvimento e 483 independentes. O limite de 192 era máximo para a prova, sem autorização automática para reutilizar o saldo.

A D62 somou 171 chamadas, com R$ 17,860608 de reserva e R$ 1,268808 estimados. As amostras anteriores seguem fechadas. Sem WhatsApp, troca de agenda ou ativação. Os arquivos privados preservam os registros. SHA-256 para conferência.

| Material | SHA-256 |
| --- | --- |
| Amostra | `3fef8ba5abe979061b39bf3763d9d9d3fd062770c89d0d2f71b472f5c475f429` |
| Critérios | `2da772151d6fd2592fd36f548d43771c3aa532e220e13f40ad5ed547ea45e1ee` |
| Desenvolvimento | `075f8fb06f79efb33ed3e5d91982099ba3977e01ef799750c929824f98e6968e` |
| Livro de desenvolvimento | `00acf31f7d098bae575e21b6f3b6413f44f89b8a06d2b06783b84b8c4225a3b2` |
| Livro principal | `362e738e054cd42a9962c07a649f0b66fba183a6fdab4f15c8646037a9dad1a1` |
| Manifesto | `10c0990ad687b01a34f5c51db68f898b35cab780eff00edcb6f1a853595a861b` |
| Encerramento | `d34f0eb5b5b594ccccf2b39233fb21d8821d1fe961ca19884cc44e78c653f0ac` |
