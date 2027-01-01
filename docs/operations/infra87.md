# Agenda da equipe no RJ Studio · preparação da hospedagem

O pacote Linux da [Agenda](agenda54.md) usa uma máquina x86-64, PostgreSQL 17
com pgvector, Caddy e um único processo de aplicação. Apenas as portas 80 e
443 do proxy ficam públicas. O serviço continua separado da autoridade do
WhatsApp. O acesso ao painel por si só não transfere as conversas para o
servidor nem vincula os agendamentos do canal. Preserve um único escritor
da agenda durante a [virada](../evidence/54/turno.md).

## O que foi medido em 30/12/2026

No Mac com PostgreSQL 17.12 descartável, passaram os 16 testes de acesso,
equipe, entrada e identidade, incluindo SMTP com TLS local, recuperação,
revogação, reinício e restauração. Os cinco testes adicionais de implantação
usam arquivos privados descartáveis e simulam as respostas HTTPS.

Em um ensaio separado da [visita de teste](../../checks/livia/seed54.py),
os dois bancos somaram 18.902.374 bytes. Os dois arquivos gerados por
`pg_dump -Fc -C` somaram 276.031 bytes em 0,16 s. Em outro PostgreSQL já
iniciado, a reposição e as verificações levaram 1,80 s. Foram conferidas a
saúde, a recusa de acesso anônimo e da sessão antiga, uma visita e dois recibos.
O kit Mac não inclui `pg_dumpall`. Os papéis fictícios foram recriados pelas
credenciais descartáveis no segundo cluster. Este ensaio local exclui a
instalação Linux, transferência, Restic, DNS, entrega de e-mail ao salão e
conferência da equipe. A validação do pacote completo usa a
[execução Linux da revisão escolhida](../../.github/workflows/agenda-release.yml).

Para repetir os testes com a [preparação local](acesso54.md#repetir-em-ambiente-descartável)
e as dependências de desenvolvimento, na raiz do repositório, use somente
um cluster descartável com os binários do PostgreSQL no caminho de execução.

```sh
.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_agenda_deploy87.py
LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_PG_PORT="${LIVIA_PG_PORT:?}" \
  .venv/bin/python -m pytest -ra tests/test_agenda_online54.py tests/test_agenda_entry53.py \
  tests/test_agenda_team53.py tests/test_pg_identity.py
```

## Como conferir o destino antes de criar o banco

Após escolher a hospedagem, siga as etapas 1 a 4 de
[Preparar o destino](agenda54.md#preparar-o-destino-confirmado). Use Python
3.11 ou superior. Verifique externamente o SHA-256 do arquivo da revisão,
extraia em diretório protegido e confira o manifesto antes de executar o
pacote. Reserve um domínio, estado e credenciais próprios para o ensaio.
Faça toda a verificação em sessão privada, sem copiar valores para o chat.

- Forneça `SITE`, `STATE`, `DOMAIN` e o caminho absoluto `CONFIG` da
  [configuração da equipe](acesso54.md#configuração-privada-e-vigência).
  O diretório pai de STATE deve existir e o destino deve estar vazio e
  ainda não criado. Use arquivos exclusivos de root com modo 0600.
- Em `/etc/livia/backup.env`, use `SITE`, `STATE`, `DOMAIN`,
  `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`,
  `RESTIC_REPOSITORY` e `RESTIC_PASSWORD_FILE`. O endereço do repositório
  segue `s3:https://endpoint/bucket/prefixo`. Use um arquivo exclusivo,
  em caminho absoluto, para a senha de uma linha. Guarde outra cópia em
  custódia independente.
- Em `/etc/livia/monitor.env`, forneça somente `SITE`, `STATE`, `DOMAIN`
  e `PING` do Healthchecks. Use uma atribuição por linha sem aspas, espaços
  ou comandos nos dois arquivos. Preserve os mesmos valores da instalação.

```sh
sha256sum -c SHA256SUMS
./manage preflight "$CONFIG"
```

O comando confere a plataforma, sincronização do relógio, ferramentas,
arquivos privados, destino, Compose e imagem. Ele carrega a imagem local
e executa o validador da própria versão em contêiner descartável, sem rede
ou volumes. Nada é publicado e nenhum e-mail é enviado. A validação dos
arquivos não prova acesso ao cofre, domínio ou caixa postal. Em seguida,
use o [roteiro de instalação e recuperação](agenda54.md) para inicializar
em pausa, restaurar em outro destino e conferir recibos antes da abertura.

## Operação contínua e custo de uso

Depois de publicar o ambiente de ensaio, execute `./manage status`. O
comando consulta o HTTPS real e mostra se a agenda está congelada. Não
reinicia o serviço nem envia o sinal de monitoramento. A sonda automática
agora exige também o identificador completo da cópia, uma captura com menos
de 15 minutos, proxy em execução e HTTP 401 ao consultar a agenda sem login.
O sinal de saúde indica serviço acessível e protegido mesmo durante a
conferência em pausa. A escrita real da equipe é uma prova separada.

O pacote inclui `observe`. Depois de conferir a montagem e a revisão, uma
cópia vencida retém o sinal sem ocultar a conferência do canal e do HTTPS.
Na instalação integrada nem mesmo um contêiner doente pode ser reiniciado
pela sonda. Conferir o diário e a autoridade com o operador. O teste de
partida exige que a opção Google da tela corresponda à configuração instalada.
Isso não confirma que um login externo tenha sido concluído.

| Uso programado | Em 30 dias sem interrupção |
| --- | ---: |
| Cópia a cada cinco minutos | 8.640 execuções |
| Monitoramento a cada minuto | 43.200 ciclos |
| Consultas HTTPS públicas de saúde e acesso | 86.400 consultas |
| Códigos de acesso com limite padrão de 80 tentativas por dia | Até 2.400 tentativas |

Cada cópia pode gerar várias operações de armazenamento. O diário de
`agenda-backup` exibe os contadores de bytes fornecidos pelo Restic em
`agenda_backup`. Compare esses dados com o tamanho real no cofre,
retenção, versões, requisições e tráfego cobrados pelo fornecedor. Um
arquivo de teste isolado não representa o armazenamento mensal do salão.

Antes da virada, acompanhe pelo menos um dia de ensaio com dados fictícios,
inclusive o período em que o Mac estiver desligado. Confira [Google e código por e-mail](acesso54.md)
no telefone e computador, permissões, desligamento de conta,
disco, duração das cópias e chegada dos alertas ao responsável e suplente.
Interrompa o sinal no ensaio, confirme o aviso e verifique o retorno.
Teste a restauração em outro host e meça o tempo até a conferência final.
As metas propostas são perder no máximo 15 minutos de alterações e retomar
em até duas horas. Um host único ainda exige recuperação manual se falhar.

## Instalação integrada do RJ · D88

Escolha um projeto novo e exclusivo. A configuração padrão permanece manual.
Para a recepção conectada, a [composição integrada](../../infra/agenda/connected.yaml)
usa a mesma imagem, o [servidor vinculado](../../src/rj_studio_ai/livia_pg/linked_online.py)
e um endereço separado para a entrada assinada. Não execute `init` da Agenda
manual para esse destino. O pré-teste `./manage preflight-linked "$CONFIG"`
confere o pacote, os arquivos privados, o relógio, a configuração da equipe
e a composição antes de instalar. Ele não solicita certificado nem envia
convites ou mensagens. No arquivo privado, além dos campos da Agenda online,
preencha `company_key` e `installation_id` da instalação designada.
Para duas pessoas com iguais poderes de gerência, inclua `co_manager` no
arquivo privado da equipe antes de criar a instalação vinculada. O outro
endereço continua em `v2_manager` no canal. Ambos devem ser distintos entre
si e da administração. A ordem só identifica a origem dos endereços.
Convide cada pessoa como Operação, com caixa postal individual protegida.
A administração pode suspender uma conta sem suspender a outra. A gerência
não pode conceder nem retirar os poderes da outra via permissões de coluna.

O vínculo de acesso inclui os dois endereços. Em instalações anteriores sem
`co_manager`, o vínculo original é preservado. Incluir, remover ou trocar
uma pessoa depois da inicialização invalida a abertura. Não altere o selo
manualmente. Planeje uma migração acompanhada para mudar a composição.

- O painel responde em `DOMAIN` e a entrada em `hooks.DOMAIN`, apenas por
  POST em `/webhooks/ycloud`. Sem encaminhar caminhos de operação ou credenciais.
  Conferir previamente os dois registros e certificados, a possibilidade de
  usar SMTP autenticado e o domínio de envio. O proxy da aplicação não dá
  acesso à administração da YCloud.
- O diretório `STATE/linked` (UID 10001, modo 0700) exige um perfil com
  catálogo publicado e testemunha em `profile`, e uma instalação supervisionada
  preparada em `channels/<company_key>`. A pasta de perfil precisa conter
  apenas os arquivos e a conexão da empresa selecionada, sem as contas do
  piloto. São pré-requisitos os bancos correspondentes em PostgreSQL 17
  exclusivo, o diário e seus recibos, o segredo local de provisionamento,
  a revisão do orçamento, o escopo de atendimento e a autoridade reconciliada.
  Use dados e segredos sintéticos no ensaio. Nunca copie o WhatsApp pessoal.
  Preparar a instalação oficial requer uma janela de migração posterior.
- A configuração privada do canal seleciona `v2_reply=free`,
  `v2_schedule=internal`, gerência e operação contínua supervisionada.
  A composição já seleciona a interpretação contextual. Verifique a lista
  e a revisão de público, a origem de preços e as permissões antes de abrir.
  Ausência do vínculo, base errada e modo pessoal impedem a entrada.
- Para o [ensaio restrito ao titular](../decisions/0056-sessao-supervisionada-na-agenda.md),
  usar `linked_owner_only=true`, sem `owner_persona`, na base de ensaio
  da equipe. Conferir a lista unitária, o diário reconciliado, a autorização
  externa e o limite mensal existente. Manter entrada geral, áudio, sugestões
  e envio manual desabilitados. A lista aprovada não abre a janela.
  Revisar o custo reservado por chamada quando ajustar `llm_input_token_budget`.
  A janela exige autorização recente com limites de duração, chamadas, envios
  e custo. A ativação privada depende da equipe vinculada fora de congelamento.
  Ao terminar, revogar, pausar e confirmar o estado externo. Uma autorização
  pessoal antiga não serve para a equipe. Não reaproveitar a base pessoal.
- Em um destino preparado e ainda sem acesso, `./manage init-linked "$CONFIG"`
  cria somente a identidade da equipe em `linked/access`. Inicia congelado,
  com o canal em pausa. A inicialização do canal pode consultar a autoridade
  para reconciliar obrigações anteriores. Só executar com o alvo autorizado.
  O processo normal usa credenciais limitadas dos três bancos. O responsável
  convida a gerência vinculada como Operação. Ela configura permissões da
  recepção e profissionais. Confira o primeiro acesso individual e a suspensão.
- Validar primeiro a cópia e o retorno. `./manage backup` exige o cofre
  separado e obtém uma [cópia física do PostgreSQL 17](https://www.postgresql.org/docs/17/app-pgbasebackup.html)
  com WAL e manifesto. A composição manual mantém a cópia lógica. O canal
  exige preservar a definição exata das restrições. O ensaio de restauração
  lógica mudou a representação de uma delas e a verificação recusou a base.
  Não recalcule a testemunha para contornar essa recusa.
- A cópia integrada compara o estado privado antes e depois, inclusive diário,
  credenciais e testemunhas. Se houver mudança, tenta de novo e falha sem
  atualizar o indicador de cópia recente se não obtiver uma imagem estável.
  Medir duração e espaço temporário tanto no Docker quanto no host. Reservar
  margem para duas cópias locais, além do banco e do crescimento do WAL.
  O volume faturável depende da deduplicação e da retenção. Programar alerta
  independente do servidor, testar com a internet do Mac desligada e medir o
  tempo para restaurar. A verificação pública espera saúde 200 e Agenda 401
  para visitante. O estado de conexão do canal precisa de conferência própria.
- Em outro projeto vazio, mesma revisão, plataforma e domínio configurado,
  `./manage restore-linked "$ID"` verifica o manifesto antes de iniciar o banco,
  compara testemunhas e para o banco. O marcador RESTORED bloqueia reabertura
  automática. Não copiar aprovações de envio. Antes de qualquer retorno,
  parar e isolar o emissor antigo, conferir saldos, revisões, recibos e mensagens
  de resultado incerto com a autoridade externa e preservar novas reservas.
  Manter o projeto restaurado isolado até concluir a conciliação.
- `freeze` bloqueia o caminho da equipe e o atendimento do canal. Antes de
  mudança de host, pausar, drenar e conferir que não há operação em trânsito.
  `publish` expõe o painel e a entrada assinada, e `unfreeze` libera escritas
  da equipe. Nenhum dos dois ativa a IA. A abertura supervisionada ainda
  requer o comando privado da autoridade e seu ensaio fora do Mac. Atualizar a
  instalação integrada exige novo ensaio isolado. A atualização automática do
  pacote manual recusa essa modalidade.
- Os controles de operação exigem acesso dentro do contêiner da aplicação,
  conexão direta ao endereço local `127.0.0.1:4186` e autenticação do operador
  do canal. Nunca encaminhe essa porta, grave a credencial no histórico ou
  exponha os controles no proxy. O painel da equipe não concede esse acesso.
  Verifique `GET /ready` em pausa e a conciliação antes de usar os controles
  privados `POST /ops/pause`, `POST /ops/emergency` ou, apenas na janela
  autorizada e com destino conferido, `POST /ops/activate`. Confirme o estado
  novamente. O congelamento impede ativação. A inicialização exige canal em
  pausa sem continuidade habilitada. Se o estado impedir o reinício, mantenha
  a instalação isolada e siga a recuperação do canal. Não edite o diário.
- Em um reinício, a pausa local pode coexistir com a autorização externa
  ainda ativa. Primeiro assegure que o emissor antigo esteja isolado. Com o
  operador autorizado, use `POST /ops/pause` mesmo que a pausa local já
  conste. Confira se a autoridade está inativa, o público no `/ready` (lista
  ou entrada geral), os recibos e os saldos. Se houver divergência, reconcilie
  antes de ativar. Uma recusa 409 exige conferência. Nunca tente ativar em laço.
- Na instalação integrada, `./manage status` separa a saúde HTTPS do painel
  do estado do canal local. O monitor retém o sinal de sucesso se o canal
  estiver pausado, bloqueado ou com entrega incerta. Mesmo uma pausa planejada
  interrompe esse sinal. Avise os responsáveis na manutenção. A sonda não
  testa a entrega externa nem consome uma geração. Confirme separadamente
  a rota do provedor, a autoridade e uma jornada no destino aprovado.
- O ensaio Linux da revisão 347d8f9 confirmou restauração dos três bancos e
  do diário em pausa com cofre S3 simulado. No servidor escolhido, repetir
  com armazenamento externo e medir o tempo até a conferência da equipe.
