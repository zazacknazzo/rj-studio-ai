# ADR 0067 · Migração em duas gravações verificadas

Decisão para a primeira empresa de uma instalação V7. Laboratório. Sem
autorização de troca do atendimento em produção.

O perfil de demonstração da instalação conectada contém o catálogo, mas suas
conversas e custos são simulações. A agenda que recebe marcações fica no
banco do canal. O terceiro banco guarda os vínculos de acesso. Usar só o
primeiro ou restaurar fisicamente os três como uma empresa V7 perderia
visitas ou levaria credenciais e decisões de envio de outra instalação.

## Decisão

1. Conferir em modo leitura o congelamento, as três identidades de banco,
   a publicação, o diário e o vínculo com a instalação. Exigir todos os
   processos antigos parados, inclusive o supervisor. A pausa sozinha
   ainda pode permitir entradas. Recusar envio pendente ou resultado
   incerto. Conferir externamente a baixa do canal e o corte de tráfego.
2. Usar outro diretório V7, vazio, em manutenção e outro servidor
   PostgreSQL. No pacote Linux o importador só lê a origem pelo socket
   local de uma cópia fria verificada. Manter o modo de servidor único
   apenas para os ensaios anteriores, fora do pacote. O operador tem
   privilégio de criação no destino. O aplicativo não escreve as provas.
3. Importar o catálogo e rascunho do perfil e as tabelas operacionais do
   canal, incluindo recibos, vínculos das conversas, clientes, histórico
   e pendências. Conservar os rastros diagnósticos e a prova das retomadas
   antigas na origem congelada. Sem sessões, senhas, códigos, credenciais
   de provedor, autorização antiga ou importação de conversas simuladas.
4. Usar o formato textual do [COPY do PostgreSQL 17](https://www.postgresql.org/docs/17/sql-copy.html)
   somente para linhas e com colunas explícitas. Gerar a estrutura pelo
   código versionado. A carga suspende gatilhos somente na transação do
   destino novo para permitir referências cíclicas. Conferir cada tabela
   por bytes, quantidade e resumo ordenado, validar chaves estrangeiras
   novamente, conferir sequências e os gatilhos de identidade.
5. Gravar a cópia e o recibo do banco da empresa antes de criar o vínculo
   em quarentena no diretório central. A repetição verifica o conteúdo,
   a estrutura e as sequências. Diante de queda entre as duas gravações,
   concluir somente o cadastro central. Banco incompleto sem prova ou
   empresa já modificada exigem inspeção. Nunca recomeçar truncando.
6. Manter a titularidade, a eventual segunda gerência e o identificador
   Google já vinculado. Exigir nova autenticação. Uma conta operacional
   só recebe a Agenda nas colunas e direitos que possuía. Conta inativa,
   sem permissão ou sem papel apropriado não recebe o vínculo habilitado.
   A administração da plataforma é separada. A titular deve entrar primeiro.
7. Levar o reservado no mês de São Paulo e a estimativa já conhecida.
   Aplicar o menor dos limites da empresa anterior, do plano e da autorização.
   O consumo anterior também ocupa o teto global do mês. O novo canal
   continua sem credencial nem permissão, inclusive após a leitura do saldo.
8. Exibir conversas anteriores em revisão ou com a interrupção mantida.
   Não reabrir prazo, proposta, confirmação de horário ou envio. Conferir
   identidade empresarial, número e recusas antes de vincular a primeira
   mensagem nova. Uma ocorrência antiga repetida não dispara resposta.

## Limites

O suporte inicial é para uma única instalação conectada em modo contínuo
com agenda interna. Essa importação tem uma janela de indisponibilidade e
exige espaço para a origem, a cópia, o WAL, temporários e o backup. A
primeira empresa precisa de uma instalação vazia. Cadastros novos continuam
pelo caminho normal. A evidência local de integridade não comprova que a
origem é a versão mais recente da autoridade externa. A equipe precisa
conciliar os recibos, conferir uma cópia externa restaurável e autorizar a
janela antes de qualquer passagem real. Nunca operar dois escritores.

Ensaios com dados fictícios em `checks/livia/migration_v7.py`. A instalação
real permanece sob o procedimento vigente até homologação e aceite.

## Conferência e retorno

O operador instala uma vez a chave pública fora dos processos de serviço.
Cada decisão exige uma assinatura Ed25519 em outra estação, com validade de
dez minutos. A assinatura vincula instalação, titularidade técnica da empresa,
ação, etapa, estado de acesso, comprovação da cópia e resumo da ata privada.
Uma alteração da origem, do destino ou das autorizações invalida o pedido.

- Em `preview`, apenas a Agenda pode ser consultada, dentro da permissão de
  cada conta. O servidor recusa alterações, outras áreas e novos cadastros.
  A interface usa o modo de consulta da própria grade. A consulta autenticada
  pela titular deixa um registro. Não constitui por si só aprovação.
- Em `reverted`, a plataforma encerra as sessões, descarta os desafios de
  acesso e devolve a cópia à quarentena terminal. A origem segue congelada.
  O operador deve conferir a autoridade independente e os dados de entrada
  do período antes de decidir sobre a volta do atendimento na origem.
- Em `released`, a assinatura separada exige a etapa de conferência,
  comprovante externo da V7 iniciado depois da cópia e restauração completa
  posterior ao preparo no mesmo repositório. A empresa começa em demonstração,
  com escrita local e sem tráfego. A conexão exige validação nova. O canal
  ainda precisa de configuração, simulação, plano, solicitação e concessão.
  Uma nova cópia de segurança ou vinculação de identidade exige atualizar
  o pedido se a assinatura ficou pendente.

As decisões terminais não têm retorno automático. Antes de devolver qualquer
agenda que recebeu alterações após a liberação, conciliar essas escritas,
os saldos e as mensagens em um ensaio próprio. Nunca descartar a instalação
nova ou desativar o congelamento da antiga para resolver uma divergência.

## Continuidade da custódia

A última leitura do diário, do selo de suspensão, da testemunha, das
credenciais e das pendências acontece dentro da transação de destino,
antes de liberar as travas. Vale o mês civil de São Paulo selado na
captura. Se o ensaio atravessar uma virada de mês, reconstruir o saldo do
período selado pelo diário. Recusar relógio anterior à última reserva.

Preservar o limite de edição original inclusive para membros inativos.
O canal tem um histórico de linhas verificadas por empresa. A mesma
linha na mesma conta empresarial recupera a conversa, o impedimento
de resposta automática e os recibos anteriores mesmo após várias
reconexões. A reconexão encerra propostas e janelas de envio antigas.
Troca de conta empresarial rompe essa continuidade.

Bloquear edição do segmento durante a conferência. Assinar a comprovação
de cópia externa e restauração com a chave privada local da instalação.
Recusar registros sem autenticação, expirados ou de outra instalação.
Exigir cobertura da empresa na ativação inicial e na concessão final.
O painel mostra estado e horário, sem material de validação.

### Recibos e versões antigas

A edição empresarial 015 recupera o vínculo de uma rota antiga pela
mensagem histórica da origem na mesma conversa. Um telefone por si só
não prova que a conta é a mesma. Havendo ambiguidade, manter revisão.
Receber também a atualização cujo horário de envio é anterior à validação
da linha, desde que a conta empresarial verificada, o destinatário e o
identificador do envio correspondam. A atualização nunca abre uma janela
para responder nem associa um recibo órfão a um envio futuro.

### Fronteira entre os bancos

A primeira abordagem de laboratório usava um único agrupamento com papéis
diferentes. Isso exigiria transportar os bancos antigos para a instalação
nova ou criar a nova no servidor existente. Escolhemos manter o agrupamento
novo limpo e disponibilizar à transferência apenas uma cópia do anterior.
Para o corte usar a [cópia de arquivos com o servidor desligado](https://www.postgresql.org/docs/17/backup-file.html),
sempre do agrupamento inteiro. O PostgreSQL fica desligado durante toda
a conferência. O [procedimento 0072](0072-conferencia-da-origem.md)
compara diretamente essa imagem com a instalação original, antes de
aceitar a primeira decisão. A pasta de origem jamais é aberta pela V7.

Ensaios isolados podem partir de um [pg_basebackup](https://www.postgresql.org/docs/17/app-pgbasebackup.html)
em formato de diretório com WAL completo e somas SHA-256. Guardar a autenticação
da procedência em custódia separada. O
[pg_verifybackup](https://www.postgresql.org/docs/17/app-pgverifybackup.html)
verifica arquivos e WAL. A cópia obtida com o servidor ligado não é uma
imagem exata do último estado desligado. Nos testes ela é restaurada como
instalação fictícia e encerrada antes de gerar a imagem para o pacote.
Exigir a mesma família de PostgreSQL 17,
arquitetura, extensões e ambiente de ordenação compatíveis. Origem confiável,
sem tablespaces externos, links, instruções de recuperação ou opções locais
pendentes de análise. Nunca iniciar um arquivo de origem desconhecida.

O servidor auxiliar só inicia na cópia temporária, sem TCP, com
[socket local](https://www.postgresql.org/docs/17/runtime-config-connection.html),
[regra local por banco e usuário](https://www.postgresql.org/docs/17/auth-pg-hba-conf.html)
e autenticação [SCRAM obrigatória pelo cliente](https://www.postgresql.org/docs/17/libpq-connect.html).
Não há credencial de proprietário da origem no importador. Os papéis
de leitura são os dos três bancos iniciais. Toda leitura usa uma única
visão por banco. Rejeitar sessões concorrentes, troca de socket e alterações
de prova. A barreira entre os três bancos continua sendo a origem congelada.
A restauração temporária exige espaço para mais uma cópia e tempo de leitura
a cada decisão. Na falha manter as barreiras e voltar ao diagnóstico, sem
autorizar o tráfego ou tentar compensar o destino por exclusão de linhas.
