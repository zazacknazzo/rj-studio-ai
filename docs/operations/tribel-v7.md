# Operação da plataforma V7

A instalação conectada do piloto tem comandos e configuração próprios.
Este documento cobre apenas uma instalação V7 isolada. O procedimento não
autoriza contratação, uso de dados reais, ativação, publicação ou migração.

## Contrato dos serviços

A entrada é `python -m rj_studio_ai.tribel`. Consultar `--help` antes de cada
operação. A opção geral `--root` vem antes do comando. A pasta de estado
é absoluta e local. Usar diretórios privados 0700 e arquivos 0600 do
usuário do serviço, sem links, argumentos com segredos, credenciais no
Git ou senhas em variáveis do ambiente. Mensagens de falha informam o
nome da operação e a categoria do erro. Saída de arquivos privada exige
caminho novo e diretório existente do operador.

| Comando | Papel | Acesso adicional |
| --- | --- | --- |
| `schema` | Identifica a estrutura do pacote sem abrir estado | Nenhum |
| `init` | Cria a instalação em pasta vazia | Proprietário PostgreSQL e escrita local |
| `identity --out ARQUIVO` | Grava o identificador da instalação para configurar a autoridade | Controle |
| `prepare` | Atende novos cadastros verificados. `--once` processa no máximo um | Proprietário PostgreSQL e escrita local |
| `web` | Interface, login, cadastro, equipe e operação | `web.json` |
| `hooks` | Eventos assinados do WhatsApp | `hooks.json` |
| `probe web` ou `probe hooks` | Confirma a instalação, o serviço e o acesso ao banco | Leitura da raiz da instalação e do respectivo socket |
| `alerts` | Avisa um único responsável por totais de incidentes | SMTP próprio, leitura de sinais e escrita no diretório de avisos |
| `observe` | Sondas, estatísticas, incidentes, limpeza de credenciais vencidas e virada das assinaturas | Leitura dos dois sockets e escrita nos sinais |
| `worker` | Um executor por instalação com oito posições por padrão | `authority.json` e arquivo `model` |
| `drain` | Fecha ativações e lê as baixas de canais | Escrita local |
| `freeze` | Barreira após a saída dos processos | Escrita local |
| `upgrade` | Atualização autorizada com todos os serviços fechados | Proprietário PostgreSQL e escrita local |
| `thaw` | Confere a edição antes de remover a barreira | Escrita local |

A tela e os webhooks usam sockets diferentes, em pastas privadas.
O proxy termina TLS e substitui `X-Tribel-Client` pelo IP real da conexão.
Não o aceite do cliente. As aplicações ignoram os cabeçalhos alternativos
de encaminhamento. O endereço visível é HTTPS, com Host preservado.
Não publicar o socket ou a rota interna de verificação. Não reutilizar
o mesmo endereço público para painel e webhooks.

- Em `web.json`, `origin` é a origem HTTPS da tela, `admin` é uma conta
  verificada e `admin_key` é um valor aleatório de 32 bytes em base64url sem
  preenchimento. Exigir Google em `google_client_id`, SMTP em `smtp` ou os
  dois. O SMTP contém `host`, `port`, `username`, `password` e `sender`.
  Começar com `registrations` e `verify_accounts` desligados. Abertura sob
  decisão própria. Revisar `mail_per_day` e `max_companies` conforme capacidade.
- Ao entrar na Administração com a chave, o titular pode confiar no
  navegador por 30 dias. O prazo começa na confirmação e não se renova
  com o uso. A sessão administrativa continua limitada a 30 minutos.
  Sair encerra a sessão e mantém a preferência. Em Minha conta, use
  **Esquecer navegadores confiáveis** para voltar a exigir a chave em todos
  os navegadores no próximo acesso. Para invalidar também sessões abertas
  em caso de perda, substitua a chave e reinicie o serviço web.
  O cookie HTTPS de uso restrito ao host é inacessível aos scripts. Contém
  um identificador aleatório. A tabela de sessões guarda a referência
  derivada em domínio separado, vinculada à conta e à versão da chave.
  Nenhum dos dois permite entrar sem uma sessão de identidade válida.
- O único campo de `hooks.json` é `hook_origin`. Configurar a mesma origem
  no campo opcional de `web.json` antes de permitir a verificação de números.
  A URL privada entregue à empresa para cadastrar no provedor é sensível.
- `authority.json` contém `endpoint` HTTPS terminado em `/v7`, `public` da
  autoridade, segredo de execução `runtime` e teto `global_microbrl`. O
  arquivo `model` contém a credencial do provedor. A chave privada de
  aprovação permanece fora do servidor. Ver [autoridade](../decisions/0061-autoridade-v7.md).
- Não iniciar o executor em uma instalação ativa para fazer uma sondagem.
  Uma nova partida revoga a concessão anterior. O comando de verificação de
  socket não executa o atendimento.

## Janela de manutenção

1. Avisar os responsáveis e definir o limite da janela e do retorno.
   Rodar `drain` mantendo o executor ativo. Repetir até zerar revogações,
   pendências financeiras e cadastros. Conciliar efeitos incertos com
   comprovantes externos. Interromper o recebimento por último. Conferir
   a política de novas tentativas do provedor antes da janela.
2. Parar entrada, executor, provisionador, observação e cópias. Obter
   `schema` de cada pacote separadamente e guardar a revisão do código.
   Se o executor parou antes de receber a confirmação das revogações,
   manter a drenagem. Com só o banco, usar `retire-drain` no controle da
   autoridade. Esse comando tem a mesma exclusão do executor, retém a
   fila e tenta obter as baixas ainda pendentes. Conferir `retirements`
   e `unavailable`. Se algum estiver positivo, investigar e repetir o
   comando após recuperar a comunicação ou o banco. Repetir `drain`.
   Conciliar separadamente qualquer efeito incerto. Não iniciar o executor
   ou a entrada durante essa recuperação.
3. Com o pacote de origem, usar `freeze` para a mesma estrutura. Para
   outra, usar `freeze --target IMPRESSAO` somente após autorizar a cópia
   externa final. Exigir recuperação completa recente. A chave de aprovação
   deve estar fixada antes da manutenção. Se ainda não houver chave, fazer
   uma janela separada com `freeze`, `pin --public ARQUIVO` e `thaw`.
   A barreira recusa sessões abertas ou operações sem conciliação.
4. Se mudou a estrutura, rodar `upgrade` pelo pacote de destino. Se
   interrompido, manter a barreira e repetir pelo mesmo pacote. Conferir
   a [decisão de retorno](../decisions/0068-manutencao-da-plataforma.md)
   antes de qualquer troca. Nunca apagar marcadores manualmente.
5. Usar `thaw` na revisão compatível, subir apenas os processos previstos
   e conferir as duas sondagens, painel, funções, cadastros e Agenda.
   Revalidar cópia e recuperação após alteração de esquema. Conciliar
   novas entradas, saldo, revogações, consentimentos e destinatários.
   Abertura de uma empresa requer seu pedido e uma decisão independente.

## Cópias e restauração separadas

Antes de cadastrar o primeiro cliente, criar repositório exclusivo e
transferir a chave da instalação e a senha do Restic para custódia
independente. Conferir a recuperação antes de depender dessa custódia.
A [decisão 0065](../decisions/0065-custodia-por-empresa.md) define o
alcance da extração, os limites e os dados sensíveis.

1. Configurar `vault.json` com `repository`, `password_file` absoluto e,
   para R2, `access` e `secret` exclusivos. O diretório `--spool` precisa
   estar fora da instalação e do repositório. O serviço não cria bucket,
   reinicializa cofre ou remove versões.
2. Executar `backup --out ESCOLHA` para uma captura com referência de
   recuperação. A escolha é privada e contém `installation`, o identificador
   completo `snapshot` e `tenant` nulo. Para extrair uma empresa, usar uma
   escolha privada separada contendo o identificador dessa empresa. A opção
   periódica `backup --interval 300` exige cofre externo e autorização de
   custo. Medir duração, espaço, operações do provedor e idade da última
   cópia concluída. Ajustar a frequência ao consumo real. Usar um único
   serviço periódico por instalação. O diretório de preparação exclui uma
   segunda instância local. Se o cadastro estiver ocupado, a cópia aguarda
   até 30 segundos e abre incidente se precisar adiar esse ciclo. Uma falha
   após iniciar o envio aguarda a próxima janela. O cadastro aguarda a cópia
   liberar o inventário e sinaliza demora a partir de um minuto.
3. Em um ambiente de recuperação com Restic, sem banco nem aplicação,
   usar `fetch --choice ESCOLHA --escrow CHAVE --exchange SAIDA`.
   A saída nova é **privada e decifrada**. Usar armazenamento temporário
   protegido e cifrado. Se a operação falhar, descartar a área incompleta
   de acordo com o procedimento de custódia e usar outro destino. Apenas
   um índice conferido recebe a autorização de transferência.
4. Montar a saída para leitura no ambiente de recuperação sem rede e
   sem acesso ao cofre. Disponibilizar a escolha e a chave por custódia
   independente. Usar PostgreSQL 17 compatível, vazio, sem escuta TCP e
   com socket privado. Executar `restore --choice ESCOLHA --escrow CHAVE
   --exchange ENTRADA --socket DIRETORIO --target PASTA_NOVA`. Conferir
   que o resultado está em quarentena e que nenhum papel restaurado pode
   fazer login. A duração considera a retirada, a transferência e a carga.
5. Devolver apenas `proof.json` da restauração completa à instalação para
   `record-drill --proof ARQUIVO`. Verificar no painel a saúde e a idade
   das duas provas. A extração parcial não vale como teste de recuperação
   geral. Reconciliar as diferenças privadas e documentar a decisão de
   recuperação antes de permitir qualquer uso dos dados restaurados.
   Retirar os arquivos de trabalho com o procedimento de custódia autorizado.

## Autoridade e estação independente

Executar `python -m rj_studio_ai.tribel.station` em estação privada independente,
com a mesma revisão de código e sem a instalação do servidor. O pacote
de serviço recusa esse modo. Os argumentos apontam para arquivos privados.
Nunca armazenar os artefatos da estação em um repositório de código.

1. No servidor isolado, obter `identity --out IDENTIDADE`. Na estação,
   conferir o identificador por canal independente. Preparar o plano com
   `installation`, `endpoint` HTTPS terminado em `/v7` e `global_microbrl`
   em milionésimos de real. O teto global não aumenta o teto de uma empresa.
2. Na estação, `generate --plan PLANO --target PASTA_NOVA` prepara três
   conjuntos. O material de `station` permanece em custódia local. Enviar
   somente o conteúdo de `server` ao operador da instalação e reservar
   `worker/secrets.json` ao cadastro privado de segredos da nova autoridade.
   A geração não instala recursos, não publica e não substitui chaves.
   Em caso de dúvida sobre uma instalação existente, preservar o livro
   remoto, os segredos e as referências. Nunca recriar para zerar o estado.
3. O [descritor independente](../../infra/waha-authority/wrangler.tribel.json)
   declara a [migração SQLite](https://developers.cloudflare.com/durable-objects/reference/durable-objects-migrations/)
   e deixa a rota pública a configurar. Validar sem publicação em
   `infra/waha-authority` com `node_modules/.bin/wrangler deploy --dry-run
   -c wrangler.tribel.json` conforme a [opção de compilação local](https://developers.cloudflare.com/workers/wrangler/commands/workers/).
   Implantar e configurar a rota e os segredos somente após decisão de
   infraestrutura, identificação do recurso exclusivo e validação do custo.
4. Depois de pedido da empresa na tela, no servidor executar
   `grant-request --form ORDEM --out PEDIDO`. A ordem exige `installation`,
   `tenant`, `expires_ms` em UTC, `cap` em milionésimos de real, `calls`
   e `sends`. A cópia externa e a recuperação precisam cobrir a empresa.
5. Na estação usar `status --station PASTA --form CONTA --out ESTADO`.
   A conta contém apenas `installation` e `tenant`. Conferir a empresa,
   número, conta empresarial, data, preço, saldos, revisões e limites por
   um canal independente. Preparar uma decisão contendo a ordem conferida,
   `channel`, `epoch`, `policy` do pedido e `revision` do estado. Só após
   aprovação do responsável, `approve --station PASTA --form DECISAO
   --request PEDIDO`. A autoridade pode recusar um pedido já aposentado.
   Em caso de resposta perdida, consultar o estado antes de nova decisão.
   O executor confere tudo novamente antes de liberar tráfego novo.
6. A estação pode revogar a concessão remota com `pause --station PASTA
   --form PAUSA`, usando a conta e a `epoch` verificadas. Pausar também
   localmente e conferir revogação e efeitos pendentes. A pausa não
   desfaz uma chamada que já saiu para o provedor.

### Resultado incerto

Com o canal em pausa, executar `pending --form CONTA --out PENDENCIAS`.
Confrontar operação e provedor. A decisão tem instalação, empresa, `id`,
`kind`, `wire`, `outcome`, `cost` e `evidence` (SHA-256 do relatório privado).
Usar os nomes de campo `installation` e `tenant`. Para entrega aceita incluir
`external`. Para modelo, usar `consumed` com valor comprovado ou `not_started`
com prova de que não começou. Em envio usar `accepted`, `rejected` ou
`not_started`. Sem comprovação, manter a reserva e o bloqueio.

1. Servidor executa `stage-effect --form DECISAO`.
2. Após revisão, estação executa `resolve --station PASTA --form DECISAO
   --evidence RELATORIO`. O relatório deve ser arquivo privado com até 64 KiB.
3. Servidor executa `apply-effect --form DECISAO` e repete a consulta das
   pendências. Os comandos usam a mesma decisão. Confirmar o valor nos dois
   livros. Não reenviar, reabrir o atendimento ou dar crédito automaticamente.

### Receber a Agenda conectada

Cumprir a [decisão 0067](../decisions/0067-migracao-da-agenda.md).
Manter o servidor conectado fora de serviço e montado para leitura. O
diretório da origem contém `access`, `profile` e `channels`. Usar servidores
distintos. Nos três comandos abaixo que têm `--origin`, incluir também
`--source-socket PASTA` com o diretório privado do socket da cópia fria
em porta 5432. O [pacote Linux](tribel-linux-v7.md#conferir-uma-cópia-do-sistema-conectado)
monta esse socket e acrescenta os dois parâmetros pelo gerenciador.
O operador aguarda por um intervalo limitado o encerramento de sessões antes
da leitura. Confere novamente o estado antes de confirmar a transferência,
atualizando a [leitura das estatísticas](https://www.postgresql.org/docs/17/monitoring-stats.html).
Não desconectar outras sessões à força.

- Congelar o destino V7 vazio e fixar a chave pública com `pin --public
  ARQUIVO`. Executar `import --origin DIRETORIO --config CONFIG --out PROVA`.
- Para poder promover depois, executar a [conferência de origem](tribel-linux-v7.md#testemunho-de-continuidade-para-promoção)
  tanto na prévia quanto na decisão final. Sem comprovação na prévia,
  somente a reversão ficará disponível.
- Obter pedido com `cut-request --origin DIRETORIO --config CONFIG
  --operation preview --out PEDIDO`. Conferir instalação, empresa, operação,
  identificador de comando, estado e prova. A decisão independente contém
  `installation`, `tenant`, `operation`, `command`, `state`, `ticket` e
  `evidence` (SHA-256 do relatório privado conferido). Usar saídas novas
  em pasta privada distinta de ambas as instalações, sem links.
- Na estação usar `sign-cut --station PASTA --form DECISAO --request PEDIDO
  --evidence RELATORIO --out CONSENTIMENTO`. No destino usar `cut-apply
  --origin DIRETORIO --config CONFIG --decision CONSENTIMENTO`. Se expirar
  ou perder o vínculo, obter outro pedido e nova decisão.
- Abrir apenas a prévia para a pessoa responsável. Conferir grade, contatos,
  histórico, acessos, saldos, bloqueios e totais. Voltar a congelar para
  decidir `reverted` ou `released`. Repetir o processo com a operação correta.
  A reversão mantém o destino bloqueado. A liberação começa em demonstração
  sem envio. A origem permanece congelada em ambos os casos. Nenhum destes
  comandos troca DNS, conecta o provedor ou reativa a instalação anterior.

## Voltar de uma atualização de estrutura interrompida

Usar este caminho apenas se ainda existir a barreira original completa.
Com liberação da escrita, perda da origem ou incerteza sobre alterações
posteriores, seguir a recuperação em quarentena. Considere primeiro retomar
a atualização da revisão fixada. Mantenha servidores isolados do público e
do provedor. Veja o [critério de retorno](../decisions/0069-retorno-a-frio.md).

1. Na origem congelada, com a edição antiga, executar
   `return-choice --out ESCOLHA`. Guardar a ordem `upgrade.json` intacta
   e transferir uma cópia privada dela. Seguir o procedimento de `fetch`
   com esta escolha integral e o mesmo cofre.
2. Em PostgreSQL vazio sem rede, com o pacote antigo, executar
   `return-prepare --ticket ORDEM --exchange TRANSFERENCIA --escrow CHAVE
   --target DESTINO_NOVO --socket PASTA --port PORTA`. A chave de custódia
   fica fora da transferência. O destino permanece em quarentena.
3. Conferir origem, inventário, total de empresas, agendas, permissões,
   recibos e saldos. Conferir no destino o arquivo privado `review.json`.
   A decisão para a estação contém os dados conferidos de `installation`,
   `snapshot`, `source`, `failed`, `ticket`, `receiver`, `operator` e
   `companies` com `operation` igual a `retire` e `evidence` igual ao
   SHA-256 do relatório privado. Nunca aprovar uma impressão divergente.
4. **A baixa da origem é definitiva.** Só após autorização de quem responde
   pela operação, na estação independente executar `sign-return --station
   PASTA --request PEDIDO --form DECISAO --evidence RELATORIO --out AUTORIZACAO`.
   O pedido é o `review.json` conferido. Na origem, em até dez minutos, usar
   `return-retire --decision AUTORIZACAO --out RECIBO`. Se falhar a retirada,
   repetir a mesma decisão com saída nova. Preservar o volume e o recibo.
5. No receptor, `return-admit --receipt RECIBO --escrow CHAVE --target DESTINO
   --socket PASTA --port PORTA`. Repetir com os mesmos parâmetros em caso
   de perda do resultado antes da liberação. A barreira final continua ativa.
   Preservar o agrupamento PostgreSQL e o diretório de estado como par.
6. Conferir os processos parados e a ausência de escrita na origem. Após
   autorização de abertura, usar `return-thaw --receipt RECIBO --escrow CHAVE
   --target DESTINO --socket PASTA --port PORTA` no mesmo agrupamento isolado.
   O comando comum de abertura recusa um retorno em andamento. Se interromper
   entre os marcadores ou perder a resposta final, repetir `return-thaw` com
   o mesmo recibo no receptor ainda offline. O comando pode reconhecer uma
   operação concluída, desde que a instalação, a evidência e o conteúdo
   continuem idênticos. Outra barreira impede a repetição. Conferir a marca
   `returned.json` e manter os serviços parados.
7. Conectar somente esse agrupamento à rede privada do novo servidor, conferir
   o par de volumes e abrir o painel sem executor. Confirmar o acesso com nova
   sessão. Renovar cópia e prova de recuperação, conferir efeitos e verificar
   cada canal antes de pedir outra ativação. Nenhum comando deste procedimento
   troca o roteamento público.

## Supervisão sem acesso de proprietário

Executar um serviço de coleta por instalação. O comando
`observe --feed SINAIS --web-sockets WEB --hook-sockets HOOKS` roda em
intervalos de 30 segundos, sem sobrepor a volta anterior. Os diretórios
de sockets correspondem aos de `web` e `hooks`. Montá-los para leitura.
O coletor reserva a instalação mesmo quando o caminho dos sinais é outro.
Usar pastas exclusivas para o preparo de cópias, sinais e avisos, sempre
fora das instalações e dos repositórios de código, inclusive os de outras empresas.
Dar ao coletor escrita somente no diretório de sinais e o acesso usual à
plataforma. Não montar senha do proprietário, SMTP ou chaves de provedor.
O teste local `observe --once` executa a volta inteira, inclusive baixa de
credenciais vencidas e movimentação de mensalidades internas devidas.

- Conferir a data do último ciclo, incidentes, cadastros, acesso aos bancos
  e sinais do canal. A saída avulsa contém contagens de ocorrências abertas
  por gravidade. A contagem de minutos sem leitura tem significado próprio
  no [painel](../decisions/0070-supervisao-da-plataforma.md).
- Ao incluir um negócio, verificar a cobertura da cópia e do ensaio de
  recuperação. Uma prova anterior pode continuar apta para as empresas que
  já estavam cobertas. O painel sinaliza isso como cobertura incompleta.
- Enquanto a rotina de avisos estiver desligada, manter a indicação de teste
  pendente. Para acompanhá-la, montar a pasta de estado dessa rotina para
  leitura e informar `--alert-status ESTADO`. O coletor nunca chama SMTP.

### Conferir a fila de uma empresa

Em Conversas, escolher **Na fila** para ver primeiro as conversas com maior
tempo de espera. O tempo começa no recebimento pela plataforma. Mensagens
em análise, retidas e tentativas de entrega têm indicadores próprios.
O resumo é do negócio inteiro, mesmo ao pesquisar um nome ou telefone.
O filtro não assume nem responde uma conversa. A consulta se repete a
cada 15 segundos com a primeira página ativa perto do topo, sem caixa
de diálogo nem foco na lista. Usar **Atualizar** ao revisar outras páginas.

O aviso `queue.pressure` corresponde a pelo menos três conversas na fila
com a mais antiga esperando oito segundos ou mais. Se uma mensagem superar
um minuto, o alerta crítico `queue.delayed` substitui o aviso. O observador
procura repetir a coleta a cada 30 segundos. Uma passagem curta pela fila
pode não aparecer no painel central. A empresa vê também a situação na hora
da consulta. O painel central recebe apenas contagens e tempos agregados.

Na ocorrência, conferir o instante da coleta, a execução do atendimento,
os limites e os recibos. Tratar entregas incertas pelo procedimento próprio.
O aviso não autoriza reenvio, aumento do teto ou remoção da fila. Conferir
o encerramento em uma leitura nova. O indicador mensal `service.slow`
permanece independente da fila atual.

### Ativar avisos depois de autorizados

1. Preparar em ambiente separado, sem bancos, pasta da plataforma ou chave de
   provedor, um arquivo privado de configuração com `installation`, `mode`
   igual a `aggregate`, `recipient`, `smtp` e, se necessário, `daily_limit`
   entre 4 e 24. Conferir o endereço individual e o teto de envio. Usar a
   mesma estrutura dos campos SMTP do login com uma credencial exclusiva.
2. Montar os sinais apenas para leitura. Usar outro volume local persistente
   por instalação e destinatário para os avisos. O comando
   `alerts --config CONFIG --feed SINAIS --state ESTADO` pode enviar mensagens.
   Com `--test` solicita um único aviso de teste e encerra. Com `--once`
   executa um ciclo completo e também pode enviar. Não há teste externo
   automático ao instalar o pacote.
3. Confirmar `transport` igual a `accepted` e conferir a chegada com o
   responsável. Em `deferred` ou `limited`, observar o intervalo e a cota.
   Em `unconfirmed`, não repetir imediatamente. Conferir a conta, o
   servidor, os registros externos e os destinatários. O operador pode
   acompanhar a saúde local com `observe --alert-status ESTADO`. A data de
   teste apresentada corresponde à aceitação pelo servidor de e-mail.
4. Após autorização, executar o processo contínuo sem essas duas opções.
   Para simular ausência de sinais, usar uma instalação descartável e um
   capturador local. Parar o emissor antes da manutenção programada e
   retomá-lo após a primeira coleta. Acompanhar a indisponibilidade de toda
   a máquina por uma verificação independente. Ver os
   [limites e critérios de repetição](../decisions/0070-supervisao-da-plataforma.md).

### Conversa de alguém que já tem ficha na Agenda

Em **Conversas**, o aviso **Identidade a conferir** mantém o atendimento
com a equipe. Confirme com a pessoa a titularidade do número e o cadastro.
Use **Ver ficha** e **Vincular ficha** somente se for a mesma pessoa. A
lista compara o telefone completo, inclusive o código do país. Um telefone
brasileiro com DDD também é aceito sem o +55. Nome parecido não prova
identidade. Se houver duas fichas com o mesmo número, uma conversa já
atribuída ou dúvida sobre a pessoa, confira os cadastros com a gerência e
mantenha o atendimento manual. Não altere um telefone legítimo para liberar
a automação. Em particular, não reúna familiares em uma ficha.

A conferência no servidor vale para a criação e o vínculo de fichas pelas
duas telas. Uma divergência preserva o estado anterior. O vínculo correto
mantém a reserva existente e não devolve a conversa à assistente por si só.
Releia a conversa, confira eventuais pendências e só então use **Retomar
automação**. Aguarde nova mensagem. Não há reenvio automático do histórico
ou revogação da opção de parar o contato.

Se chegar nova mensagem com a conferência aberta, atualize a ficha e
confira a conversa outra vez. A equipe deve confirmar a titularidade
antes de transformar uma ficha provisória em cadastro da Agenda. A
recusa de contato impede o vínculo. O telefone de uma ficha vinculada
aceita ajustes de formato. Uma mudança de titular exige tratar a
identidade separadamente. Não use outra ficha para contornar uma recusa.

Se houver oportunidades abertas para o mesmo serviço nas duas fichas,
confira os dois retornos prometidos e os prazos. Só encerre o que
efetivamente tiver sido resolvido. Reabra a conferência e confirme o
vínculo. A ficha definitiva conserva a oportunidade restante, as
decisões anteriores e o histórico de pendências.

### Recusas após troca de número

Um pedido de interrupção vale para o mesmo contato em todas as linhas da
empresa, inclusive uma linha já retirada. Uma recusa não altera os contatos
de outra empresa. A revisão 016 concilia o estado das conversas antigas que
tinham o envio bloqueado mas ainda apareciam com a equipe. Mensagens já
submetidas e entregas incertas exigem a mesma conciliação de antes. A
troca de número não libera novo contato nem autoriza transferir o histórico
para outra conta empresarial.

Uma ordem completa em linha própria, como “PARE” seguida de outra linha
com um agradecimento, interrompe o contato. Isso também vale quando a
empresa está suspensa, a mensagem chegou atrasada ou o evento já foi
registrado. Cancelar uma visita não equivale a interromper mensagens.

Se a pessoa enviar “Não quero mais” e “receber mensagens” separadamente,
a V7 confere também os trechos consecutivos conservados na mesma conversa.
As partes precisam pertencer à mesma linha e época, em ordem e com até
dois segundos entre partes tanto no horário do evento como na entrada
local. Uma mensagem da equipe ou uma saída no meio interrompe a sequência.
Na importação do sistema anterior só há um relógio para essa conferência.
Uma ordem explícita completa em um envio sempre tem prioridade. Quando
a empresa está suspensa, não se guardam fragmentos para tentar reconstruir
o pedido. Nessa situação só é possível reconhecer uma ordem inteira.

Durante a migração a leitura de origem combina as recusas do diário com
as mensagens de entrada ainda disponíveis. Na atualização de uma base V7
a conferência cobre também o texto histórico dos clientes. Não usar
mensagens da equipe ou da assistente como pedidos da pessoa. A conferência
não consegue inferir pedidos que nunca chegaram ou não foram conservados.

A partir da edição 020 cada mensagem recebida registra a última separação
do histórico conhecida na chegada. Para registros da V7 anteriores a essa
edição, o sistema não consegue reconstruir todas as devoluções da equipe.
Antes da última separação conhecida, conferir também com a equipe se houve
pedidos divididos em vários envios. O canal de arquivo da importação tem
sequência própria. Uma ordem inteira continua valendo em todos os trechos.
Se a equipe souber de outra recusa, mantenha o contato bloqueado e confira
a origem antes de reativar o canal.

### Empresas que ficaram fora de uma leitura

`observer.incomplete` é uma ocorrência crítica da instalação. Na seção de
saúde, confira **Empresas verificadas**, a última atualização dos dados
por empresa e eventuais alertas de banco. Enquanto a cobertura estiver
incompleta não use o resumo anterior para concluir que não há atrasos.
A primeira leitura integral resolve a ocorrência de cobertura. Atrasos
e falhas individuais seguem a conferência própria.

### Conversa importada sem ficha

Quando o histórico anterior não traz cadastro, a gerência pode abrir
**Conversas**, conferir o número e usar **Criar ficha provisória**. A ação
grava só o número da conversa e mantém a pausa. Confira depois o nome e a
titularidade, inclusive se já houver visita marcada. Uma nova mensagem
durante a conferência exige atualizar a tela. A criação fica indisponível
em caso de recusa, se houver cadastro existente ou com entregas em análise.
Nenhuma fala anterior é usada para deduzir nome, serviço ou permissão.

### Descrição, valor e condições do catálogo

Em **Catálogo**, confira situação e disponibilidade separadamente. Os
serviços ativos e disponíveis usam o preço oficial e a duração do cadastro.
Na ficha do serviço, abra **O que está incluído e em quais condições**.
Preencha somente informações que a cliente pode conhecer. Se houver
variações, registre na própria variação quando o valor se aplica.
Não inclua anotações privadas nesses campos.

**Consultar equipe** exige encaminhamento. **Indisponível** orienta a
assistente a informar a indisponibilidade. Somente os nomes desses serviços
vão para o contexto de atendimento. Em ambas as situações eles ficam
fora das ferramentas de preço e de agendamento. Serviços inativos ou
arquivados não entram na lista. Uma visita já marcada preserva os dados
da época do agendamento. Confira casos ambíguos com a equipe.

### Retorno cancelado por restrição de número

Uma ficha sem vínculo pode exibir **Número com restrição**. Respeite o
pedido de interrupção em todas as fichas daquele telefone na empresa.
A restrição não comprova identidade. Um retorno cancelado fica no histórico
da pendência. No funil, cancele a edição para manter o registro ou escolha
**Encerrada** e salve para encerrar a oportunidade. Para atividades internas,
use uma pendência manual sem contatar o número.

### Cadastro extenso e simulação

Após atualizar para esta edição, refaça a simulação da configuração antes
de pedir a ativação do canal. Se faltar espaço para a conversa, abra
**Catálogo** e **Conhecimento**. Elimine repetições, confira descrições e
exemplos excessivamente longos e simule de novo. Preserve todos os termos
necessários para informar preço, duração e condições. Se os dados essenciais
não couberem, mantenha o atendimento humano.

Em uma conversa, `job.context` indica que chegaram muitas mensagens juntas.
`model.context` indica que a entrada dessa etapa não coube. Confira o
histórico e continue com a equipe. Não há repetição automática de uma
reserva ou mensagem. Consulte a [decisão sobre o limite](../decisions/0073-contexto-do-atendimento.md).

### Corrigir um telefone

Trocar o número de uma ficha sem conversa vinculada cancela os retornos
do número antigo em uma única operação. A fila mantém o histórico mesmo
que ainda não tenha sido aberta. O orçamento, o interesse e as tarefas
internas permanecem. Ajustar parênteses e espaços preserva o retorno.
Antes de criar outro, confirme o destino com a cliente, atualize a ficha
e registre nova ação. A permissão anterior não acompanha a troca.

Ao conferir uma identidade em ficha provisória já nomeada, a primeira
confirmação mantém a ficha provisória. Se a titular já estiver cadastrada,
use **Vincular ficha** e confira a conversa atual e os dois cadastros.
Para uma nova cliente, confirme o cadastro na Agenda separadamente.
