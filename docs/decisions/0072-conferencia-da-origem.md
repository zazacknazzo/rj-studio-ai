# 0072 · Comprovar o congelamento da instalação original

## Problema

A cópia verificada de um banco permite ensaiar o novo serviço. Depois que
a cópia é feita, uma reserva no sistema antigo não pode aparecer sozinha
no novo. Os arquivos de pausa que vieram na cópia também não mostram se
alguém voltou a usar a instalação original.

## Decisão

A chave de transição pertence à estação independente. Uma prévia pode
ser aberta sem medição na origem. Nesse caso só será possível revertê-la.
Para promover uma única instalação conectada, exigir na prévia e na decisão
final um comprovante individual de conferência da origem pelo responsável.

1. Cumprir a retirada contínua do sistema antigo. Suspender os provedores,
   impedir acesso aos processos de escrita e novas partidas, conciliar
   efeitos, congelar os arquivos e verificar a cópia física final segundo
   [0067](0067-migracao-da-agenda.md). Desligar também o PostgreSQL antigo.
   Guardar a autoridade do corte em estação distinta. Nenhuma dessas ações
   é efetuada pela coleta de evidência.
2. Em cada pedido, ler o estado original com a
   [ferramenta independente](../../src/rj_studio_ai/tribel/source_files.py)
   do pacote verificado, sob a trava do gerenciador antigo. Conferir as
   montagens, identificadores e horários de parada dos contêineres,
   encerramento do PostgreSQL, marcador de congelamento, edição antiga e
   arquivos de acesso, perfil e canal. Do lado do leitor V7, comparar o
   conteúdo integral desses três diretórios com a origem. O nome da pasta
   pai e os donos do transporte podem mudar. As informações da instalação
   original incluem também metadados de arquivos, configuração e o conteúdo
   de todo o diretório do PostgreSQL desligado. A observação requer leitura
   local de disco. Não abre sessão SQL ou inicia processo de atendimento.
3. Produzir somente o resumo privado vinculado ao pedido e à instalação.
   A estação verifica a edição antiga conferida pelo responsável, a operação,
   o relatório, o resumo de arquivos, o horário, o identificador único do
   pedido e a prova da cópia. Na decisão final requer também a confirmação
   explícita da retirada do escritor antigo e a mesma impressão de origem.
   O pedido vence em dez minutos. A instalação confere a assinatura e a
   correspondência antes de gravar em transação.
4. Na revisão de controle 012, preservar na tabela de transições a impressão
   de origem que a estação verificou. A coluna aceita valor ausente para
   histórico e prévias isoladas. Uma prévia sem essa informação bloqueia
   a liberação, mesmo quando existem provas de backup e recuperação.
   A decisão final não liga o WhatsApp.

## Garantias e limites

O [encerramento do PostgreSQL](https://www.postgresql.org/docs/17/backup-file.html)
é indispensável para comparar seu diretório em disco. O estado dos processos
é lido por [inspeção local](https://docs.docker.com/reference/cli/docker/container/inspect/).
Uma nova partida, troca do marcador, modificação de arquivos ou substituição
do equipamento pode invalidar a comparação, mesmo quando legítima. Recomeçar
com uma cópia íntegra em outro destino após conciliação e decisão humana.

O comprovante não é um monitor contínuo do host. A confiança depende da
estação, da procedência da evidência, do operador, do host original e do
bloqueio de escrita antes da captura e depois de cada leitura. A pessoa que
aprova deve verificar que a cópia é atual, que não há outra instalação
recebendo alterações e que o provedor permanece conciliado. Se houver
dúvida sobre qualquer intervalo, impedir a promoção. Não usar o procedimento
quando a origem já tiver desaparecido. Nesse caso a tarefa é recuperação
de desastre, com suas próprias restrições.

## Alternativas e retorno

Apontar a V7 ao banco de produção durante a revisão reabriria o caminho
entre as instalações. Confiar só no relatório de uma cópia anterior perderia
toda mudança posterior. A conferência escolhida aumenta o tempo da janela
e requer duas leituras do disco antigo. O pedido de reversão continua
disponível sem liberar gravações. Preservar as provas, a quarentena e a
interrupção no provedor até a equipe decidir o retorno.
