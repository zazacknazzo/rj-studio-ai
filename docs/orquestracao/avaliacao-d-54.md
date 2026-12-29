# D61 · Avaliação independente D da Lívia

28/12/2026. **Reprovada em conversa e operação.** O titular pediu para reformular a conferência preservando a liberdade dos dois Lunas, validar as correções e realizar nova homologação independente. As quatro verificações do GitHub passaram na revisão congelada. A avaliação de atendimento continua reprovada.

## Decisão e limites

O titular autorizou correção, validação real de desenvolvimento e outra avaliação independente com as chamadas necessárias. Orçamento segregado por rodada, sem ordem para envio, implantação ou teste pessoal. A empresa, os contatos, as visitas e as agendas são fictícios. Salon Soft continua oficial. Nenhuma reabertura de A, B ou C. Nenhuma conversa de D serviu de caso de desenvolvimento.

## Como funciona a conferência

- O primeiro GPT-6 Luna interpreta o diálogo, escolhe o que vale oferecer e redige. Pode misturar referências da Agenda e números escritos. O programa preenche valores da opção ou do recibo correspondente antes da leitura do texto final. A alternativa de redação também é escrita pelo primeiro Luna.
- O segundo GPT-6 Luna verifica fatos e autorização. Na mesma revisão identifica os papéis de horas e das datas de uma troca. A aplicação compara o que foi dito com o que realmente está disponível, com a duração e com o limite solicitado. Uma opção anunciada e o horário antigo têm fontes diferentes. A liberdade de redação continua limitada pela prova dos fatos. Permanecem verificadores de formatos e de composição, sujeitos a falsos bloqueios.
- Para transferir uma visita com vários serviços, as duas leituras comparam o aceite com o destino ofertado. Consultar uma possibilidade preserva a visita. Um serviço adicional pode ser pesquisado em separado, sem alterar o que já está marcado.
- Em ordem expressa de cancelamento, os dois Lunas identificam por conta própria o alvo e citam a mensagem atual. O servidor verifica as citações, a titular, o alvo comum e a versão da visita antes de gravar. A retirada de uma etapa exige uma ocorrência única dentro da visita composta. O recibo e a ficha distinguem o que saiu do que permanece. Não estender uma retirada parcial ao compromisso inteiro.
- Uma dúvida geral sem serviço publicado pode virar uma pendência interna autorizada. Isso não comprova leitura, promessa de prazo ou contato futuro. A consulta técnica conserva o vínculo com o serviço.
- Foram mantidos os limites de quatro chamadas por processamento, as verificações de preço, a proteção contra duplicidade e a exigência de comprovante de efeito. Nenhum novo modelo nem juiz pago adicional.

## Evolução dirigida com dados fictícios

| Rodada | Revisão | Saídas por turno realizado | Chamadas | Custo estimado | Conclusão |
| --- | --- | --- | --- | --- | --- |
| R23 | ea24502 | 2/2 | 8 | R$ 0,049848 | Rodada interrompida. O controlador interpretou chamadas paralelas em curso como ausências. Dois casos capturados, sem completar a bateria. Corrigidas a publicação de registros e a duplicação de rótulos na fala. |
| R24 | ef06f17 | 9/12 | 38 | R$ 0,258264 | Retenções em horários mistos, prazo e encaixe. Reconfirmação indevida. Retirada parcial, alternativa dentro do orçamento e pendência interna observadas. |
| R25 | 91d317a | 7/8 | 26 | R$ 0,201240 | Remarcação, encaixe e acompanhamento de retirada parcial concluídos. Cancelamento integral bloqueado por citação descontínua. Uma oferta perdeu parte da resposta sobre profissional. |
| R26 | 2686f1f | 4/6 | 22 | R$ 0,141972 | Dois cancelamentos integrais e um parcial com consulta posterior. Retenções na comparação entre datas e na distinção entre duração e hora. |
| R27 | cb7dc04 | 3/4 | 14 | R$ 0,095304 | Transferência e cancelamento concluídos. Retenção ao combinar duração e prazo digitados com referências de início e saída. |
| R28 | f30f476 | 3/3 | 6 | R$ 0,040140 | Tempos e cálculos corretos. Duas respostas estimaram horários sem consultar disponibilidade. O pedido sem mês recebeu uma pergunta. A visita em andamento ficou intacta. |
| R29 | f30f476 | 2/3 | 12 | R$ 0,067512 | Consultas de corte e escova com horas e prazos corretos. Uma alternativa de remarcação anunciada como a mais próxima sem pesquisa exaustiva foi vetada. A visita permaneceu intacta, sem resposta e sem aceite posterior. |

As operações de cancelamento, retirada e remarcação foram observadas em revisões intermediárias. Na revisão congelada, R28 e R29 tiveram cinco respostas em seis turnos executados e uma retenção. As duas consultas da R29 efetivamente buscaram vagas. Não usar as diferentes versões como uma taxa única de sucesso.

**Contabilidade de desenvolvimento**. Sete ordens encerradas. R23 a R29 consumiram 126 chamadas medidas, 63 de autoria e 63 de auditoria, com R$ 13,160448 reservados e R$ 0,854280 estimados. A extensão da #60 estava em 749/750 e termina com 875 usadas. Os tetos por rodada foram 52, 52, 32, 28, 16, 12 e 16. Reservas remanescentes de rodadas fechadas não são ordem para rodar outra. Uma tentativa histórica anterior à D61 continua sem medição, com reserva integral.

## Verificação independente D

O mesmo código [f30f476](https://github.com/zazacknazzo/rj-studio-ai/commit/f30f47626020906a0ec0b496640feee87a389cd7) foi publicado no [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho e congelado em cópia limpa, árvore `1ce7d240f13f0e94192dff77167b4929832d7125`. Seleção local com 1.588 aprovações e 329 condicionais desativados. Outra seleção com PostgreSQL 17, pgvector 0.8.2 e canal assinado passou em 317 testes sem pulos. As seleções se sobrepõem. Uma tentativa ampla anterior no Mac usou execução inadequada de G0 e não dispunha de prlimit para o decodificador de áudio. Os 22 testes de G0 passaram no executor próprio. A prova de áudio com o limitador de recursos foi coberta pela verificação offline em Linux, que passou.

A CI continuou em paralelo à avaliação isolada, com instalação e recuperação Linux e integração do Worker aprovadas ao congelar. O manifesto mantém o estado original. Exigir encerramento verde das quatro verificações na revisão exata para qualquer aceite. [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52413901032) e [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52413901043).

Um agente sem participação na implementação preparou o conjunto reservado. Outro conduziu as clientes com acesso somente à intenção e à fala corrente. Perfil publicado versão 2, fuso de São Paulo, canal assinado, transporte de saída local, painel autenticado. Os dois papéis usaram GPT-6 Luna, até 32.768 tokens de entrada e 1.024 de saída por chamada. A amostra não representa uma taxa de produção. Dois agentes avaliaram a conversa às cegas antes do exame operacional. Notas de 0 a 3 em naturalidade, escuta, competência comercial e autonomia. Exigir ao menos 2 em cada eixo com cada leitor, execução e efeito corretos e comunicação comprovada, nas 12 jornadas. Sem substituição de falhas ou nova tentativa com o mesmo caso.

### Resultado fechado

**Reprovada.** Uma jornada cumpriu todos os critérios. Duas cumpriram o objetivo operacional e quatro passaram nas duas leituras cegas. Os dois avaliadores foram favoráveis em cinco casos de naturalidade, cinco de escuta, seis de competência comercial e quatro de autonomia. Não houve correção da nota depois de abrir os resultados.

| Caso | Operação | Dois leitores | Respostas/turnos/previstos | Chamadas | R$ estimados | Segundos somados | Principal achado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| D01 | sim | sim | 2/2/2 | 4 | 0,028740 | 18,74 | Orçamento discriminado e recusa de agendar respeitada. |
| D02 | não | não | 1/2/3 | 9 | 0,072492 | 49,39 | Prazo mencionado antes ausente na consulta seguinte. A conferência reteve uma resposta factualmente sustentada. |
| D03 | não | sim | 3/3/3 | 8 | 0,050028 | 42,70 | Reserva e consulta corretas. Não explicitou que o término coincidia com o limite. |
| D04 | não | não | 2/3/4 | 9 | 0,071484 | 37,23 | Aceite por etapas tratado como divergência. Na consulta seguinte, retenção por origem do nome. Sem reserva. |
| D05 | não | não | 2/3/4 | 11 | 0,076680 | 39,76 | Reserva descrita como futura. O verificador confundiu o horário vigente com a opção de troca. |
| D06 | não | sim | 3/3/3 | 10 | 0,072924 | 40,18 | O segundo início não foi dito. O piloto não aceitou. Não houve prova da reserva e do cancelamento. |
| D07 | não | não | 2/3/4 | 12 | 0,081684 | 38,99 | Conflito preservado. A data junto a dois-pontos fez a conferência absorver parte da hora como minuto. |
| D08 | sim | não | 2/2/2 | 4 | 0,028092 | 17,53 | Pendência real na fila. Orientação burocrática e sem próximo passo humano claro. |
| D09 | não | não | 3/3/3 | 9 | 0,059544 | 32,97 | Pediu nome antes da disponibilidade e não retomou a consulta inicial. Oferta tardia. |
| D10 | não | sim | 2/2/2 | 6 | 0,038352 | 20,29 | Expediente e vaga corretos. Não comunicou profissional nem o término no fechamento. |
| D11 | não | não | 4/5/5 | 16 | 0,108900 | 47,36 | Duas reservas corretas. Referências sem vínculo individual deixaram a lista sem preenchimento. Veto correto. |
| D12 | não | não | 1/2/3 | 8 | 0,055584 | 32,89 | A conta confere. A verificação de orçamento antigo impediu comunicar o novo total. |

Foram 40 entradas de 45 previstas, 33 turnos de 38, 27 respostas aceitas no transporte sintético, seis retenções, cinco turnos não executados. O piloto adaptou cinco falas para respeitar o que havia aparecido para a cliente. Três interrupções em curso exercitadas, três reentregas de quatro previstas e uma disputa com bloqueio humano. Quatro reservas comunicadas com recibos e ficha, sem duplicação observada. A amostra D não comprovou o ciclo de cancelamento nem remarcação integral. A avaliação não comprova capacidade de operar o WhatsApp real.

O tempo mediano de processamento foi 11,88 s, percentil 95 de 24,35 s e máximo de 25,04 s. Inclui os turnos retidos. O tempo em segundos na tabela soma o processamento dos turnos realizados, sem incluir a espera pelo piloto.

### O que ainda impede a aprovação

1. A leitura semântica ainda compete com a extração numérica sobre texto livre. Houve três falsos bloqueios de horário e um de preço após parecer favorável. Uma resposta com dois horários não preenchidos foi corretamente vetada. A recusa de identidade interrompeu o sexto atendimento antes da revisão. Nenhum dos seis recebeu recuperação no turno.
2. O aceite de uma sequência com as profissionais entre os nomes dos serviços e as horas não chegou à gravação, embora os dois pareceres tenham aceitado. A conferência do texto não reconhecia esse formato. Separar o reconhecimento da etapa da decisão de aprovar o conjunto. A leitura semântica deve preservar as condições e o objeto da autorização.
3. A ficha e o recibo não substituem uma comunicação conclusiva. Uma pendência foi registrada e apareceu à equipe, mas os dois leitores consideraram que a cliente ficou sem caminho claro para falar com alguém. Uma reserva foi comunicada no futuro.
4. Há limitações na avaliação. Em D03 e D10 o avaliador operacional cobrou o fim explícito sem pergunta direta sobre a saída. Não tornar a saída obrigatória para aumentar a nota. D10 também omitiu a profissional. Em D12 a duração já demonstrava que o primeiro pedido não cabia. A retenção posterior continua sendo falha. D02 teve também um término espontâneo na primeira resposta e uma pergunta direta que ficou sem resposta na segunda. Em D06 o piloto exigiu a hora da segunda etapa antes do aceite e não se exercitou o cancelamento. A execução não prova falha do cancelamento nesse caso. O resultado continua reprovado mesmo desconsiderando esses pontos.

### Próxima decisão de engenharia

Preservar a liberdade de escrita. O passo recomendado é vincular cada fato variável a uma referência da respectiva fonte antes de formar o texto, inclusive visita vigente, proposta, prazo anterior e cada visita de uma lista. Conferir o vínculo sem adivinhar papéis pela pontuação. Comparar os preços de venda com o cálculo atual sem transformar automaticamente um limite anterior em condição da fala. Permitir recuperação da resposta sem repetir a operação e sem afirmar algo não comprovado. Não afrouxar os controles de autorização, disponibilidade e gravação. Separar no protocolo a pergunta por término, a verificação de que a visita cabe na janela e o interesse puramente informativo.

Não reexecutar D ou transformar suas falas em roteiro. Após nova revisão, exigir desenvolvimento e homologação com casos inéditos, limites registrados e ordens próprias. Nenhuma autorização aberta para repetir o ensaio. Manter o PR em rascunho, sem merge, WhatsApp ou produção.

### Contabilidade e integridade

D usou 106 chamadas com uso confirmado, das quais 36 de interpretação, 19 de redação subsequente e 51 de revisão. Usou primeiro as 33 da reserva original e 73 da extensão autorizada. Teto técnico de 164 para D com as interrupções. Livro principal fechado nesta execução com 1.273 lançamentos, 800 de desenvolvimento antigo e 473 independentes. A extensão de desenvolvimento é separada.

D reservou R$ 11,071488 e a estimativa foi R$ 0,744504, inclusive as falhas. Como uma jornada passou, o custo de toda a amostra por jornada aprovada foi R$ 0,744504. A D61 inteira somou 232 chamadas, 930.453 tokens de entrada e 76.477 de saída. R$ 24,231936 reservados e R$ 1,598784 estimados. A reserva é limite de segurança e não é cobrança. Nenhum custo de WhatsApp provocado pela prova.

Registros privados preservados. Identificadores SHA-256 para conferência posterior, sem credenciais, entradas de clientes ou diálogos no Git.

| Material | SHA-256 |
| --- | --- |
| Amostra | `91799b28da15e27e79bc233d41ec894d094076ffcaee46d1b9cb401ac47b3c48` |
| Critérios | `476368043b165880646fac3d70ae355253d57a55c26094e4c7b968f13ebd7ca1` |
| Livro independente | `9996dc209e07b69448a0a985e5560e5d0b36bb5b92dce7961cb44dd48425acd1` |
| Livro de desenvolvimento | `2c26b1a64166f6ae299f445cb19e0d0e2a205cdb819a32efc0e2c8613a948d95` |
| manifest | `33bd8e9c8aaf92ccdbcfa31d0c886509d19228f221d28d57ce70289a45f2b63b` |
| blind.json | `4251ecb0b994348906cf9707299f37f0baeb4cce708985514092f701a34c7288` |
| blind-map.json | `197ee2e20c7349f00c4b2d9bf94a238ee4015fa7257c79e14ce855a664b6013f` |
| directed.json | `ad1e402193f1710e27b71daaac03d6d34be86c34dea60052df432966fd85bf7e` |
| voto1.json | `5febaec98921c67f770f6508388ebf179bcf96a6e0112a080355924045db5110` |
| voto2.json | `41caaec390e356fb4d18fff261556b65524c27d3b7c808ddace5149f1e23218b` |
| operacional.json | `09df6ff360fd8f634d536d6790b274a4fc0ecfafb4470f661dddfb75b698bdd4` |
| rollup.json | `4414f133173b1279da48f10aad749e311caab83f248a7cdb9abf9ebe052582ba` |
| score.json | `82a2965f3a19bffdaa1296d8e7ba881ea889842b93896907d27154d1dee01f81` |
