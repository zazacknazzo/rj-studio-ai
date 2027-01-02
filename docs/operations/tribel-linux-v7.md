# Plataforma V7 · pacote Linux

Usar uma máquina de confiança, Linux amd64, Python 3.12, Docker com
BuildKit e Compose atual com suporte a `!override`. O procedimento usa
o daemon local, sem contexto remoto. Restrito ao administrador do host.
O pacote da V7 não substitui o procedimento nem a instalação do piloto.

## Conferência antes de instalar

Na raiz do repositório, em uma **revisão aprovada**, executar
`bash infra/tribel/release COMMIT DIRETORIO_NOVO`. Guardar o SHA-256 de
`SHA256SUMS` no registro independente da entrega. A pasta do pacote deve
permanecer íntegra e fora do estado. Preservar a pasta anterior com seu
resumo e as imagens referenciadas. Antes de executar qualquer código do
pacote recebido, conferir o manifesto pelo valor independente e conferir
cada arquivo em máquina de confiança. Não prosseguir com pacote de origem
desconhecida ou gravação permitida a outros usuários.

Nas etapas a seguir, o nome do comando representa a parte final da chamada
`sudo python3 -I manage.py RESUMO DIRETORIO COMANDO` a partir do pacote,
em que `RESUMO` é o SHA-256 do manifesto e `DIRETORIO` é o caminho
absoluto do estado, por exemplo `/srv/tribel/ensaio`. Usar pasta exclusiva
em sistema de arquivos local. Manter o caminho e o nome do projeto estáveis.
Não guardar segredos em parâmetros ou no arquivo de ambiente do Compose.

## Primeira instalação

1. `layout-local` cria uma pasta nova, diretórios privados e credenciais
   aleatórias de PostgreSQL. Nesse modo, usar apenas dados inventados e
   endereços terminados em `.test`. Reservar `layout-connected` para um
   servidor novo com autorização específica de publicação. Não converter
   uma instalação de ensaio em produção.
2. `load` importa a imagem conferida. Instalar `web.json` e `hooks.json`
   conforme o [contrato de serviços](tribel-v7.md#contrato-dos-serviços),
   no diretório de estado. Usar UID e GID 10001 e permissão 0600. Não usar
   links. O endereço do webhook precisa coincidir nos dois arquivos. Em
   ensaio manter a inscrição fechada, sem SMTP nem verificação de provedores.
3. `init` prepara o PostgreSQL e cria uma única instalação. Se a operação
   for interrompida entre as duas etapas, repetir `init` apenas com a edição
   original. A pasta da aplicação precisa continuar vazia, o estado deve
   ter o registro do preparo, e o banco deve estar vazio e vinculado ao
   projeto. `init-db` termina após preparar o banco. Se encontrou credenciais
   parciais, não as remova. Mantenha o conjunto isolado para recuperação.
4. `start` só liga o painel, a entrada, o cadastro, a coleta e o proxy com
   o PostgreSQL. Exige os outros processos parados. No ensaio o HTTPS usa
   127.0.0.1 e porta 18443 com autoridade certificadora local. Não confiar
   nessa autoridade no sistema. O [ensaio Linux](../../checks/livia/tribel-linux.sh)
   usa o certificado público dela somente para as requisições ao loopback.
   No modo conectado esse comando já publica os endereços e pode solicitar
   certificados. Conferir antes a autorização de rede e as configurações.
5. `status` mostra serviços, estado e imagem. `check` exige a composição
   essencial em execução, confere a revisão efetiva e testa os dois sockets.
   Verifica também o sinal de inicialização de preparo, observação e dos
   serviços opcionais em execução. A saída lista serviços conferidos
   em `checked`, opcionais fora do teste em `excluded` e ausências
   inesperadas em `missing`. Uma ausência inesperada reprova o comando.
   A verificação também confere se cada contêiner e seu horário de início
   permanecem iguais entre as duas leituras. Um reinício exige nova leitura.
   Para os serviços opcionais, a partida
   aguarda o sinal do processo atual. Em erro ou demora, consultar primeiro
   `status`. A falha da espera não garante que o serviço tenha parado.
   O sinal local não comprova entrega de e-mail, comunicação com a autoridade
   ou sucesso da cópia. Conferir os comprovantes correspondentes.
   Conferir também os endereços HTTPS, login, grade e relatório. O resultado
   não autoriza nenhuma conversa nova.

## Efeitos com autorização separada

- Caminhos de entrada e saída de operações são sempre `/transfer/NOME`,
  correspondentes ao diretório `transfer` no estado. Usar um nome simples,
  sem subpastas. Preparar cada entrada privada no mesmo UID do serviço.
  Saídas devem ser novas. Retirar e proteger artefatos após cada operação.
- `identity --out /transfer/id.json` cria o identificador privado. Usar
  a [estação independente](tribel-v7.md#autoridade-e-estação-independente)
  para decisões. `pin` fixa a chave pública durante a barreira. Aprovação
  privada, segredos da autoridade e credenciais de IA têm custódias próprias.
- `backup-once --out /transfer/selecao.json` e `record-drill --proof
  /transfer/prova.json` exigem o cofre externo autorizado. A configuração
  fica em `vault.json` e a senha em `vault-pass`. Usar
  `/run/tribel/vault-pass` dentro do JSON. `backup` inicia as capturas
  periódicas. Monitorar consumo e manter cópias em custódia independente.
  Nunca montar o cofre de outra instalação.
- `test-alert` pode enviar mensagem. Exigir autorização, `alerts.json`,
  saída `accepted` e confirmação de recebimento pelo responsável. Depois,
  com serviços parados, criar `watch-enabled` com proprietário root, modo
  0600, texto `observed` e uma quebra de linha. Reiniciar a coleta com o
  conjunto essencial. `alerts` exige que a coleta em execução já acompanhe
  o emissor. Guardar um monitor externo para indisponibilidade total.
- `worker` inicia o executor. Conferir os limites, contas e autorização do
  canal antes de executar. Não há concessão nova por reinício ou cadastro.
  `stop-extra` seguido de `worker`, `alerts` ou `backup` para apenas o serviço
  escolhido. Quando essa parada for confirmada, o serviço deixa de ser
  obrigatório para `check`. O verbo `stop` para os serviços, preservando
  PostgreSQL, dados e a lista dos serviços esperados. O gerenciador grava
  essa intenção antes de cada partida opcional e a mantém em caso de erro.
  A lista vale para partidas feitas nesta versão do gerenciador.
  Depois de uma atualização, conferir `excluded` contra o plano aprovado.
  Reiniciar cada opcional exigido somente após as conferências de segurança.
  Em nenhuma circunstância a lista religa serviços por conta própria.
  A parada local não revoga sozinha a permissão do provedor.

## Procedimento de atualização

Seguir a [janela de manutenção](tribel-v7.md#janela-de-manutenção).
`drain` identifica cadastros em andamento. Repetir a conferência antes
de `stop`. Caso haja um cadastro pendente com os demais serviços já
parados, usar `prepare-once` com a marca de drenagem presente. Para
revogações interrompidas, somente no modo conectado com o banco isolado
dos demais serviços, usar `retire-drain`. Requer a autoridade já configurada,
sem chave de modelo. Confirmar que não restam revogações e bancos inacessíveis.
Repetir `drain` e conferir novamente as pendências. Manter o tráfego fechado.
`freeze` instala a barreira. Uma atualização de estrutura exige
`freeze --target NOVO_ESQUEMA` com prova de restauração válida e uma nova
captura externa. Guardar a prova do corte, carregar o pacote aprovado e
só então aplicar `upgrade`, `thaw`, `start` e `check` nos respectivos pontos
de decisão. `database` serve para iniciar só o banco de uma instalação
preparada. Voltar de estrutura exige o [procedimento de retorno a frio](tribel-v7.md#voltar-de-uma-atualização-de-estrutura-interrompida).

## Conferir uma cópia do sistema conectado

Aguardar autorização, janela e prova de recuperação. Conferir o corte
externo de entradas e saídas e a ausência de pendências. Parar todos os
escritores da origem, conferir o congelamento e impedir seu reinício.
Nunca usar uma cópia antiga para cortar o atendimento. Uma instalação
restaurada não observa alterações posteriores na original.

1. Depois de parar os escritores, desligar de forma limpa também o
   PostgreSQL 17 antigo. Preservar os contêineres parados e a trava do
   gerenciador. No host original, com Python 3.12 e o pacote conferido,
   executar `sudo python3 -I witness.py ESTADO_V2 PROJETO_V2 --cold SELO`.
   Informar o estado e o projeto Compose da instalação original. Usar
   caminhos absolutos e saída nova fora da instalação em pasta 0700 de
   root. Registrar a procedência, a hora e o selo em custódia separada.
   A ferramenta só lê a origem. Garantir espaço para a cópia, sua réplica
   temporária e o destino.
2. Mantendo a origem desligada, transportar de forma protegida o diretório
   `db` completo, inclusive WAL e diretórios vazios, conforme a
   [decisão 0067](../decisions/0067-migracao-da-agenda.md). No novo projeto,
   instalar a cópia como `source-data` com dono 999, modo 0700. Só nessa
   cópia, instalar a saída SELO como `source-data/tribel.sha256`, dono 999
   e modo 0600. Usar cópias byte a byte dos três diretórios de `linked`
   em `origin/access`, `origin/profile` e `origin/channels`. Copiar
   `agenda.json` exatamente como está para `linked.json` ao lado de
   `origin`. Não reformatar esse arquivo. Dono 10001,
   diretórios 0700 e arquivos 0600. Não misturar com a pasta `db`.
   A origem contém credenciais e informações privadas. Não anexar a
   comandos, Git, imagem, fluxo público ou relatório.
3. Preparar e congelar a V7 vazia. Conferir a identidade do destino e
   fixar a chave pública em `pin --public /transfer/transition.pub`.
   Manter somente o banco do destino em execução. Usar o gerenciador
   para `import --out /transfer/report.json` e `cut-request --operation
   preview --out /transfer/request.json`. A cada comando, uma réplica
   temporária sem rede confere todos os arquivos, o selo e o estado de
   encerramento antes de abrir um socket para leitura. Uma cópia gerada
   com o servidor ligado não atende a esse procedimento.
4. Seguir a [revisão e assinatura na estação](tribel-v7.md#receber-a-agenda-conectada).
   Executar `cut-apply --decision /transfer/signed.json`. A prévia
   autorizada permite `thaw` e então `start` em ambiente privado. Conferir
   a Agenda e os históricos. O canal permanece sem permissão de envio.
   Usar relatórios e arquivos de decisão novos para qualquer novo pedido.
   Em caso de resultado incerto ou falha ao parar o leitor, manter a barreira
   e usar `status` e `cut-status --decision /transfer/signed.json`. Essa
   consulta valida a assinatura e confere o registro da operação somente no
   banco do destino. `applied` indica confirmação dessa decisão e `latest`
   indica se ela é a decisão mais recente. Não repetir uma decisão gravada.
   Não retirar a barreira enquanto houver processo auxiliar ativo.
5. Qualquer dúvida sobre a origem, intervalo sem captura, consumo ou
   tráfego exige nova conciliação antes de prosseguir. Se a operação
   for interrompida, conferir a parada do leitor e do importador, o
   estado dos volumes e das duas barreiras. Preservar provas e decidir
   a retenção das cópias privadas ao final da janela.

### Testemunho de continuidade para promoção

Usar o mesmo pacote aprovado e a mesma estação durante toda a transferência,
mesmo se o número de versão da estrutura do banco continuar igual.
Com a estrutura de controle 012, `cut-status` também reconhece o formato
assinado anterior à inclusão do resumo do relatório. Quando a saída inclui
`previous_format`, a consulta é apenas histórica. Não aplicar a decisão.
Manter a pausa e consultar o pacote original para reverter a prévia
anterior, depois refazer a transferência em novo destino com o pacote
atual. Nunca promover uma cópia sem vínculo com a imagem fria.

Uma prévia sem este passo permite apenas demonstração e reversão. Para
promover, exigir autorização, cópia atual verificada, retirada contínua da
origem e [conferência independente](../decisions/0072-conferencia-da-origem.md).

- Depois de emitir o pedido de prévia, transferir o pedido privado por via
  autenticada ao responsável pela instalação original. Na máquina antiga
  parada, usar o arquivo `witness.py` da distribuição V7 conferida. Não
  instalar a V7 na pasta antiga nem iniciar o banco.
- Em Linux com Python 3.12, executar `sudo python3 -I witness.py ESTADO_V2
  PROJETO_V2 PEDIDO OBSERVACAO`. Informar o caminho absoluto original e o
  nome do projeto Compose usado pelo gerenciador da V2. Usar arquivos
  absolutos privados fora do estado e saída nova em diretório 0700 de root.
  O projeto precisa preservar os contêineres antigos parados, a trava
  original e as montagens. A ferramenta escreve só o resumo de observação.
- Conferir a procedência e transferir o comprovante em privado à estação.
  Acrescentar ao formulário `origin_evidence` com o SHA-256 do arquivo,
  `origin_revision` com o commit completo conferido no servidor original e
  `source_offline` verdadeiro após comprovar a parada e o controle da origem.
  Em `sign-cut` incluir `--origin-check OBSERVACAO`.
- Depois de conferir a prévia, a restauração e a cópia atual do destino,
  congelá-lo novamente. Para o pedido `released`, gerar **nova** observação
  do mesmo diretório antigo. O operador também deve comprovar a retirada
  definitiva do escritor antigo e então declarar `previous_writer_retired`
  verdadeiro no novo formulário. A evidência da prévia não vale para essa
  segunda decisão. Manter a V2 desligada, bloqueada para escrita e sob
  custódia. Toda mudança ou incerteza exige recusar o corte.
- Uma operação `reverted` não exige observação do servidor antigo. Ela mantém
  o novo destino bloqueado. Em nenhum caso apagar arquivos para tentar uma
  segunda promoção.

## Cadastro guiado com IA

Somente no perfil conectado e com autorização de publicação e gasto.

1. Conferir identidade Google, origem HTTPS e remetente SMTP. Testar a
   entrega em uma caixa autorizada antes de anunciar acesso por e-mail.
   O provedor pode restringir destinatários. Conferir o plano de preparação,
   as vagas e o segmento de beleza. Guardar a edição anterior de web.json
   em local privado fora do repositório.
2. Preparar uma única vez o diretório persistente guide da instalação,
   dono e grupo 10001 e modo 0700. Conferir a chave model já instalada.
   O arquivo guide.yaml monta a chave em leitura e o diretório de trabalho
   exclusivamente no serviço web adicionalmente ao uso da chave pelo worker.
   Nenhum valor de credencial entra no pacote ou no navegador.
3. Em web.json com modo 0600, configurar registrations como verdadeiro e
   first_access com account_cents e monthly_cents inteiros positivos em
   centavos de dólar, conforme autorização. Conferir o preço de
   [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
   e os limites da conta do provedor antes de habilitar. O valor é uma
   estimativa de uso de tokens com preço padrão, sem conversão de moeda.
4. Seguir a manutenção deste documento. Verificar a sondagem, os dois
   métodos de login configurados, a recusa de /api/guide sem sessão e o
   estado dos canais. Conferir Uso de IA na Administração Tribel. Quando o
   custo é incerto, a reserva permanece contabilizada até a virada do mês.
5. Para fechar o cadastro, remover first_access e desligar registrations
   na janela de manutenção. Conservar o diretório, inclusive em reversão.
   Rascunhos em andamento precisam da mesma instalação para retomar.
   As cópias de PostgreSQL não incluem esse arquivo. Em perda do diretório,
   manter novos cadastros fechados e reconciliar os gastos antes de reabrir.
