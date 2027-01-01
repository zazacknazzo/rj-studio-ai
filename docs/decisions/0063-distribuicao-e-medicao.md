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

- As entradas contam no mês de recebimento e as respostas no mês do aceite,
  no fuso da empresa. A competência do custo segue Brasília.
  Entrega e leitura são subconjuntos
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

## Decomposição do tempo de resposta

Desde a edição 017 de empresa, medir cada intervalo de autorização e cada
chamada externa no processo de atendimento com relógio monotônico. Gravar
durações em microssegundos nas mesmas transações que já registram o recibo
e sua conciliação. A medição não altera a assinatura, os valores reservados,
a prova da entrega ou a decisão de repetir uma operação. Colunas nulas
preservam o significado do histórico e das interrupções.

A edição 018 separa o instante de aceite do fechamento do trabalho. Capturar
a hora logo que o adaptador valida o recibo positivo, antes da gravação e
da conciliação. A preparação pode ocorrer no fim do mês anterior. Uma leitura
posterior não muda a data do aceite. Para contar respostas anteriores à
018 ou conciliadas, usar a conclusão registrada. Para importações sem trabalho
local, usar a hora disponível no histórico. Essas aproximações não entram na
amostra de latência.

O mês da latência é o do aceite automático registrado. Usar toda a rajada,
inclusive se a primeira entrada ocorreu no mês anterior. A contagem das
mensagens recebidas continua no respectivo mês de entrada. Comparar com
o limite de oito segundos antes do arredondamento. Não incluir conciliações
posteriores nem respostas humanas no tempo automático.

- Fila desde a primeira entrada local do grupo até o início do trabalho,
  incluindo a espera intencional para unir mensagens.
- Autorizações antes das chamadas de modelo e do envio, mais os acertos de
  modelo. O acerto do envio ocorre depois do aceite e fica de fora.
- IA em todas as chamadas do turno. Inclui o tempo do adaptador do modelo.
- Transporte apenas na chamada HTTP ao provedor do WhatsApp.
- Plataforma como tempo residual. Inclui persistência, verificações locais,
  formação do contexto e esperas por recursos. Não é uma medida de CPU.

Exibir médias das cinco parcelas para a mesma população de respostas com
medições completas, junto do seu tamanho e da amostra total. Excluir da
decomposição intervalos impossíveis, inclusive por correção do relógio.
Uma rajada reagrupada após o início de uma tentativa anterior conta no tempo
total. Excluí-la das médias por etapa, pois atribuir todo o intervalo anterior
à fila incluiria uma chamada ao modelo que não pertence ao último trabalho.
Não somar percentis de etapas. Um tempo medido de menos de 10 ms aparece
como `< 0,01 s`. Os números do laboratório incluem provedores fictícios.
Um aceite não prova que a pessoa recebeu ou leu a mensagem.

Uma única distribuição por chamada de IA ocultaria a fila e o custo de
fazer mais de uma chamada no mesmo turno. Não enviar eventos individuais
ao controle. Para reverter, manter o aplicativo anterior junto de seu
banco anterior enquanto não houver escritas posteriores. Depois disso,
seguir a conciliação de atualização da instalação.

## Tempo por tipo de resposta

A edição 019 registra uma de três categorias no trabalho automático
preparado. Usar a ação validada pelo aplicativo. A operação de decidir
sobre uma proposta também pode ser uma negativa, e uma pergunta sobre
preço pode exigir três chamadas ao modelo. Por isso nem o efeito final
nem o número de chamadas indicam qual era o tipo de resposta.

| Categoria apresentada | Critério |
| --- | --- |
| Conversa e informações | Resposta direta, pedido de esclarecimento, orientação publicada ou preço |
| Agenda e pedidos | Disponibilidade, alternativas e preparação de uma proposta |
| Decisão sobre a proposta | Aceitar ou recusar a oferta anterior |
| Histórico sem categoria | Resposta com relógio válido anterior à classificação |

Calcular sobre a mesma população do total, sem inferir a intenção a
partir do histórico. Não gravar assunto, texto ou dado da cliente na
categoria. A administração só recebe contagens e tempos agregados.
Comparar as classes separadamente e conservar a população inteira.
Não estimar o P95 do total pelos P95 dos grupos. A primeira categoria
serve de referência para respostas usuais. Sua classificação operacional
não é uma avaliação humana da conversa.

Manter o aviso de lentidão de todas as respostas, com amostra mínima
de vinte. O P95 discreto fica abaixo de oito segundos se ao menos 95%
das observações ficaram abaixo desse limite. Comparar inteiros antes do
arredondamento. Em vinte amostras, uma fora da meta ainda permite
cumpri-la, duas não. O tempo exibido pode arredondar para oito segundos
mesmo com 7.999.999 microssegundos.
