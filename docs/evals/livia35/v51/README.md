# Lívia V5.1 • avaliação em laboratório no Mac

A candidata do #35 usa Luna, revisão interna RJ-5.1.5. V5 original em 61b197a e V4.2 preservadas. A [causa documentada antes da edição](CAUSA.md) explica por que a voz citada não estava no caminho da V5. Sem autorização para uso comercial.

## O que mudou

- O ramo do laboratório substitui a orientação genérica de orçamento por um único pedido de decisão nativa. Ação e intenção antecedem a fala no schema estrito. O mesmo pedido é medido e transportado. Não há classificador, revisor, retentativa paga ou raciocínio transcrito para a cliente. Continuam as intervenções institucionais. A saudação, a descoberta e a venda não usam réplicas tabeladas.
- A voz e a estratégia são do perfil. Os fatos vêm da publicação da empresa. O recorte descarta preços sem intenção, inclusive nos assuntos recentes, respeita alvo e exclusão e permite retomar uma evidência aprovada que perdeu posição para outro assunto. As palavras de busca da publicação saem do texto de evidência simples. Quando necessário, mantém metadados de consulta e dependência. Só considera somar se a consulta pedir o conjunto e o cálculo do núcleo for aplicável.
- As notas são uma projeção local descartável. Até 32 turnos do mesmo chat, perfil e revisão da publicação, 14 dias ou 2 para o dia da semana. Há origem e validade por observação. A projeção local interpreta coordenação, escopo, hipótese, correções e algumas anáforas em vocabulário fechado. Não replica texto da cliente como instrução. Luna recebe o histórico literal limitado a 12 mensagens, decide a finalidade e pode desconsiderar a hipótese. A primeira prioridade é uma pista, não preferência comprovada. Não há memória global, agendamento ou consentimento derivado.
- Trocas explícitas de valores da mesma tabela podem ser vetadas. Uma cifra da contraproposta só pode ser neutralizada no fim de uma recusa inequívoca com o mesmo número único da cliente. A fala inteira volta às validações. Mínimos admitem variação linguística. Intervenção obrigatória evita inferência. Só há exceção ao gatilho de dano em relato completo de receio claramente passado. Qualquer agravante desconhecido mantém a proteção. A referência factual continua limitada, sem certificação semântica geral.

## Ensaios com Luna

Amostra intencional de desenvolvimento com prefixo sintético congelado, texto final real após os controles. Abaixo, cinco contextos comuns D05, D09, D17, D25 e D65, com uma geração por opção. Houve refinamento entre sondagens. Nas variantes D e E, a apresentação dos fatos e a voz evoluíram. Não é uma estimativa causal isolada. A representa o pedido original da V5. B troca a personalidade. C seleciona conhecimento e preserva a orientação antiga. D muda a decisão com a recuperação ampla. E combina voz, decisão, projeção e seleção.

| Variante | Nota cega de 1 a 5 | R$ por chamada | Mediana local |
|---|---:|---:|---:|
| A • V5 | 3,83 | 0,002467 | 2,227 s |
| B • voz curta | 3,62 | 0,002825 | 1,803 s |
| C • fatos seletivos | 4,07 | 0,002897 | 1,986 s |
| D • decisão na mesma resposta | 4,13 | 0,002544 | 1,968 s |
| E • V5.1 | 4,87 | 0,001954 | 2,114 s |

Na paráfrase com vários interesses, A e B cotaram em excesso, C ainda pediu variante secundária, D e E exploraram o efeito. D também trocou o preço de duas categorias num outro caso. Por isso há checagem factual separada das notas. Inverter a ordem dinâmica teve resultados mistos em quatro tentativas de desenvolvimento. Um turno chegou a 11,268 s. O seletor editorial disparou em 1/108 situações, com uma resposta mais direta no único confronto e uma suposição sobre a química. A cobertura foi insuficiente para ligá-lo. Manter prefixo estável não assegurou economia de cache nesta amostra.

### Comparação ampliada

Dois avaliadores de IA, cada um com uma ordem aleatória independente, sem rótulos, tempos ou custos. Em cada painel houve 45 opções em 15 contextos, incluindo os cinco anteriores. Notas inteiras de 1 a 5. Média simples dos seis critérios e dos dois avaliadores por opção. Um deles preparou os casos e outro avaliou memória, portanto o desenho é cego para versões mas não externo ao desenvolvimento. Nenhum voto humano registrado pelos agentes. Sem inferência estatística, teste de conversão ou previsão de produção. As notas medem percepção, inclusive em respostas de intervenção.

| Critério | V5 | V5.1 |
|---|---:|---:|
| Naturalidade | 3,80 | 4,47 |
| Relevância | 4,20 | 4,87 |
| Condução comercial | 4,00 | 4,83 |
| Concisão e perguntas | 3,97 | 4,80 |
| Continuidade | 4,70 | 4,90 |
| Interpretação | 4,60 | 4,97 |
| Média | 4,21 | 4,81 |

9 ganhos, 4 empates, 2 perdas da candidata (D45, D65). Os dois revisores divergiram sobre horário e margem de gasto. D53 empatou e precisa de maior responsabilização pela queixa. O preço máximo informado em D65 é prudente mas omite o contexto da faixa. D17 e D33 trouxeram preço sem solicitação em A, nenhum desses casos em E. A mediana do texto caiu de 109 para 64 caracteres. Um excesso de interrogações em A e zero em E, uma única interrogação ainda pode incluir duas perguntas. D49 em E usou a política de intervenção antes da API. Nas 15 situações há 14 inferências em E, 15 em A. Não há equivalência entre uma intervenção e uma resposta gerada. Os diálogos e o cadastro permanecem fora de Git. [Medições, notas individuais e contadores](medidas.json).

| Recorte | Chamadas | Total R$ | Média R$ por chamada | Mediana / p95 local |
|---|---:|---:|---:|---:|
| V5, comparações | 15 | 0,038220 | 0,002548 | 2,127 / 3,558 s |
| V5.1, comparações | 14 | 0,027432 | 0,001959 | 2,060 / 3,082 s |
| App RJ-5.1.5 incluindo repetições e par | 24 | 0,046596 | 0,001942 | 1,565 / 4,874 s |
| Todos os ensaios desta extensão | 111 | 0,252912 | 0,002278 | 1,968 / 3,558 s |

As linhas são recortes sobrepostos. O aplicativo inclui refinamentos pontuais da mesma revisão. Custos estimados com uso informado, tarifário local curto e conversão conservadora de R$ 12 por USD, sem afirmar o valor da fatura. Entrada, cache lido, cache escrito e saída no recorte A de 15 foram 20.383, 8.738, 10.907 e 3.307 tokens. No recorte E de 14 foram 12.687, zero, zero e 2.020. Uma chamada por turno elegível no laboratório. Sem Sol, pacote pago ou uso de verba comercial. Cada par explicitamente solicitado usa duas chamadas, uma por braço. Tempo local do confronto vai da submissão medida à finalização, já no app inclui o processamento local. p95 pelo posto superior. Cinco ocorrências de controle durante todos os ciclos, três por eco de limite da cliente, uma por sinônimo de mínimo e uma por confirmação não suportada. Uma resposta em negociação foi taxativa demais antes do ajuste, e outra sugeriu consulta que o laboratório não executa.

## Separação da validação offline

[108 situações inéditas](cases/README.md), 18 famílias, 250 mensagens de cliente e 23 alternativas. 72 desenvolvimento e 36 reservadas. [Números completos](offline.json). Comparação da presença de fato de preço no recorte principal para a última entrada, independente da elegibilidade da chamada. Não equivale a informar preço correto.

| Conjunto | V5 com preço em evitar / pedido | V5.1 com preço em evitar / pedido |
|---|---:|---:|
| Desenvolvimento | 31/51 e 16/17 | 0/51 e 17/17 |
| Reserva na abertura, commit 867e143 | 20/31 e 3/3 | 1/31 e 2/3 |
| Mesma reserva após ajuste | 20/31 e 3/3 | 0/31 e 3/3 |

Seis situações dependem do contexto. A primeira reserva expôs negação de orçamento (R22) e quantia indireta (R34). A segunda medição é regressão conhecida. No app, uma pergunta subsequente sobre o que encarece um serviço também ficou sem o preço na primeira tentativa. Ramificar antes da pergunta confirmou a recuperação das condições após corrigir a continuidade. Não enviar os oráculos ao modelo.

- Em 45 microconversas usadas para desenvolvimento, V5 acertou o conjunto de confirmados em 15 e V5.1 em 45 após ajuste. Indicador extraído, sem nota sobre a resposta. Há testes adicionais de negação, escopo, expiração, preço, veto e risco.
- Os sete braços de preparação (cinco principais, ordem inversa e exemplo) tiveram zero aceitações de seis injeções controladas por situação, 648 por braço, utilizando os controles compartilhados de trials.accepted. Não é auditoria geral. O texto developer estimado pelo codificador local caiu de 1106 para 650 tokens em média no desenvolvimento entre A e E.
- Com transporte falso e rede bloqueada, as duas versões chegaram às 108 últimas entradas. V5.1 fez 249 chamadas fictícias em 250 mensagens e uma intervenção antecipada. A referência fez 250. As 23 ramificações foram exercitadas separadamente com 47 chamadas falsas por versão, com pistas deliberadas onde necessário. A saída neutra desses ensaios não avalia naturalidade.
- A avaliação real do proprietário se limita à reprovação da versão anterior. As gerações novas foram feitas com clientes simuladas e inferências guiadas individuais. O lote automático pago de 108 casos permanece fora do escopo financeiro autorizado.

## Reproduzir e reverter

Seguir o [handoff](../../../handoffs/TICKET-35.md). No Mac autorizado, a pasta privada local é irmã da worktree. O atalho usa lab/control.py e 127.0.0.1 na porta 58767, com uma conversa nova. V5 e V4.2 usam 58765 e 58761. Nunca duplicar o teto, migrar o ledger para trás ou publicar a pasta privada.

Para reverter somente a experiência, abrir uma nova conversa e trocar para V5 ou V4.2, ou executar `python lab/control.py stop` e abrir o atalho original. Os testes ficam no disco. Promoção exige aprovação humana futura da revisão, revisão de segurança e das ocorrências, nova decisão de integração e validação em ambiente autorizado com fluxo de intervenção real. Não copiar diretamente o servidor, chave, dados, fila, diário ou respostas para produção. Nenhuma alteração de WhatsApp, Worker, instalação ativa ou operação comercial nesta entrega.

## Pesquisa aplicada à decisão

A revisão da documentação da OpenAI sobre [Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), [instruções e exemplos](https://developers.openai.com/api/docs/guides/prompt-engineering), [saída estruturada](https://developers.openai.com/api/docs/guides/structured-outputs), [prefixos em cache](https://developers.openai.com/api/docs/guides/prompt-caching), [otimização de acurácia](https://developers.openai.com/api/docs/guides/optimizing-llm-accuracy) e [avaliação comparativa](https://developers.openai.com/api/docs/guides/evaluation-best-practices) motivou testar instruções mais curtas, separar dados variáveis, medir acertos independentemente da validade do JSON e comparar saídas pareadas. O custo vem da [tarifa oficial](https://developers.openai.com/api/docs/pricing) refletida em lab/rates.py. O pedido conciso não gerou leituras de cache no recorte E. Não se adicionou texto para atingir um limiar.

O [estudo sobre engenharia de contexto](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) orientou testar a remoção de distrações. [Clark e Brennan](https://www.cs.cmu.edu/~illah/CLASSDOCS/Clark91.pdf) e o [trabalho de estado de diálogo da SIGdial](https://aclanthology.org/2022.sigdial-1.33/) motivaram separar o entendimento compartilhado, a declaração da cliente e uma hipótese revogável. A [pesquisa sobre escuta em vendas](https://doi.org/10.1016/j.jbusres.2019.04.048) e o [estudo sobre linguagem concreta](https://doi.org/10.1093/jcr/ucaa038) levaram a avaliar se a pergunta responde a um detalhe útil e se a atendente sabe parar. São bases para hipóteses. O resultado local está sujeito a amostra pequena, variação das gerações e julgamento sintético.
