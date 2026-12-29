# D72 · Avaliação independente O da Lívia

29/12/2026. **Sem aprovação para operar.** 10/12 jornadas passaram em tudo, 10/12 na operação e 10/12 com os dois leitores. Foram 40 respostas em 42 turnos executados de 45 previstos. A verificação remota completa ainda não estava confirmada no encerramento.

### Escopo

O titular pediu preservar a liberdade dos Lunas, corrigir os problemas e validar em laboratório. Pediu a agentes a identificação de limitações do código. Eles trabalharam somente em leitura. A amostra N ficou encerrada, sem substituição de resultados. A O tem casos inéditos. O limite acumulado de US$ 50 desde a R47 permanece. Sem acesso a clientes do salão, uso do WhatsApp ou implantação.

### Mudanças após N

- A recepção escreve uma mensagem livre também quando há várias etapas. O modelo seleciona as opções e pode redigir a fala inteira, sem o campo de fragmentos que produziu o texto vazio. Leituras antigas continuam disponíveis para reprodução local.
- A confirmação pode ser corrigida uma vez após um problema de redação. A cliente continua precisando autorizar a reserva exata. A gravação vem somente após nova revisão e só há entrega de confirmação com recibo correspondente.
- A operação pode citar a Agenda junto com a cliente quando esta aponta a mesma e única proposta entregue. A conferência permite perguntar o nome sem repetir a mesma oferta. A consulta de duas datas diferentes para o mesmo serviço admite o nome do serviço uma vez.
- Ao responder sobre uma vaga entre várias já exibidas, é preciso identificar a opção única. Repetir uma chegada não cria outra vaga. Uma pergunta posterior sem outro horário não deve virar oferta de uma saída como chegada.

### Desenvolvimento com os dois Lunas

| Rodada | Código | Respostas / turnos / previstos | Chamadas | Estimativa | Achados |
| --- | --- | --- | --- | --- | --- |
| R71 | fb46414 | 11/11/11 | 38 | R$ 0,315828 | Três reservas, duas delas com mais de um serviço, e uma remarcação concluída após o aceite. Uma quarta cliente ficou sem reserva após perguntar pelo término. A descrição da vaga foi associada a uma busca e a prova de autorização foi descartada junto com o texto. |
| R72 | c3ef499 | 6/7/9 | 20 | R$ 0,132600 | As duas perguntas sobre saída exatamente no prazo foram respondidas, com aceites e reservas efetivados. A terceira jornada parou na resposta à consulta de uma vaga exata, que aludia ao horário da cliente sem repetir os algarismos. |
| R73 | 3da5422 | 5/5/5 | 16 | R$ 0,110484 | Dois agendamentos com recibo. Uma cliente pediu mudar o início antes de marcar, a outra fechou na primeira oferta. As duas respostas citaram o horário numericamente. A formulação por referência foi comprovada localmente. Em uma resposta, o início e o limite estavam corretos, mas a frase sobre o término ficou pouco clara. |

### Auditoria das limitações

[Os 16 achados e suas evidências](interferencias-d72-54.md). Onze reproduções têm correções nos testes locais. Permanecem em diagnóstico a indisponibilidade com alternativa, a ordem dos serviços para cancelar integralmente, a exigência de saldo após a última revisão, a consulta técnica sem retorno externo e as horas escritas por extenso.

Uma resposta pode fazer referência ao único início pedido pela cliente se a busca atual provar exatamente essa hora na data e no serviço certos. O revisor precisa comprovar a oferta no resultado e citar a cliente. Sem identificar expressões ou escrever mensagens pelo modelo. A referência da R72 passou na conferência local com a proposta e o voto originais, sem nova geração. O resultado oficial da R72 permanece inalterado.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/3da5422274f2858a819af78eff24710e872e5fa4), árvore `f16ba3c2f2d31946ff25454fe0d92274a8e511a4`. Seleção com 2.404 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 1.100 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52629671597) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52629671608).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 12/12 passaram nas duas leituras. Em escuta foram 10/12, em condução comercial 10/12 e em autonomia 10/12. Os leitores aprovaram individualmente 10 e 10 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| O01 | sim | sim | 3/3/3 | 6 | R$ 0,049392 | Comparou as opções e respeitou o adiamento. |
| O02 | sim | sim | 3/3/3 | 9 | R$ 0,081768 | Reviu o limite de saída após mudança de transporte e respeitou a decisão de esperar. |
| O03 | sim | sim | 3/3/3 | 8 | R$ 0,060132 | Reservou a manicure e informou a profissional e a saída quando perguntada. |
| O04 | sim | sim | 3/3/3 | 8 | R$ 0,073224 | Confirmou dois serviços em sequência e na ordem solicitada. |
| O05 | sim | sim | 3/3/3 | 11 | R$ 0,082356 | Respeitou a correção de data, reservou e depois cancelou a escova. |
| O06 | sim | sim | 4/4/4 | 12 | R$ 0,089172 | Manteve a visita na consulta e só mudou de data após o aceite. A última inferência recebeu histórico reduzido. |
| O07 | sim | sim | 4/4/4 | 12 | R$ 0,098172 | Confirmou a manicure mais tarde e manteve o corte na mesma data. |
| O08 | não | não | 1/2/4 | 8 | R$ 0,056700 | Vaga perdida. A revisão da resposta sem autorização de escrita não conseguiu classificar a hora retirada. Ficou sem resposta. |
| O09 | sim | sim | 4/4/4 | 10 | R$ 0,072732 | Preservou a privacidade da colega e confirmou a visita da própria titular. |
| O10 | sim | sim | 4/4/4 | 11 | R$ 0,093180 | Respeitou a correção para luzes e respondeu sobre o término quando perguntada. |
| O11 | sim | sim | 5/5/5 | 14 | R$ 0,123972 | Consultou uma retirada sem executá-la e só cancelou os dois serviços quando solicitado. |
| O12 | não | não | 3/4/5 | 14 | R$ 0,100152 | A primeira reserva permaneceu. O lembrete com data e sem horário da visita anterior bloqueou a segunda reserva. |

Foram 40 respostas em 42 turnos executados. Dez reservas, dois cancelamentos, uma remarcação, três interrupções e quatro reentregas técnicas. Dois silêncios. Os 45 turnos previstos não foram completados. Desde a ordem de US$ 50, o laboratório mediu 1.438 chamadas e estimou US$ 0,94622732. Sem cobrança de WhatsApp neste ensaio. É uma estimativa da API, não uma fatura.

### Decisão de engenharia

Encerrar a rodada e manter a versão em rascunho. O08 requer distinguir a prova pública da vaga indisponível da permissão para gravar, que permanece negada. Em O12 o lembrete precisa poder citar só a data anterior com conferência da visita real. A reprodução em memória passou ao retirar apenas a data do lembrete. Resultados e ações preservados sem reabrir casos.

### Custos e evidências

O consumiu 123 chamadas, com 45 leituras, 18 redações subsequentes e 60 revisões. R$ 12,847104 reservados, R$ 0,980952 estimados. Livro principal em 2335, com 800 de desenvolvimento anterior e 1535 de avaliação. As 1.012 chamadas extras das amostras D, E, F, G, H, I, J, K, L, M e N já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D72 somaram 197 chamadas, 914696 tokens de entrada e 59288 de saída. Reserva de R$ 20,576256 e estimativa de R$ 1,539864. A reserva é limite de segurança. Estimativa de D61 a D72 em R$ 18,073392 para 2363 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `c5c1910d7c309143477daf242bd93fa0ff33c7f25b3f18f177a7c30d4d694a10` |
| Livro de desenvolvimento | `25f2ddfed47a1dea45d6de582eb8a4f13e62fe40214e3d63de947c1a7eeb447e` |
| manifest | `eb98b5b3020600dd9964deb700de789608aad94061f4d1002f3bc382fbcb4ea3` |
| blind.json | `57909b1f1ce6112d28169cc81115f98e21ce4e8018a06dce1df1b1f41632ab97` |
| blind-map.json | `b3cc29be845afa07110dba54aebf6c816dee5c0a872394698cfc0058756a1c2b` |
| directed.json | `1d13e40fb8bc060cde3829f826d94c28652153313f9e9fad46dd0d1ad6f80db7` |
| voto1.json | `1834350507ae085609da4cc74a50269d22a35a997be3000735a289bcb7d668c8` |
| voto2.json | `9ac4d42b4b53b21773d76c2185a0d1b3378746576d10c606640bca084ca23b32` |
| operacional.json | `40fc805e405ff60679f5e06492b9b7786f5cae62b71ba6119a32852b1924c820` |
| rollup.json | `2ecb0493028da7b67ad9780d8cdf9db6631947e5d93adcbb4cf4b56f813422f8` |
| score.json | `3f368e0a94db199ad2d0e45b1ed6650720c20227cc7fcbf157918a462d82064b` |