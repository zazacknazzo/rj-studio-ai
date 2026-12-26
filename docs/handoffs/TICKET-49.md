# Integração operacional · #49

Clone separado de https://github.com/zazacknazzo/rj-studio-ai.git. Único
integrador autorizado na codex/livia-v2-integracao-operacional. Antes de
retomar, confirmar exclusividade, executar git fetch origin e git status -sb,
conferir git rev-list --left-right --count 'HEAD...@{u}'. Sem força.
Base conferida do PR #48 em 55ded52fa4aa092180e7ce143e84ad2744092251
inclui #46 d7e12e37edc8819ca77a3f1e018007dbdb96657c. Orquestração na
main 994d6a7. Especificação V2 §8. Somente dados fictícios, captura e
Worker local. Verbas separadas no CP6 e na continuação CP7. Sem contato com clientes, deploy, alteração comercial ou merge.
Salon Soft oficial, AUD-01 aberto, AR-02 restrito. Reversão local por cópia
separada, preservando a escrita posterior.

## CP1 · Reprodução e regra temporal

Em PostgreSQL 17.12 com pgvector, a base passou os 14 casos anteriores
de test_agenda_chat e test_care_tasks. Na bateria test_integracao49
original, 16 falhas em 23, incluindo HTTP 200 para concluir visita futura,
oferta selecionada por ciência, identificação, três perguntas de memória,
orçamento próprio, intenções mistas, fragmentos e retorno cancelado.
Revisor independente confirmou reserva por descrição após escolher a
primeira vaga. Proteção temporal no painel, criação, edição e transição.
Presença e falta a partir do início, conclusão a partir do fim composto no
fuso da empresa. Ajustada a prova antiga de conversão para visita passada.
Próxima reprodução em cluster descartável configurado conforme ci_agenda.sh

    python -m pytest -ra tests/test_integracao49.py tests/test_crm.py

Ainda em integração, regressões de conversa, fila, login, canal, recuperação
e provas finais. Usar a aplicação do #48 para comparação sem alterar dados.

Reteste CP1, transições e tentativa de criação com baixa, 1/1 em 7,20 s.

## CP2 · Diálogo, memória e identificação

Referência anterior b1f948d. Oferta vinculada à pessoa, serviço, tempo e
publicação. Separação entre ciência de preço e autorização. Fragmentos,
interesses por trecho, fatos revogáveis e referência histórica. Na revisão
destacada, 46/46 em conversa e CRM. Na reexecução do último ajuste, 1/1
para oferta única, ciência, aceite, consulta, interesse e cancelamento.
A prova independente de memória exigiu corrigir uma declaração da massa
que referia serviço ausente. Repetir com a fila já integrada.

    python -m pytest -ra tests/test_agenda_independente.py tests/test_integracao49.py

Próximo CP integra o caminho do canal e recepção. Restam migração,
evidência de tela, ensaio sem verba e verificação de CI.

## CP3 · Mesa operacional e atualização pausada

Base do checkpoint 7df2705. Um único banco selado por canal para CRM,
Agenda, memória e Pendências. Entrada assinada e confirmação humana
externa por padrão. Ver ADR 0045. O modo próprio é explícito e restrito
à homologação. A conta de recepção exige concessão, independente dos
direitos por agenda. Sugestão fora da seção crítica com revalidação.
Migração aditiva pelo comando prepare-v2 somente com instalação pausada.

Reexecução local com PostgreSQL, pgvector, Worker local, MiniLM e
transporte capturado, 46/46 em 211,03 s.

    python -m pytest -ra tests/test_agenda_independente.py tests/test_integracao49.py tests/test_luna_desk49.py tests/test_luna_draft49.py tests/test_memory_dialog49.py tests/test_agenda_dialog49.py

Revisões destacadas, 8/8 de concorrência e revogação e 2/2 do navegador
integrado em Chrome. Migração detectou o bloqueio já mantido pelo emissor,
distinção entre pausa e revogação e dois destinatários distintos na massa
anterior. Reexecução corrigida de upgrade, 1/1. A CI exige o núcleo novo
em ci_agenda.sh. Rodar também com Playwright e Chrome instalados.

    python -m pytest -ra tests/test_connected_browser49.py
    bash scripts/ci_agenda.sh .venv/bin/python

Restam prova final do Mac, matriz, ensaio isolado e CI do PR. Não usar
chave nem serviço remoto. Sem autorização para gasto.

## CP4 · Contraprovas do canal, do relógio e da identidade

PR #50 sobre #48. Base do checkpoint 10153d2. Nova revisão independente
identificou reserva por adjetivo em maiúsculas, troca de pessoa em letras
minúsculas, resposta anterior à oferta e perda de contexto no recibo de
entrega. Corrigidas e reprovadas as tentativas indevidas em 5/5 contraprovas.
O relógio é o da entrada autenticada. Acompanhamos todos os membros do
lote. A queda da mesa bloqueia o console antigo com 503, inclusive após
retirar a configuração. Uma empresa que já ativou V2 conserva v2-required
no diretório da empresa no painel. Manter o marcador até rever contas e
permissões, mesmo na reversão. Sem catálogo C, reter para a equipe.

25/25 em test_integracao49, inclusive visita composta em Manaus até o
minuto limite e ciclo completo de retorno sem venda. 7/7 em canal, migração,
revogação e navegador. Mais 1/1 em troca de posse conectada. No fluxo
próprio, cada um dos 7 retornos recebeu dois callbacks assinados de entrega.
Resultado final de 7 entregues, 3 recibos de ação e uma visita cancelada.
A migração com publicação anterior entrega apenas a resposta prévia e
mantém o segundo pedido pendente sem acionar modelo legado.

    python -m pytest -ra tests/test_luna_desk49.py tests/test_luna_upgrade49.py tests/test_luna_draft49.py tests/test_connected_browser49.py tests/test_integracao49.py

Próximo CP registra atalho, ensaio, galeria, decisão e matriz. Validar a CI
da ponta final. Sem merge, envio, uso de chave ou alteração comercial.

## CP5 · Candidata do Mac, ensaio e avaliação

[PR #50](https://github.com/zazacknazzo/rj-studio-ai/pull/50) sobre a
branch do #48, que contém #46. Última referência publicada antes deste
checkpoint 6cc0625. [Matriz, galeria e roteiro](../evidence/operacao49/README.md).
[Entrada, reversão, políticas e limites](../evidence/operacao49/OPERACAO.md).

Mac separado em Application Support/Livia-Operacao-49, portas locais
4249 e 56459. Atalho compilado e assinatura verificada. Os arquivos de
conta em .local/crm49 são privados. Entradas Recepção e Turno verificadas.
Chrome e WebKit, 5/5 larguras cada, após respeitar o bloqueio de tentativas
de login. Após reinício real dos dois processos, a visita de Celina manteve
id, versão, vínculo, 15h, um recibo de gravação e doze mensagens.
Capturas do painel conectado separadas das da demonstração.

Comandos complementares na cópia sintética, além dos CPs anteriores

    python -m ruff check .
    python -m ruff format --check .
    python checks/livia/rehearsal49.py
    python checks/livia/crm49.py --browser chrome
    python checks/livia/crm49.py --browser webkit --webkit-path "$WEBKIT"
    python -m pytest -ra tests/test_pg_pilot.py
    LIVIA_TEST_PG_NATIVE=1 python -m pytest -ra tests/test_pg_cutover.py
    npm test --prefix infra/waha-authority
    python -m pytest -ra tests/test_waha_cloudflare_integration.py

O modo nativo de teste usa pg_dump e pg_restore no PATH e banco de teste
local na porta 56450 ou 56446, sem dependência de Docker. Cópia lógica e conferência da restauração passaram em
PostgreSQL 17.12, 0,233 s e 0,978 s na massa mínima. A prova de
restauração fria requer initdb e pg_ctl. A prova do painel de prontidão
deve aceitar também o adaptador de diagnóstico sem banco de mensagens.

Reexecuções locais de regressões, 29/29 em 354,38 s e 25/25 em 96,47 s.
Worker real local, 36/36 JavaScript e 20/20 protocolo Python. Na seleção
de piloto faltava o Playwright de Node, 23/29 passaram e as seis provas
de navegador passaram depois de resolver o pacote. No offline macOS,
3.165 passaram, 217 casos dependentes de serviços de teste foram pulados
e o decodificador Linux requer prlimit. No [primeiro ciclo Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51438016365)
passaram 3.109 com 37 omissões na instalação sem psycopg e 250/250 na
seleção dedicada, além do Worker. Usar os números da ponta no PR.
Os escopos sobrepostos não são uma contagem de testes únicos.

## CP6 · Ensaio real e correção de falhas de contexto

[Resultados e limites do ensaio](../evidence/operacao49/LUNAS.md).
Uma autorização nova de até R$ 9 consumida em 23/12/2026. Vinte entradas,
36 inferências, 17 capturas literais. Estimativa de R$ 0,136368, reserva
de R$ 3,760128. Sem repetição paga. Reter as evidências brutas em privado.
O painel do Mac continua em simulação gratuita. Não usar a autorização
desta rodada para outra sessão, sugestão ou teste de canal.

Roteiro interrompido em uma retenção. O PostgreSQL confirmou ausência
de inferência e entrega no sétimo turno. A recepção sintética registrou o
pedido. Continuamos somente os treze turnos seguintes na mesma base.
Ajustados o relatório de supressão, o denominador editorial e o limite de
capacidade. Conferir o fuso do salão, o registro de retorno e os nomes das
profissionais também na entrega. Sem migração de esquema.

Regressões na seleção obrigatória test_luna_rehearsal49. Na repetição
sem chave, 20 entradas, 19 capturas, 1 retenção prevista, zero falha
automática, duas cotações verificadas e uma visita cancelada. A prova paga
mediu uma versão em correção. Não classificá-la como validação final.

Próxima verificação somente leitura

    git fetch origin
    git rev-list --left-right --count 'HEAD...@{u}'
    git merge-base --is-ancestor origin/codex/livia-v2-crm-memoria HEAD
    git diff --check origin/codex/livia-v2-crm-memoria...HEAD

Consultar o SHA e as verificações do PR #50. Sem aprovação paga vigente,
não executar --paid. Pendentes a avaliação humana, a prova externa,
as condições de hospedagem e o corte da agenda futura. Manter Salon Soft
oficial, AUD-01 aberto e AR-02 restrito. Não ativar ou publicar o serviço.

## CP7 · Contraprovas da revisão 355d8d7

Continuação autorizada na branch da #49. Main lida em db823d9. Cópia separada
e PostgreSQL 17.12 na porta local 56451. Na base passaram 28 casos de
test_agenda_dialog49 e test_luna_rehearsal49. Na nova seleção falharam 12
de 16, inclusive três provas com persistência. A visita das 13h foi gravada
com o aceite das 14h, a recusa gerou dois retornos e a oferta de 14h exigiu
mais duas linhas. Após o ajuste, passaram os 16, inclusive uma reabertura do
painel antes do aceite correto e repetição após criar e remarcar. Ruff passou.
Em verificação a regressão ampliada e a leitura das conversas completas.
Próximo comando para ensaio sem despesa na cópia descartável configurada

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56451 PYTHONPATH=src:tests .venv/bin/python checks/livia/conversations49.py diagnostico

Nova autorização privada exclusiva para diagnóstico e reteste de até R$ 10
cada, mais R$ 5 para o teste pessoal durante 24 horas. Não reaproveitar.
Somente entradas fictícias e captura. Manter o Salon Soft oficial.

## CP8 · Diagnóstico e nova revisão de atendimento

CP7 remoto conferido em fc80b54. Os 56 casos de agenda, diálogo, fluência e
ensaio passaram no Mac. Na rodada real de diagnóstico em fc80b54 foram
35 entradas, 72 chamadas e 29 respostas aceitas. Custo estimado de R$ 0,219804.
Houve cinco interrupções indesejadas e uma prevista, preservadas no registro.
Não repetir a autorização. O reteste usa outros diálogos e uma revisão distinta.

Ajustados reconhecimento de finalidade e titular, continuidade de memória pela
fala da cliente, negação, soma de preços, limite de horário e esclarecimento da
chegada. Os 20 casos de fluência passaram localmente na iteração. Regressão
ampliada e reteste editorial em andamento. Conferir a CI da ponta e registrar
as ressalvas do parecer antes da avaliação humana. Reprodução gratuita

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56451 PYTHONPATH=src:tests .venv/bin/python checks/livia/conversations49.py reteste

## CP9 · Contrato factual após o reteste

CP8 remoto 75859de. Na rodada de reteste, 41 entradas, 38 capturas,
94 chamadas e R$ 0,291120 estimados. O CRM registrou o total por item na
cotação conjunta. A chegada das 11h não reservou a visita das 10h.
A remarcação não autorizada manteve a original, mas a resposta de
esclarecimento foi retida. Uma referência a esmalte foi perdida no filtro de
titularidade e a escova indisponível não teve as alternativas entregues.

A revisão seguinte separa ação futura possível e operação executada.
Compartilha o tratamento de finalidade com a memória e limita a repetição
obrigatória de dados na explicação de uma opção já vista. Um teste detectou
que a palavra de incerteza numa frase impedia o retorno solicitado na
seguinte. Escopo corrigido. Verificar CI, revisão humana e versão local.
Para repetir o roteiro de confirmação em simulação gratuita na porta 56451

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56451 PYTHONPATH=src:tests .venv/bin/python checks/livia/conversations49.py confirmacao

Cada rodada paga requer autorização própria e não reutilizável.

## CP10 · Recibo e leitura independente das conversas

CP9 remoto conferido em 566a9cf. A CI de agenda passou. No job offline,
o download do Gitleaks falhou com HTTP 403 antes da análise. A CI do CP8
também detectou a regressão de retorno corrigida no CP9. No Mac passaram
146 testes do conjunto ampliado e os 36 do worker. Não somar baterias
sobrepostas. Consultar a CI da ponta para o resultado após este checkpoint.

Autorização adicional exclusiva de R$ 5 para uma última confirmação fictícia
com dois Lunas na revisão 566a9cf. O limite preventivo parou o ensaio em
44 chamadas. Não reutilizar. As 18 entradas, inclusive uma confirmação
retida depois de a visita ser remarcada, constam no [relatório](../evidence/operacao49/AUDITORIA.md).
O teto pessoal de R$ 5 permanece separado. Sem envio externo a clientes.

Agora a operação concluída viaja com a versão do recibo. A cotação espontânea
de preço fixo depende da mensagem original, entrega aceita e auditoria da
fonte exata. O primeiro teste integrado falhou quando o auditor não citou a
cliente. A consulta agora recupera o pedido pelo próprio vínculo de resposta.
Os 25 casos focados e a repetição dos dois casos de preço, incluindo o novo
teste PostgreSQL, passaram no desenvolvimento. Conferir os 26 juntos na ponta

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56451 PYTHONPATH=src:tests .venv/bin/python -m pytest -q tests/test_agenda_fluency49.py

Riscos e reversão na decisão 0046. A última correção não foi submetida a
uma quarta rodada paga. Falta a leitura da equipe e o teste pessoal no Mac.
Preservar a ordem das dependências, o bloqueio comercial e o Salon Soft.

## CP11 · Escopo comum para conversa, preço e visita

CP10 remoto conferido em c0bafe5. A verificação local da galeria leu 94
entradas e suas fichas em 28 conversas e confirmou exportação. A ação de
envio da interface foi interceptada em teste, mantendo as 47 chamadas do
operador. A prova de envio ao transporte de captura é separada.

A revisão de negações encontrou 5 falhas em 11 casos novos. A seleção
corrigida com 23 casos de escopo e PostgreSQL passou. Mais três controles
incluem qualificadores que não devem apagar o assunto. Os 28 testes rápidos
selecionados passaram. A regressão ampliada e a CI devem ser verificadas na
ponta. Sem nova autorização paga. Decisão 0046 atualizada.

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56451 PYTHONPATH=src:tests .venv/bin/python -m pytest -q tests/test_agenda_fluency49.py

As 40 verificações do arquivo são gratuitas. A leitura da recepção e o
aceite editorial continuam pendentes. Não incorporar, ativar nem migrar.

## CP12 · Estabilidade da instrução do autor

CP11 remoto conferido em 2133817. Passaram os 40 casos focados no Mac.
Os três roteiros gratuitos percorreram 108 entradas, com 106 capturas e
dois encaminhamentos de terceiro. No navegador com modelos programados,
o percurso da visita dupla produziu uma reserva, uma mudança e dois recibos.

Na CI offline, test_one_repair detectou em dois casos que a revisão privada
mudava a instrução principal entre tentativas. O comunicado interno agora
segue só nos dados da correção, preservando integralmente a instrução.
No Mac, 89 testes passaram e oito exigiam o PostgreSQL na seleção sem banco.
Repetir a seleção com banco descartável e conferir a CI da ponta

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56451 PYTHONPATH=src:tests .venv/bin/python -m pytest -q tests/test_luna_c.py tests/test_luna_rehearsal49.py tests/test_agenda_fluency49.py

Não houve nova inferência paga. Mantêm-se os limites e pendências do CP11.
