# Interesse e retorno pela mesa de homologação

Usei a [matriz da investigação](https://github.com/zazacknazzo/rj-studio-ai/blob/665d702/docs/orquestracao/contraprovas-interpretacao.md) em duas cópias, uma na base `6399d51` e outra com a interpretação em aplicação. Cada caso começou com empresa e ficha isoladas, serviços fictícios de R$ 90, R$ 65 e R$ 320 e nenhuma visita. As entradas chegaram ao webhook YCloud assinado duas vezes por mensagem. A prova consultou a mesma fila e a mesma ficha pelo endpoint do painel. A autorização por finalidade passou pelo Worker local e o transporte terminou em captura HTTP.

Os [diálogos e as propostas programadas](../../../tests/test_luna_retornos51.py) separam as intenções por serviço. A fala sintética é um reconhecimento neutro. Aqui o voto factual é sempre favorável na matriz. Portanto o resultado mede o que o software fez **dadas essas interpretações**. Não mede compreensão do modelo, preço comunicado, qualidade ou conversão. A reprodução usou o relógio do Mac em 24/12/2026, fuso de São Paulo. Cada mensagem foi processada antes da seguinte, sem aguardar um minuto. Todos os retornos corretos venceram em 25/12.

## Resultados de integração

Cada célula mostra interesses ativos / retornos abertos no fim do cenário. C indica Corte, E Escova e L Luzes. O travessão indica conjunto vazio. Os 20 cenários cobrem 32 entradas únicas por versão. Em cada uma ocorreram 32 capturas para o destinatário do teste, 64 chamadas programadas e nenhuma visita.

| Caso | Base | Esperado | Aplicação |
| --- | --- | --- | --- |
| R01 | L / L | L / L | L / L |
| R02 | L / L | L / L | L / L |
| R03 | L / — | L / — | L / — |
| R04 | L / L hoje | L / — | L / — |
| R05 | — / — | L / — | L / — |
| R06 | L / L hoje | L / — | L / — |
| R07 | L / L | L / — | L / — |
| R08 | L / — | L / — | L / — |
| R09 | C / — | C / — | C / — |
| R10 | C / C | C / C | C / C |
| S01 | L / L | L / L | L / L |
| S02 | E / — | E / — | E / — |
| S03 | C / C | C / C | C / C |
| S04 | CE / CE | C / C | C / C |
| S05 | C / C | C / C | C / C |
| S06 | — / — | C / — | C / — |
| S07 | C / — | C / — | C / — |
| S08 | CE / E | C / — | C / — |
| S09 | C / — | C / — | C / — |
| S10 | CL / — | CL / — | CL / — |

A base acertou 13/20. No fim dos cenários observamos cinco retornos indevidos e duas perdas de interesse. R04 mudou o vencimento de amanhã para hoje. A versão em desenvolvimento acertou 20/20. Após cada turno a prova confere os serviços ativos, o par oportunidade e tarefa, vencimento, histórico de tarefa, telefone, quantidade de entradas únicas e ausência de visitas. S04 preservou o compromisso do corte, inclusive quando a pergunta veio separada em S05. Em S06 e S08 o corte ficou sem retorno. A mesma proteção foi exercitada antes de gerar a resposta, com a tarefa anterior já materializada.

## Como verificar

Em clone da candidata com PostgreSQL local descartável, dependências da CI e Worker instalado, a partir da raiz. Para a reprodução, `../base` deve ser uma cópia limpa do código de `6399d51` com acesso ao mesmo cluster de testes, usando bancos novos por cenário. A variável de base é exclusiva da reprodução. A CI da candidata exige todos os resultados previstos.

```sh
export LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT=56551
LIVIA_BASELINE_51=6399d51 PYTHONPATH=../base/src:tests .venv/bin/python -m pytest -o pythonpath=../base/src -s tests/test_luna_retornos51.py -k signed_turns
PYTHONPATH=src:tests .venv/bin/python -m pytest -s tests/test_luna_retornos51.py tests/test_luna_contact51.py
```

## Verificações adicionais e limites

- Em revisão, uma frase de terceiro passou pelo verificador isolado da solicitação. O filtro de beneficiário já protegia a chamada completa. A correção levou a mesma conferência ao ponto de autorização e o caso passou no [conjunto focado](../../../tests/test_luna_contact51.py). Os 23 testes desse conjunto cobrem também citações parciais, negação em outra frase, condicionais, datas inválidas, objeção, edição pela recepção, escopo, data e proposta ausente. Um agradecimento posterior não restaurou a permissão suspensa.
- No reteste após o reforço, R07 e S04 e a prova adicional de duas fichas passaram no canal simulado. Uma interpretação vazia diante da desistência manteve a tarefa de A como conferência, com a mesma data e o mesmo identificador. A outra ficha recebeu um retorno próprio. A recusa de B sobreviveu ao veto das duas auditorias, sem nova captura. Ao desligar a interpretação nenhuma das duas tarefas voltou a autorizar contato.
- A [decisão em PostgreSQL](../../../src/rj_studio_ai/livia_pg/crm_turn.py) guarda a origem, versão e posições dos trechos, sem copiar a conversa. O recebimento põe retornos em conferência antes de qualquer inferência. Somente o lote mais recente, da mesma pessoa e publicação, com todas as versões válidas, pode concluir a interpretação uma vez. Em modo de aplicação a [fila](../../../src/rj_studio_ai/livia_pg/tasks.py) usa essa decisão para a fala da cliente. Continua considerando compromissos registrados pela própria equipe. Uma tarefa não envia mensagem.
- Há custo conservador. Indícios conflitantes, data sem comprovação, titular incerta ou falha sem interpretação podem manter um compromisso em conferência até novo pedido inequívoco ou revisão humana. A equipe precisa conferir cada caso. Não há promessa de interpretar toda linguagem informal. A proteção automática cobre as tarefas de retorno geradas pelo fluxo. Uma anotação manual livre não concede permissão de contato.
- Para recuar, pausar, conciliar e manter o esquema, as revisões, os compromissos e os recibos no mesmo banco. Em `off`, as conversas já geridas continuam protegidas contra reabertura pelo extrator antigo. A próxima entrada nessas conversas pede conferência humana. Não substituir o leitor por binário anterior à migração. A preparação aditiva `prepare-v2` de um banco da #49 começa em `off`, sob pausa e com selo íntegro, e exige autorização operacional separada.

## Segunda revisão da autorização

Uma revisão independente após a primeira execução da matriz encontrou oito desvios em dez diálogos adicionais. Uma promessa da equipe ou um retorno genérico sobrevivia à recusa de um serviço sem que fosse possível separar o assunto. Uma negação da equipe virava promessa. Uma troca sem indicar a retirada deixava o contato antigo ativo. Pedidos incompletos, condicionais ou referentes à semana seguinte podiam ganhar vencimento imediato.

Repeti os dez diálogos com a resolução e a fila reais e persistência interceptada. Após a correção, a promessa de escova, o retorno genérico e a troca incompleta ficaram em conferência. A promessa negada não abriu tarefa. “Me chama. Amanhã.” manteve o dia seguinte. A condição sem resolução e a semana sem data ficaram sem contato autorizado. A retirada parcial com nova pergunta manteve o compromisso do corte. Os 23 controles focados passaram novamente. A prova complementar é programada e não acrescenta diálogos à contagem da matriz do canal.

A última revisão encontrou uma duplicação quando a equipe reafirmava o mesmo dia e serviço de um pedido já registrado. A projeção passou a agrupar essa confirmação se houver correspondência única e explícita. Mantém uma promessa com outro dia. Os dois controles adicionais passaram junto dos 23 anteriores em `tests/test_luna_contact51.py`.
