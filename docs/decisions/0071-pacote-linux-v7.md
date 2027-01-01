# 0071 · Instalação da plataforma no Linux

## Escopo

Preparar uma instalação V7 nova. Preservar o instalador da Agenda piloto,
os serviços atuais e seus dados. A escolha de um único host simplifica a
primeira operação e mantém as travas locais. Uma queda da máquina inteira
exige a custódia externa e o procedimento de recuperação. Não há tolerância
automática a perda do host. Usar Linux x86-64 com sistema de arquivos local.

## Origem e separação

- Montar a imagem exclusivamente com um objeto Git, sem contexto da pasta
  de trabalho. Autorizar fontes Python e SQL, recursos públicos da interface
  e dois arquivos de construção. Excluir perfis de exemplo, bases de
  conhecimento locais, vídeos, exportações e configuração da instalação real.
- Fixar por resumo as imagens do Python, PostgreSQL com pgvector e Caddy.
  Exigir o SHA-256 de uma distribuição binária para cada dependência Linux
  de CPython 3.12. Verificar dependências após instalar sem rede a partir das
  distribuições aprovadas. A distribuição de [Restic 0.20.0](https://github.com/restic/restic/releases/tag/v0.20.0)
  usa [verificação de conteúdo durante a construção](https://docs.docker.com/reference/dockerfile/#add---checksum).
  Rever a lista e os avisos de segurança em cada atualização. A fixação
  por hash não demonstra ausência de defeitos.
- Gerar arquivo de imagem, identificador, revisão, estrutura e manifesto.
  A origem do resumo do manifesto precisa ser independente da transferência.
  Não executar nem o verificador antes de conferir o pacote com ferramentas
  de confiança. A imagem do banco e a da borda continuam referenciadas
  por resumo. Preservar também essas imagens para recuperar sem internet.
- A [definição de serviços](https://docs.docker.com/reference/compose-file/services/)
  distingue processos que leem a instalação, preparam empresas, gravam
  apenas os sinais e enviam avisos. Processos com a chave da plataforma
  pertencem à mesma fronteira de confiança. Um provedor de identidade,
  um banco por empresa e uma política da aplicação não protegem contra
  comprometimento do servidor inteiro. Usar outro projeto, outras chaves
  e outro servidor para ambientes de confiança distintos.
- O proxy é o único serviço que publica portas. Validar Host e SNI e
  substituir o endereço real no [proxy para sockets privados](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy).
  Desabilitar a interface administrativa e reduzir registros que poderiam
  revelar URLs. A [configuração TLS](https://caddyserver.com/docs/caddyfile/options)
  interna e as portas de loopback permitem o ensaio sem domínio real. A
  verificação externa da disponibilidade continua necessária.
- Os [perfis de execução](https://docs.docker.com/compose/how-tos/profiles/)
  isolam a partida de processos adicionais. Perfis facilitam a operação.
  A autorização dos efeitos continua nos comandos, nas decisões assinadas,
  nas permissões e na conferência de consumo. O operador do Docker e o
  administrador do host são privilegiados. Nunca expor o daemon ao serviço.
- O agrupamento do receptor usa somente socket local, em execução distinta
  sem rede. Não recebe volumes da origem, chaves de canais ou credencial do
  cofre. A transferência privada precisa de volume cifrado. A restauração
  comum permanece em quarentena.

## Aceite

Usar o [ensaio descartável](../../checks/livia/tribel-linux.sh) para validar
a transferência da imagem, os limites de acesso, a terminação TLS privada,
o cadastro com caixa em memória, a preparação real das bases, a barreira,
a retomada e a recuperação local. O ensaio conserva apenas resultados
agregados. A configuração de internet é examinada sem ligar processos
externos. Não equivale a aceite de DNS, certificado público, e-mail real,
Google, cobrança, chamadas de IA ou WhatsApp.

## Controle no host

A [inspeção dos contêineres](https://docs.docker.com/reference/cli/docker/container/inspect/)
compara a imagem carregada e a revisão dos processos em execução. Extrair
somente campos de identificação e estado. Consulta e parada locais ainda
dependem do gerenciador verificado e do registro de instalação protegido
por root. Preservar essa informação em caso de incidente. Esses dois
comandos toleram a falta da imagem ou de uma credencial e não aguardam uma
transferência longa. Partida e parada continuam mutuamente exclusivas.

A primeira criação fixa um nome aleatório do projeto no
[preparo do PostgreSQL](https://www.postgresql.org/docs/17/app-initdb.html).
O nome é uma verificação operacional de identidade. Só admitir uma criação
interrompida com registro local de início, pastas correspondentes, autenticação
do proprietário e catálogo vazio do mesmo agrupamento. A pasta da V7 deve
estar vazia. Um preparo que já criou parte da instalação requer investigação.
A drenagem obtém a mesma trava de transação do cadastro antes de contabilizar
pendências. Ver o [procedimento no host](../operations/tribel-linux-v7.md).

## Entrada da versão conectada

O [leitor da cópia fria](0067-migracao-da-agenda.md) é um processo de uso
único, sem rede, iniciado por [Compose run](https://docs.docker.com/reference/cli/docker/compose/run/).
A pasta original é somente leitura. O PostgreSQL trabalha em um
[volume anônimo](https://docs.docker.com/engine/storage/volumes/) associado
ao processo com `--rm`. O aplicativo de migração recebe uma montagem do
arquivo do socket, a configuração vinculada e três diretórios de origem
somente para leitura. Não montar o diretório de dados desse banco no cliente.

Se a parada for interrompida, inspecionar o projeto, os volumes e os sockets
antes de recomeçar. A remoção normal do volume temporário não assegura o
apagamento físico dos dados no dispositivo de armazenamento. Reservar
armazenamento privado e criptografado e respeitar a retenção da operação.
A [prova Linux](../../checks/livia/tribel-migrate.sh) usa somente dados
inventados. O teste também simula a estação no executor efêmero. A custódia
dos aprovadores reais precisa ser separada do servidor.

## Partida e término observáveis

O processo do contêiner pode existir durante a leitura das credenciais.
Aguardar com [Compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
e uma [verificação de saúde](https://docs.docker.com/reference/compose-file/services/#healthcheck).
Preparo, observador, executor, cópia e aviso mantêm uma
[trava de processo](https://man7.org/linux/man-pages/man2/flock.2.html)
em área temporária exclusiva do contêiner após carregar sua configuração.
A saída libera a trava. O arquivo remanescente sozinho nunca passa.
Conferir separadamente o desempenho e o último resultado de cada serviço.
A verificação local não chama provedores nem provoca efeitos no cliente.

Se o leitor temporário não parar depois de aplicada uma decisão, comunicar
a falha de limpeza separadamente. Com o destino ainda congelado e somente o
banco em operação, permitir consulta do comprovante pelo comando assinado.
Comparar empresa, comando, operação e resumo da assinatura com a gravação
da transação. Essa consulta independe do banco de origem, não repete a
decisão e informa se já houve decisão posterior.
