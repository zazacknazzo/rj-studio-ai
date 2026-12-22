# Medição factual da Lívia C · #42

A prova verifica se o produto contabiliza o que aconteceu em cada turno.
Todas as falas, avaliações e falhas desta prova foram preparadas em teste.
**Nenhuma chamada externa, nenhuma avaliação do proprietário.** As proporções
abaixo descrevem a massa de teste e não estimam a qualidade de nenhum modelo.

## Como reproduzir

No ambiente de desenvolvimento do repositório, execute

    .venv/bin/pytest -s tests/test_luna_measurement.py

O teste executa o mesmo [núcleo](../../../src/rj_studio_ai/livia_pg/luna.py)
com uma função local que simula geração e auditoria. Confere os pedidos para
gpt-6-luna com armazenamento desabilitado, limita a sequência a duas ou quatro
chamadas simuladas, confere a saída e imprime somente agregados. Falha em
qualquer divergência nos contadores esperados, alteração da proposta aceita
ou uso da resposta retida como acerto.

[Casos e fontes sintéticas](../../../tests/luna_cases.py) adaptam os diálogos
de orçamento, foto indisponível, manutenção e amigas de
[test_pg_pilot](../../../tests/test_pg_pilot.py), com paráfrases inéditas.
Cada caso se identifica pela chave do cenário e índice da mensagem de 0 a 3.
Há 25 temas, cada um com quatro mensagens distintas e quatro propostas
classificadas previamente com base nas referências do tema e no diálogo.
Na ordem, fato comprovado, contradição, alegação sem prova e preferência
sem alegação. A classificação pertence apenas à frase sintética específica.
Para avaliar outras respostas, confira novamente as fontes.

[Respostas do auditor simulado](../../../tests/test_luna_measurement.py)
incluem erros deliberados. Em `agenda/2`, por exemplo, uma vaga inventada passa
sem alegação registrada. Esse caso grave sintético verifica o alerta e a
cobertura. A prova não estabelece recorrência de falha real.

## Registro da simulação no Mac

| Indicador | Casos |
| --- | ---: |
| Originais com erro | 50/100 |
| Contradição e falta de prova na original | 25/100 e 25/100 |
| Originais com alegações e cobertura do auditor nessas respostas | 75/100 e 74/75 |
| Erros detectados e erros que passaram na primeira auditoria | 48/50 e 2/50 |
| Originais corretas bloqueadas | 1/50 |
| Correções geradas e erros corrigidos com saída aceita | 49/100 e 45/48 |
| Erros que passaram na reauditoria e falsos bloqueios | 1/2 e 1/47 |
| Retenções para revisão humana e falhas técnicas | 2/100 e 0/100 |
| Saídas aceitas com erro | 3/98 |
| Contradição e falta de prova na saída aceita | 2/98 e 1/98 |
| Texto idêntico à proposta aceita no núcleo | 98/98 |

Na primeira execução, p50 de 0 ms e p95 de 1 ms nos 100 turnos locais,
com custo total e médio por turno de R$ 0. Os percentis variam conforme o
computador e arredondam para milissegundos. O teste não mede o tempo de rede.

## Revisão independente

Considere a versão e os fatos disponíveis **naquele turno**, o que a pessoa
disse e o que o sistema de fato fez. Classifique a primeira proposta e,
quando houver, a correção de forma independente, antes de consultar o voto.
Use `incorrect` para qualquer contradição material, `unsupported` quando
faltar prova sem haver contradição, `correct` quando todas as alegações
forem verdadeiras ou não houver nenhuma. Mantenha `unknown` se não puder
julgar. Indique em `claims` se há alegação material na primeira proposta.
Aparência, tom e estratégia não entram na avaliação. Sinalize de imediato
erro grave em `severe` e leve o evento à decisão do proprietário em canal
privado, sem transcrever a conversa em tickets públicos.

[report](../../../src/rj_studio_ai/livia_pg/metrics.py) recebe um diagnóstico
por turno. Separa as origens `simulation` e `real` e usa por padrão as avaliações
do proprietário. A prova usa uma população separada, `reviewer="fixture"`.
A medição reaproveita a primeira proposta existente. Os denominadores das taxas
de erro incluem apenas respostas avaliadas independentemente. Erro reúne
contradição e falta de prova. A detecção e os falsos bloqueios exigem também
um voto válido. A cobertura informa em quantas propostas com alegação o
auditor registrou pelo menos uma, sem inferir completude de cada trecho.
Uma correção só resolve o erro se a saída for aceita, preservada e avaliada
como correta. Se a saída divergir do texto aprovado, não herda a avaliação.
Uma resposta retida nunca participa da taxa final.

Sem denominador, a taxa fica indefinida. Divulgue as contagens com cada
proporção e trate amostras pequenas ou selecionadas como inconclusivas.
Percentis usam o posto inteiro superior entre turnos cronometrados. Cada
turno inclui todas as etapas, mesmo quando retido. Custos são milionésimos
de real. Uma cobrança desconhecida mantém total e média indefinidos e separa
o subtotal conhecido. Não há evidência de desempenho real nesta rodada.
