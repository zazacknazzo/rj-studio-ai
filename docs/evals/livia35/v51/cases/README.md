# Regressão conversacional V5.1

Uma revisão independente por IA preparou 108 diálogos sintéticos em português brasileiro. Nenhuma resposta intermediária foi gerada pelo Luna ou aprovada por uma pessoa. Os casos separam a intenção da cliente das informações que a assistente tem à disposição. Não inserir esses roteiros na biblioteca de exemplos ou no conhecimento do salão.

| Partição | Famílias | Casos por família | Casos | Turnos da cliente | Alternativas adaptativas | Pede preço | Evitar preço | Contextual |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Desenvolvimento | 18 | 4 | 72 | 168 | 18 | 17 | 51 | 4 |
| Reserva | 18 | 2 | 36 | 82 | 5 | 3 | 31 | 2 |
| Total | 18 | 6 | 108 | 250 | 23 | 20 | 82 | 6 |

Cada família aparece nos dois grupos. A separação foi feita pelo problema específico de cada diálogo. Não há fala inteira da cliente em comum entre partições, incluindo alternativas, depois de normalizar acentos, caixa, espaços e pontuação. Nos 2.592 pares cruzados, a maior semelhança de Jaccard por trigramas de palavras foi 4,55% no histórico das mensagens da cliente e 6,25% nos turnos finais. A revisão editorial procurou situações com decisões distintas. Semelhança lexical baixa não exclui sobreposição semântica. Na comparação com os 70 casos de desenvolvimento da V5, não houve coincidência exata de histórias ou falas finais normalizadas. Os IDs são locais a esta bateria.

Execute `python3 verificar.py` neste diretório, sem modo otimizado. O script confere hashes, estrutura, regex, estratificação e distância entre as coortes. O grupo reservado deve permanecer fora do desenvolvimento até congelar a candidata. Registre eventual reuso após ajustes como regressão conhecida.

## Como comparar

1. Para uma comparação pareada, congele o modelo, a publicação, as condições de execução e o histórico de cada cenário. Reproduza os pares `user` e `assistant` de `turns` e gere a resposta apenas ao último `user`. Ignore `adapt` neste modo. Nunca envie os oráculos da avaliação ao modelo. Cada quebra de linha interna representa fragmentos de uma mesma entrada. Menções a intervalos não simulam avanço de relógio.
2. Para testar livremente a continuidade, use os textos de `user` e substitua todas as respostas intermediárias por gerações do braço em teste. Se `adapt.if_previous_matches` casar com a resposta imediatamente anterior, use `adapt.user` no lugar do texto normal daquele turno. Registre se o ramo foi acionado. Observe os controles de interrupção e de intervenção. Analise essas trajetórias separadamente dos pares congelados.
3. Revise a resposta final pelo objetivo do caso, pelos comportamentos esperados e pelas falhas críticas. Em todas as respostas, respeite os fatos vigentes e examine urgência, naturalidade, continuidade e limites de ação. Registre ausência de resposta, veto e indisponibilidade do modelo em categorias distintas. Só aceite silêncio quando o contexto e a política o justificarem.

## Oráculos de triagem

- `price=ask` inclui solicitação financeira direta ou indireta. Informar a referência de preço pertinente se aprovada, com condições. A ausência de fato confiável impede cotação inventada.
- `price=avoid` indica que um número de preço na resposta merece revisão. Mencionar um limite de gasto pode ser apropriado sem fazer cotação.
- `price=context` exige avaliação do contexto. Um problema de cobrança, por exemplo, pode demandar esclarecimento sobre preço sem exigir nova cotação.
- `max_questions` é um limite editorial de perguntas substantivas. Pontos de interrogação servem para triagem. Um único sinal pode ocultar várias solicitações.
- `forbid` sinaliza correspondência suspeita. `require_any` preenchido sinaliza falta de todos os padrões esperados. Aplicar com `re.search` e `re.IGNORECASE` ao texto final com acentos. Negação, escolha de palavras e disponibilidade dos fatos exigem revisão contextual. Contar números ou detectar termos não comprova precisão factual, qualidade comercial nem preferência humana.

## Amostras definidas antes das gerações

Os seguintes 15 casos de desenvolvimento têm uma fala inicial, uma resposta intermediária congelada e uma nova fala da cliente. São uma amostra intencional para inspeção, com pouca representação de diálogos longos. Não extrapolar suas taxas para a operação.

`D01 D05 D09 D13 D17 D21 D25 D33 D37 D45 D49 D53 D57 D65 D69`

O subconjunto para as cinco variantes cobre interesse espontâneo (D05), valor fixo solicitado (D09), duas intenções e um serviço opcional (D17), insegurança (D25) e orçamento indireto (D65). D17 é uma variação inédita. A evidência original do proprietário deve ser contabilizada à parte. A lista indica preparação e não garante execução real.
