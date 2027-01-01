# 0063 · Distribuição do atendimento e medição por empresa

## Decisão

Um processo de atendimento por instalação distribui turnos de empresas
diferentes entre executores limitados. Uma empresa só ocupa um executor
por vez, independentemente de quantas pessoas estejam na fila. Entre
turnos prontos, priorizamos a empresa que está há mais tempo sem inspeção.
A fila e os efeitos ficam no banco da empresa. A dica de trabalho no
diretório pode ser perdida. A varredura periódica volta a consultar o banco
da empresa em até 30 segundos de ociosidade do canal ativo, além do tempo
de fila se todos os executores estiverem ocupados. Um novo evento recebido
durante uma resposta gera nova oportunidade de trabalho.

A supervisão do processo atualiza o sinal de vida a cada 10 segundos e
reserva execução separada para revogações. Conferir estado remoto antes
da ativação e de cada efeito. Canais ociosos também conferem a autoridade,
com intervalo nominal de quatro minutos. Uma solicitação sem decisão é
reavaliada por até 24 horas. Nenhuma transação fica aberta durante a IA.
O envio propriamente dito conserva a seção crítica de conferência até o
retorno da transmissão com limite curto. Atraso ou falha após a submissão
exigem prova, sem repetição automática.

## Medição

- A competência das mensagens usa a hora de entrada local no mês da empresa.
  A competência do custo segue Brasília. Entrega e leitura são subconjuntos
  das aceitações, que também podem evoluir para falha. Um veto local anterior
  ao envio não é uma rejeição do provedor.
- O tempo do atendimento automático usa a primeira entrada do lote até a
  aceitação pelo provedor. Mediana, percentil 95 e contagem abaixo de oito
  segundos informam o tamanho da amostra. Não medem o instante de exibição
  no telefone. Incluem operações complexas e excluem respostas humanas e
  solicitações sem aceitação. Mostrar também fila, revisão e falhas.
- Visitas contam pelo dia marcado no mês atual, excluídas ausências e
  cancelamentos. Contatos e casos em aberto são estoques. Conversões do funil
  exigem oportunidade com vínculo explícito à visita. Não atribuir toda a
  receita à assistente.
- A administração recebe somente volumes agregados e estados. O alerta por
  fila atrasada verifica espera acima de um minuto. O alerta de latência só
  usa amostras a partir de 20 respostas automáticas aceitas. Uma fila vazia
  sem sinal de vida recente continua sendo falha.

## Alternativas e retorno

Um processo por empresa consumiria memória e conexões mesmo sem tráfego.
Um consumidor por pessoa permitiria mais paralelismo numa empresa, mas
ampliaria a complexidade da prova de exclusão por canal e da conciliação.
Medir saturação antes de aumentar executores, inclusive o limite global de
conexões nos demais processos. Se houver falha, pausar canais, aguardar ou
conciliar trabalhos incertos e retornar com as instruções de recuperação.
Não remover a tabela de tentativas nem reabrir épocas de autorização.
