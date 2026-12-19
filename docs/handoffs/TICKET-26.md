# Retomada da Missão 1 · #26

Origin https://github.com/zazacknazzo/rj-studio-ai.git
Base 63a3f205804caeacceed8332633e22693ddbc3eb, branch exclusiva
codex/livia-s35-postgres-aud01. Escritor humano confirmado nesta sessão,
um integrador publica. Na troca confirmar exclusividade novamente. Ler AGENTS,
#25, #26 e [spec](../specs/LIVIA-M1.md). Não transferir .local, dados ou segredos.
Só Mac e sintéticos. AUD-01 aberto (rollback conjunto), AR-02 restrito. Sem
Acer, S2.5, operação comercial, contratação, deploy, merge ou Missão 2.

Antes de escrever, executar no clone e parar se divergente ou com WIP concorrente.

    git fetch origin && git status -sb && git remote -v && git worktree list
    git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'

Reproduzir em venv conforme docs/operations/livia-s3.md e registrar resultado próprio.

    p=.venv/bin/python
    "$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_livia_companies.py

## CP0 · 18/12/2026
Base remota acima verificada, igualdade 0/0, clone limpo e isolado. Branch
ausente, criada na base com conector GitHub. Git local sem login de publicação,
usar commits fast-forward com SHA esperada e comparar árvore e SHA após fetch.
Mac arm64 Python 3.14.7 ci.lock, pip check, testes S2 e S3 23 passaram em
47,48 s. Guia PR 21 em 5b9abc2, ADR 0035. CP1 em desenvolvimento, contratos
de UI e identidade em paralelo. Próximo comando para verificar serviço local
após criar segredo privado e subir Compose dedicado
`docker-compose -f compose.pilot.yaml ps`. Obter SHA atual de origin.

## CP1 · 19/12/2026 · aceite técnico da migração sintética
CP0 remoto conferido em 9baa95e2ae1cb7011e50c938a384403fcba294bb.
[Procedimento, evidências e limites](../operations/livia-pg.md). PG 17.7
em Docker Desktop loopback. Agente PostgreSQL executou 12 testes em 41,40 s.
Integrador executou importação e restore, 1 em 17,15 s e 1 em 10,44 s
após reforço do escopo apontado pela revisão. Carga 144/144. Revisão de
privilégios independente recusou seis conexões cruzadas. Restauração
em quarentena. Regressão Linux em curso. Sem declarar homologação externa.
Próximo comando após preparar o ambiente conforme procedimento e integrar
a frente de identidade em CP2
`LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_identity.py`.

## CP2 · painel e produto no Mac
CP1 remoto verificado 90d2223b7ac8d53444b1a96ff31bf6155e7e8374.
Provisionar conforme [guia PG](../operations/livia-pg.md), depois
`./scripts/livia.command iniciar` em Mac com Docker Desktop. Porta 4185.
Credencial de bootstrap em .local/pilot/admin.txt, removida ao redefinir,
códigos em .local/pilot/mail. Arquivos locais privados jamais no Git.
Vínculo individual por e-mail, controle separado, plano de módulos de
homologação sem ativação externa. Histórico e revisão por empresa, operador
publica o conjunto, restauração cria versão nova.
Teste de identidade 3 em 30,06 s. Jornada pela API PostgreSQL 1 em 32,62 s
com rascunho, publicação, conflito, captura, preço, duas empresas, troca,
restauração e restart no checkout integrado com alterações de driver do CP3.
Chrome com mocks em 4 larguras, testes reais em curso. Linux histórico
com hooks de CP1, 2901 passaram. Em andamento CP3, integração PG do transporte
estrito, remoção de instruções de setor, browser real e regressões finais.
Próximo comando `LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_product.py`.

## CP3 · núcleo e integração offline
CP2 remoto confirmado a695001af2d20db5360e78d7b24897737d4f188e.
[Decisão de canal](../decisions/0036-livia-channels.md). Perfil publicado,
sem instruções setoriais na nova composição. Seleção de preço do simulador
mais restrita. Cliente de modelo sem proxy ambiente, controles de ativação,
interrupção de administração e isolamento de canal reforçados após revisão.
Chrome real desktop e móvel passou com captura sintética. Agente de banco
executou 49 testes de canal antes de exigir vínculo explícito em todos os
casos e mais cinco focados após a guarda. Repetição integral em andamento.
Nenhuma conta ou API real usada. Homologação de texto depende da configuração
privada indicada pelo proprietário. Áudio real permanece bloqueado em modo
privado. Próximo comando com PostgreSQL local
`LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_gateway.py tests/test_pg_ycloud.py`.

## CP4 · fronteiras simuladas aprovadas, teste externo pendente
CP3 confirmado 3f575939b95224c21d751eda6d9009f7ba5dc736.
51 testes de canal incluindo exigência de vínculo e negativa de backlog
em 131,98 s. Em seguida reforçados limites da janela privada, parada
do modelo, chamadas e tentativas e visibilidade da reserva. 4 testes
de gateway passaram em 35,56 s. [Roteiro e limites](../operations/livia-m1-canal.md).
Autorização condicional recebida para texto. Sem caminho privado fornecido
até este ponto. Não houve conexão externa ou pagamento. Áudio privado
bloqueado. CP5 em andamento. Uma falha em test_concurrent_recoveries_have_one_current_session
com várias suítes concorrentes no Mac, 42 testes de recuperação passaram
na repetição em 10,54 s. Não alterar AUD-01. Próximo comando com porta livre
`node checks/livia/pilot.js work/capturas`.

## CP5 · evidência visual e acesso local
CP4 confirmado em eed268056c26f96b3a4a225afc13da29e46ee461.
Chrome 158 com PostgreSQL, 1366 e 390 px passou nas duas rodadas,
incluindo administração, leitor, intervenção, permissões, recuperação,
publicação, reversão, módulos e axe. Vinte capturas sintéticas, seleção
em docs/evidence/livia-m1. Mac, porta 4185, iniciar duas vezes, parar,
reiniciar, confirmar 401 e admin em navegador com zero empresas, sair.
Wrapper de Mac compilado, assinatura local verificada, sem segredo embutido.
Linux isolado em 3f57593 passou 671+676+749+805. Worker 29, ponte 20,
modelo da prévia 2. Teste PG final conjunto em execução. Próximo comando
`LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_*.py`, com DOCKER_HOST
do Docker Desktop. Não parar a aplicação entregue para testes sem verificar
uso. Sem homologação externa.

## CP5 · entrega local para auditoria em 19/12/2026

Ponta remota conferida antes deste relatório em
7691e43cc019890db2a3642ee3ea9837264c67d5. Consultar origin para obter o
SHA do relatório. [Resultados, limitações e roteiro](../operations/livia-m1.md).
Na rodada final, 71 testes PG passaram em 101,55 s e 175 da seleção Mac
em 64,65 s. O teste de limites do decodificador foi executado no Linux.
A falha intermitente de recuperação não voltou a ocorrer na repetição.
Investigar concorrência em ambiente isolado. P95 de captura passou de
5,46 s para 6,48 s. AUD-01 aberto. Aplicação local vazia em 127.0.0.1:4185.
Aguardar auditoria do orquestrador. Não iniciar #27.

CP4 permanece pendente. A autorização de texto depende dos recursos
privados indicados pelo proprietário. Até esta entrega faltou o caminho
da configuração. Janela não iniciada, sem exposição ou uso de APIs pagas.
Não buscar segredos. Seguir [limites do canal](../operations/livia-m1-canal.md).
Áudio real bloqueado. Sem aprovação de operação comercial.

Para conferir a entrega, executar no clone exclusivo e esperar 0 e 0.

    git fetch origin && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'

Para reproduzir a jornada por API com o banco de testes preparado,
sem interferir no servidor entregue, executar

    LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_product.py

## CP5 · correção do atalho macOS

Remoto anterior verificado em f9fbb45cd686afa66e5205e2fc73059df763ef3a.
Reproduzido o erro -10006 antes do menu. O AppleScript interpretava
`launch` como comando. Renomeada a variável para `launcherCommand`
e agrupados os argumentos do shell. Aplicativo local recompilado e
assinatura verificada. Teste do código descompilado com seleção simulada
e sem abrir arquivos confirmou início, URL, presença do acesso e da caixa
de recuperação. HTTP 200. Interface nativa indisponível para inspeção
visual. Sem troca de senha ou reinício do serviço. CP4 continua pendente.
Próxima verificação no Mac de entrega após conferir a ponta remota
`open ../../outputs/Livia.app` e selecionar **Ver acesso inicial** em privado.
