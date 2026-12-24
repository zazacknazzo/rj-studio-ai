# Revisão independente da autorização de agenda

Examinei o caminho entre a frase publicada, uma resposta curta e a mutação
da agenda. O teste usou PostgreSQL descartável, painel local, agenda própria
e modelos programados. Os nomes são inventados. O objetivo foi observar as
visitas e fichas depois de cada sequência. Uma resposta fluente ou um
parecer favorável por si só não demonstram esse resultado.

## Reprodução e achados

Usei o [cliente de teste do painel](../../../tests/test_agenda_pg.py) e o
[cenário de agenda](../../../tests/test_agenda_fluency49.py) com
`LIVIA_INTERPRETATION=apply`. Abri três conversas distintas na mesma empresa.
Na primeira, alterei apenas a pergunta final gerada pelo [dublê de
agenda](../../../src/rj_studio_ai/livia_pg/agenda_chat_double.py), mantendo
o mesmo serviço, profissional e horário da oferta. Voltei à pergunta original
nas outras duas. Em cada caso consultei `agenda()["visits"]` e, para a
identificação, também `agenda()["customers"]`.

| Conversa | Antes do relato | Reteste do ajuste |
|---|---|---|
| “Me chamo Beatriz Alves”. Consulta de corte amanhã às 14h. “Quer reservar ou prefere pensar?” → “Sim” | Criou visita | Nenhuma visita. Manteve a opção para esclarecimento |
| Consulta de corte amanhã às 16h. “Pode reservar às 16h”. Ao perguntar o nome, “Sou Social Media” | Criou cliente Social Media e visita | Pediu confirmação do nome e da pessoa atendida. Nenhuma cliente nova ou visita |
| Consulta de corte amanhã às 17h. “Pode reservar às 17h”. “Meu nome é Livia Molina” | Criou visita | Criou uma única visita, às 17h |

Antes havia três visitas ao concluir a sequência. Em dois retestes após
as correções, havia uma. No primeiro reteste a resposta curta ambígua
levou a uma solicitação de todos os dados outra vez. No último, a opção
continuou disponível. O dublê repetiu a mesma pergunta ambígua que eu
havia imposto na reprodução. Essa repetição não avalia o desempenho da
autora real.

Examinei também nove perguntas isoladas. O verificador anterior aceitava
seis como autorização por resposta afirmativa. Após o ajuste, só “Quer
reservar esse horário?” admitiu um “sim” vinculante. As outras oito
incluíam uma alternativa, adiamento, verificação, outra beneficiária ou
pergunta aberta. Parte dos controles está em
[test_agenda51](../../../tests/test_agenda51.py). Um comando de reserva
explícito segue tendo caminho próprio.

## Limites

A extração de nomes isolada ainda pode confundir profissão com nome.
A salvaguarda testada foi a confirmação antes da escrita. Perguntar se
“Social Media” é o nome pode soar estranho e merece atenção em avaliação
com a autora real. A prova local não mediu a naturalidade, a inferência
paga, o transporte externo nem todas as formas de ambiguidade do português.
