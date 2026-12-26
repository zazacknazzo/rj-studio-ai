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

## CP7 · diagnóstico E e fila de saída

Ponta anterior 86a163707d9cc4e61c39709214a43012f19f7171 conferida, 0/0.
[Amostra E](../evidence/53/amostra-e.md) encerrada em 156 chamadas de 800,
R$ 16,293888 reservados e R$ 0,914256 estimados. Reprovação da candidata
2640e2e. Os casos abertos passam a regressões. A espera sem tentativa em
E6 tinha origem no bloqueio pelo estado terminal da entrega anterior. Cinco
consultas passam a usar a mesma condição. Só no transporte de captura local,
a recusa comprovada permite processar outra entrada. Sem alteração do
evento rejeitado. Estado incerto mantém o bloqueio, inclusive após reinício.
Duas contraprovas passaram em 23,96 s junto às mudanças de comprovação de
comunicação em integração. CI [offline CP4](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51893369459/job/160439751093)
acusou 24 falhas por importação indireta de psycopg na leitura de valor.
A função passou a importar o validador puro diretamente. 46 casos de
evidência e avaliação passaram sem o módulo no processo local. Nenhum teste
foi removido. Pendentes as correções conversacionais, a revisão e F.

    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_agenda_interruption53.py -k 'terminal or unknown'

No mesmo lote, validação da diferença exata entre duas cotações, unidade
na medição, descrição da troca atômica de solicitação, consulta à equipe,
[delegação](../evidence/53/delegacao.md) e distinção entre aceite da saída
e menção do recibo pelo auditor. 54 testes dirigidos de interrupção, decisão
e evidência. Mais 142 regressões de transporte. 36 verificações de evidência
na última repetição, inclusive preço liberado de R$ 53,75 sem alteração do
catálogo. G de contingência reservada à parte antes da próxima abertura,
SHA-256 1fc52903abde2a608cf4e1b1648450ea2e25eed4708fc537fe0e8035c7caec8f.
Até 224 chamadas somente se houver correção depois de F e saldo para repeti-la.

    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_agenda_delegation53.py tests/test_agenda_choice53.py tests/test_luna_evidence53.py

## CP8 · congelamento de F e instalação

Remoto anterior 4b5cad98bfeb4941226038b846d5b3bcfd14cc15 conferido, 0/0.
281 aprovações na seleção local e 79 exclusões dependentes de workerd.
[Agenda compartilhada](../evidence/53/compartilhada.md) 2/2 em 46,36 s.
[Laboratório](../evidence/53/laboratorio.md) com autorização, interrupção,
reserva e ficha em navegador isolado. A verificação detectou a colisão
entre telefones iniciais e a faixa do simulador. Corrigida a origem dos
oito números e barrada a redação após conflito de identidade, com prova PG
própria em 10,77 s. A montagem escolhe o próximo dia quando o início do turno
já passou. O login aceita senha redefinida sem armazenar o novo segredo.

Congelar o SHA remoto deste CP antes de abrir F. Controle 038656e e amostra
reservada de até 400 chamadas. Registrar SHA, métricas, CI e parecer no PR.
Instalar em cópia privada com revisão conferida, preservando cluster, pastas
privadas e saldo. Os atalhos abrem a grade e a conversa na mesma empresa.
Conferir sem enviar mensagens pessoais, inclusive depois de reiniciar.

    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53_lab.py tests/test_agenda_shared53.py
    .venv/bin/ruff check .
    .venv/bin/ruff format --check .
    git diff --check

## CP9 · correções materiais e nova prova reservada

Ponta anterior 454f888f171a8de8a9667322503c53c548b8dfd3 conferida, 0/0.
[CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51895168959).
O Mac reabriu os três perfis e o laboratório sem autorização de envio
pessoal, após reinício do PostgreSQL. O inspetor mostrou 0 de 95 chamadas.
10/10 provas de navegador em 160,63 s. F consumiu 221 chamadas em 20 sessões.
2/9 autônomas contra 0/9, com promessa indevida de retirada de um dado.
A revisão 454f888 foi reprovada. [Matriz de evidência](../evidence/53/README.md).

A retirada passou a exigir confirmação explícita do auditor e releitura
na transação. A oferta abandonada não pode ser reaproveitada por uma
apresentação de nome. O laboratório exibe o pedido externo também na fila.
7/7 na escolha, 4/4 nos retornos, 108 na seleção de direitos individuais,
preço e reparos e 116 no último lote de provas do contrato e avaliação.
Os conjuntos se sobrepõem. Os três testes do canal rodaram em cópia
isolada de CP8 com a mudança da fila e workerd local. 3/3 em 27,03 s.

Depois de publicar, conferir os dois SHAs, instalar e testar de novo e
exercitar G contra 038656e. Até 224 chamadas em 12 sessões. Conferir o uso
acumulado e descrever a qualidade por revisão no PR, separado da decisão
sobre a Agenda. Operação comercial bloqueada.

    git fetch origin
    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py

## CP10 · instante da saída e autoridade da ficha

Ponta anterior e0b2aba04fa0a58344ec3a41c690006aeadd5cb5 conferida, 0/0.
[CI anterior](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51896332012).
Em CP8 foram 645 casos PG sem exclusões em 1.025,81 s, mais preparação.
Ampliado apenas o prazo máximo desse job para 30 minutos pela ampliação das
provas transacionais. As verificações e o bloqueio por exclusão permanecem.
Antes da nova edição, 99/99 no Mac em 419,43 s, 10/10 de interface em
169,41 s e reabertura de quatro janelas em verificação isolada. Nenhuma
chamada pessoal. A galeria de G, conferida em 390 e 1.440 px, tem seis pares.

G consumiu 148 chamadas e reservou R$ 15,458304, uso estimado R$ 0,872748.
No total, 525/800 e R$ 54,835200 de reserva, estimados R$ 3,089484. Reprovada
a conversa em e0b2aba apesar de 3/5 autônomas. A [matriz](../evidence/53/README.md)
distingue os resultados das contraprovas posteriores. [Relatório de G](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8084604350).
Amostra H reservada antes de abrir G, SHA-256
c34d408b7039046e8f720807cf6720746f08044bfc2a95ad8ed17a8442a036e3.
Até 192 chamadas e R$ 20,054016 na reserva global já autorizada.

Após as correções, 135/135 na seleção de escopo, decisão, busca e preço em
95,46 s. Sete casos distintos da contraprova de revogação em PG, incluídos
controles já exercitados no primeiro conjunto. 297 na seleção rápida com
82 dependentes de PostgreSQL ou workerd excluídos, a verificar na CI completa.
Ruff passou. Publicar, conferir a ponta, repetir a prova da revisão instalada e
exercitar H contra 038656e. Registrar no PR os SHAs, a CI, as exclusões, o uso
final, os pareceres e as pendências. Sem revisão comercial ou aceite humano.

    git fetch origin
    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py
    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP11 · sessão pessoal e inspeção da recepção

Ponta anterior 9722fa8053b8cc5e76a6206eba0e1943613782cf, 0/0,
[CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51897258734).
Antes de abrir H, uma inspeção adversarial do laboratório encontrou falhas
de autorização na repetição de ingresso, na recusa e no vencimento.
[Reprodução e resultados](../evidence/53/laboratorio.md). 12 casos de
compatibilidade com PG e quatro provas de laboratório no Chrome. Todas
essas provas usaram respostas programadas. H continua inédita, com o mesmo
limite de 192 chamadas. Nenhum débito pessoal durante a preparação.
Ruff e diff conferidos. A revisão não troca o contrato das duas IAs ou
o banco da instalação. Atualizar a cópia local sem recriar a empresa.

Congelar e identificar no PR a revisão instalada e a usada pelo avaliador.
Atualizar resultados, falhas, data, saldo, testes ignorados e os três
pareceres no próprio PR. Não usar o resultado de outro commit como aceite.
Sem uso da amostra D, contato ou liberação comercial.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py
    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP12 · ciclo da avaliação técnica e finalidade da consulta

Ponta anterior 6712624f9fe58a57cb54cc3a8fa0ba451b1975ca, 0/0.
[CI anterior](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51897788655).
[H](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8084807189)
exerceu essa revisão em 12 sessões. 3/5 autônomas frente a 1/5, reprovada.
11 provas de navegador passaram em 163,66 s. A instalação reabriu nos
quatro modos depois do reinício. Nenhuma chamada pessoal. E até H somam
677 chamadas, R$ 70,711296 de reserva e R$ 3,917880 estimados.

Ajustes após H descritos no [ADR](../decisions/0049-recepcao.md).
Reprodução PG da oportunidade comercial duplicada e da desistência
indevidamente tratada como remoção de memória. Seis provas do conjunto
de revogação em lotes. A retirada da consulta via recepção falhou em
9,52 s antes do vínculo e passou em 7,80 s depois. 299 testes na seleção
rápida e 82 ignorados por dependências de PG, workerd ou ambos.
O teste rápido não substitui a CI sem exclusões na suíte de integração.

A próxima prova tem duas partes distintas. J usa só a candidata como
regressão, limite de 40 chamadas, SHA-256 do manifesto
59abbc080c5846ba6291ce6e1ce0f7e5fe1e4a52339b0f87e49184766e8c881e.
I permanece inédita para comparar a candidata congelada com 038656e,
até 80 chamadas, SHA-256 do manifesto
e479f7750168269beeac193b7db64998bda8a33ec0598c606abad23f7103d38c.
Não misturar as duas notas, nem extrapolar o teto global de 800.
Conferir a revisão instalada e anexar ao PR os resultados de cada prova,
contas, CI e os três pareceres. Verde técnico não libera a operação.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py
    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP13 · contrato da medida decimal e ficha atual

Remoto anterior 5a6107a3997510c417f8abb5408e0aa994f4b50f conferido, 0/0.
[CI anterior](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51898536493).
[J](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8084871932)
consumiu 26 chamadas. Desistência encerrada e resposta superada recusada.
Duas falhas no esclarecimento de medidas por extenso. A revisão já havia
passado em 11 provas do navegador em 182,43 s e na remarcação hipotética
controlada. Esses resultados não aprovam a orientação sobre decimais.
CP11 teve 115/115 no recorte da missão em 493,71 s. A seleção PG da
integração posterior de consulta e CRM passou em 30/30 em 266,76 s.

A declaração de limites foi vinculada ao validador. Provas adicionais
da ficha e da ausência de valor. 132/132 em 21,88 s, formatação e Ruff
conferidos. Há sobreposição entre recortes. No checkout de trabalho o
recorte PG integral estava em andamento durante a troca de fontes.
Repetir no SHA publicado, usando a CI do PR como prova em cópia limpa.

E, F, G, H e J somam 703 chamadas, reserva de R$ 73,426944 e estimativa
por tokens de R$ 4,068888. K reservada para repetir os esclarecimentos
da candidata em até 16 chamadas, SHA-256 do manifesto
99dddc383b9d23e67f836b1dd1a2a06b8cd5505ea4aa77918bf98c3c9b27c3e1.
I continua reservada separadamente para a comparação final em até 80
chamadas. Manter D intacta e o teto pessoal separado. Registrar no PR
o SHA exercitado, resultados das duas provas, as exclusões e pendências,
CI, pareceres, reabertura local e contador pessoal. Qualquer mudança
posterior de produto requer nova avaliação inédita.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py
    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP14 · medida em uma descrição selecionada pela recepcionista

Ponta anterior f5da4092f6124f6728801435be1b01d8413b5433 conferida, 0/0.
[CI anterior](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51898945925).
[Regressão K](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8084925963)
em quatro entradas. Uma quantidade exata persistida em duas tentativas.
Nenhum erro de arredondamento ou falsa confirmação entregue. A experiência
foi reprovada. [Falha e correção](../evidence/53/README.md). 2/8 falhas
reproduzidas na nova prova, depois 8/8. 309 aprovações no conjunto rápido
e 82 exclusões PG ou workerd. Esclarecimento e persistência no PostgreSQL
em 11,21 s com respostas programadas. Ruff, formato e diff conferidos.
A revisão anterior abriu pelos dois aplicativos locais e conservou oito
visitas, nenhum histórico pessoal e zero uso. Atualizar sem reinicializar.

E, F, G, H, J e K somam 717 chamadas, R$ 74,889216 de reserva e
R$ 4,157952 estimados. I continua inédita, até 80 chamadas, com o
manifesto indicado no CP12. Registrar a execução no PR com o SHA
publicado e o controle 038656e, as repetições, limites, exclusões,
CI, experiência local, três pareceres e o que ainda reprova a operação.
Não substituir o SHA avaliado por um fecho meramente documental.
Manter em aberto o aceite humano e a decisão de virada do salão.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py
    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP15 · orçamento da cliente e aceite por referência à oferta

Ponta anterior 7b7777c56869f544e46856f292e79dafbde850a7, 0/0.
[CI anterior](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51899321170).
A [comparação I](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085031283)
passa a regressão. Atualização da main 04de439 verificada. D32 e os critérios
novos estão refletidos nas [contraprovas](../evidence/53/README.md) e na
[decisão](../decisions/0049-recepcao.md). Sem alteração na branch de controle.
No Mac conferidos CP14, 8 visitas e zero entradas ou tokens pessoais.

Com os modelos programados, 8 falhas em 22 provas monetárias antes da
correção. A expansão inicial da oferta presumiu dia e hora em duas provas
antigas. Corrigida a projeção parcial e preservados os dois testes.
334 aprovações na seleção rápida e 82 exclusões por ambiente PG ou workerd.
A prova adicional de consulta e saldo no PostgreSQL passou em 12,31 s.
A seleção de sete provas da oferta passou em blocos, além de duas jornadas
da Agenda da #52. Verificar a seleção conjunta no SHA publicado.
Ruff, formato e diff conferidos.

Até I somam-se 781 chamadas, R$ 81,573888 de reserva, R$ 4,555452
estimados pelos tokens. [Extensão única](https://github.com/zazacknazzo/rj-studio-ai/blob/04de439756515f6472a013735ee9f3723f38539e/docs/orquestracao/operacao.md#ensaios-da-53)
de até 240 chamadas e R$ 25,07 na conta de teste. Tetos acumulados
1.040 e R$ 108,63. Manter D da #52 intacta. Manifestos privados
reservados antes da correção, SHA-256 e limite de chamadas por lote

- L · regressão decimal · 16 · c016f5dc366061ff450689970ab4a0cc3abdaf2e23d46521165fcfb3ca2ff488
- N · regressão de I · 40 · c20de5d91887086d1b668b1f502d9fb62a5a9e94f1ad8b8200c2f917c10064b4
- M · inédita pareada, quatro objetivos e duas repetições · 160 · 5a9766e7fa4e4281af24e5f99a9faa81a02475d49bb04101d8ab8e60730527dc

Publicar os resultados no [PR 50](https://github.com/zazacknazzo/rj-studio-ai/pull/50)
sem trocar o SHA apenas para atualizar o relato. Incluir as falhas, as
exclusões, o consumo conciliado e a CI. Verificar novamente o SHA instalado,
a reabertura, as duas avaliações humanas pendentes e os três pareceres.
Não confundir a repetição de um aceite com a repetição de uma jornada.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_luna* tests/test_eval53.py
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py
    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP16 · D33, controle da pergunta e entrada da equipe

Conferi origem e cópia no CP15 558bea76188b9822aa0b8cacaf4ad626f84423ee,
0/0. [CI anterior](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51900435754).
Mac no CP15 com quatro acessos testados, 8 visitas e zero mensagens e tokens
pessoais. Naquela revisão, 167 testes na seleção PG em 622,39 s e 11 no
navegador em 210,35 s. [L](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085257982)
concluiu os dois casos com Lunas reais. Interrompi
[N](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085258249)
e [M](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085258509)
ao receber a nova orientação. Os resultados parciais não aprovam a candidata.

Reli a #53 e a [direção no PR](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085108131).
Na main, D33 em 3736577 e roteiro da equipe em 3b8b4d3.
[Decisões e reversão](../decisions/0049-recepcao.md) · [Prova contextual](../evidence/53/contexto.md)
· [Entrada manual](../evidence/53/manual.md). A iniciativa de encerrar um
retorno deixa de vir da prosa da equipe. Uma pergunta com autorização
independente pode persistir com a fala retida. A correção do orçamento,
a visita e um interesse comercial novo têm vínculos separados. A avaliação
de risco pelo sentido da conversa ainda pode falhar nos dois modelos.

No desenvolvimento, 45 casos de contexto em 120,24 s com PG. Depois, mais
quatro contraprovas de escala mista reproduzidas e corrigidas. A seleção
rápida passou em 366 casos, com 89 exclusões PG ou workerd. As 18 provas
de data e as duas de entrada da equipe passaram separadamente. As provas
dos revisores têm sobreposição. Ruff, formato e diff conferidos. Executar
outra vez no SHA publicado antes do parecer.

Uso reconciliado até a pausa, 821 chamadas, reserva de R$ 85,751808 e
estimativa de R$ 4,791744. Com 40 chamadas já usadas da extensão de 240,
restam no máximo 200 pela D32. Não renovar automaticamente. Antes de
alterar, o revisor reservou dois novos manifestos privados

- Q · regressões, 40 chamadas · f1f4e78c1ac488db72f52b8b6eaad64454c802680b65b720913507075e5251f7
- P · inédita, sete pares com uma repetição, 160 chamadas · 7c8ae25ebcebe03d8c6e8cedd29ff8931313f2b0e68b226b4c1a971774b2b7c4

Preservar D da #52 e toda a verba pessoal. Conferir contagem, controle
038656e, revisão instalada e CI. Relatar no PR as repetições, efeitos por
objetivo e os três pareceres, sem trocar a revisão por um fecho documental.
Votação do proprietário e da recepção continua separada do parecer técnico.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna*53.py tests/test_eval53.py
    LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP17 · consulta independente e retomada de proposta · 26/12

Base 97e8ca007c00c62dc74cffd2cdf6de01b34f812f conferida em origin,
divergência 0/0. Releitura da main 3b8b4d31e9f9bd15695912a91cf80e94a54614c9,
[missão](https://github.com/zazacknazzo/rj-studio-ai/issues/53) e
[orientação D33](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085108131).
A entrada manual existe desde CP16. E-mail e recuperação administrativa
fora do laboratório, operação remota e conferência real da virada seguem
pendentes. Não remover o Salon Soft.

A [regressão Q no CP16](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8093925601)
confirmou a reserva e o CRM único, mas reprovou a consulta inicial e
a retomada da proposta. [Primeiro desvio, generalização e limites](../evidence/53/contexto.md).
O CRM registra a prova da versão liberada. O cálculo do histórico não
introduz outra autoridade nem duplica a venda. A consulta pode ser
reavaliada sozinha após uma recusa da ferramenta de ficha. As condições
da pergunta e do voto permanecem obrigatórias.

O [CP16 na CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51901966663)
passou em PostgreSQL e nas fixtures do canal, falhou sem o driver na
verificação de publicação incompleta. A repetição local do erro de importação
passou após adiar a carga de memória. A seleção simulando ausência do driver
teve 14 aprovações e 4 exclusões de integração. A execução local longa
de CP16 teve 232 aprovações e 4 falhas em consulta de estado e prazos,
com 11 aprovações de navegador. Repetir todas na nova revisão.
Na árvore do CP17, 376 aprovações e 89 exclusões de ambiente em
test_luna* e test_eval53. As duas novas provas do histórico no PostgreSQL
passaram. Ruff, formato e diff conferidos.

Até Q, 846 chamadas conciliadas, reserva de R$ 88,363008 e estimativa
de R$ 4,968072. Da extensão, 65 usadas e no máximo 175 restantes.
R repete a primeira entrada de Q1 com até quatro chamadas, manifesto
b5476811d716cb61c7d691048a3545038b789fa69776fe68d5b5ea753d7cc987.
P conserva o manifesto reservado no CP16 e até 160 chamadas. A contagem
e o teto financeiro mais restritivos continuam obrigatórios. As provas
pagas não podem ser retomadas por outro executor a partir deste registro.
Guardar os votos separados e deixar o saldo pessoal intacto.
Registrar no PR os resultados, falhas, SHA exato e pareceres. Nada de
republicar um SHA diferente apenas para documentar a prova.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    export LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia
    .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna*53.py tests/test_eval53.py
    LIVIA_BROWSER53=1 .venv/bin/python -m pytest -ra checks/livia/browser53*.py

## CP18 · resposta após a ferramenta e identificação histórica · 26/12

Controle da missão 038656e. Base conferida no PR e no checkout de integração
a50d8bfa5b781a8ca6df76522b3e9c06d48e0293, origin 0/0. Main 3b8b4d3.
[R](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8096779388)
e [P](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8096903647)
reprovaram o CP17. O CP17 teve 253 aprovações locais com PostgreSQL e
11 com navegador. Nenhuma delas detectou a confirmação falsa efetivamente
entregue pelos modelos. A [revisão](../evidence/53/revisao-final.md)
expõe a primeira divergência por caso, estados e limites das correções.

Trabalho em árvore destacada da mesma revisão durante a prova do CP17.
Antes das correções, falharam as duas provas de apresentação e saldo.
Falharam depois cinco contraprovas sobre recusa da ficha, ordem das
parcelas e substituição de oferta desatualizada. O verificador de campo
precisa declarar se a nova proposta respeita as recusas. Ajustamos os
simuladores ao protocolo mantendo a prova de origem da #52. Uma prova
de confirmação falsa injetava a mesma frase na segunda geração e testava
que ela nunca estivesse na entrada do último voto. Corrigimos a prova
para distinguir os dois rascunhos e conferir também a ausência de ambos
na entrega. A seleção rápida local da árvore teve 389 aprovações, com
89 exclusões de ambiente. O teste da janela de decisão exercitou o
Chrome com sessão local HTTPS, 1440 e 390 px. A revisão independente
impediu renovar uma apresentação antiga além de 24 horas.

Até P e R, 979 chamadas conciliadas, R$ 102,254592 de reserva e
R$ 5,772288 estimados por tokens. Depois de I foram 198 chamadas. Restam
no máximo 42. Último plano de prova, sem nova extensão ou verba pessoal

- T · regressão da ficha, até oito chamadas. Manifesto e6c42030760eb472705263e99f2840824ace758e61e072f06e8f2b67acb733ad.
- S · dois primeiros pares inéditos na ordem reservada, até 32 chamadas.
  Manifesto b1c83819aee30c40e93eb43f799fca8f2d09be286065a352f842c1cf7187d946.
  A parcela executável não inclui repetição. Não agregar resultados de P.

Congelar a revisão publicada. Confirmar no PR o SHA das verificações,
as falhas, a CI, a contabilidade final, a instalação e os três pareceres.
Sem autorização para repetir chamadas a partir deste arquivo. Não confundir
homologação local da agenda com aceite humano ou implantação comercial.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    export LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia
    .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna*53.py tests/test_eval53.py
    LIVIA_BROWSER53=1 .venv/bin/python -m pytest -ra checks/livia/browser53*.py
    .venv/bin/ruff check .
    .venv/bin/ruff format --check .

## CP19 · uma única prova para a autorização da pergunta

Partida f4757b913cf94720e5b2fbb6368d2697981f0c74, checkout e origin
conferidos em 0/0. Main 3b8b4d3. A [CI do CP18](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51970754358)
segue no PR. Localmente 276 testes integrados em 725,55 s e 12 no navegador
em 205,40 s. O Mac abriu nos quatro perfis com oito visitas de ensaio e
nenhuma mensagem ou consumo pessoal. As amostras reais [T](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8097115062)
e [S](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8097115711)
foram congeladas com o CP18. S teve 2/2 na candidata e 1/2 no controle,
sem repetição. Nenhum dos dois Lunas reais foi chamado no CP19.

A contraprova independente [reproduziu três perdas de tarefa em três
tentativas](../evidence/53/revisao-final.md#pergunta-recuperada-após-veto).
Corrigido o consumidor da prova de operação. Mantidas as vedações de
contato, autorização e escopo e a retenção da fala. Nenhum ajuste aos
modelos, voz ou ferramentas disponíveis. Em árvore destacada, 21 provas
de contexto em PostgreSQL em 110,98 s e seleção rápida com 398 aprovações
e 89 exclusões de ambiente. Conferir no PR a suíte integrada no commit.
Comparação offline de P, S e T com as funções desta revisão. Nenhuma
diferença no resgate em 26 turnos ou na seleção e reavaliação da pergunta
em 43 votos. Nenhum resgate real nessa amostra. Não extrapolar para
conversas inéditas.

Ensaios pagos encerrados, 101 sessões e 1.015 chamadas conciliadas.
R$ 106,014720 reservados e R$ 5,961192 estimados pelos tokens. Depois
de I, 234 chamadas e R$ 24,440832 de reserva. A capacidade remanescente
da extensão não cobre um par. Nenhuma autorização para nova rodada.
Preservar as amostras, a verba pessoal e os votos. A prova inédita na
ponta final e o aceite das duas pessoas estão pendentes. Atualizar o
PR com os pareceres e CI. O Salon Soft permanece oficial.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    git rev-list --left-right --count 'HEAD...@{u}'
    export LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia
    .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna*53.py tests/test_eval53.py
    LIVIA_BROWSER53=1 .venv/bin/python -m pytest -ra checks/livia/browser53*.py
    .venv/bin/ruff check .
    .venv/bin/ruff format --check .
