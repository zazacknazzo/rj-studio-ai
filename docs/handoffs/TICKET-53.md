# #53 · Agenda da equipe e atendimento

Origem [RJ](https://github.com/zazacknazzo/rj-studio-ai), branch exclusiva
`codex/livia-v2-integracao-operacional`, PR #50 sobre
`codex/livia-v2-crm-memoria` (55ded52). Integração e publicação pelo executor
desta missão. Conferir a propriedade com o responsável ao trocar de conta.
Somente homologação, dados sintéticos, saídas locais. Salon Soft ainda oficial.
Sem merge, produção, importação privada, mensagens externas ou orçamento herdado.

## CP1 · controle em 26/12

Após fetch, ponta remota e local 038656e17de9c8225af2459112f74c9ba81968ed,
divergência 0/0, cópia anterior limpa, controle destacado sem alterações.
[Especificação](https://github.com/zazacknazzo/rj-studio-ai/blob/6c012cfc55b7c40be1bafa4772022bc7d94d57be/docs/orquestracao/missao-recepcao-agenda.md).
Executado o [diagnóstico da origem](https://github.com/zazacknazzo/rj-studio-ai/blob/6c012cfc55b7c40be1bafa4772022bc7d94d57be/docs/orquestracao/desenho-atendimento.md#contraprova-independente-no-cp13).
A entrada e o valor proposto 80/80 e 180/180 passaram. 180/80 passou
indevidamente na leitura atual, tanto em field_updates quanto em _fact.
180/80 histórica e 80/180 atual ficaram sem prova. A primeira divergência
ocorre antes do voto, no vínculo por substring. Sem escrita e sem API.
Seis testes de reparo e veto passaram no mesmo controle.

Na inspeção, app.create_app só instala agenda, CRM, memória e tarefas em
agenda_demo ou channels. No primeiro caso usa a própria loja da simulação.
No segundo desk.workspace depende de external_channel e confere perfil e empresa.
Sem ambos não há rota da agenda. A prova operacional deve partir de base nova.

A avaliação independente reservou E antes dos ajustes. SHA-256 do manifesto
`40f656847adedc1f1758eb070da1a9e9502e9b4c79c5248a4d8a657f126d6e2e`.
Oito objetivos, duas repetições, nove sessões elegíveis para autonomia e uma
com equipe por revisão. D da #52 segue reservada. Pendentes A–K, experiência
em navegador, comparação real autorizada, avaliação humana e CI da candidata.

    git fetch origin
    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    PYTHONPATH=src:tests .venv/bin/python -m pytest tests/test_luna_review52.py -k 'repa or veto'

## CP2 · origem do valor e unidade de medida

Remoto CP1 conferido em 2ca7a6908b7d0f40b148101079944029f92d94e0, 0/0.
Das 25 contraprovas programadas, 19 falharam antes da correção. Depois,
25 passaram. Em PostgreSQL uma jornada de oito entradas e uma revogação
conferiu a persistência, a origem anterior, decimais, outra pessoa e a recusa
de confirmação sem prova. A primeira versão do teste tentou ler a tela
em outra thread com o banco ainda bloqueado. Interrompemos essa execução e
separamos a leitura da API da transação. [Decisão](../decisions/0049-recepcao.md).
Sem chamadas a modelos. Próximo passo, composição, pendências e concorrência.

    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_evidence53.py tests/test_agenda_ficha53.py

## CP3 · equipe sem canal

Remoto CP2 dbf071ed0abea6dec31db5675d32ff693dbf1a6b conferido, 0/0.
108 aprovações na seleção de ficha, revisão e CRM e uma jornada separada
na ficha com conferência de values. A equipe executou mais 3 testes de
instalação e 13 anteriores no Mac, sem exclusões. [Acesso, corrida e
restauração](../evidence/53/acesso.md). Próxima prova de integração inclui
a decisão técnica, a interface e interrupções. Sem exposição pública.

    LIVIA_PG_TEST=1 .venv/bin/python -m pytest -ra tests/test_agenda_team53.py

## CP4 · composição e decisão técnica

Remoto accdb18a087d4feef3e09880617e0e2286627e7d conferido sem divergência.
Em base PostgreSQL descartável a escolha da segunda cotação foi usada na
consulta e na reserva de um só item. Outro teste recusou uma decisão antiga,
reutilizou a mesma tarefa, aceitou uma resposta única da responsável e
limitou-a à primeira nova entrada. 77 aprovações e duas exclusões locais
de workerd na seleção de agenda, revisão e foco. [Decisão](../decisions/0049-recepcao.md).
[Virada simulada](../evidence/53/virada.md) aprovada em 6,30 s.
[Protocolo de comparação](../evidence/53/AVALIACAO.md) preparado. A segunda
amostra independente de contingência tem manifesto SHA-256
a15734c9e53d28667ddf78f6d032f0c7d6f0809d73a00091451b5a120ad7760d.
Autorização específica para até 800 chamadas sintéticas em dois ensaios.
Saldo do teste livre separado, com confirmação no início. Sem inferência
real neste checkpoint. Pendem a revisão de interrupções, o Mac e os ensaios.

    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda_choice53.py tests/test_agenda_transition53.py tests/test_eval53.py

## CP5 · interrupção e retomada

Remoto 2640e2e717da8b8eacc54e8d587261dc82b7c111 conferido, 0/0. Essa é a
primeira candidata do ensaio E, em comparação com 038656e, sob autorização
específica. Não atribuir os resultados desse ensaio a versões posteriores.
[Interrupções](../evidence/53/interrupcoes.md) com encerramento de processo,
repetição e falhas SQL em base sintética. Seleção 17/17 e repetição final
7/7. Próximo passo, integrar interface e rever perdas em E antes do novo
congelamento. Caixa pessoal ainda sem consumo.

    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda_interruption53.py

## CP6 · dia de salão

Remoto cc45e7384178cc41501362ec503597a9810f8d98 conferido, 0/0.
[Provas de navegador e de escopo](../evidence/53/ux.md) com 30 combinações
em dois motores. Duas verificações adicionais de arraste, envio duplo e
cancelamento passaram em 13,29 s. Corrigida a exposição de interesse e
memória de visita compartilhada após redução do acesso a uma coluna.
Próximo passo, corrigir as falhas materiais de E e validar a instalação.

    LIVIA_BROWSER53=1 LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53.py checks/livia/browser53_drag.py
