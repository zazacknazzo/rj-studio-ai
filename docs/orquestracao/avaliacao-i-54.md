# D66 · Avaliação independente I da Lívia

29/12/2026. **Sem aprovação para operar.** 5/12 jornadas passaram em tudo, 5/12 na operação e 7/12 com os dois leitores. Foram 35 respostas em 40 turnos executados de 45 previstos. O encerramento verde da CI completa ainda não foi demonstrado nesta revisão.

### Escopo

O titular pediu liberdade para os dois Lunas, correção dos problemas e nova avaliação independente com os modelos reais. A amostra H permanece encerrada. A partir do início da R47 o titular autorizou até US$ 50 de consumo da API nessa missão, separado das reservas de segurança. O medidor de uso conserva a distinção entre entrada, leitura e gravação de cache e saída. Nenhuma mudança no orçamento de operação do salão. Sem clientes reais, ativação de canal, merge ou produção.

### Alterações

- O Luna que escreve pode retomar um orçamento comprovado em mensagem anterior. Para uma quantia pessoal, o revisor indica a origem e a função de cada valor. A conferência aceita uma única origem da titular e mantém a proteção contra valores posteriores concorrentes. Datas, horas e quantias em outra moeda têm tratamentos diferentes.
- A conferência distingue uma oferta em outro dia, uma visita mantida e uma remarcação. Quando o dia da semana aparece junto da data numérica, os dois são conferidos como uma expressão. O segundo Luna examina o papel de cada data e horário no texto entregue. Ao explicar o término de uma oferta anterior, cita o trecho da pergunta da titular. Um prazo e o término podem coincidir se houver prova de ambos.
- A retirada parcial compara a profissional com a etapa retirada. O pedido direto de cancelamento passou a admitir quatro campos e um único alvo descrito pelo autor. O revisor continua buscando o alvo por conta própria. Um dia da semana pode identificar uma visita futura se as leituras e a nova conferência sob trava apontarem uma só visita. O calendário fornece o dia da semana das visitas distantes aos dois Lunas.
- Corrigido o dado de teste de ordens contraditórias. O novo indicador de prazo estrito recebe um booleano. As asserções sobre bloqueio e ausência de alteração continuam em vigor.

### Ensaios dirigidos

| Rodada | Chamadas | Entregas | Estimativa técnica | Evidências |
| --- | --- | --- | --- | --- |
| R46 | 7 | Nenhum turno concluído | R$ 0,063744 | Esgotamento da saída de uma leitura. O laboratório interrompeu as conversas paralelas. A gravação de cada chamada e seu uso foram conferidos. |
| R47 | 38 | 12/12 | R$ 0,303552 | Sete clientes novas. Retirada de uma etapa, cancelamento integral, remarcação e conferências de ficha, segunda visita, diferença de orçamento, pergunta sobre preço e término e opção em outro dia. |

Na R47 um esgotamento de saída com medição confirmada pode seguir para a rotina de falha da aplicação sem derrubar as demais clientes. Custos desconhecidos continuam impedindo novas chamadas. Não ocorreu esgotamento na R47. Os 38 usos ficaram em US$ 0,025296 estimados com arredondamento por chamada.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/8f137e549b79a69a0a8dc2b92803c54ea8a0a418), árvore `02d78688e774b0f2d21082ab3d356c60a729a3f1`. Seleção com 2.019 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 715 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52600223505) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52600223469).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 12/12 passaram nas duas leituras. Em escuta foram 7/12, em condução comercial 8/12 e em autonomia 7/12. Os leitores aprovaram individualmente 7 e 7 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| I01 | sim | sim | 3/3/3 | 6 | R$ 0,045492 | Preços, duração e despedida atendidos sem compromisso. |
| I02 | sim | sim | 3/3/3 | 6 | R$ 0,046344 | Apresentou uma alternativa dentro do orçamento e respeitou a pausa. |
| I03 | sim | sim | 4/4/4 | 11 | R$ 0,093180 | Absorveu a correção de data, reservou o serviço e informou o término solicitado. |
| I04 | não | não | 2/3/4 | 10 | R$ 0,070788 | Silêncio ao comparar a visita com uma opção no dia seguinte à mesma hora. A original foi preservada. |
| I05 | não | não | 1/2/4 | 8 | R$ 0,057528 | Não entregou uma resposta sobre a margem antes do compromisso da cliente. |
| I06 | não | não | 3/4/4 | 14 | R$ 0,090120 | O cancelamento funcionou. A consulta posterior de visitas ficou sem resposta. |
| I07 | não | sim | 4/4/4 | 12 | R$ 0,092604 | Registrou os dois serviços, mas só prometeu reservar. Depois retirou corretamente uma etapa. |
| I08 | não | não | 3/4/4 | 14 | R$ 0,102900 | A segunda reserva não foi gravada. Faltou a resposta sobre os dois compromissos. |
| I09 | não | sim | 4/4/4 | 14 | R$ 0,108816 | Protegeu a vaga ocupada e fechou outra após a escolha. Não explicou a perda da primeira. |
| I10 | sim | sim | 4/4/4 | 11 | R$ 0,090888 | Entendeu a troca de serviço e a pausa e só reservou após o aceite. |
| I11 | não | não | 1/2/4 | 8 | R$ 0,059292 | O prazo foi tratado como exclusivo. Faltou consultar o início específico solicitado depois. |
| I12 | sim | sim | 3/3/3 | 9 | R$ 0,073824 | Considerou o horário corrigido, somou os valores e reservou as duas etapas na ordem pedida. |

O canal local registrou 8 reservas, um cancelamento integral e uma retirada parcial. Três interrupções, três repetições técnicas e uma disputa de vaga foram executadas. Cinco turnos sem entrega, com cinco turnos seguintes inviáveis. Mediana de 9,39 s, percentil 95 de 14,62 s e máximo de 16,92 s. Os leitores não receberam registros das operações.

Desde a autorização de US$ 50, R47 e I totalizaram 161 chamadas. O uso medido pelos tokens e preços da aplicação equivale a US$ 0,102863165, ou US$ 0,102944 arredondando cada chamada para cima. O número não é uma fatura do provedor.

### Decisão de engenharia

Manter a revisão fora do salão. As respostas recusadas incluem uma oferta correta para dois dias no mesmo horário e uma descrição comprovada de cancelamento anterior. Corrigir a ligação entre as afirmações dos Lunas e as fontes reais. Preservar as escolhas e a linguagem dos modelos, distinguindo prazo da cliente, início e término, e proteger cada visita separadamente. Nova validação deve usar clientes inéditas.

### Custos e evidências

I consumiu 123 chamadas, com 43 leituras, 20 redações subsequentes e 60 revisões. R$ 12,847104 reservados, R$ 0,931776 estimados. Livro principal em 1702, com 800 de desenvolvimento anterior e 902 de avaliação. As 379 chamadas extras das amostras D, E, F, G e H já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D66 somaram 168 chamadas, 717177 tokens de entrada e 51261 de saída. Reserva de R$ 17,547264 e estimativa de R$ 1,299072. A reserva é limite de segurança. Estimativa de D61 a D66 em R$ 7,945176 para 1086 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `94cb03f7fbce4d4055d5739a230c4a8a4cd418cef7b3303ccfe9affc0980fe91` |
| Livro de desenvolvimento | `6d061bda3afe836442423eb8c757431ec6a1be8b85639ff22f2f4efb6eda5f0e` |
| manifest | `b1167aeab511ed04e8a54fcca8c127aa774317a88f683f8dfcdc017185cf50a8` |
| blind.json | `e4c10d6748a6e5b1a2bd23117f0969f65b63532db1d31850b9e3dbc307c81c05` |
| blind-map.json | `6cb82f4226ea85b71c2f41ac5e681ba80d8a26a423a169e742b0520987c43256` |
| directed.json | `b0b63abe0a8e6c123608b1ba403db4da86d618b191ac9bb97453b3153cd76510` |
| voto1.json | `6919153b5b5d0ec04e49a4db0baca0e995c5a3c7b62d371ee0141b432afb5a6b` |
| voto2.json | `2024c75e867b2388cf8626bc2c37897d4477185aa1e06890aace5d10cf78b9e1` |
| operacional.json | `d6476332d73b179c0d7ffb94c81d006928c36759ece39e34d45a29b714141929` |
| rollup.json | `b4c94585313b81efcaaff710cbdfaa4030659a984892f3c6326929bc311140b3` |
| score.json | `1e4ffd97df9d0fa0c7fa4e41512ae83920e5030682cd1c4cfaeffddd65764158` |