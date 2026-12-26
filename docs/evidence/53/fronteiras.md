# Entrada, revisão e saída na interpretação contextual

Base exercitada `558bea76188b9822aa0b8cacaf4ad626f84423ee`. Critério [D33](https://github.com/zazacknazzo/rj-studio-ai/blob/37365774d4ad143ba4a1b0def875e9e07ce011eb/docs/orquestracao/missao-recepcao-agenda.md#4-a-inteligência-e-as-ferramentas). A prova usa clientes fictícias, propostas programadas na fronteira HTTP dos Lunas, banco PostgreSQL isolado e saída capturada. Não houve comunicação externa, chamada paga ou modificação de instalação.

## Primeira divergência

Na base, `turn.required` aplicava padrões de risco do V1 antes de chamar o autor, inclusive no modo contextual. Uma citação de um livro com “está ardendo” encerrava o atendimento antes da primeira leitura. O mesmo acontecia ao negar um pedido de reembolso e ao identificar um acompanhante pela profissão. A mudança de intenção não chegava aos modelos. No esgotamento de tentativas locais ainda era possível produzir uma confirmação pela persona anterior, sem revisão.

A primeira execução de `tests/test_luna_boundary53.py` teve 9 falhas em 14 casos. Sete vinham do filtro, uma da saída de contingência e uma da jornada completa interrompida antes da leitura. Essa contagem inclui riscos reais que precisam chegar ao intérprete para decidir o encaminhamento. Ampliei a prova depois para incluir a publicação incompleta e a disputa entre uma autorização e uma intervenção.

## O que decide cada camada

- A entrada conserva o bloqueio explícito de descadastro do canal, inclusive se vier em uma linha de um lote. Em modo contextual, o restante segue para a leitura. Os padrões da persona V1 e de alteração de horário seguem disponíveis nos modos anteriores.
- O Luna autor assinala a transferência com `handoff`. O revisor pode exigir a parada com `suspend`, inclusive no plano anterior à escrita. A aplicação interrompe o processo diante de qualquer um desses sinais. A falha do modelo também leva à revisão humana. Não há confirmação automática sobre o que a equipe fará.
- Sem catálogo, o adaptador contextual local e o de canal retêm a mensagem e desativam a sugestão legada. Uma tentativa exaurida não pode recorrer ao gerador V1. Os testes desses desvios usam objetos locais e verificam as chamadas de retenção sem iniciar conexão com o provedor.
- O contexto de publicação com catálogo entrega os fatos aprovados e preserva turnos completos dentro do limite. O gerador sintético de exemplos do painel local já estava excluído no modo contextual. A proposta efetiva continua passando por revisão, controle de versão, permissão de entrega e conferência do estado da agenda. Não foi preciso alterar o agrupamento, o transporte ou os comandos de atendimento manual.

## Contraprovas

Na jornada com seis conversas, apenas a menção literária recebeu resposta. A entrada chegou inteira ao autor e ao auditor e o corpo recebido foi o aprovado. Duas situações de sintoma, uma solicitação de pessoa da equipe, uma falha de rede simulada e um comando de descadastro deixaram cinco intervenções ativas. O comando não chamou modelo. Nenhuma delas gerou outra mensagem, visita ou recibo de agenda.

Em mais duas conversas a oferta já tinha sido entregue e o autor propôs a reserva com referência e consentimento válidos. Uma parada veio do autor e a outra do auditor na fase de plano. Cada conversa teve uma transferência, conservou apenas a mensagem anterior à intervenção e terminou sem reserva nem recibo. A ficha não incorporou o nome proposto. A fila não recebeu tarefa de retorno, consulta técnica ou comunicação de reserva.

Na árvore de trabalho sobre a base indicada, com as instruções de intervenção dos dois papéis, 127 testes passaram em 71,10 segundos, sem ignorados. Destes, 18 são os novos casos em [test_luna_boundary53.py](../../../tests/test_luna_boundary53.py). A reprodução exige uma instância descartável de PostgreSQL com as extensões de teste.

```bash
LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia \
  .venv/bin/python -m pytest -ra -o addopts='' -q \
  tests/test_luna_boundary53.py tests/test_luna_review52.py tests/test_agenda_assist.py \
  tests/test_agenda_interruption53.py::test_degradation_does_not_disable_staff \
  tests/test_livia_persona.py tests/test_agentic_surface.py tests/test_pg_turn.py --tb=short
```

## Limites

O reconhecimento do risco e do pedido de atendimento humano depende da leitura contextual. A prova mostra a execução dos sinais de proteção e a ausência de uma saída alternativa sem revisão. Não mede se os dois Lunas reais sinalizarão todos os casos. Uma omissão simultânea permanece possível. A comparação semântica com casos inéditos é separada. O descadastro literal reconhecido pelo canal continua conservador, inclusive quando ocupa sozinho uma linha.
