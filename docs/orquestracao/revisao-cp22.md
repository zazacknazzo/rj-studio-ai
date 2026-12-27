# Reserva, conversa e recuperação · revisão do CP22

> **Seguimento experimental.** O [experimento #59](https://github.com/zazacknazzo/rj-studio-ai/pull/59) testa a retirada das duas inferências posteriores à gravação quando a fala já pôde ser auditada. [Fluxo de confirmação em duas chamadas](confirmacao-54.md). Os resultados deste documento pertencem às revisões originais.

26/12/2026 · [Missão #54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) · [PR #58](https://github.com/zazacknazzo/rj-studio-ai/pull/58) · [309e3e3](https://github.com/zazacknazzo/rj-studio-ai/commit/309e3e3b84b3e5d8aa9b042b9415bac815389269) · [Protocolo e evidências do executor](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/docs/orquestracao/homologacao-54.md) · [Passagem](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/docs/handoffs/TICKET-54.md)

**Parecer do orquestrador.** Manter o teste pessoal fechado. A avaliação com os dois Lunas reprovou o [CP20](https://github.com/zazacknazzo/rj-studio-ai/commit/416fe173e9bd81efbf79c5c4125afd6189c3178f). O CP22 tem correções verificáveis e passou na integração. Ainda não foi homologado com os modelos reais. Preservar D33, D37 e D38, a interface e o Salon Soft como agenda oficial.

## O que ocorreu

Conferi o relatório privado do executor, com 81 jornadas ou recortes e 286 turnos em várias revisões. Na amostra independente A, contei 51 turnos processados e 45 respostas capturadas. Dos 51 turnos, 28 precisaram de pelo menos quatro chamadas, incluídas as interrupções. A saída era simulada. Não houve prova de entrega a um aparelho. As 12 jornadas iniciadas permanecem no denominador.

| Casos | Evidência no CP20 | Consequência |
| --- | --- | --- |
| F1 e F8 | A reserva e o cancelamento foram gravados, cada um uma vez. A comunicação falhou depois da gravação. | Conferir o recibo e recuperar só a comunicação. Repetir a operação é indevido. |
| F2, F4 e F9 | Falhas de conexão ou esgotamento do prazo antes da reserva, ao encerrar ou em nova consulta. | Separar a falha técnica de uma decisão ruim dos modelos. |
| F5 e F6 | A resposta pareceu adequada. O CRM atribuiu à titular a iniciativa de outra pessoa ou tratou sugestão da Lívia como desistência da cliente. | Confrontar cada efeito com a pessoa, o serviço e a decisão que lhe deram origem. |
| F10, F11 e F12 | Afirmação sobre o dia inteiro com busca parcial, diferença de preço sem resposta e perda da data e da oferta durante uma interrupção. | Manter as fontes necessárias para decidir, calcular e revisar. |
| F3 e F7 | Reserva e remarcação concluídas. | As duas jornadas passaram de ponta a ponta. |

A avaliação cega aprovou 5/12. Foram gravadas 7/9 reservas previstas. Não se observaram duplicidades ou falsas confirmações de operação. Mesmo se as cinco jornadas afetadas pelo transporte tivessem passado integralmente, as outras falhas limitariam o resultado a 7/12 naquela amostra. Essa conta não estima o desempenho do CP22.

**Voz.** Em F7 a cliente só queria saber qual horário valia. A resposta repetiu o término e a troca anterior. Em F11, a cliente queria saber quanto economizaria e recebeu o preço restante sem a diferença. Avaliar se a resposta resolve a dúvida atual e elimina trabalho da cliente. Não transformar os exemplos em frases obrigatórias.

## Comparação que executei

Usei duas cópias isoladas do código, com os mesmos testes do CP22 e respostas simuladas. O CP20 passou em 37/60 e o CP22 em 60/60. As diferenças se concentraram na proteção do histórico, na comparação e nas decisões do CRM. Os testes foram escritos para esses problemas. Os resultados não medem a frequência dos erros em conversas inéditas.

| Arquivo de testes | CP20 | CP22 |
| --- | ---: | ---: |
| [Contexto das ofertas](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/tests/test_luna_offer_context54.py) | 3/10 | 10/10 |
| [Comparação](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/tests/test_luna_comparison54.py) | 18/21 | 21/21 |
| [Decisões da cliente](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/tests/test_luna_decisions54.py) | 0/13 | 13/13 |
| [Resultado](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/tests/test_luna_outcome54.py) | 7/7 | 7/7 |
| [Comunicação](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/tests/test_luna_reporting54.py) | 9/9 | 9/9 |

Para reproduzir, usar o diretório de testes do CP22, um diretório de código por revisão e o ambiente de dependências de teste. Selecionar explicitamente a origem para que a configuração local do pytest não substitua o código avaliado.

```sh
PYTHONDONTWRITEBYTECODE=1 LIVIA_PG_TEST=0 LIVIA_WORKER_TEST=0 \
PYTHONPATH="$REVISAO/src:$PWD/tests:$PWD/checks/livia" \
python -m pytest -c /dev/null -p no:cacheprovider -q \
  tests/test_luna_offer_context54.py tests/test_luna_comparison54.py \
  tests/test_luna_decisions54.py tests/test_luna_outcome54.py tests/test_luna_reporting54.py
```

Também conferi os registros da [CI do CP22](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52023517270). Foram 1.255 aprovações em PostgreSQL sem exclusões, 3.795 offline com 92 condicionais pulados e 20 de protocolo. A [recuperação no Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52023517277) passou. Há sobreposição entre suítes.

## Recomendação para a próxima rodada

1. **Recuperação antes de novas despesas.** No [adaptador](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/src/rj_studio_ai/providers/openai.py#L146-L202), prazos diferentes chegam à mesma categoria de erro. Medir a etapa da falha, o tempo restante, a distinção entre conexão, escrita, leitura e prazo local, a existência de recibo e o estado de envio, sem conteúdo privado. Não atribuir a causa a um provedor sem evidência.
2. **Reduzir a dependência de novas inferências após a gravação.** Provar em ambiente descartável que a intenção de comunicar o resultado sobrevive a falha e reinício. Reconciliar o estado da visita, a entrada mais recente, o controle humano e a entrega. Se houver recibo e ainda for seguro responder, recuperar somente a comunicação. Se a entrega for incerta, preservar a pendência até conciliação. Injetar falhas antes e depois da gravação e na entrega. Confirmar ausência de duplicações na Agenda e no canal.
3. **Retestes dirigidos se autorizados.** Usar variantes inéditas de F5, F6, F10, F11 e F12, interrupções e os casos de recuperação. Comparar a conversa, os dois pareceres, a ficha, os recibos, o painel e a saída em cada turno. Se persistirem perdas de contexto, testar uma representação compacta de ofertas, orçamentos e pendências vinculada às fontes. O Luna continua decidindo o significado. Evitar adicionar regras por frase ou aumentar indiscriminadamente o histórico.
4. **Avaliação final.** Congelar código e publicação, preservar a amostra B lacrada até essa etapa e aplicar a rubrica independente original no mesmo SHA da CI. Reportar também as falhas. O aceite do proprietário e a confirmação para iniciar a janela pessoal permanecem separados.

## Limites

O executor contabilizou 800 chamadas de desenvolvimento e 163 de avaliação. Estimou R$ 6,429804 nas 955 com métrica e manteve R$ 0,504060 reservados nas oito sem métrica. A fatura pode diferir. Restam 237 chamadas exclusivamente para avaliação final.

**Extensão pendente.** Até 400 chamadas adicionais de desenvolvimento, reserva máxima adicional de R$ 41,7792 e estimativa informada de R$ 2 a R$ 4, até 31/12/2026. Este parecer não concede autorização. Sem compras, recargas, uso de verba pessoal, envio externo ou alteração de produção.
