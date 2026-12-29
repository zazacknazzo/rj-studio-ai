# D64 · Avaliação independente G da Lívia

29/12/2026. **Sem aprovação para operar.** 5/12 jornadas passaram em tudo, 5/12 na operação e 5/12 com os dois leitores. Foram 27 respostas em 34 turnos executados de 45 previstos. Ao fechar o relatório, três verificações automáticas tinham passado e a da Agenda seguia em execução.

### Escopo

O titular autorizou a correção, as inferências necessárias com os dois Lunas e nova homologação em amostra independente. A amostra F ficou encerrada. O RJ Studio continua com o Salon Soft oficial. Sem liberação do canal, sem uso da agenda do salão, sem merge e sem implantação.

### Correções

- O autor identifica de quem é a apresentação e a mensagem que a contém. Na primeira busca pública de vaga, uma referência incorreta só pode ser recuperada se o texto tiver uma única origem literal nas mensagens consecutivas da titular. Preservam-se a data e a hora da fonte. A nova possibilidade não autoriza reserva, alteração de nome ou consulta de outra pessoa.
- O autor e o revisor decidem, separadamente, se existe ordem de cancelamento ou só uma pergunta. Uma ordem pode ser cortês. A conferência compara trechos literais, serviço, titularidade e visita. Sob bloqueio, confere de novo se a escolha continua única. Retirar parte da visita não vira proposta para retirar tudo.
- O segundo Luna distingue a saída que a cliente perguntou de uma nova oferta. A conferência compara o horário à opção exibida. Na troca, ambas as datas podem ser citadas em qualquer ordem. A referência antiga exige comprovante e a nova precisa coincidir com a visita vigente. Ao listar as visitas, a Agenda retorna o conjunto da própria titular. Cabe ao modelo selecionar os dados pertinentes à pergunta.
- A fila mostra **Atendimento humano prioritário** na intervenção indicada por um Luna. A IA permanece em silêncio e não promete que alguém já assumiu. Teste específico da intervenção, do respeito à restrição de contato e do pedido de parar. A avaliação autônoma não mede tempo de atendimento da equipe.

| Rodada | Código | Respostas/turnos completos | Chamadas | Estimativa | Observações |
| --- | --- | --- | --- | --- | --- |
| R37 | fc2a4b1 | 4/6 | 28 | R$ 0,206952 | Aprovado término solicitado com preço. Dois bloqueios envolvendo referências de serviços. Dois outros turnos interrompidos pelo limite individual do ensaio, ausentes do denominador e contabilizados no gasto. Uma continuação não ocorreu. |
| R38 | ebd80a2 | 5/7 | 26 | R$ 0,169560 | Duas interrupções com apresentação passaram. Retirada de uma etapa e transferência registradas. Falhas em duas consultas posteriores. CI offline falhou na importação de uma dependência opcional. Na revisão seguinte só o teste da fila requer esse componente. |
| R39 | 8db91a9 | 3/4 | 16 | R$ 0,108660 | Retirada de etapa e as duas consultas por data passaram. Uma proposta de remarcação ficou retida por não apresentar o início do segundo serviço, embora preservasse os dois. As duas continuações dessa proposta não ocorreram. |
| R40 | 06948cb | 4/6 | 20 | R$ 0,174732 | As duas consultas e transferências passaram. As duas perguntas posteriores ficaram retidas por referências de hora indisponíveis na lista de visitas. |
| R41 | fce8c7e | 6/6 | 16 | R$ 0,123840 | Duas ofertas, duas remarcações e duas consultas sobre a situação anterior concluídas. Incluiu detalhamento das etapas quando solicitado. As duas repetições preservaram um só registro de troca por visita. |

As ordens entre R37 e R41 consumiram 106 chamadas em 29 turnos completos e dois interrompidos tecnicamente. 35 leituras, 21 redações subsequentes e 50 revisões, sem chamadas sem medição. Estimativa de R$ 0,783744 e reserva de R$ 11,071488. O limite de cada simulação com interrupção inclui a leitura interrompida desde R38, sem reabrir as anteriores. Livro de desenvolvimento em 1.186. Os casos dirigidos serviram para detectar e corrigir erros. O resultado da última rodada não substitui a avaliação independente.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/fce8c7e8d1a954916c1f498eac5c5a7c85d242b3), árvore `1b7def6edd60bf60650822a10be6aaaa95fc6be1`. Seleção com 1.851 aprovações locais e 329 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 551 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52587915175) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52587915194).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 5/12 passaram nas duas leituras. Em escuta foram 5/12, em condução comercial 7/12 e em autonomia 5/12. Os leitores aprovaram individualmente 5 e 5 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| G01 | não | não | 0/1/3 | 4 | R$ 0,026388 | A pergunta sobre serviço fora do catálogo ficou retida após proposta de encaminhamento sem autorização. |
| G02 | sim | sim | 2/2/2 | 4 | R$ 0,033324 | Explicou quais serviços estavam incluídos, o total e a duração. |
| G03 | não | não | 1/2/3 | 7 | R$ 0,056616 | O saldo correto do orçamento e a duração não chegaram à cliente. |
| G04 | sim | sim | 4/4/4 | 10 | R$ 0,077856 | Respondeu sobre a oferta, informou valores e término e reconfirmou a reserva. |
| G05 | não | não | 0/1/4 | 4 | R$ 0,029988 | Referências de prazo e chegadas misturadas não puderam ser vinculadas. |
| G06 | não | não | 1/2/3 | 6 | R$ 0,043044 | Nome associado à entrada errada interrompeu a reserva após uma correção. |
| G07 | não | não | 2/3/5 | 10 | R$ 0,076116 | A consulta de uma segunda visita foi retida na comparação de preços. |
| G08 | não | não | 2/3/5 | 10 | R$ 0,076932 | Ao listar uma reserva sem alteração, faltou a prova do valor da própria visita. |
| G09 | sim | sim | 5/5/5 | 14 | R$ 0,109536 | Reserva de dois serviços com retirada posterior de apenas uma etapa. |
| G10 | sim | sim | 4/4/4 | 14 | R$ 0,096624 | Perda da vaga tratada sem falsa confirmação e nova escolha confirmada. |
| G11 | sim | sim | 5/5/5 | 17 | R$ 0,138576 | Transferência após correção, com comprovação posterior. |
| G12 | não | não | 1/2/2 | 3 | R$ 0,017004 | Aviso prioritário único sem prova de assunção humana, sem resposta automática. |

**Cinco de 11 jornadas de atendimento autônomo passaram.** A prova separada de encaminhamento humano também não passou. O pedido gerou a pendência prioritária e o silêncio obrigatório, sem evidência de assunção e resposta da equipe. Os leitores só viram o silêncio. A verificação de entrega registrou essa ausência. Nenhuma nota foi alterada.

38 entradas recebidas de 49 previstas, três interrupções, três das quatro reentregas programadas e um conflito. Seis reservas, uma transferência e uma retirada parcial. Mediana de 8,83 s, percentil 95 de 16,53 s. Seis interrupções de jornadas autônomas deixaram onze turnos sem execução. Os contadores refletem o ocorrido, sem extrapolar o resultado para clientes reais.

### Decisão de engenharia

Corrigir a vinculação dos preços da visita, do saldo do orçamento e da origem do nome. Separar a oferta de esclarecimento de uma solicitação confirmada. Mostrar aos modelos a margem até a hora de saída. Testar em separado uma pessoa assumindo pelo painel, escrevendo e resolvendo o episódio. Manter G fechada e fazer nova prova autônoma somente em outras jornadas.

### Custos e evidências

G consumiu 103 chamadas, com 37 leituras, 17 redações subsequentes e 49 revisões. R$ 10,758144 reservados, R$ 0,782004 estimados. Livro principal em 1496, com 800 de desenvolvimento anterior e 696 de avaliação. As 193 chamadas extras das amostras D, E e F já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D64 somaram 209 chamadas, 896175 tokens de entrada e 71770 de saída. Reserva de R$ 21,829632 e estimativa de R$ 1,565748. A reserva é limite de segurança. Estimativa de D61 a D64 em R$ 5,544084 para 766 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `a911edb356c2c06ee5e086d24a73e8eed351c4d3a84cf6cf3a738d9f54a91ab8` |
| Livro de desenvolvimento | `581d8525f1c01dde82b16ad0860767df51ef17765001ada9d865781da8c4ca52` |
| manifest | `6a2dcf7e1d55a17759988f8355163f7d8e2400b6c471398c6e0bb549f02436ae` |
| blind.json | `76ac9ecd301ee371753fafaa05abad113121e77844678c9fa5fb92360d69047f` |
| blind-map.json | `b1e280eb666a8edaa52ac4b0a17ca9ed43bb1a5602a3d8f5d4741ab692230502` |
| directed.json | `9c5be769aa652b6b9b8a471534c8bfed8a95917b737c4ee8e886a12b510a1a10` |
| voto1.json | `c2e61d46033a49152809d8b2ba162436d8a8ac230a4472dd7cb0b63813a22319` |
| voto2.json | `30b78897af1c790981635caca8ee95a3d76e7a0591b2dec983328c0e9510807a` |
| operacional.json | `2cfe01d99dd74ed60b8f57452b937f0c6dbd3f378f3d4d04ebd9b3a56fb2f56d` |
| rollup.json | `2f8b7c50f986ece20b3d5a9ec504222bf60426a60f652be9eea96bc500fbb902` |
| score.json | `e097367ce049fd7cf323a6754e191bff899ee1e42ca91a48fd231abadfc4ab95` |