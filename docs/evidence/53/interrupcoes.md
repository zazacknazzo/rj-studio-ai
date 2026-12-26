# Interrupções, disputa de vaga e comunicação

Revisão independente da #53 em 26/12, com [testes reproduzíveis](../../../tests/test_agenda_interruption53.py).
As entradas passam pela API de homologação, com o mesmo executor, PostgreSQL e
fila da instalação local. Os eventos de correção na fronteira da entrega usam
o adaptador de entrada diretamente. Doze casos exercitam a aplicação e cinco verificam o limite da exceção de
preferências. Os dois papéis têm saídas programadas na
fronteira HTTP. Não há chamada paga nem provedor de mensagens. Os testes usam
dados fictícios e não avaliam naturalidade.

Em um banco PostgreSQL descartável com o usuário de provisão do piloto, execute
com LIVIA_PG_PORT apontando para esse banco.

    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda_interruption53.py

## Falhas que apareceram durante a revisão

1. Após um veto final, a recepção podia assumir, resolver e devolver. A visita
   continuava visível, mas a prova da operação desaparecia junto com a oferta.
   Um teste que só inspecionava a visita passou. A exigência adicional de ver
   o recibo anterior no contexto falhou. Agora o servidor procura o recibo no
   diário anterior da mesma conversa, titular, publicação e versão cadastral.
   Confere de novo a versão da visita e separa o aceite do transporte.
   A consulta do recibo abrange as últimas 24 horas. Ela não restaura opção,
   consentimento, mensagem ou tentativa de envio. A visita atual continua
   consultável independentemente do prazo dessa prova.
2. Um erro SQL após inserir uma preferência derrubou o processamento local,
   apesar da visita já registrada. A nova transação parcial preserva a reserva
   e reverte apenas a anotação opcional, com indicação no CRM e tarefa de
   conferência sem conteúdo privado. Só se aplica a erros de dados ou
   integridade quando todas as alegações auditadas se referem exclusivamente
   ao recibo válido da agenda. Falhas de conexão não são ignoradas. Recusas,
   revogações, desistências, incertezas e afirmações sobre campos da ficha
   não recebem essa exceção.

## Provas por capacidade

| Prova | Interrupção | Observação |
| --- | --- | --- |
| B | Serviço, dia e hora em três entradas, correção depois de preparada a primeira saída | O modelo recebeu os três fragmentos ordenados, a saída anterior foi cancelada antes do envio e a captura recebeu somente a resposta atualizada. |
| B | Correção com o autor ou o auditor parado antes da gravação | A autorização anterior perdeu validade nas duas execuções. O próximo contexto recebeu o aceite anterior e a correção. Nenhuma visita foi criada. |
| B | Mudança de dia pedida depois da gravação e antes da resposta | O turno foi superado. A única visita permaneceu, o novo contexto recebeu o recibo e a indicação de que a confirmação não havia saído. |
| G | Erro SQL após inserir a preferência no turno da reserva | A anotação foi desfeita, a reserva confirmada uma única vez e a tarefa aberta sem expor a preferência. |
| G | Segundo voto nega a confirmação após gravação | Uma visita composta, um recibo, confirmação retida e tarefa de comunicação atribuída. A operação repetida recebe 409. Reinício, intervenção e próxima pergunta recuperam a mesma reserva e seu recibo. |
| G | Processo encerra imediatamente antes de redigir sobre a reserva | Um subprocesso sai sem desmontar a aplicação, após verificar o recibo no banco. Ao reabrir, a grade e a pendência da recepção recuperam a visita mesmo sem o registro final do turno. |
| G | Transporte de captura com resultado desconhecido | Uma tentativa e uma visita. A resposta não aparece como recebida e a mesa impede resposta manual até conciliação, inclusive após reabertura. |
| H | Recepção assume antes da gravação | Conversa em controle humano. Nenhuma reserva ou confirmação automática. |
| H | Equipe bloqueia a vaga durante a auditoria | A consulta foi refeita e excluiu a vaga ocupada, sem criar visita parcial. |
| H | Equipe remarca durante o segundo voto | A confirmação de 14h não chegou. A próxima consulta viu a mesma visita às 16h, sem usar recibo desatualizado. |
| K | Modelo inacessível, pausa e limite de chamadas atingido | A equipe criou três bloqueios. Nenhuma resposta saiu durante a indisponibilidade. |

## Resultado

Todos os 17 casos passaram em 99,77 segundos. Após tornar explícita a tarefa
da preferência, oito verificações direcionadas passaram em 25,58 segundos.

## Limites

Os testes controlam o momento da interrupção, sem depender de uma corrida
aleatória. O encerramento abrupto foi do processo da aplicação em ambiente
isolado. O servidor de banco permaneceu em execução. Não houve queda física
de energia, dispositivo móvel real, entrega remota nem reenvio do resultado
incerto. A medida de entrega é o aceite do adaptador de captura. Quando a
confirmação fica pendente a recepção precisa conferir e fechar a tarefa.
A checagem ainda depende da identificação semântica das alegações pelo auditor.
