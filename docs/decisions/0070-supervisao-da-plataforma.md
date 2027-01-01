# 0070 · Supervisão e avisos de operação

## Escolha

Separar a coleta das telas e do executor. O serviço de supervisão usa
o acesso comum à plataforma para testar o aplicativo e a entrada assinada,
ler as estatísticas de cada empresa e registrar incidentes. O envio de
avisos recebe apenas contagens por categoria. Assim pode identificar uma
coleta vencida mesmo com o banco parado. Uma rotina dentro do servidor web
teria o mesmo destino da aplicação em uma falha. Um serviço externo completo
exigiria outra instalação, conectividade e aprovação dos custos.

### Medição

- Reservar o diretório da instalação e o dos sinais com trava exclusiva.
  Cada consulta local precisa de prova nova vinculada à chave da instalação,
  à função e a um desafio aleatório. A identificação e a chave não passam
  pela sonda. Um socket de outra instalação ou da outra função conta como
  falha. A prova identifica o serviço configurado por um operador de
  confiança. Processos com a chave do servidor compartilham essa confiança.
- Consultar os dois sockets com o mesmo caminho local de prontidão. Medir
  no máximo uma observação por minuto para cada serviço. Se a leitura falha
  e se recupera no mesmo minuto, conservar a falha. Um minuto sem leitura
  não entra no número de minutos verificados. Preservar o mês de Brasília
  atual e o imediatamente anterior. A primeira implantação pode começar
  no meio do mês.
- As barras de 24 horas agrupam blocos consecutivos de 60 minutos até
  o minuto da leitura, inclusive. Exibir separadamente falha, cobertura
  completa, cobertura parcial e ausência de amostra. A sonda mede o caminho
  local até o banco de controle. A falha de uma base de empresa também abre
  incidente próprio. Verificar o domínio, o provedor e a experiência externa
  de forma independente antes de comunicar disponibilidade.
- Medir pressão de conexões com reserva para administração, incluindo
  clientes de outros papéis cujo tipo pode estar oculto. Ver os
  [limites de conexão](https://www.postgresql.org/docs/17/runtime-config-connection.html)
  e os [campos de atividade visíveis](https://www.postgresql.org/docs/17/monitoring-stats.html).
  O espaço livre é o do volume da aplicação. Verificar também os volumes
  de PostgreSQL e da transferência se estiverem em discos diferentes.
- O comando executa manutenção de credenciais expiradas e virada de plano
  ou mensalidade no livro interno. É uma rotina de escrita, sem débito
  externo. Observar validade de tarifas, consumo, entrega, respostas lentas,
  recuperação de efeitos e credenciais, atrasos e provas de custódia.
  Uma cópia válida anterior ao cadastro não cobre a empresa nova.

### Privacidade e indisponibilidade

O processo publica um arquivo local por substituição atômica, em pasta
privada. Usar identificador de instalação apenas para validar o vínculo
entre processos. Os totais são agrupados por gravidade e família de serviço.
Códigos desconhecidos viram uma contagem geral. Nenhuma autorização, conversa,
nome ou endereço do cliente, rastro de exceção, trecho de resposta ou prova
privada segue para o processo de aviso. Conceder apenas leitura desta pasta
ao emissor. A credencial de envio fica separada da aplicação.

A indisponibilidade da máquina inteira, da rede ou do servidor SMTP pode
impedir o aviso. Acompanhar o serviço externamente e ensaiar o recebimento
com o responsável antes de promover. Não abrir tráfego por causa de um
resultado de saúde ou de uma confirmação de transporte.

### Custo e reversão

A estrutura 011 armazena dois booleanos por minuto e o identificador do
minuto. As consultas de agregação usam o banco de cada empresa em sequência.
Medir uma volta com a população esperada. Uma execução demorada pode deixar
lacunas que aparecem no painel. Para pausar a rotina, aguardar a saída limpa
do processo. Durante a pausa as estatísticas perdem validade e a manutenção
de contas deixa de ocorrer. Para trocar a estrutura consultar a
[decisão 0068](0068-manutencao-da-plataforma.md).

## Ritmo de avisos

O emissor opcional usa SMTP com validação do certificado e transporte cifrado
desde a conexão ou antes da autenticação. A [biblioteca de envio](https://docs.python.org/3.12/library/smtplib.html)
informa a aceitação pelo servidor. A chegada à caixa do responsável precisa
de confirmação independente. Uma falha depois de transmitir pode ter efeito
incerto. Não há promessa de entrega exatamente uma vez.

1. Diante de uma leitura válida, normalizar os incidentes em grupos fechados.
   A saída tem um destinatário fixo. O e-mail nunca recebe o identificador
   da instalação, o código original de erro ou conteúdo de empresa. Excluir
   avisos do próprio transporte para evitar notificações circulares.
2. Tratar sinal estranho, adulterado, futuro, atrasado ou vencido como
   falha de supervisão. O primeiro início sem arquivo espera até 150 segundos.
   Uma leitura recusada por horário futuro não vira válida pelo decurso do
   prazo. A recuperação exige duas coletas limpas com horários distintos,
   separadas por pelo menos 25 segundos.
3. Registrar a tentativa em arquivo privado antes de chamar o transporte.
   Guardar o resultado local e a última aceitação. Uma interrupção entre
   envio e registro mantém a tentativa sob dúvida. Aguardar 15 minutos
   para repetir um aviso incerto do mesmo grupo. Uma nova categoria crítica
   ou agravamento continua elegível no próximo intervalo. Não reenviar
   automaticamente o teste do responsável.
4. Por padrão, até 12 tentativas em 24 horas corridas. Duas posições finais
   ficam reservadas a casos críticos. Intervalo mínimo de um minuto. Uma
   gravidade maior ou um novo grupo crítico podem usar a próxima posição.
   Demais mudanças aguardam cinco minutos. Quando o quadro não muda, repetir
   após seis horas nos críticos e um dia nos avisos de menor gravidade.
   O objetivo é conter repetição e custos de transporte. Medir os limites
   do serviço contratado antes de ativar.

O estado local protege a janela entre reinícios. Nunca apagar o histórico
para forçar reenvio ou migrar um livro para um destinatário diferente.
Uma reversão de relógio, troca de destinatário ou arquivo inválido exige
conferência. Os testes usam um receptor em laço local e credenciais efêmeras.

## Ordem das leituras e fila em movimento

O supervisor regular continua com execução única e ciclo de 30 segundos.
Uma espera de oito segundos pode disparar aviso se a coleta observar a
pressão. Uma fila que surge e termina entre duas leituras pode passar sem
aviso. Os percentis mensais e a fila no painel têm objetivos diferentes.

Uma coleta independente não deve encerrar a ocorrência de uma amostra
mais recente da mesma empresa. Reservar a observação no controle, por
empresa, antes de abrir a transação de leitura. Manter a reserva até a
gravação conjunta da estatística e dos incidentes. Uma leitura concorrente
aguarda dentro do limite de bloqueio já configurado. Se esse tempo expirar,
a coleta fica incompleta. O custo adicional é manter uma conexão de
controle enquanto a conexão da empresa coleta os totais. A trava não é a
da Agenda, dos envios ou da manutenção.

Usar o início da transação da empresa como limite conservador da amostra.
Comparar a última ocorrência de falha de banco ou efeito desconhecido com
esse limite antes de encerrar o alerta. Acontecendo uma falha durante
a consulta, aguardar uma nova verificação. Usar a hora efetiva ao registrar
a ocorrência, inclusive se a operação começou antes do observador.

Na lista de conversas, cada página traz no máximo 40 linhas junto com a
contagem do mesmo instante. Ler novamente ao mudar de página e atualizar
a página atual sem acumular linhas de coletas anteriores. Se uma pausa ou
o fim dos atendimentos eliminar aquela parte da fila, voltar ao início.
A leitura não toma posse da conversa.
