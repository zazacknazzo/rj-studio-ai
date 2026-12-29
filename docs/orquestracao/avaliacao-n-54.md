# D71 · Avaliação independente N da Lívia

29/12/2026. **Sem aprovação para operar.** 6/12 jornadas passaram em tudo, 6/12 na operação e 7/12 com os dois leitores. Foram 35 respostas em 38 turnos executados de 45 previstos. A verificação remota completa ainda não estava confirmada no encerramento.

### Escopo

O titular manteve os dois Lunas, a liberdade de interpretação e de redação e o limite acumulado de US$ 50 no consumo da API desde a R47. Sem dados de clientes reais, sem envio externo, sem implantação. A avaliação M foi encerrada com cinco falhas. Duas das jornadas pressupunham uma gravação antes da oferta. Os dois resultados continuam registrados. A nova amostra permite que a cliente responda à proposta antes de cada reserva.

### Mudanças

- A apresentação em reais usa o mesmo cálculo do catálogo. O primeiro Luna escreve a resposta e o segundo confere o resultado. O valor em centavos e as verificações financeiras continuam sendo a referência.
- Uma alternativa requer escolha nova. O revisor pode identificar um horário mencionado como indisponível ao lado das opções atuais. Exige evidência da perda na opção previamente entregue e evidência das alternativas na consulta atual. A ausência na lista, por si só, não demonstra que a vaga se perdeu.
- Separei a chegada da cliente do começo de cada etapa e a confirmação de uma visita de um pedido independente ainda pendente. Encurtei o guia para preservar o histórico em mensagens interrompidas.
- O segundo Luna pode atestar que uma visita anterior continua marcada sem exigir que a Lívia repita toda a ficha. Cada horário mencionado deve corresponder à visita certa. A saída exige pedido expresso.
- A anotação de preço não exige comparar com o orçamento. A distinção entre limite inclusivo e estrito sobrevive ao histórico. O valor para leitura em reais sai do menu de evidências. A pergunta de confirmação aceita a origem já informada na afirmação de situação da visita.

### Desenvolvimento com os dois Lunas

| Rodada | Código | Respostas / turnos / previstos | Chamadas | Estimativa | Achados |
| --- | --- | --- | --- | --- | --- |
| R69 | 3435d83 | 7/8/9 | 29 | R$ 0,256764 | Preço e sequência corrigidos. A confirmação adicional foi retida ao mencionar a visita anterior sem detalhar a hora. Em outro turno a redação sugeriu continuidade automática sem prova de que ocorreria. A simulação de concorrência usou texto onde a Agenda esperava minutos e falhou antes do aceite. O teste foi encerrado como parcial com o consumo integral. |
| R70 | b6986d3 | 10/10/10 | 34 | R$ 0,293604 | Uma disputa de vaga sem reserva indevida e duas sequências de visitas distintas com quatro reservas. O lembrete da anterior passou tanto na versão breve quanto com data e hora. A simulação de concorrência foi corrigida antes da rodada. |

### Auditoria do código

Três agentes em leitura isolaram 16 limitações em memória. Sete têm correções e testes nesta revisão. As demais constam na [lista de investigação](auditoria-interferencias-54.md). Quatro tratam da apresentação de horários, duas da reescrita de uma reserva autorizada, uma de consulta interna, uma do saldo após a última revisão e uma da ordem dos serviços no cancelamento integral. A pré-condição de saldo foi reproduzida isoladamente, sem atribuição a um atendimento real. Essas simulações não substituem a avaliação independente.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396), árvore `4196723919bcdee6e16c07cd3fc630a43d8c0a63`. Seleção com 2.395 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 1.091 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52626315104) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52626315137).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 9/12 passaram nas duas leituras. Em escuta foram 9/12, em condução comercial 9/12 e em autonomia 7/12. Os leitores aprovaram individualmente 7 e 7 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| N01 | sim | sim | 3/3/3 | 6 | R$ 0,048912 | Comparou durações e preços, explicou a diferença de 15 minutos e acolheu o adiamento. |
| N02 | sim | sim | 4/4/4 | 10 | R$ 0,090060 | Uma manicure dentro do orçamento, fim no início da pausa e repetição sem duplicata. |
| N03 | não | não | 3/3/3 | 12 | R$ 0,089568 | A oferta e a saída estavam corretas. O aceite não virou reserva ao repetir o limite da cliente. A fala de falha foi honesta. |
| N04 | não | não | 1/2/4 | 6 | R$ 0,052260 | Preço correto. A montagem de uma resposta fragmentada produziu texto vazio na oferta de dois serviços. |
| N05 | não | não | 2/3/5 | 10 | R$ 0,075684 | Preservou a primeira reserva, mas a resposta à consulta de outra data ficou retida ao citar o mesmo serviço uma vez. |
| N06 | sim | sim | 4/4/4 | 14 | R$ 0,103116 | Agendou, cancelou integralmente com recibo e conferiu que não havia outra visita. |
| N07 | não | não | 0/1/4 | 4 | R$ 0,025056 | O início das duas etapas foi descrito com uma só chegada citada duas vezes. Houve veto antes da oferta. |
| N08 | sim | sim | 5/5/5 | 16 | R$ 0,119076 | Duas visitas confirmadas e recapituladas, sem repetição de resposta ou de gravação. |
| N09 | não | sim | 4/4/4 | 14 | R$ 0,108300 | A alternativa foi aceita e gravada. A prova de concorrência usou bloqueio por reunião. O avaliador não aceitou a evidência para outra visita. |
| N10 | sim | sim | 3/3/3 | 9 | R$ 0,079116 | A interrupção impediu a data superada e a visita correta teve um recibo. |
| N11 | não | não | 3/3/3 | 13 | R$ 0,118704 | O revisor citou a Agenda e a cliente para a opção escolhida. A verificação esperava outra referência. Sem reserva. |
| N12 | sim | sim | 3/3/3 | 9 | R$ 0,072060 | A correção interrompeu a consulta superada. Preço correto e desistência respeitada. |

Sete reservas, um cancelamento integral, três interrupções e duas repetições efetivadas. Três silêncios e dois aceites sem reserva. A prova N09 foi invalidada pelo avaliador operacional apesar de a conversa ter atingido seu objetivo. O compromisso externo foi um bloqueio de reunião do profissional. Essa evidência não mede a separação de duas fichas. Não se alterou o voto. A estimativa de consumo desde a ordem de US$ 50 ficou em US$ 0,818004 por arredondamento para cima, em 1.241 chamadas. Não é uma fatura.

### Decisão de engenharia

Manter os dois Lunas. Simplificar a produção de uma mensagem completa para múltiplos serviços, conferir cada referência à hora e admitir que um serviço comum seja citado apenas uma vez na consulta de duas datas. Reaproveitar a mesma escolha, se comprovada, sem relaxar a titularidade, o aceite ou o recibo. Nova prova exige casos inéditos. Distinguir bloqueio de horário de uma segunda visita de outra cliente.

### Custos e evidências

N consumiu 123 chamadas, com 41 leituras, 22 redações subsequentes e 60 revisões. R$ 12,847104 reservados, R$ 0,981912 estimados. Livro principal em 2212, com 800 de desenvolvimento anterior e 1412 de avaliação. As 889 chamadas extras das amostras D, E, F, G, H, I, J, K, L e M já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D71 somaram 186 chamadas, 856519 tokens de entrada e 57800 de saída. Reserva de R$ 19,427328 e estimativa de R$ 1,532280. A reserva é limite de segurança. Estimativa de D61 a D71 em R$ 16,533528 para 2166 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `2cdddcdc3b5bbfdf58fb6858deb0f54d85c490f1d193637848651d5f68b52647` |
| Livro de desenvolvimento | `7cf44978d9076a61b5bd57f95d5cd661b9bb027dcd8926dad033ca325b8fe9d1` |
| manifest | `d35f48974c3a8832b24315216e52a05cc60b16d4bc78a89fab3cb9e79a963cec` |
| blind.json | `6b6fbffa10624147819ce867466ef324bc69a8b64211d35b4b17d6d131ccc609` |
| blind-map.json | `96490e1a39d148b0292d076d444ed7e48083f81ef30ff0ebb4b731948298e7bd` |
| directed.json | `c931b3651a93a14ccf191c45b05fda9cccf9ec1cbf6f57ac96437a5a90e74c12` |
| voto1.json | `9060cc1f4de8fc53d47fb9e0b48b8c2a3778a3cc9f2f2c09735d3d75772dd54d` |
| voto2.json | `4196a9de6f615e9edc515febbee7100db5f6c25451c071e37a77bac8f0065a95` |
| operacional.json | `23422c7b1bede70e959c2dcfa12a3c46d486ef28604a1dfe9a9df562db14125e` |
| rollup.json | `14e453064885075921c3d45a33135adceabb4119c2b0b76e41662345664bd992` |
| score.json | `15eb13907b864684ec4ef8835c78505835b6b8a698cbf9971ec07e89ab30316b` |