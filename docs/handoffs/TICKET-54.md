# #54 · Agenda online e WhatsApp supervisionado
## Agenda por profissional e atendimento da recepção

Na branch exclusiva `codex/livia-login-ux` o titular aprovou a publicação
da prévia da Agenda e Pendências, depois a reativação das sugestões para
mensagens elegíveis dentro do teto existente de R$ 30 por mês. A revisão
anterior conferida no remoto e no servidor foi
`1268249263a8003be00a22399fdf557a98d00f61`. Nenhuma alteração nas políticas
de acesso, autenticação, canal, envio, modelos ou preços no código.

- A grade passa a mostrar o expediente inteiro com intervalos livres também
  em telas pequenas. Grade por profissional é o padrão. Dia compacto, semana
  e lista são opcionais. Indicador do horário sobre os eventos e sem interceptar
  toques. As permissões de cada coluna continuam valendo.
- Em Pendências, separar a conversa já entregue à equipe da ação de atribuí-la
  a uma pessoa. A devolução exige confirmação, recibos e atualização de
  contexto entre as ações autorizadas. Revisar uma eventual retomada de
  resposta em etapa própria. O texto sugerido só vai para o campo ao ser
  selecionado. Resposta rápida da recepção é distinta de sugestão gerada.
- Provas locais com dados fictícios em Chrome e inspeção das capturas de
  telefone, tablet e desktop, filtros, modos, lacunas, navegação e conversa.
  Corrigidos o corte do seletor em tela estreita e o rótulo de hora inicial.
  Sintaxe dos módulos, comparação dos 16 arquivos da base e cabeçalhos da
  instalação conferidos. Nenhum envio ou agendamento real de teste.
- A revisão publicada no GitHub antes do último ajuste de Desfazer foi
  `f6cb476510c99dc78176874687353d9c21bf1d61`. Usar sempre a revisão mais
  recente, que também preserva a autoria do rascunho e o foco ao desfazer.
  Quatro casos de grade passaram em Chrome. Oito cenários isolados de
  atendimento cobriram confirmação de retorno, nova mensagem concorrente,
  pedido humano, janela fechada, assunto sensível, edição e envio simulado.
  As abas foram conferidas em 820 px. Os testes de assistência precisam das
  dependências de `infra/waha-authority` instaladas para simular o Worker.
- Este checkpoint registra a implementação, não um comprovante de instalação.
  Acompanhar os testes de integração, pacote Agenda Linux e comparação de
  imagens. Usar só a revisão autorizada, com backup, canal ocioso e reversão.
  Conferir a chave de sugestões, o teto e a saúde depois da troca. Não repetir
  publicação nem intervenções com base apenas neste documento.

    git fetch origin && git rev-parse HEAD '@{u}' origin/codex/rj-virada
    PYTHONPATH=src:tests:checks/livia python -m pytest -q checks/livia/browser_grid54.py

## Integração do acesso online

Branch exclusiva `codex/livia-login-ux`. Revisão visual
`35c5f98d33a0534a53ccac41cea0667a184e21ba` integrada à revisão da Agenda
`6ba7c7299e2e54533f614df0bde62e3832f35b23`. Ambos os registros anteriores
estão preservados abaixo. Apenas o cabeçalho deste documento precisou de
conciliação. Os oito arquivos do acesso seguem idênticos à revisão visual.
Para a próxima atualização, partir da revisão efetivamente instalada,
conferir os dois históricos e preservar o novo acesso e as restrições de perfil.
Este registro de código não confirma a instalação. Conferir o pacote Linux,
a revisão em operação e as autorizações no ambiente privado.

## Login online da Lívia · revisão visual

- Repositório `zazacknazzo/rj-studio-ai`. O proprietário reservou
  `codex/livia-login-ux` exclusivamente para esta execução. Confirmar
  exclusividade humana novamente ao trocar de executor.
- Base aprovada `origin/codex/rj-virada` e última ponta verificada da branch
  antes deste checkpoint em `24896cc5972c787c216d27a6b0e2677d764f8ebd`.
  Consultar a ponta atual no remoto. Preservar os demais ramos e a PR 66.
- Escopo de interface do login online da [especificação de acesso](../specs/AGENDA-ACESSO-54.md).
  Nenhuma alteração nos serviços, tokens, cotas, destinatários, políticas
  de perfil, Agenda, canal ou modelos. Sem merge ou publicação no servidor.

**Checkpoint.** Escolhida a tela clara, sem foto, com marca verde. Google
Identity Services continua no frame próprio. O e-mail permanece acessível
se o Google falhar. O código usa um campo nativo, oito posições visuais,
colagem com espaços ou hífen, preenchimento automático e envio explícito.
Conservados os atalhos de convite e instalação, a escolha de perfis
autorizados, o primeiro acesso e a suspensão. A falha de leitura do contexto
oferece nova tentativa sem exibir o formulário local.

**Provas desta execução.** Mac, Python 3.14.7, PostgreSQL 17 descartável,
Worker local, equipes e provedores simulados. Antes das alterações, 15 testes
aprovados em `tests/test_google_login.py`, `tests/test_agenda_online54.py` e
`checks/livia/browser54.py`. Na seleção de 48 casos abaixo, 47 passaram na primeira
rodada. O WebKit detectou que redimensionar o botão do Google durante a
observação da própria caixa provocava um ciclo de notificações. Reproduzido
em isolamento. A correção em `google.js` acompanha a largura da janela do
frame. Os dois casos de `-k google_selection` passaram após a correção em
Chrome e WebKit. O teste novo de recuperação do contexto e colagem passou
nos dois motores. Os 48 casos têm resultado positivo entre as rodadas.
Ruff, formatação do teste, sintaxe dos seis módulos JS e verificação do diff
aprovados. A suíte integral do repositório não foi executada.

Inspeção visual em Chromium e WebKit, larguras simuladas de 320 a 1440 px.
Prévia local separada do pacote. Conferidos a renderização do botão oficial
sem login, a colagem com zero inicial, a orientação da tela, a prevenção
de duplo envio, a recuperação de erro e a instalação simulada. Sem uso de
conta real, entrega de e-mail, instalação em aparelho físico ou alteração de
produção. Pendente aprovação visual do proprietário antes de publicar.

**Próxima ação.** Em cópia limpa e com PostgreSQL exclusivamente descartável
em `LIVIA_PG_PORT`, conferir divergência zero, reler este registro e reproduzir
a prova de navegador. Não publicar nem abrir o canal.

```sh
git fetch origin && git status -sb && git rev-parse HEAD origin/codex/livia-login-ux
git rev-list --left-right --count HEAD...origin/codex/livia-login-ux
export LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_BROWSER54=1 PYTHONPATH=src:tests:checks/livia
python -m pytest -o addopts='' --tb=short -ra tests/test_agenda_online54.py tests/test_google_login.py tests/test_luna87_online.py tests/test_pg_identity.py tests/test_agenda_deploy87.py tests/test_agenda_entry53.py tests/test_agenda_team53.py tests/test_luna_owner54.py checks/livia/browser54.py checks/livia/browser54_poll.py
```

## Acesso exclusivo à Agenda

Base conferida em origin `24896cc5972c787c216d27a6b0e2677d764f8ebd`.
Exclusividade mantida em `codex/rj-virada`. Preservar main, PR 66 e os demais ramos.
A permissão Somente Agenda restringe a conta operacional às colunas concedidas.
O servidor omite notas, conversas, preferências, histórico de alterações e telefones
completos. Busca de agendamento com quatro caracteres e até oito resultados,
sem listagem do CRM. Gerência continua responsável por conceder as colunas.
Uma remarcação preserva notas internas. Não combinar com Recepção ampla.
Manter importações reais, decisões de público e autorizações fora do repositório.

Ruff e sintaxe dos módulos verificados. Primeira busca em teste recusou a chave da
operação. Contrato corrigido. Dois testes da suíte local tiveram respostas vazias
em estado e recuperação durante sobrecarga do Mac. Repetir em banco descartável.
Conferir testes e pacote Linux antes da instalação. Verificar a revisão remota
com `git ls-remote origin refs/heads/codex/rj-virada`. Próximo teste com PostgreSQL
descartável configurado, `LIVIA_PG_TEST=1 pytest -q tests/test_agenda_team53.py`.

## Recepção · serviços em sequência e bloco único

Escrita exclusiva mantida em `codex/rj-virada`, repositório
`zazacknazzo/rj-studio-ai`, base e última ponta conferida em origin
`1e44dd0c01a5f5d1404f289ea9989c7ad70f75e6`. Conferir a ponta remota e
combinar exclusividade com o proprietário ao trocar de executor.
Preservar main, PR 66 e os demais ramos.

Uma profissional por sequência, seleção múltipla na ordem de atendimento,
busca, ordenação, preço e término calculados. Ajustar o término desloca o
início e mantém a duração cadastrada. Para combinar profissionais ou criar
pausas, usar a edição por etapa. Blocos juntam apenas ocupações adjacentes da
mesma visita e coluna. O servidor continua recebendo cada etapa em uma única
operação versionada e validando as vagas. Sem mudanças nos modelos, login,
autorização ou canal.

Foram aprovados 4 testes de composição em `checks/livia/browser_sequence.py`
e 9 regressões em `browser53.py`, `browser_agenda52.py` e `browser53_drag.py`
com equipes fictícias, PostgreSQL descartável, Chromium e WebKit.
Ruff e revisão das telas concluídos. Sem falhas nessas suítes.
Pendente neste checkpoint o pacote Linux e a verificação de integridade no
destino. O reinício encerra sessões. Não usar dados reais em testes nem
abrir o WhatsApp. Manter registros operacionais fora do repositório.
Próximo comando após conferir o SHA remoto:
`gh workflow run agenda-release.yml --ref codex/rj-virada -R zazacknazzo/rj-studio-ai`.

## Leitura inicial do canal integrado e acesso simplificado

Branch exclusiva `codex/rj-virada` em `zazacknazzo/rj-studio-ai`. Base remota
conferida em `codex/tribel-orquestrador-online` no commit
`9ac54f57ee95e87b946c50ed8dc2a6ecb6776120`. Preservar main, PR 66 e demais branches.
Conferir ponta remota antes de continuar e combinar exclusividade com o proprietário.

O canal de agenda interna com resposta livre aceita `v2_plan_output_tokens`
entre 1024 (padrão) e 2048. Só a leitura inicial usa a folga de entrada,
mantendo o custo máximo reservado por etapa. O consumo efetivo pode subir.
As revisões, a redação, as autorizações e a retenção de respostas incompletas
continuam iguais. Não há repetição automática. O registro reflete o limite enviado.

Verificação local com ambientes descartáveis e provedores simulados passou
em 46 testes de acesso, 84 do canal e leitura e 38 do adaptador e orçamento
(quatro comuns aos últimos dois grupos), além de Ruff. Sem falhas nessas suítes.
Ainda é possível esgotar a leitura. Faltam empacotamento, verificação no destino
e avaliação real em janela autorizada. Não abrir o canal pelo simples deploy.
Dados operacionais e de migração ficam em registro privado fora do Git.
Próximo comando após conferir a ponta publicada do ramo:
`gh workflow run agenda-release.yml --ref codex/rj-virada -R zazacknazzo/rj-studio-ai`.

## Entrada por Google ou código de uso único · versão em teste

Em `zazacknazzo/rj-studio-ai`, o proprietário reservou ao orquestrador online
a escrita exclusiva em `codex/tribel-orquestrador-online`. A base conferida
em `origin/codex/tribel-acesso-e-agencia` e a última ponta verificada antes
deste checkpoint na nova branch foram `5dd2c8cdf3bd6b93f1f12b32a8bb0a06dcf8671d`.
Consultar a ponta atual no remoto. Antes de trocar de executor, confirmar
exclusividade com o proprietário. Preservar main, PR 66 e demais branches.

**Concluído na branch.** [0058](../decisions/0058-acesso-online.md) e
[guia](../operations/acesso54.md). Google e código de e-mail independentes,
inclusive na Administração. Sem senha ou autenticador online. Sem alteração
de esquema. Mantidos o acesso local, a instalação pelo navegador, os vínculos,
a seleção de perfil e a suspensão. Testes do Google e da identidade incluídos
na seleção de CI da Agenda.

**Evidências da execução.** Na base, foram reproduzidos o teste de identidade
Google e o de convite adiado. Nesta revisão foram aprovados 23 casos de acesso,
identidade, integração e implantação, 17 de equipe, entrada e sessão do titular
e 6 de navegador em Chromium e WebKit. PostgreSQL 17 e Worker locais, dados
sintéticos, SMTP de ensaio e Google simulado. A prova de assinatura usa chave
gerada no teste. Ruff, formatação Python dos arquivos alterados, sintaxe
JavaScript e shell conferidos. Sem execução da suíte integral.

A primeira rodada esperava 404 nas rotas antigas de senha. O servidor recusou
POST com 405, corrigido no teste. No ensaio extra, a primeira configuração
temporária ocultou o arquivo de acesso ao cluster descartável. Corrigida a
ordem de inicialização, `checks/livia/seed54.py` passou. Após revogar os
fatores de duas contas fictícias pela rotina offline, o código da base
reabriu a mesma instalação de ensaio, permitiu a entrada das duas contas
pelo fluxo anterior e manteve a gerência e a visita. Essa prova não cobre
o pacote na VPS nem uma restauração da instalação vinculada.

**Pendente.** Com autorização específica, conferir caixas e contas ativas
antes de instalar. Uma conta ativa pode entrar sem receber convite. Validar
Google, entrega real, cota de correio, os dois perfis, suspensão e retorno
em ambiente controlado. Não publicar no servidor, migrar, disparar mensagens
ou convites, chamar serviços pagos ou reativar o canal sem autorização.
O problema de geração incompleta continua separado desta alteração.

**Próximo comando** para retomada em cópia limpa com ambiente de teste
preparado e `LIVIA_PG_PORT` apontando exclusivamente ao PostgreSQL descartável.

```sh
git fetch origin && git status -sb && git ls-remote origin refs/heads/codex/tribel-orquestrador-online
git rev-list --left-right --count HEAD...origin/codex/tribel-orquestrador-online
```

Confirmar a branch e divergência zero. Ler este registro e reproduzir com
Python 3.12, dependências do piloto e Worker de teste local.

```sh
export LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests:checks/livia
python -m pytest -q -o addopts='' --tb=short -ra tests/test_agenda_online54.py tests/test_google_login.py tests/test_luna87_online.py tests/test_pg_identity.py tests/test_agenda_deploy87.py
python -m pytest -q -o addopts='' --tb=short -ra tests/test_agenda_entry53.py tests/test_agenda_team53.py tests/test_luna_owner54.py
LIVIA_BROWSER54=1 python -m pytest -ra checks/livia/browser54.py checks/livia/browser54_poll.py
```

Na nuvem, o lançador do Playwright usou o binário Chromium local no lugar
do canal Chrome e as bibliotecas locais do WebKit. Usar diretórios temporários
separados. As seções a seguir registram versões anteriores.

## Primeiro acesso, Google e instalação pelo navegador

Branch exclusiva `codex/tribel-acesso-e-agencia`, base remota
`697dfc877c38b13e57673e76d956709880a14043`. Verificar a ponta com
`git ls-remote origin refs/heads/codex/tribel-acesso-e-agencia`.

A entrada online distingue convite, recuperação e autenticador. A administração
pode manter a conta inativa, ativar separadamente e confirmar o envio de um
convite para quem ainda não concluiu o primeiro acesso. A rota `/#instalar`
explica a instalação do aplicativo web. Ícones e fontes são locais.
Sem armazenamento offline de fichas, sem mudança de destinatários do canal.

O identificador público opcional `google_client_id` habilita Google Identity
Services para Gmail verificado e previamente cadastrado. O servidor valida
assinatura, emissor, destinatário, validade e desafio de uso único. Uma prova
curta permite escolher o perfil e exige o mesmo autenticador do fluxo de
senha. Somente o titular da instalação pode escolher também sua conta
operacional com o sufixo +agenda. O vínculo com o identificador Google é
gravado após o segundo fator. Nenhuma chave privada do cliente é necessária.

Na instalação anterior, em pausa, salvar configuração e controle e aplicar
`ALTER TABLE accounts ADD COLUMN IF NOT EXISTS google_sub text`
como proprietário do banco de acesso. Para voltar, restaurar imagem e
configuração antigas mantendo a coluna opcional. A versão anterior rejeita a
nova chave de configuração. Não enviar convites nem reabrir o canal no boot.

Ruff passou. Ensaios com PostgreSQL descartável, Worker local e entregas
fictícias passaram após instalar a dependência de teste Miniflare ausente na
primeira tentativa. Incluem gerência dupla, revogação, convite posterior,
tokens de teste assinados, interrupção da fila e quatro casos no Chromium
e WebKit com Google simulado. A autorização real na conta pessoal segue
pendente. Próximo comando de empacotamento
`gh workflow run agenda-release.yml --ref codex/tribel-acesso-e-agencia`.
Conferir restauração no CI, revisão, acesso anônimo e pausa antes da troca.

## Interrupção antes da leitura da Agenda

Na branch exclusiva `codex/tribel-acesso-e-agencia`, base confirmada
`e13055dcecdc19b5e5d3c47dde89c75e609b8bce`, uma nova entrada assinada
entre a validação e o contexto do CRM fazia a mensagem antiga pedir revisão
humana. Uma tentativa de processar a sucessora durante o bloqueio ainda
podia esbarrar na proteção do banco. A entrada obsoleta agora segue a
rotina de interrupção. Uma retenção genuína encerra as mensagens ainda
intactas da mesma conversa na mesma transação.

Em PostgreSQL descartável com Worker local, o teste de concorrência falhou
antes da correção e passou depois dela, incluindo uma única confirmação
fictícia sem repetição. Ruff passou nos arquivos envolvidos. Para repetir,
`LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 python -m pytest tests/test_luna87_channel.py -k new_message_before_context`
com a infraestrutura de ensaio. O teste não comprova entrega externa.
A correção emergencial usa apenas os dois módulos sobre a instalação
anterior. Ao instalar a imagem consolidada, retirar a sobreposição.
Acompanhar os limites no recibo vigente, sem renovar, repetir mensagens
ou inferir autorização deste documento. O trabalho de acesso segue separado.
Verificar ponta com `git ls-remote origin refs/heads/codex/tribel-acesso-e-agencia`.

## Plano de isolamento do piloto

Branch `codex/tribel-acesso-e-agencia`, base remota conferida
`89e09de97bba8a9addfd223fec79699cf8fcf545`. Consultar a nova ponta com
`git ls-remote origin refs/heads/codex/tribel-acesso-e-agencia`.

A [proposta 0057](../decisions/0057-planejar-instalacoes.md) compara caminhos
para #26. O inventário local rejeita sobreposição declarada de empresas,
instalações, projetos, domínios, dados, autoridades, canais, credenciais e
destinos de cópia. Executado o exemplo fictício e 23 testes com êxito.
Conflitos declarados não provam isolamento efetivo. Continuam pendentes
o ensaio de carga conjunta, a restauração independente e o controle de
acesso cruzado antes de qualquer segunda empresa em produção.

Na frente do canal, o [pacote Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52886305324)
da revisão `35c54f2c190792710a4d3f3afd828f70f2bb9c6e` passou pelo ensaio
de restauração e reinício. Operação em pausa, versão do Worker, namespace,
vínculos, lista e contadores conferidos. Ativação temporária verificada nas
duas pontas com encerramento programado. Não inferir vigência a partir deste
registro. Consultar a autorização atual antes de qualquer nova intervenção.
Nenhum ajuste de primeiro acesso ou proposta de isolamento entrou nesse pacote.

Próximo comando de verificação local
`PYTHONPATH=src python -m rj_studio_ai.livia_pg.installation_plan < checks/livia/instalacoes-exemplo.json`.
Antes de codificar o fluxo de produção audiovisual, validar os campos de
briefing e as responsabilidades com a equipe interessada.

## Primeiro acesso na Agenda online

Branch exclusiva `codex/tribel-acesso-e-agencia`. Base inicial do canal em
`5272b55ed6507f67c20c1bdba333d175393bfe0a`, avançada sem divergência para
`35c54f2c190792710a4d3f3afd828f70f2bb9c6e` após verificar a publicação em
`origin/codex/rj-whatsapp-supervisionado`. A nova branch não altera a produção.

O e-mail identifica a conta exata, incluindo apelidos com +, e encaminha ao
convite ou à recuperação. O endereço do link indica só a tela. Após salvar a
senha, a aplicação solicita o segundo fator sem repetir o preenchimento.
Uma falha nessa etapa volta à entrada com a senha já salva. Não há sessão
antes do autenticador. Nenhuma mudança nos papéis ou na conversa.

Provas locais em PostgreSQL descartável, Chrome e WebKit com HTTP e e-mail
interceptados. Faltou o WebKit da versão instalada e um ensaio combinado
esgotou o volume temporário. Instalado o navegador correspondente e reduzido
o uso de disco, a execução isolada passou nos dez testes de
`tests/test_agenda_online54.py` e `checks/livia/browser54.py`. Ruff e sintaxe JS
passaram. O ensaio não comprova entrega SMTP real, ativação de alias na conta
do provedor ou posse de um autenticador. Sem envio real.

Pendente verificar o inventário de duas instalações fictícias. Próximo comando
`PYTHONPATH=src python -m pytest -q tests/test_installation_plan.py` após incluir a prova.
Consultar SHA publicado com `git ls-remote origin refs/heads/codex/tribel-acesso-e-agencia`.

## Um convidado temporário na janela supervisionada

Branch exclusiva `codex/rj-whatsapp-supervisionado`, base conferida em origin
`5272b55ed6507f67c20c1bdba333d175393bfe0a`. A solicitação do titular autoriza
um segundo participante apenas nesta janela e permite reservas reais de teste.
Nenhuma alteração de login, tom, áudio, operação manual ou atendimento geral.

O Worker exige o identificador derivado do escopo em `GUEST_PARTICIPANT`,
data limite em `GUEST_UNTIL_MS` e ativação assinada que coincide com ambos.
O operador usa `owner_control.run("window", ..., guest=...)` com a entrada
privada em E.164. A autorização local expira ou pode ser retirada antes.
A lista permanente continua unitária. A conversa automática verifica o
remetente a cada etapa. Custos e respostas compartilham o saldo restante.

Provas em bases descartáveis com HTTP capturado e sem inferência paga.
Os 37 testes do Worker passaram. O ensaio integrado primeiro barrou o
convidado na reserva do modelo. Corrigida a consulta da permissão vigente,
os dois casos passaram no Linux, incluindo consulta, confirmação, entrega,
bloqueio de grupo e terceiro e retirada do comprovante. Ruff passou.
Falta validar o pacote, atualizar o mesmo Worker e a VPS em pausa, verificar
vínculos e contadores, programar encerramento, abrir e verificar os dois lados.
A entrega real depende de mensagem iniciada pelo convidado. Sem repetição.
Próximo comando após o push e conferência do SHA
`gh workflow run agenda-release.yml --ref codex/rj-whatsapp-supervisionado`.

# #54 · Agenda online e WhatsApp pessoal

## Sessão restrita na Agenda vinculada

Branch exclusiva `codex/rj-whatsapp-supervisionado` no repositório
`zazacknazzo/rj-studio-ai`. Base conferida em origin, ponta da gerência dupla
`59293f60b0d97091268005a2744ca3d561bc7604`. Consultar o SHA deste checkpoint
com `git ls-remote origin refs/heads/codex/rj-whatsapp-supervisionado`.

Implementada a [sessão temporária](../decisions/0056-sessao-supervisionada-na-agenda.md)
com lista unitária, vínculo próprio e limites da autoridade existente.
No ensaio de catálogo extenso, a resposta inicialmente parou por
`context_limit`. Corrigido o uso do limite configurado nas etapas de resposta
livre, mantendo o padrão. A configuração de ensaio usou 49.152.

Passaram Ruff e formatação dos arquivos alterados. Em Linux descartável com
PostgreSQL e Worker local, passou o novo teste de vínculo, prova divergente,
congelamento, admissão, grupo, reserva e revogação. Passaram mais 17 testes
de orçamento, equipe online, canal e sessão anterior. Em ensaio privado
separado, o catálogo completo, as colunas e o recesso passaram juntos com
essa janela. Foram usadas respostas simuladas e clientes fictícios.

Próximo comando em ambiente descartável com os serviços de teste configurados:
`LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 pytest -q tests/test_luna_owner54.py::test_owner_window_on_linked_internal_agenda`.
Conferir pacote Linux, custódia do diário, pendências e consumo antes de
qualquer migração. Sem alteração da entrada ativa, emissão externa, teste de
modelo pago ou autorização de atendimento público. AUD-01 aberto, AR-02 restrito.

## Gerência compartilhada da equipe vinculada

O titular reservou a branch `codex/rj-gerencia-dupla` de
`zazacknazzo/rj-studio-ai` para esta alteração. Base conferida em origin
`0e9488747b16105daf2ed5da549dd472fc49cb36`. Consultar o SHA publicado com
`git ls-remote origin refs/heads/codex/rj-gerencia-dupla` antes de retomar.

A Agenda integrada aceita a segunda conta opcional de gerência no vínculo
privado de uma nova instalação. As duas contas são individuais e têm os
mesmos poderes. A administração permanece separada. A versão anterior do
vínculo continua válida sem o novo campo. Mudança na dupla exige migração.
Ver [operação](../operations/infra87.md). Sem credenciais ou dados pessoais
no repositório. A mudança não ativa o atendimento nem substitui a agenda oficial.

Em contêineres descartáveis Linux, com PostgreSQL e Worker local, passaram
os três testes de `tests/test_luna87_online.py`, inclusive a revogação de uma
sessão sem afetar a outra, as duas escritas de gerência, a recusa de promoção
por permissão de coluna e a divergência do vínculo após reinício. O painel
de administração com respostas simuladas preparou cada convite em larguras
de 390 e 1280 px. No ensaio mais amplo, o contêiner de testes não incluía
o simulador de correio e o cliente de cópia do PostgreSQL. Após incluir a
caixa fictícia, o ensaio TLS passou. A recuperação lógica requer `pg_dump`.

Para repetir após conferir a revisão, use o cluster descartável e o Worker
local da D88 com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0
.venv/bin/python -m pytest -ra tests/test_luna87_online.py`. Verifique o
pacote Linux antes de instalar. Permanecem pendentes a implantação integrada,
o correio autenticado, a conferência dos agendamentos futuros e os aceites
de operação. A autorização de teste restrito não abrange clientes.

## D88c · Sinalização do canal e retomada segura

Sobre 6d64ce9. O estado privado considera a entrada geral do piloto.
O monitor da instalação vinculada separa a saúde do painel da autorização
local e retém o sinal de sucesso durante uma pausa. Após reiniciar, conferir
e pausar a autoridade antes da retomada. A simulação com autoridade ainda
ativa recusou a retomada direta, aceitou pausa e retomada autenticadas e
não reenviou a mensagem. Passaram esse teste e dez casos de migração de
público e compatibilidade. Para reproduzir no ambiente descartável da D88
trocar os caminhos do comando por `tests/test_pg_pilot.py::test_migrate_in_place
tests/test_ycloud_commercial.py tests/test_luna87_online.py`. Conferir a CI
e seguir o [procedimento](../operations/infra87.md). Sem tráfego comercial,
nova compra ou alteração em produção. Aguardando escolha de hospedagem.

## D88b · Operação local da instalação integrada

Sobre 347d8f9. A revisão anterior passou no ensaio Linux com cofre S3
simulado e restauração dos três bancos e do diário em pausa. A nova
revisão limita o uso dos controles autenticados ao próprio contêiner.
O reinício exige pausa sem continuidade habilitada. O teste de partida
com PostgreSQL 17 descartável e provedores simulados passou, incluindo
recusa de acesso remoto e congelamento. A seleção da CI de Agenda agora
inclui os arquivos test_luna87. Conferir os resultados da revisão no PR
e repetir o comando da D88 abaixo em instância descartável. Sem abertura,
nova contratação ou tráfego real. Aguardar a escolha de hospedagem.

## D88 · Integração e preparação de hospedagem do RJ

Sobre 940dde2, sem alterar a produção ou contratar serviços. O canal interno
supervisionado pode selecionar a fala livre. Visita, CRM e saída aprovados
são gravados juntos. Pausa e mensagem concorrente invalidam a prévia. A
instalação vinculada usa o controle individual da equipe e a mesma Agenda
do canal. Ver [decisão](../decisions/0055-atendimento-integrado.md) e
[operações](../operations/infra87.md). O protocolo financeiro vigente não
autoriza as releituras adicionais do laboratório.

Passaram 348 testes no conjunto de integração com PostgreSQL 17 descartável,
incluindo os fluxos da equipe e as interrupções. Testes adicionais passaram
na disputa pela vaga em ambas as ordens, na inicialização vinculada e no
bloqueio de acesso sem autenticação. Ensaios com API e entregas simuladas.
No navegador, Chromium 1366 e 390 e WebKit 320, com dados sintéticos.
A cópia lógica recriou uma restrição com representação diferente. Para a
instalação integrada usar cópia física com diário, manifesto e conferência
independente. O retorno fica isolado até conciliar a autoridade de envio.

Repetir na raiz com a preparação de teste local da equipe, PostgreSQL e
Worker descartáveis. Nunca apontar para o salão.

```sh
LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 LIVIA_PG_PORT="${LIVIA_PG_PORT:?}" \
  .venv/bin/python -m pytest -ra tests/test_luna87*.py tests/test_agenda_deploy87.py
```

Conferir CI da revisão e central D88. Aguardar escolha de infraestrutura.
Faltam ensaio no destino, confirmação de domínio e e-mail, validação dos
limites do canal, migração e abertura supervisionada. Salon Soft oficial.

## D86d · Uma etapa identificada por serviço e data

Depois da primeira bateria completa, a repetição começou pelos casos
críticos. A D86c cobriu 99 roteiros. Em D095, os dois Lunas concordaram
no serviço, visita e dia. Um citou só o serviço e o outro repetiu a data
e o serviço em ordem inversa. A prova do serviço, literal e independente,
continua válida quando a data comum está explícita, é única e não há
outros números. Uma visita concorrente invalida a decisão na gravação.
A D86d prioriza essa jornada e continua a fila dentro do mesmo teto.
Verificar test_luna86_coordinates, testes de integração e resultado na central.

## D86c · Retomar a oferta sem confundir consulta e execução

A D86b percorreu os 115 roteiros, com 112 até o fim e 103 alterações
verificadas. Restaram três interrupções e quatro operações ausentes.
A reconsulta agora pode preservar a origem das oportunidades e preencher
o preço aprovado de uma opção vigente sem reapresentar a vaga. Uma busca
com sequência divergente pode voltar para o outro Luna antes de substituir
a opção. Uma recusa geral confirmada não depende de concordância sobre
o encerramento de cada serviço. Os dois leitores continuam obrigados a
identificar a mesma visita e a mesma operação. Âncoras de serviço, data
e hora independentes conservam a prova do pedido e a trava de versão.
Uma leitura interrompida da oferta simples ganha orientação na única
repetição já prevista. Sem processamento da fala. Validar com test_luna86*,
suíte de Agenda e CRM e rodadas isoladas dentro do saldo global da D86.

## D86b · Conferência da oferta e da pergunta atual

Na prévia os 69 turnos terminaram. N842 recebeu uma espera comercial por
referência incompleta na conferência de uma oferta já revalidada. Pedir a
fonte atual aos dois Lunas e distinguir referência redundante de prova ausente.
Manter as travas de contato. A autora diferencia pedido de início, consulta
de prazo e recibo. A confirmação de leitura já tem o recibo logo acima.
Sem bloqueio por estilo ou transformação do texto. Reexecutar os 115 casos
com o saldo da D86. As medidas da prévia ficam separadas na central.

## D86 · Conjunto escolhido, prazos e conversa

Atribuir os horários a saída, evento ou transporte é tarefa independente
dos dois Lunas. As referências ficam privadas e não são usadas para controlar
a mensagem. Na composição, só a necessidade nova orienta o campo pedido_agora.
A ficha separa o fechamento de um subconjunto de uma recusa de contato.
Só arquivar a parte substituída com duas decisões independentes e prova
na mesma oferta e visita. Discordância comercial não autoriza nem impede
a gravação. Sem filtro de fala. A D85 deixou imprecisões de prazo, repetições
e um interesse solto. Verificar com `pytest -q tests/test_luna86*.py`,
suíte PG descartável e a bateria completa na ordem D86 de US$ 3 no total.
Sem WhatsApp, amostra independente, merge ou produção. Registro na central.

## D85f · Datas já na abertura e preço após a escolha

A abertura recebia só 15 dias, o restante da conversa 36. A mesma referência
de 36 dias chega agora aos dois Lunas desde o início. Quando a cotação própria
foi conferida, os itens já estão ativos e a escolha foi mostrada, um interesse
automático ainda sem preço pode receber a referência de entrega. Não inventar
consulta comercial nem sobrescrever valor anterior. A gravação continua sujeita
a recibo, versão e preço. Conferir os testes test_luna85* e a central D85.

## D85e · O que a cliente pediu e o que o orçamento permite

Uma cotação para a própria titular já não cria uma oportunidade sem
decisão comercial na leitura livre. Uma substituição sem par fora dos
serviços escolhidos não pode executar e sai do plano antes da revisão
da reserva. A leitura original fica no diário. Recusas e condições continuam
visíveis, sem contornar o voto. A oferta que a Agenda manteve disponível
ganha evidência de reconferência também no caso positivo. Os dois Lunas
continuam responsáveis pelo texto. Usar test_luna85*, testes de integração e
o saldo da ordem D85 em jornadas fictícias. Sem WhatsApp nem produção.

## D85d · Conferência antes do voto

Em D85c, houve 489 respostas em 507 turnos e 94 alterações com recibo.
Os dois leitores podem citar a mesma etapa por trechos complementares.
A abstenção impede a ação curta. Só uma leitura truncada e medida pode
recomeçar uma vez, antes das ferramentas. A verificação compara fatos
antes do voto, que continua vinculante. Nenhum trecho da justificativa
é interpretado. A recusa validada protege o contato mesmo se houver dúvida
sobre a venda. Uma comparação pode calcular preços sem abrir interesse.
Validar com test_luna85*, suítes de Agenda e CRM e jornadas completas
no saldo da D85. Canal e produção fechados.

## D85c · Verificação do conjunto

D85b perdeu conexão durante a validação. As interrupções e falhas funcionais
estão separadas na central. Agora as citações independentes de serviço e de
data preservam o alvo e os dois consentimentos. O filtro por prazo explicita
a diferença entre duração incompatível e ocupação. Ao revisar, só a autora
recebe seu rascunho anterior com a objeção. A revisão final permanece cega
ao primeiro voto. Uma consulta sem evento ou comando com plano aprovado
e sem retorno pendente não inventa uma suspensão comercial.
Usar os testes da D85 e a suíte da Agenda. Sem liberar WhatsApp ou produção.

## D85b · Continuidade de horário e orçamento

A primeira etapa de D85 teve 116 respostas, mas perdeu uma reserva e incluiu
previsões não pedidas. A nova versão leva o limite da busca na oferta válida,
separa o pedido atual da mensagem, reconhece o preço combinado de serviços
de interesse e mantém as decisões e a redação com os dois Lunas. A verificação
segue no mesmo limite financeiro. Resultados na central da #54 e #60.
Repetir o comando da D85 para os testes locais, sem chamadas externas.

## D85 · Escopo da consulta, do contato e da visita

Após f3bb41b no rascunho do PR #66. O planejamento livre mede o pedido real
antes de cortar o histórico e separa os exemplos de voz. A ficha da titular
explicita visitas e presença. O horário de término é uma estimativa. Uma
proposta pendente de cancelamento continua vinculada apenas àquela visita.
Outro alvo exige ordem atual, análise independente e unicidade na Agenda
inteira. O CRM separa substituição de demanda e adiamento de desistência e
recusa de contato. Não há análise de estilo ou reescrita em código.

A execução offline anterior falhou porque os testes sem banco carregavam
a memória do PostgreSQL. A importação agora depende de uso do adaptador.
Conferir a validação na central da #54 e #60. Versão experimental, sem
homologação ou canal ativo. Para reproduzir as verificações locais focadas

    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna*85*.py tests/test_luna_deadline84.py tests/test_luna_history_after79.py

## D84 · Continuidade do aceite e prazo compartilhado

Rascunho do [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66),
após 7cd6e1b. O protocolo de redação livre continua opcional. A leitura de horário
só chega à redação e à revisão quando os dois pareceres concordam e o recibo da
prévia pertence à opção aceita. Entrega e gravação continuam condicionadas à
revalidação. A simulação contextual usa até 50 s no turno, com posse de 55 s.
Uma recusa de prazo, saldo ou posse no fechamento descarta a prévia.
O parecer final no protocolo livre tem uma única decisão, aprovação ou objeção.
Margens da busca e referências aceitas em shown chegam às duas etapas da
redação. A verificação da agenda e a redação continuam separadas.

Conferir resultados, falhas e custos na central de orquestração da #54 e #60.
Não reabrir rodadas encerradas. Sem canal externo ou produção. Para retomar
a verificação de prazo e escopo localmente, sem chamadas ao provedor

    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna*84.py

## D74 · Agenda e ficha com redação livre

No rascunho do PR #66, após aa5de68, o protocolo opcional restringe referências a
vagas, operações atuais e cancelamentos aos dados da Agenda. A ficha distingue
um preço comunicado de um cálculo disponível. A revisão de uma mensagem após
a perda de vaga não autoriza outra reserva. A redação continua única e livre.

Conferir a rodada de desenvolvimento e as pendências na central de orquestração
da #54 antes de retomar. Não repetir rodadas encerradas. Sem ativação no salão.
Para conferir localmente, em cópia com as dependências instaladas, sem rede

    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_free*.py

## D54 · Agenda integrada e segunda auditoria

Candidata no [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66)
sobre o #65. Consultar [resultados, falhas e pendências](../evidence/54/integrada-d54.md).
A prova do canal em conjunto com a recepção vale no ambiente interno de
ensaio. O Mac pessoal continua na D53. Não importar reservas, trocar a
agenda oficial ou reabrir o WhatsApp nesta revisão. A R06 parou. A R07 terminou com
três silêncios. Não repetir essas rodadas ou usar chamadas independentes.
As correções posteriores à R07 ainda precisam de prova real.

Para reproduzir sem IA externa, em PostgreSQL local **descartável** com
pgvector, dependências do piloto e Worker instalados, definir LIVIA_PG_PORT
e configurar o proprietário do banco de ensaio conforme scripts/ci_agenda.sh.

    LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests:checks/livia python -m pytest -q tests/test_luna_{catalog_ref,check_status,name,preco,slot_proof,team,last_slot,stale}54.py

## D52 · Interface da recepção

27/12/2026. A pedido do titular, a revisão de interface parte do PR #64 em
`d8ef666`. A seleção acompanha a busca. Rascunhos de resposta são privados
da sessão na aba. A edição de visita mostra diferenças, preserva intervalos
e impede uma remarcação sem alteração. O guia opcional fica em Minha conta.

[Mapa dos 21 achados, critérios de aceite e ensaios](../evidence/54/recepcao-d52.md).
Conferir o teclado virtual e o zoom nativo em aparelhos reais antes da
liberação. A D51 encerrou. Sem nova janela pessoal ou mudança da D38.

## D50 · assumir, responder e devolver com mensagem pendente

27/12/2026. O titular pediu sugestão no campo da conversa assumida, envio
pelo painel e resposta à última mensagem pendente na devolução. A branch
`codex/livia-54-atendimento-d50` parte do PR #63 em `00d00ef`. Mudança da
regra anterior restrita à devolução confirmada no painel contextual com
operador habilitado. A retomada geral mantém o corte de admissão.

A última mensagem de texto precisa ter origem verificada, pertencer à sessão
e estar sem resposta nem tentativa automática. A confirmação cita a pergunta.
O recibo, o controle e o retorno à fila são gravados em uma transação. Uma
nova tomada antes da primeira tentativa pode interromper o trabalho. Nesse
caso é possível devolver de novo após conferir o histórico. A execução e a
entrega continuam sob autorização, limite financeiro e auditoria normal.

O rascunho usa identidade própria de cobrança e não executa ferramentas nem
grava no CRM. Antes de comprar uma sugestão pessoal, reservar espaço para
mais um par de chamadas. O painel nunca envia o texto sem ação do operador.
Composição manual só após assumir, com nova entrada na janela pessoal e
saldo de envios. Uma resposta pelo aplicativo empresarial ainda pausa a
sessão pessoal. Conferir recibos quando houver incerteza, sem repetir.

Provas locais com entradas assinadas, PostgreSQL descartável, Worker local,
Lunas programados e HTTP capturado. Cobertura de painel em tela de celular,
migração de uma base existente, reversão da transação, troca de mensagens
durante sugestão, devolução com e sem pendência e limites por sessão.
O primeiro teste novo de navegador falhou por executar o modelo simulado
dentro do loop do Playwright. A fila agora é drenada após sair do navegador.
A repetição passou. O ensaio de uma escolha feita durante a pausa mostrou
que a oferta anterior perde a autoridade para efetivar uma visita. Manter
essa proteção. A retomada permite responder e consultar a Agenda novamente.

Passaram os 37 testes do Worker, uma seleção de 40 casos de atendimento,
orçamento e Agenda e 8 casos focados após os ajustes finais, com sobreposição.
O pytest geral direto no Mac exigiu repetir G0 com a barreira de rede e áudio
com prlimit. Essas duas seleções passaram em Linux sem rede, 44 casos.
Reproduzir com as dependências do ensaio instaladas.

    npm test --prefix infra/waha-authority
    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests:checks/livia python -m pytest tests/test_owner_return50.py tests/test_owner_manual50.py tests/test_draft_budget54.py tests/test_connected_browser49.py tests/test_luna_owner54.py tests/test_luna_upgrade49.py tests/test_luna_assistance.py tests/test_luna_booking54.py

Verificar a CI e o [registro de orquestração](https://github.com/zazacknazzo/rj-studio-ai/tree/docs/orquestracao-54-pessoal-02d9314/docs/orquestracao)
antes de qualquer intervenção. A D49 só cobria a instalação anterior.
[Procedimento de manutenção e de abertura](../operations/canal54.md).
Atualização do mesmo Worker, migração em pausa e janela com
`--operator-replies` exigem autorização do titular. Este código não autoriza
publicação, reabertura, merge nem operação comercial. Sem validação com
modelos pagos ou no aparelho nesta etapa.

## D48 · Agendamento, Conversas e ficha

Em 27/12, o titular pediu rever as três telas do painel e devolver uma conversa
à Lívia. Branch codex/livia-54-interface-d48 exclusiva a partir do PR #62 em
7f13184. Esta autorização de interface substitui a preservação visual anterior
apenas nessas superfícies. Sem alteração de voz, agenda oficial ou produção.

O painel pessoal bloqueia mensagens manuais. A leitura da autoria da pausa
dependia dessa permissão, impedindo a devolução. Agora confere o operador no
recibo da pausa mesmo em ensaio pessoal. A devolução usa a operação existente
com revisão e confirmação explícitas, sem reenviar o passado, reabrir o canal,
comprar inferência ou liberar envio manual. Se houver revisão humana, é preciso
assumir e resolver antes de devolver. Manter a proteção de entrega e orçamento.

O resumo da ficha prioriza a próxima visita e preserva o histórico de oportunidades
na aba dedicada. A grade e as regras de acesso permanecem. Testes com dados
fictícios em Chromium e WebKit, incluindo celular e tela estreita. No Mac, 6 casos
de navegador e controle com PostgreSQL e Worker, mais 17 casos de Agenda,
painel e canal pessoal passaram. Suíte local sem banco com 953 aprovados e
335 ignorados pelos requisitos de integração. Ruff, sintaxe JS e diff conferidos.
Revisar a CI e obter avaliação visual do titular. Não há autorização para
nova ativação ou merge. Repetir em ambiente isolado já preparado com

    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_BROWSER53=1 python -m pytest -o addopts='' -q tests/test_connected_browser49.py tests/test_luna_owner54.py tests/test_pg_inbox_controls.py tests/test_luna_desk49.py 'checks/livia/browser53.py::test_front_desk_day[chromium]' 'checks/livia/browser53.py::test_breakpoints[chromium]'

## D47 · continuidade e decisão comercial

Sobre f98a12a, o titular aprovou os sete pontos. Instruções técnicas conforme
o contexto, leitura da própria fala anterior e voz de recepcionista experiente.
Orçar quando o preço ajudar, conduzir a decisão sem pressão, respeitar a pausa.
Dois diálogos mais longos em vez de quatro aberturas. O primeiro Luna organiza
as operações antes do texto na mesma leitura. Sem outro modelo, filtro de
estilo, veto editorial, mudança em recibos ou relaxamento da auditoria.
Na montagem local de um turno simples com histórico, as instruções do autor
caíram de 11.343 para 5.752 caracteres. Não mede qualidade ou custo total.

Ruff e 25 testes de publicação passaram, incluindo migração com PostgreSQL
descartável e Worker assinado. Executar a única R05 autorizada da #60 sobre
este SHA com jornadas inéditas no canal simulado, inspecionar falas e efeitos
e registrar o resultado em docs/orquestracao. Verificar separadamente a sessão
pessoal autorizada em exceção à D38. Persistem riscos de interrupção, bloqueio
indevido e divergência entre hora anunciada e vaga. Sem B, produção ou merge.

## D46 · Horários de início, término somente a pedido

Base 518e69695efe8c1dbc4e7ecbbfe530e0360d97f7. A D45 mostrou que o autor
ainda enumerava saídas junto das opções. O perfil publicado sugeria dar
destaque à saída quando útil e a orientação após a consulta reforçava esse
critério. O titular restringiu o anúncio da saída a perguntas sobre o fim.
Agora o autor recebe essa orientação inclusive nas confirmações. Pode
considerar compromissos em silêncio. Dados de término, auditor, permissões,
cálculos e transações preservados. O perfil anterior intacto é reconhecido
em manutenção para migração sob pausa. Conferida equivalência com a
publicação de ensaio da base.

Ruff check e format passaram. Seleção de Luna, CRM e Agenda com 945
aprovações e 331 exclusões de ambiente. A suíte do perfil com PostgreSQL
descartável e Worker local passou em 17 casos. As provas verificam os
dados e as instruções dos dois papéis. Aderência espontânea ainda depende
de observação. Conferir CI pelo SHA e estado da sessão em privado.
Só houve autorização para trocar a persona dentro do saldo e prazo
remanescentes da D45. Sem reativação adicional, merge ou produção.

    git fetch origin && git rev-parse HEAD '@{u}'
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest tests/test_luna_reception60.py tests/test_luna_scope54.py tests/test_luna_offer_context54.py tests/test_luna_owner_voice54.py

## D44 · Como oferecer horários no WhatsApp

Base 417f0be31f47bd638601d521d3e8ed301662febe do PR #62. O titular pediu
respostas mais naturais às consultas de horário. Após d8fe3f5, esclareceu
que a prioridade é a maneira de apresentar as vagas. O autor pode oferecer
vários horários próximos na mesma frase, com o dia ou período em comum.
Evitar repetir o itinerário e preservar cada vaga individual. Sem quantidade
predeterminada. A amostra não comprova lotação. Só vincular as opções
mencionadas. Sem mudança de auditoria, consulta, agenda ou permissões.

A primeira redação longa ocupou espaço de histórico em três testes de
interrupção com contexto extenso. Orientação curta ao retomar ofertas e
detalhes após a consulta resolveram os três casos sem mexer nos limites
ou nos testes existentes. Ruff check e format passaram. Seleção local de
Luna, Agenda e CRM com 936 aprovações e 331 exclusões por ambiente.
Os testes simulam uma, duas e três alternativas na mesma conversa de oferta. Não medem a escolha
espontânea do modelo. Conferir CI pelo SHA. Não implantado na janela D43.
A perda do vínculo durante uma interrupção real segue em investigação
separada. Sem nova autorização de execução, reabertura ou merge.

    git fetch origin && git rev-parse HEAD '@{u}'
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest tests/test_luna_reception60.py tests/test_luna_scope54.py tests/test_luna_offer_context54.py tests/test_luna_owner_voice54.py

## D42 · Voz e iniciativa do primeiro Luna

Base do PR #59 em 02d9314782bcce92c1b999921b8624ff317f0f0e.
O titular aprovou as cinco propostas editoriais. Leitura e continuação
recebem a orientação comum. O Ateliê Aurora usa quatro dos [16 diálogos
fictícios](../evals/V2/recepcao-d42.md) e uma estratégia mais curta.
Só a transferência pausada admite migrar o perfil anterior intacto.
Sem alterações de permissões, auditor, catálogo de serviços ou interface.

Ruff check passou. A CI de 6213aca apontou uma quebra de linha no terceiro
exemplo. Corrigida com Ruff format, sem mudança de conteúdo. As duas
verificações passaram localmente. Seleção local Luna, Agenda e CRM com 932 aprovações e 331
exclusões de ambiente. A prova com histórico longo verifica a chegada
dos exemplos ao autor, a exclusão do auditor e o limite de bytes.
Sem evidência de ganho espontâneo até avaliação real. Conferir CI pelo SHA
e a situação da janela exclusiva no [registro de orquestração](https://github.com/zazacknazzo/rj-studio-ai/tree/docs/orquestracao-54-pessoal-02d9314/docs/orquestracao).
A exceção para o titular tem validade própria e não permite reativação.
Permanecem riscos de horário divergente e de falso bloqueio de preço.
Não abrir B, #60, canal geral ou produção.

    git fetch origin && git rev-parse HEAD '@{u}'
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest tests/test_luna_owner_voice54.py tests/test_luna_reception60.py tests/test_luna_budget60.py tests/test_luna_scope54.py

## #59 · Da cotação ao agendamento · D39

Base 694ac44ae300e0a7e4e51e1c9f7b8146b25629e1. A [D39](https://github.com/zazacknazzo/rj-studio-ai/blob/ffeb8544e4c8077585cd7270a4c789d1e2e9c807/docs/orquestracao/atendimento.md#da-cotação-ao-agendamento)
orienta o primeiro Luna na leitura e após a consulta. Respeitar a prioridade
e o orçamento. Se houver abertura, facilitar a escolha do dia ou oferecer
uma vaga já verificada para a combinação. Dar espaço se a cliente quiser
pensar. A iniciativa comercial fica a critério do autor. Auditor, permissões,
agenda, perfil publicado e regras de gravação permanecem iguais.

As três novas provas usam respostas simuladas. Elas verificam que a cotação
aceita tanto o convite quanto a pausa, e que é possível sugerir a combinação
consultada sem reservá-la. Não medem a escolha espontânea do Luna. Seleção
local de Luna, Agenda e CRM com 927 aprovações e 331 exclusões de ambiente.
Conferir CI no SHA publicado. Em eventual avaliação autorizada, observar
iniciativa e respeito à indecisão em diálogo inédito. R01 a R04 encerradas.
Sem nova execução na #60. Preservar B, WhatsApp e produção fechados.

    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest tests/test_luna_budget60.py tests/test_luna_scope54.py tests/test_luna_reception60.py tests/test_luna_owner_voice54.py

## #60 · Limite da consulta à equipe após a R04

Na T09 a assistente ofereceu uma consulta interna para serviço ausente do
catálogo. Não houve solicitação nem tarefa real. A reprodução isolada de
team_review.scope recusou tanto serviço ausente como identificador desconhecido.
O contexto dos dois Lunas agora explicita que só há consulta vinculada a um
serviço publicado. Não supor uma nova capacidade ou cadastrar por aproximação.
Com o catálogo vazio, a capacidade de abrir consulta fica desativada.

Base ef0d59e5df93a03654f92031a28a30662e6a4b26 no #59. Seleção local com 956
aprovações e 359 exclusões de ambiente. Conferir tests/test_luna_reporting54.py
e a CI. As duas mudanças posteriores à R04 têm provas simuladas. A qualidade
com os dois Lunas está em aberto. Encerradas R01 a R04. Nenhuma ordem para
nova execução. B, WhatsApp e produção fechados.

## #60 · Comparação com o teto de gasto

A [R04](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8122176852)
usou 0e16fa1cc67523a46a220d5ba74ea2be5ffa03bf. A T03 parou no primeiro
turno. A leitura e o cálculo estavam certos. A resposta citou só o total
comercial e comparou com o teto sem repetir o valor da cliente. Na auditoria
foram devolvidos dois papéis para um número. A divergência impediu o envio.

O formato do segundo Luna limita os papéis às quantias escritas. Uma
comparação pode qualificar o próprio total. Exigir a fonte da cliente, a
prova comercial, a posição de total exato e a desigualdade correta. O CRM
continua recebendo a cotação comercial. Sem interpretar frases no código.
O autor recebeu orientação mais breve para manter a continuidade sem induzir
a repetir a hora de término, em particular depois da T07.

Reprodução com a proposta privada preservada e o parecer tipado simulado.
A comparação correta passou e a invertida foi recusada. As oito provas de
tests/test_luna_budget60.py e a seleção local de 954 testes passaram, com
359 condicionais fora da seleção executada. Verificar a CI e a próxima
prova com os dois modelos. A R04 não avaliou estas mudanças. Operação
exclusiva do orquestrador no #59. O Mac executa só o protocolo da #60,
com 248 chamadas já usadas. Não repetir R04, abrir B ou ativar o canal.

## #60 · R03 analisada e melhoria de continuidade após a prova

Base dcae61db4d33c7fd37a629d1f6f049caeb6151db no #59. Trabalho exclusivo
do orquestrador. A [R03](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8121728279)
avaliou o produto c264d73. Foram 29 respostas em 29 turnos e seis reservas
conferidas com uma cancelada depois. Conferência separada das operações e
da experiência de leitura. A repetição de detalhes e uma sugestão comercial
adiada limitaram o resultado. Na disputa por um horário, uma mudança foi
tratada como erro na oferta anterior.

O autor recebe a mesma orientação de voz ao interpretar e ao responder
após consulta. Usar o que a cliente já sabe, propor a alternativa quando
viável e comunicar o necessário. Sem filtro de linguagem ou textos fixos.
Uma opção própria apresentada e agora indisponível deixa apenas dia, hora e
serviços como contexto. Sem ID de execução, motivo, comando ou dados de
terceiros. Não comprimir a ordem de um conjunto parcialmente indisponível.
O auditor continua factual e a transação continua responsável pela gravação.

Na seleção local passaram 946 testes, com 359 exclusões de ambiente.
Conferir tests/test_luna_reception60.py e a prova de disponibilidade em
tests/test_agenda52.py na CI. A R03 não avaliou estas novas alterações.
Usar a #60 para localizar a próxima prova, respeitar 167 chamadas já
contabilizadas. B e 237 chamadas finais permanecem separadas. D33, D37 e
D38 mantidas.

## Prova de disputa durante a auditoria

O teste de disputa de 63ab4ec falhou na bateria que atravessou a meia-noite
de São Paulo. Ele calculou o dia relativo no pedido e outra vez na pausa.
O log não permite afirmar que as datas divergiram. Agora o teste confere
a data da oferta auditada, a profissional e o bloqueio persistido antes de
liberar o auditor. Mantidas as exigências de ausência de visita, recibo e
confirmação. Sem mudança do produto ou do laboratório congelado da R03.
Base c264d73650ede73f1c5f42f512d8c94afbbe2df7. Conferir o teste de conflito
em tests/test_agenda_conditional54.py na integração PostgreSQL.

A CI offline de c134ab255c260459840d2ddde2bf517897726382 não conseguiu
importar o módulo de Agenda sem o driver opcional. A suíte com PostgreSQL
agora inclui obrigatoriamente as três contraprovas de vínculo da #60.
O trabalho offline usa o mesmo critério de disponibilidade das demais
provas de Agenda. Sem alteração do produto nesta correção da seleção.

## Visita própria completa na ficha · #60 R02

Na [R02](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110567307)
o terceiro serviço tinha uma condição no evento. A consulta não abriu um
interesse incondicional. O livro da Agenda vinculou só os dois que já existiam.
Agora uma nova reserva da própria cliente pelo canal vincula cada serviço
distinto efetivado na mesma transação. Preservar os dados já existentes, sem
deduzir autorização de contato, preço informado ou desistência. Não mudar a
política de captação durante consultas, na recepção ou em remarcações.

Base 36ddde27fff9b96ae534888c779a4250487d7c27 no #59. O orquestrador mantém
a autoria. O Mac só executa o laboratório indicado na #60. A contraprova
falhou antes e passou após a correção. Na seleção local, 942 passaram e
359 dependem do ambiente. Verificar na CI o fluxo completo da opção
condicional em tests/test_agenda_identity54.py com PostgreSQL e conferir a
R03 antes de concluir sobre os dois Lunas. Sem homologação ou ativação.

## Alcance da escolha · complemento posterior ao congelamento da R02

Na T06 da R01 o pedido de consulta de uma opção menor encerrou um interesse
no CRM antes da escolha final. O primeiro Luna marcou retirada. O parecer
genérico do segundo foi aceito. Separar a composição da opção e o encerramento
comercial. O parecer para retirada passa a distinguir `end_interest` de
`selection_only`. A leitura da conversa cabe aos Lunas, sem correspondência de
palavras. Uma aprovação genérica já não pode encerrar o interesse. A restrição
a contato e as autorizações operacionais continuam independentes.

Base conferida 63ab4ece34d019977c8466c9ad2012f412c31106, exclusiva do orquestrador
no #59. O Mac executa a R02 sobre essa base, a partir do laboratório
977d29c2fff024418013c88c38e315ed8415b720. Não atribuir os resultados da R02
a este complemento. Rodar `python -m pytest tests/test_luna_decisions54.py`.
Passaram 939 na seleção ampliada local, 358 condicionais de ambiente. A prova
de preservação das duas oportunidades no PostgreSQL integra a CI. Exigir
evidência separada com os dois modelos antes de aceitar a mudança.

## Retorno da R01 · 26/12/2026 · PR #59

O orquestrador é o escritor de `codex/livia-54-confirmacao-2-lunas`.
A [R01](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110100264)
avaliou a base a0a31de886d0bbb93186e574043d94c7da81c9cc com os dois Lunas.
Dez jornadas sintéticas, 25 dos 29 turnos previstos, 22 respostas e três silêncios.
Quatro das seis reservas previstas foram gravadas. A prova de cancelamento não
alcançou a fase de cancelar. A amostra B continua intacta. Estimativa de R$ 0,539004
em 77 inferências, reserva de R$ 8,042496. Nunca reaproveitar a janela pessoal.

O orquestrador leu os registros privados no Mac e reproduziu as causas em offline.
Sem decisão profissional disponível, o esquema expunha uma ação impossível (T04).
Na T07 um nome repetido com referência incorreta interrompeu a operação apesar
da identidade já declarada. A comparação privada agora aceita a identidade
vigente da própria conversa sem renovar a declaração, modificar o nome ou dar
consentimento. Pedidos de terceiros preservam a prova histórica. Na T05, corte
avulso e pacote eram citações distintas da mesma publicação. A primeira proposta
tinha a referência de saldo errada e continua bloqueada. A correção auditada
passa na reprodução usando o preço unitário comprovado junto do pacote.

Cinco falhas em 12 contraprovas antes da mudança. Após corrigir, 12/12.
A seleção maior encontrou uma regressão de consulta sobre acompanhante.
Corrigida a separação por titular e repetida a seleção ampliada no Mac, com 933
aprovações e 357 exclusões dependentes do ambiente. Duas provas novas exigem
PostgreSQL e Worker. A avaliação com modelos reais desta revisão ainda está pendente.
Para retomar, verificar o SHA atual no PR e seguir a descrição mais recente da #60.
Rodar `python -m pytest tests/test_luna_resume60.py tests/test_luna_sequence54.py`
na revisão congelada antes do teste integrado. Não editar a branch do laboratório
nem integrar o produto na main. D33, D37 e D38 vigentes.

## Execução direta · 26/12/2026 · PR #59

O proprietário pediu que o orquestrador executasse esta rodada. Continuamos
em `codex/livia-54-confirmacao-2-lunas`, sem tocar na branch do #58.
Base remota 1989240f6299fdbb1675fb3bf5c34eae824fbe40, conferida por conteúdo
dos oito arquivos sobre o mesmo CP22. Publicação pelo conector com verificação
do pai, da árvore e do conteúdo. Os hashes dos commits locais de preparação
podem diferir dos remotos por autoria e data. Usar o SHA do GitHub.

Dez falhas reproduzidas com dados sintéticos antes da correção. O texto de
confirmação podia ser impedido por citar também o estado da visita. O auditor
recebia instruções sobre uma prova ainda indisponível. O histórico perdia o dia
e o limite da cliente. Uma recusa da acompanhante suspendia a titular e o índice
das recusas podia mudar quando uma medida era recusada pela ficha.

Simplificamos as instruções dos dois papéis. A resposta de sucesso continua
dependendo do recibo exato. A projeção do CRM preserva o índice do evento
original. A autorização de contato incerta continua retida. Diagnóstico privado
de conexão, leitura, escrita, indisponibilidade de conexão e prazo sem conteúdo
de requisição ou dados da exceção. Sem retentativas automáticas.

Seleção local com 929 aprovados e 319 dependentes de ambiente. Ruff aprovado.
O caso de 13.000 bytes adicionais passou a caber. O ensaio mantém essa entrada
e verifica também excesso real de contexto. Reproduzir sem rede

```sh
python -m pytest -q tests/test_luna_integrated54.py tests/test_luna_transport54.py tests/test_luna_offer_context54.py
```

Confirmar a CI no SHA publicado, inclusive PostgreSQL e Worker. Sem uso do
saldo pessoal ou da amostra B. API de inferência inacessível neste ambiente.
Extensão para novas chamadas de desenvolvimento ainda pendente. A versão
não está homologada. Sem instalação, ativação ou produção.

## Experimento isolado de orquestração · 26/12/2026

Branch exclusiva `codex/livia-54-confirmacao-2-lunas` sobre o CP22
`309e3e3b84b3e5d8aa9b042b9415bac815389269`, independente do executor do #58.
[ADR proposta](../decisions/0053-confirmacao-com-recibo.md). Reproduzido o
fluxo de quatro chamadas na base. O mesmo pedido, com texto já preparado
e auditado, exige duas na proposta. O simulador falha se houver uma terceira.
Quinze casos focados passaram. Na seleção local, 849 passaram e 318 dependem
de ambiente. Ruff passou. A CI deve confirmar PostgreSQL e Worker isolados.

Reprodução sem rede a partir de ambiente preparado

```sh
python -m pytest -q tests/test_luna_conditional54.py
bash scripts/ci_agenda.sh "$(command -v python)"
```

Para o segundo comando, usar somente PostgreSQL descartável com pgvector,
LIVIA_PG_PORT definido e Worker local, como na CI. Não usar a instalação
pessoal. Pendente medir quantas vezes os Lunas reais usam a rota, a correção
das ações e a naturalidade. Sem verba nova autorizada, sem abrir amostra
independente e sem religar o WhatsApp. Nenhum efeito sobre o Salon Soft.

[Ordem](https://github.com/zazacknazzo/rj-studio-ai/issues/54) ·
[Especificação e D34 na main conferida](https://github.com/zazacknazzo/rj-studio-ai/blob/04cdfcd97a6558a2f660b5f506251438dee3879d/docs/orquestracao/producao-agenda-whatsapp.md).
Origem https://github.com/zazacknazzo/rj-studio-ai.git. Branch dedicada
`codex/livia-agenda-producao-whatsapp-privado`, criada em cópia nova sobre
`codex/livia-v2-integracao-operacional` em aa1eea88c310f29729e4650577b78293840e14d9.
O executor da #54 integra e publica. Combinar exclusividade ao trocar de conta.
PRs #46 d7e12e3 → #48 55ded52 → #50 aa1eea8 abertos e encadeados por
ancestralidade. Sem merge. Diferenças da main desde o ancestral, apenas documentação.

## CP1 · autoridade privada · 26/12/2026

Conferidos o CP19, o roteiro de operação e a D33. Repetidos 130 testes
de contexto e evidência localmente. A leitura assinada da autoridade do
canal mostrou pausa e finalidade v1. A revisão de público encontrada
permite entrada geral. Sonda sem serviço. Não religar assim. Nenhuma
ativação, chamada de IA, mudança ou tentativa de envio por esta missão.

Worker com vínculo opcional por instalação ao hash do titular. Em modo
restrito requer lista unitária, consentimento temporário por revisão,
contadores brutos independentes e as autorizações do caminho contextual.
Teste local em Miniflare, 37 aprovados. Pendente integração com a
aplicação, ensaio isolado, autorização, conciliação e prova no aparelho.
Não promover este CP sozinho. Não criar outra autoridade. D32 encerrada,
AUD-01 aberto e AR-02 restrito. Sem contratação, migração ou troca da
agenda oficial. Demais frentes em implementação fora deste checkpoint.

    git fetch origin
    git rev-parse HEAD origin/codex/livia-agenda-producao-whatsapp-privado origin/main
    npm ci --prefix infra/waha-authority
    npm test --prefix infra/waha-authority
    .venv/bin/python -m pytest -q tests/test_luna_context53.py tests/test_luna_evidence53.py

## CP2 · acesso da equipe · 26/12/2026

[PR #55](https://github.com/zazacknazzo/rj-studio-ai/pull/55), CP1 b215ba9
publicado e conferido. Conta sem senha inicial utilizável, e-mail por
SMTP/TLS, segundo fator TOTP, controle por pessoa, revogação e sinal
de congelamento da equipe. O GET condicional da grade volta a verificar
o acesso e o conteúdo. Ensaios dos especialistas no PostgreSQL descartável,
quatro casos online e dois da entrada manual, três de turno, verificação
condicional da grade e carga com três sessões. Sem contato externo.
Pendente ensaio de navegador, entrega do e-mail em caixa externa, pacote
Linux e restauração, uso em aparelho físico e aceites de transição.
As alterações do canal na aplicação continuam fora deste CP.

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=<porta_descartável> .venv/bin/python -m pytest -ra tests/test_agenda_online54.py tests/test_turno54*.py

## CP3 · promoção e restauração · 26/12/2026

CP2 8fe2aa1 conferido no remoto. Compose isolado e artefato por SHA.
Restauração destrutiva no destino existente não permitida. A primeira
execução Linux deve construir e restaurar em projeto distinto, com
material fictício e repositório cifrado local. Validação de sintaxe
e Compose no Mac, sem iniciar seu Docker. Acompanhar o resultado real
do job antes de promover. Destino externo, DNS e cobrança em aberto.

    gh pr checks 55
    bash infra/agenda/release HEAD /tmp/pacote-limpo

## CP4 · correções de promoção

CP3 af515f1 confirmado. A primeira construção Linux terminou, mas a
raiz temporária do ensaio não atendia à restrição de caminho do instalador.
Corrigido o caminho no ensaio. Versão da cópia passa a vir da instalação
em execução, comparada ao rótulo da imagem, inclusive ao atualizar.
Instalação e recuperação iniciam congeladas. Cópia anterior à liberação
obrigatória. Verificar nova execução. Sintaxe Bash e Compose conferidos.

    gh pr checks 55

## CP5 · sessão pessoal e contraprovas

CP4 8c61915 confirmado. Integração em PostgreSQL e Worker assinado local.
Quatro casos da sessão, regressão focada e contraprova independente de
revogação após consumo. Duas inferências programadas e nenhum envio ao
retirar confirmação durante a permissão. A troca de persona conserva o
diário. [Turno e separação](../evidence/54/turno.md). Não implantar sem
confirmação, quitação de pendências e plano de retorno. A revisão da
instalação do canal é anterior ao CP19. A autoridade consultada ainda
não contém a trava de sessão. Nenhum efeito na operação real.
A primeira restauração Linux do CP4 chegou ao serviço saudável em 15 s,
mas falhou na verificação posterior. Não aprovada. Ver próximo checkpoint.

    LIVIA_WORKER_TEST=1 LIVIA_PG_TEST=1 LIVIA_PG_PORT=<porta_descartável> .venv/bin/python -m pytest -ra tests/test_luna_owner54.py tests/test_turno54_canal.py

## CP6 · revisão de recuperação

CP5 1475d2b conferido. O ensaio anterior escolhia o primeiro elemento
de snapshots agrupados por caminho. Podia assim restaurar o estado vazio.
Agora usamos o ID produzido pelo próprio backup, exigimos uma referência
única e comparamos registros e recibos. Impedimos ainda a abertura por
um pacote divergente, idade negativa e cópia anterior à migração.
Repetir até três vezes a captura se a testemunha avançar durante o dump.
Sintaxe dos scripts, Ruff, formatação e JS conferidos. As provas locais
de acesso incluem STARTTLS de loopback, espera pela habilitação de
conta, recuperação, troca de gerência suspensa e cota de correio.
[Operação e acesso](../operations/acesso54.md). Nenhum convite externo.
Conferir o job Linux no SHA antes de liberar o artefato.

    gh pr checks 55
    LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 PYTHONPATH=src:tests:checks/livia LIVIA_PG_PORT=<porta_descartável> .venv/bin/python -m pytest -ra checks/livia/browser54*.py

## CP7 · continuidade, prova conjunta e operação

CP6 4312ae3f965f7d3a37055fcbd6c5f860ff5247b9 conferido. Ensaio Linux
aprovado no CP6 com snapshot exato e TLS local. A nova execução exercita
o protocolo S3 em loopback. Ampliado o tempo do job de integração por
conta das novas jornadas, sem remover testes. [Evidências e limites](../evidence/54/README.md).
[ADR 0050](../decisions/0050-agenda-e-sessao.md), [procedimento do canal](../operations/canal54.md),
[instalação e retorno da Agenda](../operations/agenda54.md) e
[guia da equipe](../operations/acesso54.md). Nova manutenção sem banco
para desligar a retomada automática sob pausa. A instalação anterior
permanece intacta. 63 casos de canal em PostgreSQL com pgvector e
8 casos sem a extensão, inclusive memória textual e manutenção.
Contraprova combinada em 19,47 s. Sem aprovação do teste ou gasto,
sem autorização de configuração de recursos reais ou de transição.

Antes de promover, conferir o SHA e o resultado de cada job. Se a
execução falhar, corrigir em cópia separada. Enquanto houver pendência,
preservar o Salon Soft e o WhatsApp humano. Começar pela conciliação
em pausa e por homologação sem dados reais no destino autorizado.

    git fetch origin
    git rev-list --left-right --count 'HEAD...@{u}'
    git rev-parse HEAD '@{u}' origin/main
    gh pr checks 55
    npm test --prefix infra/waha-authority

## CP8 · inteligência e sessão privada

A pedido do proprietário, suspender a produção e preservar a interface.
O Salon Soft continua oficial. A partir de 79acc44, trabalhar apenas na
inteligência e nas provas, em branch separada. O CP7 fica congelado.

Na sessão privada com a revisão anterior houve uma entrega comprovada
ao único destino autorizado e duas entradas suprimidas. Quatro chamadas,
um envio, nenhum destino externo à lista. Pausa local e remota conferida,
sem acertos de consumo pendentes. Retirada a autorização local daquela
janela. Não repetir as entradas nem retomar automaticamente.

A inspeção reproduziu em cópia uma causa possível de pausa entre turnos.
O diário reconstrói primeiro um estado pausado. Uma leitura concorrente
podia invalidar definitivamente a janela. Agora a leitura aguarda a revisão
completa. A ordem de aquisição é canal e depois empresa. Liberar ambos
antes da chamada pessoal. Na base, duas falhas unitárias e perda da
janela no teste integrado. Após a correção, cinco provas passaram com
PostgreSQL descartável e Worker assinado local, inclusive segundo turno,
vencimento, intervenção, revogação e retirada do comprovante. Isso não
atribui causalidade à pausa real. A mudança não está instalada.

Próximo passo em homologação, com banco e Worker exclusivamente locais.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT=<porta_descartável> PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_owner_replay54.py tests/test_luna_replay54.py tests/test_luna_owner54.py

## CP9 · continuidade e auditoria factual

CP8 8d61b45e27ff39e5a579e562b6674a68f3bf1d6a conferido. [ADR 0051](../decisions/0051-auditoria-de-compromissos.md)
e [evidências](../evidence/54/inteligencia.md). Incorpora os casos de
concorrência, memória de cotação entregue, correção do alvo de uma
visita, recusa de recibos incompatíveis e distinção entre orçamento
pessoal, saldo, preço e gratuidade. No controle de cálculo não utilizado
a fonte fica nas referências gerais. O voto que alega indevidamente um
preço sem unidade agora é testado como contraprova.

Ruff e 711 testes locais sem serviços aprovados. Cinco casos integrados
com transporte capturado passaram. Conferir a regressão ampliada e os
jobs da revisão publicada. Não instalar na sessão real. Produção e
mudanças visuais suspensas. Sem gasto adicional em modelos.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    gh pr checks
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q -o addopts='' tests/test_luna_*54.py tests/test_owner_replay54.py tests/test_agenda_coordinates54.py

## CP10 · regressões de histórico, comparação e desistência

CP9 868a11d0ab2fc94472b028b06c32165201065841 conferido. A integração
reprovou quatro casos. Reprodução local em histórico e desistência,
quatro falhas em dez antes da correção, dez aprovados depois, sem
editar os testes afetados. [Evidências e riscos](../evidence/54/inteligencia.md).
Treze casos adicionais. Ruff aprovado. Repetir a integração inteira no
SHA novo. Verificar resultados no PR 57 sem promover a revisão. Nenhuma
mudança na interface ou na instalação. Respeitar D33 e D37.

    git fetch origin
    git rev-parse HEAD '@{u}' origin/main
    gh pr checks 57
    LIVIA_PG_TEST=1 LIVIA_PG_PORT=<porta_descartável> PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q -o addopts='' tests/test_agenda_history53.py tests/test_agenda_retire53.py tests/test_luna_provenance54.py

## CP11 · continuidade na reserva após identificação

Base 1be5735 conferida com a branch remota do CP10. Revisão local exclusiva
para o ensaio pessoal. Sem promoção para produção ou mudança no painel.

No incidente, a oferta ainda era válida e a identificação estava registrada.
O turno final foi entregue com prova de conversa e sem operação na agenda.
O CRM omitiu a gravação de memória e reteve os escopos. O caminho de veto
reproduz esses sinais. O parecer histórico não foi armazenado. Dois ensaios
com decisão real no CP10 conseguiram gravar, portanto a causa semântica
histórica continua em aberto.

Quando a mensagem anterior não lista opções, prior_display preserva o último
conjunto exibido se continuar integralmente válido. Nunca escolhe por ninguém,
não estende o prazo e não concede permissão. A auditoria recebe a distinção entre
identificação existente, apresentação anterior, plano e autorização atual.
O ensaio pessoal cifra as decisões dos dois pareceres, o tipo de operação e
o resultado no campo privado limitado aos 50 últimos registros. Sem nova rota
ou dados de conversa no registro público.

Reprodução com PostgreSQL descartável e Worker de teste local, sem provedor pago

    PYTHONPATH=src:tests:checks/livia LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 LIVIA_PG_PORT=<porta> .venv/bin/python -m pytest -q -o addopts='' tests/test_agenda52.py tests/test_luna_receipts54.py tests/test_luna_replay54.py

Teste de aceitação pendente no aparelho. Para investigar uma ocorrência,
comparar as etapas em livia_channel_traces com private_turns e agenda_receipts
na mesma persona privada. Não reproduzir uma entrada nem repetir uma operação.

## CP12 · identificação, voz e reserva no canal interrompido

[PR 58](https://github.com/zazacknazzo/rj-studio-ai/pull/58), branch
`codex/livia-54-reserva-integrada-f7e9731` sobre o CP10 do PR 57.
O commit 0412fdf reproduz os arquivos do CP11 local f7e9731. As duas
revisões têm hashes distintos. Ver [ADR 0052](../decisions/0052-reserva-e-identificacao.md).

- O esquema do autor exige uma decisão única sobre o nome da titular. Os
  testes cobrem a origem atual, histórico, conflito, terceiros, ausência de
  autorização e a persistência na mesma ficha. O diagnóstico pessoal protegido
  distingue origem, vínculo e reconciliação sem copiar o campo do nome.
- A publicação do perfil fictício inclui voz e exemplos comerciais nos dois
  momentos de redação. Um perfil anterior intacto pode ser atualizado durante
  uma transferência pausada e conciliada. Preservar rascunhos do operador.
- A contraprova do canal confronta entradas assinadas, consulta, escolha,
  identificação, reentregas, painel autenticado e recibo. Inclui interrupções
  durante a preparação e durante cada uma das quatro chamadas. HTTP dos modelos
  e transporte de saída simulados. Usar PostgreSQL descartável e Worker local.
- Na revisão e9a46b7 o teste sem rede revelou uma importação antecipada
  de psycopg. A importação foi isolada no ramo de conflito. As 50 provas de
  identidade e recibos passaram localmente com o módulo indisponível.

Conferir os trabalhos do SHA atual antes de qualquer indicação de prontidão.
O incidente pessoal não tem o valor estruturado de origem preservado.
O ensaio técnico não comprova naturalidade nem a decisão dos Lunas reais.
Sem instalação, envio, compra, reativação, mudança de interface ou migração.
O Salon Soft permanece oficial. Não reutilizar uma autorização anterior.
Para recuar, conservar a instalação anterior e os seus dados. Não restaurar
um diário ou reapresentar mensagens para reconstruir uma visita.

    git fetch origin
    gh pr checks 58
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q -o addopts='' tests/test_luna_identity54.py tests/test_luna_receipts54.py tests/test_luna_owner_voice54.py
    LIVIA_PG_PORT=<porta_descartável> PYTHONPATH=src:tests:checks/livia bash scripts/ci_agenda.sh .venv/bin/python

## CP13 · continuidade e evidência de disponibilidade

Retomada em clone novo. Exclusividade humana confirmada para a branch do PR 58,
base remota 42aa13bc4d0601a2a2968e25433ccf6c1b4bc411 e divergência 0/0.
O executor repetiu a seleção de identidade, recibos e voz com 54 aprovações e
1 caso de integração fora da seleção sem serviços. [Decisão, reprovações e
limites](../orquestracao/homologacao-54.md). Cinco novas reproduções do canal
e duas da ficha falharam na base e passaram após a correção em PG descartável.
Sem alteração de interface, ativação ou instalação. Para recuar, usar outra
cópia da revisão anterior e preservar os recibos. Nunca repetir mensagens.
Conferir CI e retestar a experiência com a autorização técnica vigente.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_after_tool54.py tests/test_luna_catalog_fact54.py
    LIVIA_PG_PORT=<porta_descartável> LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_recovery54.py tests/test_agenda_reintroduction54.py

## CP14 · prova de composição, escopo de tarefa e atendimento

CP13 conferido em 189d6257e4ac0f8f4fa30d3bb60e5bb781bfabf6 e reprovado
na bateria real. [Denominadores e pendências](../orquestracao/homologacao-54.md).
Ruff e seleção local dos Lunas passaram após preservar a recusa de serviços
inexistentes. Repetir os dez casos e variações em laboratório descartável
sob o teto técnico. Não usar a janela pessoal. Conferir a CI pelo SHA.
Reversão por cópia independente sob pausa, sem mexer na instalação anterior.

    git fetch origin && git rev-parse HEAD '@{u}'
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_outcome54.py tests/test_luna_source54.py tests/test_luna_owner_voice54.py

## CP15 · consulta, estado e transferência

CP14 conferido em bd9e4a110e4fe57fc7d1380ebd90a6715f1bd504. Reprovado em
15 jornadas. [Evidências e limites](../orquestracao/homologacao-54.md).
A opção de presença ou cancelamento exige entrega e aceite. Busca mais ampla
não permite qualquer alteração. O recibo distingue visita transferida e
cancelamento. Seleção local de Luna com 647 aprovações e 114 condicionais
fora da execução. Status e coordenadas com 22 aprovações incluindo PostgreSQL.
Ruff passou. Retestar o mesmo conjunto no canal isolado e conferir o CRM
inclusive sem reserva. Verificar CI e auditoria independente antes de congelar.
Recuperação em cópia separada sem repetir eventos. Instalação anterior intacta.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    LIVIA_PG_PORT=<porta_descartável> LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_agenda_status54.py tests/test_luna_scope54.py tests/test_luna_recovery54.py

## CP16 · relógio local, identidade atual e comunicação recuperada

CP15 conferido em f8dfe2c139cd1f7b61b89c5fb7c7074a09527ef3. [Relato da
reprovação e da recuperação](../orquestracao/homologacao-54.md).
Na cópia de origem o cenário de comunicação do recibo no turno seguinte
manteve alerta indevido. A correção fecha somente a comunicação comprovada
e reabre em conflito de entrega. Prova dirigida de recuperação e contraprova
em PostgreSQL e Worker local passaram. Seleção local com 648 aprovações e
114 condicionais fora da execução. Ruff passou. Verificar a CI por revisão,
repetir os casos de identificação, recuperação e mudança de dia, incluir
variações e conferir a fila autenticada. Manter a autorização pessoal fechada.
Reversão por outra cópia sob pausa, preservando histórico e comprovantes.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    LIVIA_PG_PORT=<porta_descartável> LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_agenda_interruption53.py tests/test_luna_recovery54.py tests/test_agenda_status54.py tests/test_luna_scope54.py tests/test_luna_owner_voice54.py

## CP17 · cobertura das mensagens e comprovação do preço da visita

CP16 conferido em 636fa47be196f09bd7be6a13dede79a427ca1a8e. [Falhas,
custos e limites](../orquestracao/homologacao-54.md). A série anterior
falhou em identificação, retomada, comunicação de transferência, limites
de consulta e condução comercial. O reteste dirigido inclui nome separado,
nome de ficha já vinculada, remarcação, aceite condicionado e consulta
técnica. Seleção de 67 casos com PostgreSQL descartável aprovada. Repetir
a avaliação independente e consultar a CI. Não usar a amostra reservada
para depuração. A instalação não mudou. Para recuar, manter a pausa e
separar nova cópia do SHA anterior sem restaurar autoridade de envio.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_sequence54.py tests/test_luna_scope54.py tests/test_luna_identity54.py
    LIVIA_PG_PORT=<porta_descartável> LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_agenda_status54.py tests/test_agenda_coordinates54.py

## CP18 · recuperação de comunicação, oferta e dúvida técnica

CP17 conferido em d688a728459606f2cb2e9e0b08a4a9d83e3ba119 e reprovado.
[Evidências e custos](../orquestracao/homologacao-54.md). Rodar a seleção
de comunicação e consulta, repetir com canal descartável e conferir CI.
Só abrir a amostra reservada após congelamento do SHA. Resultado real
e eventual reprovação no PR sem editar a candidata congelada. Nenhum
procedimento no Mac antes da homologação. Reversão por cópia em pausa.
Não usar saldo de teste pessoal nem renovar autorizações.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_reporting54.py tests/test_luna_sequence54.py tests/test_luna_outcome54.py

## CP19 · orientação após consulta à equipe

CP18 conferido em a6848ab5399a03047ab8067b4cdbbfa22615941b. Comunicação
recuperada, um recorte reprovado comercialmente. A nova contraprova de
capacidades falhou nos dois modos antes da mudança. [Detalhes e pendências](../orquestracao/homologacao-54.md).
Conferir CI e reteste em cópia limpa. Resultados finais vinculados ao SHA
no PR sem alterar a revisão congelada. Não ativar instalação ou janela
pessoal. Recuo por cópia separada da revisão anterior em pausa.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_reporting54.py tests/test_luna_owner_voice54.py

## CP20 · decisão técnica independente da visita

CP19 conferido em db384cef066fd82c065075536d366b4703402e98 e reprovado
em uma sondagem real. [Falha e mudança](../orquestracao/homologacao-54.md).
Repetir o mesmo turno no saldo técnico, conferir tarefa e mensagem recebida.
Não utilizar a reserva final para depurar. Sem promoção se houver falha.
Resultados no PR, CI pelo SHA e recuo em cópia separada sob pausa.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_reporting54.py tests/test_luna_outcome54.py

## CP21 · CP20 reprovado, teste pessoal bloqueado

Revisão congelada 416fe173e9bd81efbf79c5c4125afd6189c3178f. Só 2 de
12 aprovações integradas. [Protocolo, resultados, custos e limitações](../orquestracao/homologacao-54.md).
Correções de histórico, cobertura da busca, comparação e autoria de
decisões do CRM são posteriores. Conferir CI pelo SHA no PR 58.
Desenvolvimento esgotado, avaliação remanescente de uso exclusivo.
Sem inferência de desenvolvimento até nova autorização. Manter a segunda
amostra lacrada até novo congelamento. Não implantar ou abrir janela.
Retomar em cópia limpa separada, mantendo pausadas as versões anteriores.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_offer_context54.py tests/test_luna_comparison54.py tests/test_luna_decisions54.py
    LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_agenda_decisions54.py tests/test_agenda_status54.py

## CP22 · histórico recente e fontes dos orçamentos

CP21 em 38fe8eb57349ca2d4e0f5decbf1b56d465d42869. Reproduzida em
PostgreSQL a perda do limite da cliente e da origem de uma comparação.
[Diagnóstico e pontuação](../orquestracao/homologacao-54.md). Conferir a
CI do SHA publicado. CP22 sem homologação real. Manter a pausa, a amostra
reservada e a instalação anterior. Retomar em cópia limpa por SHA após
autorização de desenvolvimento. Sem transferência de orçamento entre lotes.

    git fetch origin && git rev-parse HEAD '@{u}' origin/main
    PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_luna_offer_context54.py
    LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_agenda_history53.py tests/test_agenda_retire53.py
