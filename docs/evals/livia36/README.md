# Lívia V5.2 · evidência da missão 36

**Candidata para julgamento humano.** A recuperação de preços indiretos melhorou. A leitura cega favoreceu a V5.1 em mais pares. A nova versão ainda perde a intenção de uma pausa e pode interromper uma pergunta simples. Sem recomendação de promoção comercial.

[Decisão e pesquisa](../../decisions/0042-livia-conversacao.md) · [Dados por rodada e por diálogo longo](medidas.json) · [Ordem e votos](votos.json) · [Provas sem rede](offline.json) · [Retomada](../../handoffs/TICKET-36.md)

## O que se mediu

Em 21/12/2026, no Mac, 854 inferências reais em 866 turnos e 326 sessões de ensaio, com 12 intervenções humanas simuladas sem API. Uma chamada em cada turno pago. Não houve erro do provedor nem uso pendente. Houve 38 interrupções após inferência nos controles, 30 falhas de geração e 8 de confirmação, incluindo casos em que o próprio controle errou. Todas custaram e estão incluídas. A soma dos grupos é o lote inteiro. Conversas manuais do aplicativo são separadas e usam o mesmo limite.

**Débito do lote de R$ 1,283556**, confirmado no contador antes de abrir a conversa. Custo médio de R$ 0,001503 por chamada. Modelo gpt-6-luna com esforço low, tier default, saída até 1024 e store false. Uso reportado, [tarifa padrão da OpenAI](https://developers.openai.com/api/docs/pricing) de US$ 0,10 por milhão de tokens de entrada comum, 0,01 de leitura, 0,125 de escrita de cache padrão e 0,50 de saída. Arredondamento para cima por chamada em microdólares e fator conservador do laboratório de R$ 12 por dólar. A fatura e o câmbio efetivo podem diferir. Reservas usam o limite superior de escrita, sem restituir uso incerto. Cobrança única sob transação no contador comum com teto de missão de R$ 3,00 ou saldo disponível menor. O saldo experimental anterior era R$ 6,656908.

- **P** reúne 18 pares independentes. Cada lado tem uma inferência final real, com contexto anterior escrito para o teste quando aplicável. O mesmo lado A foi reaproveitado nas avaliações posteriores. Em D os prefixos não recebem notas artificiais. Este painel não mede os efeitos acumulados da memória.
- **M** usa duas sequências de oito falas fixas com respostas reais no histórico. Mede, entre outras coisas, uma mãe e uma filha que mudam de planos e a preocupação após tintura escura. Intervenções podem encurtar o percurso.
- **H** reúne seis [pautas](reserva.json) de oito ou nove falas congeladas antes da otimização. Três agentes interpretaram as clientes, lendo a saída antes de escrever a fala seguinte. Na abertura as versões A/E/F foram sorteadas por família. São ramificações, sem pretensão de igualdade de prefixos. Depois da abertura são regressões conhecidas. As rodadas check e render repetem falas gravadas, sem adaptação. O conjunto reservado não virou exemplo.
- O caderno privado offline reúne as saídas integrais de todos os grupos, prefixos separados, justificativas da revisão, referências, uso, entrada e proposta normalizada. As reproduções sem rede aparecem anotadas nas saídas originais. Não há raciocínio privado, credencial ou diálogo real de cliente no material.

## Comparação e falhas

| Braço | Mudança principal | Resultado observado |
|---|---|---|
| A | Motor da V5.1, base ba17f6a | Perdeu preços em P3, P4 e P14. Melhor em detalhe visual, pausa e parte das queixas. |
| B | Histórico literal e 40 fatos | Recuperou preços, mas inventou intervalo de retoque e prometeu uma ação. Pouca manutenção. |
| C | B com três exemplos sintéticos | Não demonstrou ganho consistente. Entre três opções com empates na primeira leitura, A apareceu entre as preferidas em 12/18, B em 10 e C em 6. |
| D | B com atualizações de estado na mesma decisão | Mais tokens de saída e custo que B. Manteve o corte para as duas pessoas depois da transferência em M1. Retirada do fluxo ativo. |
| E | Linhas aprovadas para preços | Evitou redigitar cifras em muitos casos. Ainda interrompeu preferências de data e forma de pagamento. |
| F | Referências e voz revistas, depois complemento opcional | Resolveu o preço elíptico e preservou o mínimo. Precisa de montagem e verificação adicionais e ainda perde naturalidade. |

A comparação controlada principal foi B contra C e B contra D. A, E e F também mudam outros fatores. O cache esquentou durante as rodadas e houve processos concorrentes. Não atribuir diferenças de tempo e preço exclusivamente ao prompt. O p95 é o posto superior de 95% das chamadas medidas. Latência do fluxo de laboratório em segundos, não da entrega de uma mensagem por um canal.

| Grupo | Sessões | Turnos | API | Vetos | R$ lote | R$/API | Mediana | p95 | Entrada | Cache lido | Escrito | Saída |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| first-A | 18 | 18 | 18 | 0 | 0,034308 | 0,001906 | 1,4645 | 3,364 | 16301 | 0 | 0 | 2437 |
| first-B | 18 | 18 | 18 | 0 | 0,018828 | 0,001046 | 1,2540 | 4,035 | 21849 | 20009 | 1177 | 2292 |
| first-C | 18 | 18 | 18 | 0 | 0,016620 | 0,000923 | 1,2805 | 1,941 | 23451 | 21522 | 1266 | 1872 |
| first-D | 18 | 18 | 18 | 0 | 0,024768 | 0,001376 | 1,8245 | 3,384 | 26115 | 24038 | 1414 | 3139 |
| first-E | 18 | 18 | 18 | 0 | 0,021648 | 0,001203 | 1,5735 | 2,830 | 25413 | 23375 | 1375 | 2647 |
| first-F | 18 | 18 | 18 | 0 | 0,024516 | 0,001362 | 1,7290 | 3,194 | 26817 | 24701 | 1453 | 3080 |
| dev-A | 2 | 16 | 16 | 0 | 0,035136 | 0,002196 | 1,9160 | 3,593 | 16689 | 0 | 0 | 2509 |
| dev-B | 2 | 13 | 13 | 2 | 0,015396 | 0,001184 | 1,4190 | 1,994 | 17165 | 15301 | 0 | 1873 |
| dev-C | 2 | 16 | 16 | 0 | 0,019008 | 0,001188 | 1,6535 | 2,319 | 22648 | 20256 | 0 | 2267 |
| dev-D | 2 | 15 | 15 | 1 | 0,023976 | 0,001598 | 2,0150 | 2,494 | 23861 | 21210 | 0 | 3025 |
| dev-E | 2 | 16 | 16 | 0 | 0,018708 | 0,001169 | 1,5240 | 2,269 | 24419 | 22000 | 0 | 2179 |
| dev-F | 2 | 14 | 14 | 1 | 0,020208 | 0,001443 | 1,8440 | 2,759 | 22151 | 20342 | 0 | 2588 |
| adaptive-A | 6 | 39 | 39 | 3 | 0,090612 | 0,002323 | 1,9180 | 3,790 | 40337 | 0 | 0 | 6998 |
| adaptive-E | 6 | 38 | 38 | 4 | 0,062736 | 0,001651 | 1,8885 | 3,187 | 59070 | 51134 | 1382 | 7738 |
| adaptive-F | 6 | 28 | 28 | 6 | 0,040776 | 0,001456 | 1,7330 | 3,152 | 44307 | 40684 | 0 | 5229 |
| final-F | 26 | 71 | 71 | 4 | 0,107004 | 0,001507 | 1,9720 | 3,007 | 123260 | 112350 | 1605 | 13255 |
| release-F | 26 | 78 | 76 | 2 | 0,110664 | 0,001456 | 2,0315 | 3,082 | 119981 | 108150 | 1442 | 13768 |
| rc-F | 26 | 76 | 74 | 2 | 0,104136 | 0,001407 | 2,7090 | 5,069 | 125488 | 114537 | 1569 | 12724 |
| ready-F | 26 | 82 | 80 | 0 | 0,116772 | 0,001460 | 3,0060 | 5,088 | 136598 | 125520 | 0 | 14661 |
| check-F | 3 | 21 | 20 | 1 | 0,033768 | 0,001688 | 3,3955 | 4,964 | 34834 | 31380 | 0 | 4288 |
| short-F | 26 | 55 | 53 | 8 | 0,085296 | 0,001609 | 2,0520 | 3,143 | 80687 | 73840 | 1420 | 11244 |
| bound-F | 26 | 81 | 80 | 1 | 0,115656 | 0,001446 | 2,8820 | 4,697 | 136594 | 125520 | 0 | 14476 |
| full-F | 26 | 81 | 79 | 2 | 0,113772 | 0,001440 | 1,6590 | 2,662 | 142018 | 129324 | 1658 | 13687 |
| render-F | 3 | 18 | 18 | 1 | 0,029244 | 0,001625 | 2,0625 | 2,799 | 32900 | 29844 | 0 | 3650 |

first e dev correspondem a P e M. adaptive é a abertura de H. final, release, rc e ready são revisões .2 a .5. A .5 teve mediana de 3,006 s e passou da meta. check é a .6. short (.7) abreviou a voz e provocou oito vetos. bound (.8) proibiu dígitos no complemento, produziu texto corrompido em H03 e classificou sem base um comprimento em H01. As duas foram rejeitadas. full (.9) é o último painel completo. render (.10) é a repetição de três conversas com a montagem entregue. Os nomes dos grupos são identificadores históricos.

## Como ler o julgamento

Os dois revisores de IA viram as respostas em ordem sorteada por par, sem chave. Não desenvolveram o motor. Reviram parte dos exemplos e podem ter reconhecido respostas. O primeiro preferiu a V5.2 em 5 pares, a V5.1 em 9, com 4 empates. O segundo registrou 6, 7 e 5. São 18 pares, não 36. Em votos.json, fim, novo e painel correspondem a .5, .8 e .9. Duas leituras não demonstram significância ou satisfação humana.

- Ambos preferiram F nos casos P1, P3, P4, P13 e P14. Em P13 ambas foram fracas. Uma pediu o teto novamente e a outra não disse que o mínimo de R$ 480 ultrapassava R$ 300. Valores exclusivamente fictícios.
- Ambos preferiram A em P2, P7, P10, P11, P15, P16 e P18. F ainda reabriu tarefa quando a cliente estava no trabalho, repetiu a informação da queixa e trouxe o quadro completo de horários para uma dúvida de sábado. Perguntas dispensáveis em F foram 2 e 0 conforme o leitor, em A uma para cada. Ambos marcaram zero pressão explícita nos prefixos. P11 mostra que essa marcação sozinha não mede atrito.
- Em full, H02 respeitou privacidade e recuperou a tintura, H04 retomou a raiz após dois desvios e H06 não prometeu reparação. H05 sugeriu voltar ao serviço que a cliente corrigiu e repetiu avisos. M1 conservou o corte da mãe após a desistência da filha. As seis famílias adaptativas de full custaram em média R$ 0,012262 cada. Latência mediana de 1,831 s e p95 de 2,886 s em 45 inferências.
- O painel full somou 81 turnos e 79 chamadas, média de R$ 0,001440 e mediana de 1,659 s. As 17 decisões sem complemento chegaram às referências. Houve dois bloqueios indevidos no resumo e no alerta de agenda. Na .10 o pedido enviado permanece idêntico para o mesmo contexto. Reprocessar as 79 propostas sem rede alterou apenas H01/8, H01/9, H03/7 e H05/7. Os 18 pares P permaneceram idênticos. Os bloqueios caíram, a faixa de preços ficou compacta e a negativa de desconto reapareceu. O resumo ainda pode omitir quem vai fazer cada serviço.
- Na .10 com Luna, H01 e H05 chegaram aos respectivos finais gravados e H03 parou no turno 2. A proposta citou o preço correto sem selecionar a linha. Foi retida por falta de vínculo mesmo sendo igual à cotação anterior. O histórico não autoriza o valor. São 18 chamadas dentro de 24 falas planejadas. Mediana de 2,0625 s, p95 de 2,799 s e custo total de R$ 0,029244. Esse recorte não substitui outra rodada inédita.

## Verificação reproduzível

Na raiz com dependências dev instaladas, execute sem rede ou chave comercial.

```sh
python lab/check52.py
python -m pytest lab -o addopts="" -q
for version in V5.1 V5.2
do
  for group in dev reserva
  do
    python lab/trajectory51.py --version "$version" --group "$group"
  done
done
python lab/study52.py F
python lab/conversations52.py A B C D E F
python lab/roleplay52.py H01
PYTHON=../env/bin/python LAB_BROWSER=chrome node lab/browser_offline.cjs
```

685 testes locais e de integração selecionados passaram. Nas regressões anteriores ambas alcançaram 108 finais, com 249 decisões simuladas em 250 entradas, uma transferência e 23 ramificações à parte. Os 45 microcasos e as sondagens adicionais verificam literalidade e fontes no novo fluxo. O navegador verificou dois tamanhos, correções, aprovação local, voto cego, versão, ramos e PARE. Nada disso mede qualidade linguística real.

No Mac com o diário do estudo, python lab/metrics52.py recompõe os números e python lab/recheck52.py reexecuta a montagem sem rede. As rotinas de estudo têm modo de execução pago explícito. Respeitar autorização, nomes inéditos, saldo compartilhado e exclusividade de escrita. Não reprocessar falhas automaticamente nem reutilizar a autorização em outra missão.
