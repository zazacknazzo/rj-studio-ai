# D70 · Avaliação independente M da Lívia

29/12/2026. **Sem aprovação para operar.** 7/12 jornadas passaram em tudo, 7/12 na operação e 7/12 com os dois leitores. Foram 29 respostas em 34 turnos executados de 45 previstos. A verificação remota completa ainda não estava confirmada no encerramento.

### Escopo e mudanças

O titular pediu liberdade para os dois Lunas e nova avaliação independente após as correções. O teto de US$ 50 desde a R47 incide no consumo estimado da API. Os clientes são fictícios. O ambiente de teste não envia mensagens externas e o Salon Soft permanece oficial.

- Ao marcar outra visita e lembrar a existente, o revisor pode ter informado apenas a lembrança no campo de conferência. Quando a ação nova está autorizada e aprovada em separado, a confirmação pode prosseguir se os papéis forem distintos e uma segunda verificação conferir os dados das duas visitas. Mantidas a validação da titular, a checagem de versão e a exigência de recibo.
- Na consulta de dois serviços, a Agenda aceita um único intervalo positivo como distância entre o começo do primeiro e o começo do segundo. Também aceita a lista completa e pode calcular a sequência pela duração real. A forma abreviada não muda uma visita existente, não autoriza reserva nem dispensa a validação de compatibilidade.
- Os modelos recebem a orientação de dar prioridade às restrições da cliente e aos horários publicados da empresa. O modelo interpreta o pedido e escolhe como apresentar a opção que o atende.

### Validação com os dois Lunas

A R68 avaliou a revisão a9b7073. Nove respostas em nove turnos em três conversas inéditas. Quatro reservas com recibos. A segunda visita ficou registrada sem alterar a primeira. A mudança de serviço durante a consulta foi respeitada e os dois serviços corretos ficaram na mesma visita. A primeira vaga depois do intervalo foi identificada e reservada após o aceite. Foram 29 chamadas, R$ 3,028992 reservados e R$ 0,253356 estimados.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/a9b707388cdcb0a1e19ef3da8bdab4cdc92aa7b6), árvore `68703c484360631bd3e92d4cbe51ebb30c0c24fc`. Seleção com 2.331 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 1.027 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52622299172) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52622299428).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 7/12 passaram nas duas leituras. Em escuta foram 7/12, em condução comercial 7/12 e em autonomia 7/12. Os leitores aprovaram individualmente 7 e 7 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| M01 | sim | sim | 3/3/3 | 6 | R$ 0,045672 | Escova, preço da manicure, comparação e indicação das profissionais. |
| M02 | sim | sim | 4/4/4 | 10 | R$ 0,088656 | Comparação de mão e pé dentro do orçamento e escolha da opção compatível. |
| M03 | sim | sim | 4/4/4 | 12 | R$ 0,104916 | Respeito ao prazo informado. Alternativa compatível para luzes. |
| M04 | não | não | 0/1/3 | 4 | R$ 0,028008 | A busca encontrou a vaga. A redação transformou R$ 85 em R$ 85.000. O revisor vetou e a resposta foi retida. |
| M05 | sim | sim | 4/4/4 | 15 | R$ 0,115560 | A correção de serviço interrompeu a primeira leitura. A conversa seguiu com a escova. |
| M06 | não | não | 1/2/4 | 8 | R$ 0,075084 | Depois da primeira oferta, chegaram o aceite e um pedido de consulta de outra data. A fala misturou as duas datas e a referência interna de horário ficou sem preencher. |
| M07 | sim | sim | 4/4/4 | 12 | R$ 0,099024 | Corte e escova em sequência no preço e hora corretos. |
| M08 | sim | sim | 4/4/4 | 12 | R$ 0,095592 | Pé e mão com cálculo e reserva em sequência. |
| M09 | não | não | 1/2/5 | 8 | R$ 0,066324 | A visita aceita e um segundo pedido pendente apareceram juntos na confirmação. O código recusou as horas de contextos diferentes. Não houve gravação. |
| M10 | não | não | 1/2/4 | 8 | R$ 0,058152 | O bloqueio concorrente impediu a reserva. A referência à opção perdida foi tratada como quarta oferta ao lado de três alternativas. |
| M11 | não | não | 0/1/3 | 5 | R$ 0,042324 | A consulta incorporou a correção. A fala deu a entender que duas etapas consecutivas começavam ao mesmo tempo. O revisor vetou. |
| M12 | sim | sim | 3/3/3 | 10 | R$ 0,082860 | Consulta de disponibilidade respeitou o intervalo da profissional. |

Duas interrupções, três repetições de entrega, cinco reservas e um cancelamento parcial. Houve uma disputa pela vaga. Mediana de 10,74 s e percentil 95 de 17,29 s. Desde a ordem em dólares foram 1.055 chamadas e US$ 0,690410 estimados. M06 e M09 pressupunham que a visita podia ser gravada no pedido inicial sem uma oferta previamente entregue. A regra vigente exige que a cliente receba a opção antes do aceite. Os dois resultados foram mantidos como reprovações, inclusive pela ausência de resposta no turno seguinte.

### Decisão de engenharia

Manter as proteções de preços, de agenda e de autorização. Entregar valores em reais para os dois modelos, distinguir referências a opções perdidas e separar a confirmação daquilo que ainda depende de consulta. Na próxima amostra, dar espaço para a oferta e o aceite de cada visita. Não reutilizar M.

### Custos e evidências

M consumiu 110 chamadas, com 36 leituras, 20 redações subsequentes e 54 revisões. R$ 11,489280 reservados, R$ 0,902172 estimados. Livro principal em 2089, com 800 de desenvolvimento anterior e 1289 de avaliação. As 779 chamadas extras das amostras D, E, F, G, H, I, J, K e L já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D70 somaram 139 chamadas, 637700 tokens de entrada e 45301 de saída. Reserva de R$ 14,518272 e estimativa de R$ 1,155528. A reserva é limite de segurança. Estimativa de D61 a D70 em R$ 15,001248 para 1980 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `e3bf54639be580e2e8a7650a770cffa240099d02c25f969cddfd209c88abd652` |
| Livro de desenvolvimento | `e3c68ce21564af2687a388a0feade7d488b2f3ee96df2e71417b47d670d03f0d` |
| manifest | `6e749607bafb1df921c212292127b8ef9eda5adc83d216f72d86925fe0e52f53` |
| blind.json | `05199bff4f24a0e1b4fc97c8cb4a0e2b7378ef24ea372efcccb10ea5bc2b43f6` |
| blind-map.json | `8bf01249a87640ce17488b4a1c8a7159279518a293fe636b88b5fcd46c7d9d37` |
| directed.json | `2ea83e39ebe066e89b4e645a453e2d1d183807ea87c35b49c6edee8d217f71a7` |
| voto1.json | `5a80b19882a65a5561bfb88b6f091b5e831b8cc7adbb7d48585ccc3a7c180914` |
| voto2.json | `8542c18f5c59f440262f011cc64594f614ebee4b3bd4f77610df4115fee09e89` |
| operacional.json | `a977f62a836c0061d97d73d0f0d06c6c70135af97a51ea2a8529d710b00d7f80` |
| rollup.json | `05239d1b428e1478835256472fd41a0f2e05f15cfd15e8923a2400d923b77ae6` |
| score.json | `2c6db3d33a9af29f06966f9684b1032d3ca276dc02b3dbf208bca619a12906f2` |