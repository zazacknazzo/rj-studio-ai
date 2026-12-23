# Lívia · #45 · Agenda V2

zazacknazzo/rj-studio-ai · branch exclusiva codex/livia-v2-agenda.
Um integrador Codex no Mac autorizado pelo proprietário, agentes com arquivos separados.
Confirmar exclusividade humana na troca. Sem merge, deploy, Acer, Worker, gasto,
clientes reais, mensagens externas ou alteração comercial. Ler AGENTS e docs/specs/V2.md.
Antes de retomar, parar se houver divergência ou outro escritor.

    git fetch origin && git status -sb && git remote -v && git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'

## CP0
Base e último origin/main conferido 5131d1eff4ab7fccdaac1daeaa11e64e47ca8442,
clone novo, branch remota ausente, 0/0 na base. Índice vazio do clone parcial
reconstruído com git read-tree HEAD, árvore limpa. Especificação aprovada.
Pendente motor, interface, captura e provas. Reproduzir em cluster dedicado
com requirements/ci.lock e pilot.txt e registrar a execução própria.

    LIVIA_PG_PORT=56445 LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_product.py

## CP1 · Persistência e captura
CP0 remoto dc26c5cc63fe646ca77fc203e54c962282789c54 conferido.
Python 3.14.7, PostgreSQL 17.7 em Docker local 56445. Base test_pg_product 3/3.
Motor e captura opt-in, publicação, perfil e habilitações. Nos testes dos agentes,
test_agenda_pg 4/4 e test_agenda_chat 5/5 incluindo disputa, pausa e recuperação.
Runner conjunto inicial 3/3 durante desenvolvimento. Modelos simulados.
Script de demonstração sem canais. UI e provas visuais em andamento. Não copiar .local.
Próxima execução no cluster dedicado após verificar a ponta e a exclusividade

    LIVIA_PG_PORT=56445 LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_agenda*.py

## CP2 · Agenda integrada
CP1 remoto 9c858e13a4e83f6ea132549f677490d98a7638e1 conferido. Grade, ficha, edição,
equipe e permissões. Chrome real com emulação de 1366, 1440, 820, 390 e 320.
O primeiro reinício recusou a testemunha com dois links no diretório sincronizado.
Pasta privada migrada para Application Support/Livia-Agenda-45 e login revalidado,
sem enfraquecer a verificação. Corrigidos relógio e alinhamento da ação principal.
Em curso provas integradas, inspeção pós-ajustes, revisão independente e roteiro.
Antes de retomar conferir ponta e reproduzir

    LIVIA_PG_PORT=56445 LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_agenda_pg.py

## CP3 · Revisões e abertura no Mac
CP2 remoto 41c91b1afe8494ce46d995ae3499144222e27b8a conferido.
Corrigidos histórico entre agendas, intenção ambígua, comprovante superado na
captura, foco e retorno da conversa, filtros, subtotal fixo e ícones compactos.
Python 3.14.7 no Mac. Passaram 31 testes de PG e 13 de conversa com interseção.
A regressão de confirmação após cancelamento falhou antes e passou depois.
Chrome confirmou disputa em duas sessões, arraste, edição, visita composta,
WhatsApp simulado até a ficha e volta, homônimos e três perfis.
O atalho que lia Documents foi bloqueado pelo macOS. Cópia independente em
Application Support/Livia-Agenda-45 aberta pelo Finder com login verificado.
Testes gerais apontaram diretório sincronizado, fixture antiga sem draft e
prlimit ausente. Com temporário nativo passaram 23 testes locais, corrigida
fixture e passaram 22 testes de áudio em Linux sem rede. Suíte completa em
reexecução. Próxima ação, validar o atalho e revisar evidências e PR.

    .venv/bin/python scripts/open_agenda.py --verify

## CP4 · Entrega no Mac

Última ponta previamente verificada bf61942bd32b4d120c08d40bda37afad49b6920d.
[PR de avaliação #46](https://github.com/zazacknazzo/rj-studio-ai/pull/46).
Confirmar a ponta de entrega pelo comando do início desta nota, sem presumir
que seja o SHA anterior. Sem merge, publicação comercial, canal ou cobrança.

[Galeria e roteiro de cinco minutos](../evidence/agenda45/README.md).
O dia sintético inicial é 23/12/2026. A conta gerência é aberta pelo atalho.
O ensaio de Conversas gravou o corte de Alice Prado. Os exercícios de corte
e progressiva foram cancelados, preservando suas trilhas e liberando as vagas.
No CP4 foram corrigidas quebras de texto a 320 e 820 px e posicionamento
inicial no dia. Chrome em 320 px confirmou o ciclo de bloqueio, desbloqueio,
cadastro, reserva, confirmação, remarcação com conflito, alternativa e cancelamento.
As duas sessões também passaram no fluxo completo em 1440 e 390 px.
Ruff, formatação e pip check passaram. As provas dependentes de prlimit e
ffmpeg de /usr/bin exigem Linux, sem alterar o decodificador comercial.
Em Docker Linux isolado, 22 testes de test_ycloud_audio passaram. No Mac use
o diretório temporário nativo do runner, fora de diretórios sincronizados.

### Próxima ação exata para a outra conta

Após confirmar a exclusividade e igualdade com origin, registrar seu próprio
resultado dos testes e comparar com os ensaios anteriores.

    LIVIA_PG_PORT=56445 LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_agenda_pg.py tests/test_agenda_chat.py
    .venv/bin/python scripts/open_agenda.py --verify
    open "../Lívia - Agenda.app"
    gh pr checks 46

Os comandos acima são para o Mac de avaliação. O atalho usa a pasta privada
Library/Application Support/Livia-Agenda-45 do usuário e o contêiner
livia-v2-45-mac em 127.0.0.1 porta 56445. Painel em 127.0.0.1 porta 4245.
Não usar bases ou portais ativos. Para conferir outra permissão usar o script
open_agenda.py com --role helena, leitura ou recepcao. A cópia do Finder
é separada do clone. Para atualizá-la após novos commits, encerrar só a cópia
de avaliação, conferir processo e porta antes, executar scripts/build_agenda_mac.sh
na raiz e reabrir. A pasta Application Support também guarda o log local de
abertura. Nunca enviar arquivos de conta, pastas de banco ou credenciais ao Git.

### Reprodução em Mac novo sem instalação prévia

Usar clone limpo, Google Chrome e Docker Desktop. Criar venv com Python 3.14,
instalar requirements/ci.lock, requirements/pilot.txt e playwright==1.66.1,
instalar o pacote editável sem dependências nem isolamento de build. Em ambiente
vazio e portas livres provisionar somente o PostgreSQL dedicado e o atalho.

    umask 077
    mkdir -m 700 .local && openssl rand -hex 32 > .local/pg-owner
    docker run -d --name livia-v2-45-mac -p 127.0.0.1:56445:5432 -e POSTGRES_PASSWORD="$(cat .local/pg-owner)" postgres:17.7-bookworm
    scripts/build_agenda_mac.sh
    open "../Lívia - Agenda.app"

A massa parte da data de inicialização e não traz os ensaios manuais. Não
recriar sobre uma base existente. Para uma futura virada seguir o
[plano de conferência e reversão](../decisions/0043-agenda.md). Aceite
do proprietário e autorização comercial permanecem separados.

## CP5 · Retomada de 23/12 e CI da agenda

Ponta anterior 59f8d61969fad0d9681b915c8d786432f47defad conferida em origin e no
PR aberto, main 5131d1e, divergência com upstream 0/0. Clone novo. Esta rodada
usa instância descartável livia-agenda-46-hml, porta local 56446. Não tocar na
instalação anterior nem nos canais. Novo job com psycopg, PostgreSQL 17.7,
Miniflare local, suítes Luna e agenda, artefato JUnit e falha em qualquer skip.
Bash -n e git diff --check passaram. Reexecução de test_round_trip em arquivo
da base falhou no setup de admin durante saturação do Mac. Outra inicialização
expirou aguardando lock de provisionamento. Executar em série e conferir a CI.
Computer Use em leitura mostrou grade, filtros, ausências, feriados e preferências.
Demais implementações em curso. Próxima ação no ambiente dedicado

    LIVIA_PG_PORT=56446 bash scripts/ci_agenda.sh .venv/bin/python

## CP6 · Motor e restrições

CP5 remoto 27fc2a67224f0112f6a7ebb8a973044f9a058e36 conferido, job
agenda-postgres verde na base. Busca minuto a minuto nos limites de ocupação,
proteção de passado, pares por empresa, vínculo conferido pela gerência,
fechamentos da equipe e permissões revalidadas. Ruff e prova de busca com
1.000 comparações passaram. O Docker ficou indisponível durante a prova inicial.
No Mac o novo PostgreSQL 17.12 roda exclusivamente em 127.0.0.1:56447.
A primeira carga do painel foi concluída. Suíte PostgreSQL em andamento.
A seguir, integrar a conversa e as telas que consomem as operações.

    LIVIA_PG_PORT=56447 LIVIA_PG_TEST=1 .venv/bin/python -m pytest tests/test_agenda_pg.py

## CP7 · Jornada de recepção e atalho local

CP6 remoto a394b11d34e50c94a5cc488b915a2db10227fd70 conferido. A suíte
offline apontou importação indireta de psycopg por uma anotação de tipo.
Separada a anotação com TYPE_CHECKING e repetidas 1.000 comparações sem o
driver. Não se alterou a exigência de PostgreSQL no job de integração. Ruff,
formatação e diffs limpos. Chrome em 1440, 1366, 820, 390 e 320. Reproduzido o
domingo indevido às 08h no código antigo. Agora sem vagas. Em 1440 e 320,
filtros locais, bloqueio de feriado com visita, fechamento e liberação em dois
dias. No desktop uma vaga após o corte das 08h10 começa às 08h40. Arraste
parcial preservou a progressiva. Implementados busca, vínculo com conferência,
combinações, repetição, atraso e ausências. Cópia de entrega em preparação.
No Mac Apple Silicon usar pasta Livia-Agenda-46 e porta 4246 com PostgreSQL
nativo 17.12 em 56447. Não reiniciar o Docker nem a instalação anterior.
Próxima prova após concluir a revisão independente das conversas

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56447 .venv/bin/python -m pytest tests/test_agenda_chat.py

## CP8 · Autonomia e comprovantes

CP7 remoto de1f4b053a64827dba360c87720570a4a4e5eea9 conferido. O job integrado
de CP6 expôs a expectativa antiga de simultaneidade irrestrita na captura.
O teste agora exige recusa antes da autorização do par e sucesso depois.
A primeira rodada local de 10 casos de conversa passou, inclusive disputa e
InteractiveAccess com transporte HTTP simulado. Em revisão posterior, 3 testes
focados passaram com LIVIA_PG_TEST=1 para alternativas falsas, ambiguidade e
confirmação sem prova. A frase sobre preço preserva a oferta sem renovar o prazo.
A consulta de cancelamento considera a data também depois de “para”.
Sem chamada paga, canais, Worker remoto ou alterações comerciais. Verificação
do atalho passou em Chrome. Próxima ação de revisão da ponta já integrada

    LIVIA_PG_PORT=56447 LIVIA_PG_TEST=1 .venv/bin/python -m pytest tests/test_agenda*.py
    gh pr checks 46

## CP9 · Recepção e recuperação de prova

CP8 remoto 9752585d57fc73f6985a18f4cd64e6e43b08528b conferido. O novo job
agenda-postgres executou 147 testes com sucesso e sem skips no CP8. A rodada
local anterior passou nos 19 testes coletados. No fechamento foram reforçadas
a consulta ambígua, a remarcação com dia e hora em mensagens separadas e a
recuperação do comprovante do próprio inbound. A série final foi iniciada de
novo. Verificar a execução da ponta pelo PR. A prova de busca exaustiva
também independe do driver. Ruff, format, pip check e diff passaram.

[Comparação por jornada e evidências](../evidence/agenda45/v2/README.md).
Computer Use autorizado no navegador integrado, sem preencher campos, acionar
gravações nem guardar fichas ou imagens da conta real. Só observação de
controles e horários. Não extrapolar a frequência de uso. Sem evidência de
necessidade de série automática de visitas. Validar com a recepção.

Chrome na instalação final confirmou oferta, ambiguidade, pergunta de preço,
identificação, gravação, remarcação e cancelamento de Alice Prado, vínculo
explícito de Marina Duarte, perfis, relógio e leitura móvel. Outra sessão
confirmou persistência local dos dois números de exibição e restauração do
padrão, ciclo de situações, liberação e histórico. Massa fictícia em 23 e
24/12/2026. O segundo dia contém o roteiro integral. Modelos substituídos
na fronteira HTTP na prova com InteractiveAccess, simulação direta no atalho.
Sem canal, deploy, gasto ou operação comercial. AUD-01 continua em aberto.

### Retomada desta cópia (substitui as instruções Docker do CP4)

Depois de verificar a ponta e a exclusividade, conferir CI e reproduzir em série

    git fetch origin && git status -sb && git rev-parse HEAD '@{u}'
    gh pr checks 46
    LIVIA_PG_PORT=56447 LIVIA_PG_TEST=1 .venv/bin/python -m pytest tests/test_agenda*.py

Em Mac Apple Silicon, a cópia de avaliação usa Application Support do usuário
do Finder, pasta Livia-Agenda-46. Com o banco local parado, reabrir pelo atalho
Lívia - Agenda V2.app ou verificar sem mostrar janela na pasta da instalação

    cd "$HOME/Library/Application Support/Livia-Agenda-46"
    PYTHONPATH=src .venv/bin/python scripts/open_agenda.py --verify

Para reproduzir em Mac novo, preparar o venv como no CP4, Chrome e npm.
Com 4246 e 56447 livres e sem pasta privada preexistente, criar .local/pg-owner
localmente com umask 077 como no CP4. Executar scripts/build_agenda_mac.sh no
clone e abrir o app criado na pasta ascendente. Não iniciar Docker. A base
nativa usa senha local e escuta somente no loopback. O clone pode ter HOME
virtual diferente do Finder. Não misturar as instalações, testemunhas ou bases.
Na atualização futura, fechar apenas a cópia de teste e conferir server.pid e
o listener 4246 antes de reiniciar. Preservar data, .local e agenda-46 juntas.
A troca comercial depende de nova decisão, conciliação e restauração ensaiada.
