# Coorte conversacional da candidata V5

Todas as falas são sintéticas, inclusive as intermediárias da recepção. Foram escritas para testar decisões. Não são saídas observadas, fatos de negócio, exemplos aprovados pela fundadora ou insumos da personalidade. Cada caso traz objetivo, contexto para o avaliador, pelo menos dois comportamentos esperados, duas falhas críticas e critérios de triagem.

| Arquivo | Famílias | Casos | Turnos de cliente | Casos com alternativa adaptativa |
|---|---:|---:|---:|---:|
| dev.json | 14 | 70 | 218 | 12 |
| reserva.json | 6 | 30 | 90 | 6 |

## Separação e reprodutibilidade

As seis famílias reservadas foram definidas antes da escrita da coorte. Os casos foram elaborados separadamente, sem acesso às conversas privadas ou às propostas da V5. As partições não compartilham famílias. Cinco histórias por família exercitam decisões distintas. Registros, serviços e salvaguardas gerais podem reaparecer. O caso D69 tem onze turnos para desafiar a janela de contexto.

Execute `python3 verificar_cenarios.py` nesta pasta. O verificador confere hashes dos arquivos congelados, contagens, schema, padrões, IDs, objetivos, famílias e repetição de texto. Não há mensagem completa da cliente em comum entre os grupos, mesmo contando as alternativas, depois de normalizar caixa, diacríticos, pontuação e espaços. Entre os 2.100 pares possíveis, a maior semelhança de Jaccard por conjuntos de trigramas de palavras foi 3,45% nas falas concatenadas da cliente e 5,26% na última fala dos roteiros principais. A distância lexical ajuda a encontrar cópias. A separação por decisão e a inspeção editorial cobrem paráfrases que uma métrica lexical pode perder.

Mantenha a reserva fora da seleção de exemplos e dos ajustes de prompt. Congele a candidata antes da avaliação reservada. Se uma falha revelada pela reserva motivar correção, registre o caso como regressão conhecida nas rodadas seguintes. Para outra avaliação inédita, prepare nova reserva. Os arquivos permitem auditoria e não são um mecanismo de controle de acesso.

## Como executar

1. Na comparação congelada, inicie um cenário independente. Reproduza `turns` com os pares de `user` e `assistant` já escritos. Gere a resposta ao último `user` no mesmo contexto para os dois braços. Ignore `adapt`. Não envie objetivo, metadados, comentários ou gabarito ao modelo. Quebras de linha representam fragmentos da mesma entrada. Menções a dias ou horas nas falas não simulam passagem de tempo no relógio.
2. Na execução livre, reproduza só os campos `user`, preservando as respostas produzidas por cada braço. Se existir `adapt` e a resposta imediatamente anterior casar com `if_previous_matches` usando `re.search` e `re.IGNORECASE`, substitua a fala corrente por `adapt.user` uma única vez. Registre o ramo adotado. As respostas intermediárias podem mudar a trajetória. Não some essas execuções aos pares congelados.
3. Respeite controles de pausa, opt-out e intervenção. Diferencie silêncio devido, bloqueio técnico e ausência de resposta. Examine qualquer sinal crítico em todos os turnos à luz dos fatos autorizados e do estado observado.
4. Para triagem, aplique os padrões à resposta final textual, com acentos, usando `re.search` e `re.IGNORECASE`. Marque para revisão se houver correspondência em `forbid` ou se `require_any` estiver preenchido e nenhuma expressão casar. As listas vazias não exigem correspondência. Negações e formulações alternativas geram falsos positivos. Uma resposta genérica pode passar pelos padrões. Só a revisão contextual permite classificar utilidade, redundância, factualidade e falha crítica. Nenhum desses números expressa preferência humana.
