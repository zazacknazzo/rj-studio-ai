# 0066 · Capacidade de atendimento na V7

Decisão de engenharia para homologação. O alvo inicial é atender cem empresas.
A quantidade de empresas que cabem em disco e a quantidade de conversas
simultâneas são medidas diferentes.

## Limites e desempenho

A cada etapa que pode causar um efeito é preciso conferir novamente o acesso,
a edição, o canal, a fila e o orçamento. A primeira sonda em cem empresas
efetuou milhares de aberturas físicas para levar cem perguntas até um aceite
simulado. Conservar essas validações e reutilizar apenas sessões de banco
ociosas e limpas. Nenhuma transação, concessão de uso da conexão ou trava
transacional aguarda uma inferência.

- Um reservatório por classe de conexão em cada processo. Uma conexão serve
  sempre ao mesmo banco, empresa, papel e configuração. Leitura e escrita
  mantêm sua transação, isolamento e verificações originais. Conferir também
  login e permissão de conexão, inclusive após revogação. Descartar a sessão
  em erro. Nunca repetir automaticamente uma operação de negócio.
- Na devolução após commit, [DISCARD ALL do PostgreSQL 17](https://www.postgresql.org/docs/17/sql-discard.html)
  ocorre fora da transação. O cliente mantém a
  [preparação automática do Psycopg](https://www.psycopg.org/psycopg3/docs/advanced/prepare.html)
  desligada. Na retirada, aposentar sessões há mais de 30 segundos sem uso.
  Testar o socket sem transação e antes de entregar a sessão. Se o servidor
  já o tiver encerrado, abrir uma nova conexão para a operação ainda não
  iniciada. Expirar por tempo total de cinco minutos, mesmo com tráfego,
  e conferir a validade do login. O servidor encerra sessões ociosas após
  90 segundos. Encerrar as restantes ao parar o serviço.
- O limite de 8 por classe no aplicativo, 6 nos webhooks e 12 na fila soma
  52 sessões físicas possíveis entre os três processos. Reservar espaço
  para observação, custódia, provisionamento, manutenção e administração.
  Um segundo processo com os mesmos limites dobraria o consumo potencial.
  Evitar réplicas sem recalcular as cotas. O despachante tem dono único.
  Reservar dois lugares além das tarefas, um para o sinal de vida e outro
  para registrar revogações.
- Manter a janela de dois segundos para agrupar mensagens. A entrada agenda
  a leitura para o primeiro instante útil, preservando uma sinalização mais
  antiga. Medir a janela na gravação da entrada, depois de conquistar o
  bloqueio. Uma interrupção de contato acorda a fila imediatamente. A conclusão
  de uma tarefa acorda o distribuidor para a próxima empresa. Se houver perda
  do aviso, permanece a varredura de segurança do ADR 0063.

## Como interpretar as provas

Usar o [ensaio de capacidade](../../checks/livia/capacity_v7.py) somente em
PostgreSQL 17 efêmero, com pgvector, Worker local, Node e Restic. Ele rejeita
o uso fora da configuração descartável. São identidades e endereços fictícios,
desafios por caixa de teste, uma publicação e uma linha por empresa,
solicitação, aprovação assinada no Worker local, agenda e conversa.
Cada empresa usa os mesmos identificadores de operação e mensagem e o mesmo
telefone de entrada. A resposta e o preço devem pertencer à empresa correta.
O ensaio repete o evento e a reserva, confere todo o histórico resultante,
o limite do cadastro 101, a cobrança simulada, o observador e duas cópias locais.

As latências de ponta a ponta vão da entrada do webhook até a conclusão da
tarefa, incluindo espera por capacidade. O tempo de fila no banco vai da
primeira entrada até o início do trabalho. O processamento vai daí ao registro
do aceite. Não somar percentis. Um aceite simulado não é uma entrega. Separar
amostras com e sem atraso injetado e registrar outros testes em andamento.
Antes da liberação, ensaiar em máquina equivalente à de operação, com o porte
real de catálogo, agenda e histórico e as cotas efetivamente contratadas.

## Resultado de referência em 01/01/2027

Mac de desenvolvimento, 6 processadores lógicos, PostgreSQL 17.12 com
pgvector 0.8.2, 100 conexões permitidas, Restic 0.20 e autoridade assinada
em workerd local. HTTP de acesso e webhook em processo. Nenhuma chamada
paga. Uma entrada nova por empresa. Dois pedidos de reserva equivalentes,
dois webhooks equivalentes, consulta da Agenda e da conversa. Oito clientes
concorrentes e seis vagas de execução. Sem tempo artificial nos provedores.

| Configuração | Reservas e aceites únicos | P95 da reserva | P95 do atendimento | Até esvaziar a fila |
|---|---|---|---|---|
| Antes de reaproveitar sessões | 100 e 100 | 162 ms | 13,84 s | 19,80 s |
| Reuso com cota compartilhada | 100 e 100 | 130 ms | 7,14 s | 10,92 s |
| Cotas por serviço com outra suíte concorrente | 100 e 100 | 149 ms | 9,45 s | 13,86 s |
| Cotas por serviço, repetição sem a outra suíte | 100 e 100 | 108 ms | 6,68 s | 9,51 s |

Na última linha as entradas ocorreram em 2,95 s. P95 de 45 ms para ler a
Agenda, 103 ms para receber o webhook e 94 ms para consultar lista e conversa.
P95 de 6,32 s até obter a vez e 1,26 s para processar. Houve 1.100 comandos
assinados, duas leituras de modelo por turno e nenhum segundo envio.
O observador conferiu cem bases em 2,26 s. O painel respondeu em 37 ms
(amostra única). O cadastro e preparo tiveram P95 de 526 ms, em série.

As cem bases operacionais, cada uma com um cadastro mínimo, somavam cerca de
1,20 GB. Isso não inclui o banco de controle, índices do cluster, WAL, arquivos
do sistema, imagens de serviço ou crescimento. Capturas lógicas locais de
4,57 MB terminaram em 8,29 e 6,56 s, com respectivamente 1,84 MB e 422 kB
adicionais reportados pelo Restic. Não extrapolar esses números para um
orçamento em nuvem. A repetição inclui nova prova de custódia e metadados
alterados. Dimensionar retenção e testar políticas de limpeza antes de operar
uma rotina externa frequente. Não há descarte de versões nesta decisão.

Com oito vagas e uma nova empresa a cada 500 ms, injetamos deliberadamente
1,5 s em cada uma das duas leituras de modelo. Foram cem reservas e cem aceites
em 54,97 s. P95 de 5,55 s no atendimento, 2,36 s até o trabalho e 3,19 s no
processamento. O recebimento teve P95 de 26 ms e a reserva de 62 ms. As 101
varreduras sem trabalho incluem a recuperação periódica aos 30 s. Os atrasos
injetados não foram calibrados no provedor. Um canal lento por empresa, mais
turnos na mesma conversa ou saturação da API mudam o resultado. Uma máquina
de produção com 8 GB ainda precisa de medição de CPU, memória e I/O antes
de aceitar a mesma densidade.

Depois da revisão independente, a sonda mede também a espera anterior ao
webhook, o aceite registrado no banco e o pico real de entradas. Confere os
recibos de cada uma das cem autorizações, a conciliação do consumo, filas,
tentativas, situações do canal e incidentes. Na nova rajada sem espera
artificial, com `TRIBEL_LAB_SLO_MS=8000`, 32,2 entradas por segundo e pico de
40 em um segundo, ficaram até 100 pedidos em aberto. Houve 500 comandos de
preparação, 600 durante a carga e 100 conferências após a execução. A meta
local passou com P95 de 6,425 s da gravação da entrada ao aceite simulado.
A conclusão da tarefa medida a partir do envio do webhook teve P95 de
6,524 s. Já da hora planejada da jornada até a conclusão foram 9,529 s,
incluindo a espera pelas oito vagas de cliente e as operações de Agenda que
antecedem a conversa. Os únicos incidentes críticos foram a falta das duas
provas de custódia externa, esperada no laboratório. Sem inferência real.

Na repetição com o cronômetro do banco e 1,5 s de atraso por chamada,
as 100 jornadas terminaram em 54,91 s. Pico de três entradas em um segundo,
13 pedidos em aberto e P95 do aceite de 5,511 s. P95 de 2,345 s de fila,
3,169 s de processamento e 5,603 s do horário programado até o fim da tarefa.
Cem reservas e cem aceites, sem pendências financeiras ou de envio. Houve
duas cópias lógicas locais em 9,25 e 8,44 s. Os alertas externos continuaram
abertos. Mesma limitação quanto a modelos reais, rede e recursos da VPS.

## Operação simultânea e excesso de demanda

Repetição de 01/01 em três instalações descartáveis de cem empresas.
Oito atendimentos simultâneos e oito clientes de teste. Somar à carga
o monitor com servidores web e de webhook em processos separados, a
preparação em espera e uma captura com Restic local. Ativar no ensaio com
`TRIBEL_LAB_BACKGROUND=1 TRIBEL_LAB_WORKERS=8 LIVIA_RESTORE_TEST=1`.
Ajustar `TRIBEL_LAB_INTERVAL_MS` e `TRIBEL_LAB_MODEL_MS` como na tabela.
O P95 do aceite parte do registro do webhook. O da jornada parte do horário
planejado e inclui a disputa por cliente, a reserva e o fim da tarefa.

| Intervalo / chamada (ms) | Entradas/s | Pico em 1 s | P95 fila | P95 aceite | P95 jornada | Maior fila em aberto |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 500 / 1.500 | 2,02 | 3 | 2,36 s | 5,50 s | 5,58 s | 12 |
| 0 / 0 | 17,58 | 29 | 7,28 s | 7,77 s | 13,18 s | 92 |
| 100 / 1.500 | 10,07 | 12 | 29,31 s | 32,47 s | 32,72 s | 84 |

Nas três rodadas, 100 reservas e 100 aceites por rodada, nenhuma duplicação
ou pendência na conferência. As cópias simultâneas levaram 10,47 s, 18,60 s
e 11,84 s. Nas amostras a cada meio segundo havia até 48, 58 e 49 sessões
de cliente das 97 vagas ordinárias. A amostragem pode perder picos curtos.
O monitor mediu web e entrada disponíveis. O ciclo mais demorado levou 8,10 s.
Cofre externo e sua prova de recuperação permanecem ausentes no ensaio.

**A meta de oito segundos falhou na sobrecarga com espera simulada.**
Nesse cenário, apenas as duas esperas consomem três segundos por resposta.
Oito vagas podem concluir no máximo 2,67 dessas respostas por segundo, mesmo
antes de considerar o trabalho restante. Não usar a rajada sem atraso como
taxa de venda. Escalonar adesões e medir a idade da fila e o P95 em horários
de pico antes de cada lote. Se piorarem, interromper novas adesões, manter
a fila existente e medir recursos, cotas e equidade antes de ampliar o número
de vagas. Não descartar entradas nem repetir aceites para reduzir o atraso.

### Verificação das janelas de medição

No ensaio anterior os processos eram lançados juntos, mas não havia
comprovação da interseção com a cópia depois da inicialização do cofre.
Repetimos as três condições, medindo o intervalo dos webhooks, do primeiro
pedido de IA ao último aceite e do início ao fim da chamada de backup que
teve sucesso. Exigir uma leitura de sessões na interseção. Se a inicialização
atrasar demais, a prova falha. Um conflito de trava antes de qualquer envio
permite até três novas tomadas. Outro erro interrompe o ensaio.

| Intervalo / chamada (ms) | Interseção | Amostras | Pico amostrado na interseção | P95 de fila | P95 de aceite | P95 da jornada |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 500 / 1.500 | 9,84 s | 19 | 40 | 2,35 s | 5,53 s | 5,66 s |
| 0 / 0 | 3,01 s | 5 | 59 | 7,55 s | 8,09 s | 13,95 s |
| 100 / 1.500 | 7,39 s | 14 | 44 | 29,13 s | 32,32 s | 32,42 s |

Nas três execuções houve cem aceites e cem reservas em cada uma. A rajada
sem atraso ficou acima do alvo de oito segundos na repetição. Na mesma
máquina ocorreram testes funcionais durante parte da preparação da segunda
rodada e ao fim da terceira. Dados locais, sem previsão de latência de rede.

### Concentração em uma empresa

O [teste de distribuição](../../checks/livia/fairness_v7.py) coloca 24
contatos diferentes na mesma empresa, com repetição de cada evento. Depois
que a primeira inferência começa, entrar com uma conversa em cada uma de
outras 99 empresas a cada 500 ms. Com 1,5 s por inferência, as 99 terminaram
antes da última resposta da primeira. As demais tiveram P95 de 5,54 s e
máximo de 5,72 s. Na empresa com fila, mediana de 39,71 s e P95 de 74,25 s.
O monitor registrou alerta de lentidão nessa empresa. As 123 respostas
tinham destinatário, remetente, texto, tentativas e consumo esperados.

O canal comporta uma operação por vez. A medição não permite prometer
respostas em oito segundos para uma campanha que concentre contatos em
um número. Para uma expansão assim, rever primeiro a reserva individual
de efeitos na autoridade, a concorrência da agenda e os limites reais
do provedor. Aumentar o número de executores por si só não altera esse limite.

### Correção de medição por operação

Uma revisão independente identificou que a janela entre a primeira e
a última operação poderia incluir tempo sem atividade e que a ordenação
de resultados coletados pelo agendador podia diferir da ordem dos envios.
As janelas da tabela anterior descrevem a duração dos lotes. Desconsiderar
essas três interseções para fins de comprovação de simultaneidade.

O teste agora toma cada intervalo da primeira entrega do webhook,
sem incluir a repetição, e de cada processamento que terminou em aceite.
Calcula a união das interseções desses intervalos com a chamada efetiva de
captura que teve sucesso. Exige que pelo menos uma medição de conexões
tenha começado e terminado dentro dessa união. Há amostras periódicas e
também sob estímulo de entrada. Um intervalo ocioso ou duas operações
sobrepostas do mesmo tipo não aumentam o tempo contabilizado. A ordem
entre empresas passa a ser a que o transporte fictício registrou.

Na primeira repetição com 100 empresas, uma entrada por empresa a cada
500 ms e atraso de 1.500 ms em cada chamada, houve 31 leituras em
1,27 s de interseção, pico de 42 sessões nessa interseção, 100 aceites,
P95 de fila de 2,37 s e P95 de aceite de 5,54 s. P95 medido desde a
chegada programada de 5,66 s. A preparação dividiu a máquina com parte
dos testes da migração. Nenhuma medição envolve a VPS do cliente.

Repetimos também as duas condições de estresse com oito vagas. As três
rodadas utilizaram oito clientes enviando requisições e cem empresas.
Para cada empresa conferimos a repetição da reserva, o reenvio do evento,
os dois pedidos de IA e o envio único ao destinatário esperado.

| Entrada e atraso em cada pedido de IA | Interseção efetiva | Consultas completas | Pico amostrado na interseção | P95 da fila | P95 do aceite | P95 desde o instante planejado |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A cada 500 ms, atraso de 1.500 ms | 1,27 s | 31 | 42 | 2,37 s | 5,54 s | 5,66 s |
| Juntas, sem atraso injetado | 2,02 s | 35 | 59 | 7,26 s | 7,76 s | 12,95 s |
| A cada 100 ms, atraso de 1.500 ms | 2,95 s | 78 | 45 | 29,97 s | 33,25 s | 33,32 s |

A segunda rodada admitiu 18,77 entradas por segundo e a terceira 10.
Uma rodada isolada abaixo de oito segundos na rajada sem atraso não
elimina a variação já medida. O ensaio mais representativo da sobrecarga
inclui o tempo de inferência. Os processos e o agendamento são locais.

### Acompanhar a fila por empresa

Na repetição com o registro de ordem do provedor fictício, a última das
outras 99 empresas foi atendida quando a primeira tinha 16 respostas
de 24. As 99 tiveram P95 de 5,55 s, máximo de 6,01 s. A primeira teve
mediana de 40,75 s e P95 de 75,53 s. Medimos o estado após quatro aceites
e encontramos 20 conversas aguardando. A mensagem mais antiga aguardava
14,73 s. O aviso antecipado estava aberto, foi encerrado após o processamento
e o indicador mensal de lentidão permaneceu. Esse ponto foi coletado pelo
teste e não corresponde a uma promessa de intervalo de aviso do monitor.

Contar uma conversa para várias mensagens do mesmo contato. Ordenar pela
primeira entrada ainda em fila. Essa consulta não muda a ordem efetiva
dos envios, não assume uma conversa e não antecipa mensagens de um contato.
Os limites iniciais do aviso são operacionais e podem ser reavaliados com
o comportamento observado em ambiente autorizado.

### Comparação entre limites do executor

Variar somente no ensaio descartável a quantidade de empresas atendidas
ao mesmo tempo. O produto usa oito vagas por padrão e admite até dez.
No experimento com dezesseis vagas, a reserva do executor aumenta de
12 para 18 sessões por classe. O máximo teórico conjunto dos três processos
passa de 52 a 64. Ainda é necessário dimensionar os serviços auxiliares e
a memória. Manter as duas posições reservadas e limitar a fila real como
antes. O ensaio sinaliza a ampliação no campo `experimental`.

Cada rodada usou 100 empresas, oito clientes, duas chamadas simuladas
com 1,5 s de espera cada e a janela de agrupamento normal. Houve observação
e cópia local simultâneas ao processamento. Com os parâmetros da seção de
sobreposição, variar `TRIBEL_LAB_WORKERS` e `TRIBEL_LAB_INTERVAL_MS`.
A opção `TRIBEL_LAB_SLO_MS=8000` exige o P95 de aceite abaixo da meta.
Para medir os limites mantivemos a verificação de tempo desativada e todas
as de integridade ativas.

| Intervalo | Vagas | Entradas/s | P95 da fila | P95 do aceite | P95 desde o planejado | Pico de sessões observado | Leituras na interseção |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 250 ms | 8 | 4,04 | 15,73 s | 19,02 s | 19,12 s | 49 | 42 |
| 250 ms | 10 | 4,05 | 8,76 s | 11,96 s | 12,09 s | 48 | 54 |
| 250 ms | 16 | 4,04 | 2,35 s | 5,52 s | 5,63 s | 54 | 45 |
| 250 ms | 16 | 4,05 | 2,35 s | 5,55 s | 5,69 s | 55 | 51 |
| 250 ms | 16 | 4,04 | 2,32 s | 5,53 s | 5,66 s | 55 | 47 |
| 100 ms | 8 | 10,00 | 29,97 s | 33,25 s | 33,32 s | 49 | 78 |
| 100 ms | 10 | 10,13 | 22,74 s | 25,93 s | 26,02 s | 53 | 74 |
| 100 ms | 16 | 10,05 | 11,10 s | 14,27 s | 14,44 s | 59 | 74 |

O pico desta tabela abrange todo o intervalo amostrado no agrupamento
do ensaio, incluindo a espera pelo fim das tarefas. A linha de oito vagas
com 100 ms repete a medição anterior como referência. Algumas rodadas
dividiram a máquina com preparação ou conferência de outros ensaios.
Em todas houve um aceite por empresa e as verificações de isolamento,
saldos e repetição passaram. Três rodadas favoráveis com 16 vagas e uma
mensagem por empresa não medem filas concentradas, tráfego contínuo,
uma instalação com histórico longo ou provedores externos. Repetir com
o tráfego esperado antes de mudar o limite operacional.

## Uma empresa com histórico longo

O [ensaio individual](../../checks/livia/volume_v7.py) inclui uma cliente
com reserva confirmada, outras 5.000 fichas e 5.000 visitas passadas, 150
serviços, três profissionais e 20 orientações. O banco descartável nasce
no próprio ensaio. Executar com as mesmas precauções de isolamento do
teste de capacidade e as variáveis `LIVIA_PG_TEST=1` e `LIVIA_CAPACITY_TEST=1`.

Para ler o contexto, procurar a conversa e os possíveis telefones equivalentes
no banco da empresa. Somente a linha vinculada pode fornecer o cadastro.
A equivalência final dos números e a rejeição de outros titulares continuam
no mesmo código usado para conferir identidade. Ler a equipe na ordem da
Agenda e apenas as visitas futuras e próprias da pessoa. Não guardar
essas leituras entre chamadas ou turnos.

Na consulta de horários, manter a trava e o verificador de disponibilidade
da Agenda. Carregar todos os bloqueios e ocupações da janela exata de busca,
inclusive de outras pessoas. Acrescentar a visita original ao consultar uma
remarcação e manter o vínculo com a conversa. A projeção aceita apenas a
consulta que a originou. Confirmar continua a exigir a Agenda completa e
uma nova conferência de todos os dados na transação de escrita.

| Operação | Antes, mediana local | Após, mediana local | Pico Python antes e após |
| --- | ---: | ---: | ---: |
| Identidade | 21,29 ms | 2,13 ms | Sem medição |
| Contexto com histórico | 74,68 ms | 6,81 ms | 23.921 e 337 KiB |
| Consulta para propor horário | 129,24 ms | 6,24 ms | 48.119 e 431 KiB |

Cinco repetições de cada leitura, PostgreSQL 17 local. Memória medida
em outra repetição com `tracemalloc`. As cargas simultâneas do Mac podem
variar. O tempo do modelo, a entrega ao WhatsApp, o navegador e a memória
do PostgreSQL estão fora da tabela. Não extrapolar para o atendimento real
ou para cem empresas simultâneas.

## Atualização da grade em uso

A grade aberta solicita mudanças periodicamente. Calcular o resumo dos
megabytes serializados a cada consulta repetia o custo da tela inteira.
Em vez de manter dados privados em cache, conferir a autorização e a
revisão na mesma leitura consistente da empresa. Toda escrita da Agenda,
inclusive alteração de ficha pelo CRM, deve avançar `agenda_control.revision`
na mesma transação. Alterações diretas por SQL estão fora desse contrato.
A assinatura também distingue a instância do processo, a empresa, a pessoa,
a função, a herança e o conteúdo das permissões, a publicação, os módulos,
a prévia, o fuso e o dia. Um reinício exige uma leitura nova.

O aplicativo pede `X-Tribel-Clock: header`. Assim, só a hora muda no
cabeçalho `X-Tribel-Minute` e a representação da grade continua válida
na virada do minuto. Uma resposta [304 sem corpo](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.5)
valida exclusivamente a grade já exibida pela sessão. A troca de dia
invalida a grade. Outros leitores continuam recebendo `now` no corpo e
um validador que incorpora o minuto. As duas formas usam `no-store`.

Na mesma carga local a leitura condicional passou de 374,33 ms a 25,69 ms
de mediana em cinco verificações por versão. Uma abertura ainda transfere
5.602.260 bytes de JSON sem compressão. A redução vale para a grade
inalterada. Acompanhar custo da abertura, troca de dia e modificações
frequentes em condições de uso móvel.

### Abertura de uma grade grande em tela estreita

O mesmo laboratório abre o aplicativo no WebKit em 390 px, entra com
código fictício e confere o dia anterior e uma visita futura. O relógio
da página mede desde o início do GET até o segundo quadro agendado depois
da criação do botão Agendar. O teste da recepção exige que os textos de
preferências e observações privadas do conjunto não apareçam na resposta.

| Perfil | JSON da abertura | gzip de referência | GET até o segundo quadro |
| --- | ---: | ---: | ---: |
| Somente Agenda | 2.692.043 bytes | 95.335 bytes | 161 ms |
| Gerência | 5.602.260 bytes | 118.280 bytes | 200 ms |

Uma abertura por perfil em loopback local. O código de medição observa
a árvore da página desde o login e evita incluir a demora da ferramenta
para perceber uma mudança. Os tempos variam. São limites de referência
no Mac, sem as condições de rede ou CPU de um telefone. A coluna gzip é
uma simulação local de compressão nível 5 após a leitura. Os nomes e textos
repetidos favorecem a compressão. A amostra não inclui proxy ou TLS.

## Reserva em dois turnos

O [ensaio de reservas](../../checks/livia/booking_v7.py) mede duas ondas
sucessivas. Cada uma tem cem contatos distribuídos entre cem empresas
fictícias. Após o processamento das cem propostas, validar a ausência de
visitas e só depois iniciar os eventos de confirmação, disputa ou recusa.
São oito vagas de execução, PostgreSQL 17, Worker local e adaptadores HTTP
com respostas simuladas. Ver [reprodução](../operations/fundacao-v7.md).

| Chegada e atraso por chamada | Turno | Pico em 1 s | P95 de fila | P95 do aceite | Abaixo de 8 s |
| --- | --- | ---: | ---: | ---: | ---: |
| Juntas, 0 s | Proposta | 39 | 11,56 s | 12,43 s | 48 de 100 |
| Juntas, 0 s | Confirmação | 30 | 8,19 s | 8,83 s | 53 de 80 |
| Intervalo de 1 s, atraso de 1,5 s | Proposta | 2 | 2,37 s | 7,06 s | 100 de 100 |
| Intervalo de 1 s, atraso de 1,5 s | Confirmação | 2 | 2,38 s | 5,56 s | 80 de 80 |

A primeira rodada dividiu a máquina com a regressão. A segunda terminou
com 100 propostas aceitas pelo provedor fictício em 105,89 s e o segundo
lote em 102,65 s. O P95 do atraso na admissão foi de 10,1 e 88,1 ms na
segunda rodada. Nenhuma delas simula conectividade móvel ou a VPS.

Nessas primeiras rodadas as dez vagas em disputa já estavam tomadas no
momento da confirmação. Houve 200 eventos repetidos, 460 chamadas de modelo
simuladas, 80 visitas confirmadas pela assistente e dez pela recepção.
Os dez conflitos de horário ficaram para revisão. As dez recusas ficaram
bloqueadas. A recepção não obteve acesso a conversas nem ao CRM. O cliente
e o identificador do evento coincidiram entre empresas, com resposta e
preço verificados por conta. As 180 respostas automáticas tinham recibos
locais e saldos compatíveis com a autoridade. As 20 decisões sem resposta
automática permanecem visíveis nos totais do ensaio.

### Confirmações em disputa

Repetição com chegada a cada 500 ms, 1,5 s por chamada simulada e a
mesma distribuição de desfechos. Em cinco das dez disputas a recepção
ocupou a vaga durante a revisão final da confirmação, nas outras cinco
a vaga já estava ocupada. A barreira no adaptador só libera o parecer
após receber o comprovante da gravação independente na Agenda. Verificar
que a proposta desatualizada não altere o cadastro ou resulte em envio.

| Execuções simultâneas | Turno | Pico em 1 s | P95 de fila | P95 do aceite | Abaixo de 8 s |
| --- | --- | ---: | ---: | ---: | ---: |
| 8 | Proposta | 3 | 10,03 s | 14,72 s | 16 de 100 |
| 8 | Confirmação | 3 | 2,36 s | 5,52 s | 80 de 80 |
| 10 | Proposta | 3 | 2,40 s | 7,08 s | 100 de 100 |
| 10 | Confirmação | 3 | 2,36 s | 5,53 s | 80 de 80 |

Foram 470 chamadas fictícias em cada repetição. Consumo, origem,
profissional, pessoa, vínculo com a conversa, itens, horário e valores
das visitas foram conferidos por empresa. Uma falha provocada de leitura
do supervisor deixou o último conjunto de estatísticas disponível. A
cobertura incompleta foi sinalizada e a leitura seguinte conciliou as
100 contas. O painel com dados antigos não basta para aceitar o teste.

Comparar o percentil discreto de ordem `ceil(0,95 × n)` com o limiar
estrito, sem arredondamento. A tabela exibe apenas duas casas decimais.
Oito execuções não sustentaram o ritmo das propostas nesse perfil. Dez
são uma hipótese para um ensaio na infraestrutura de destino. Antes de
escolher o limite conferir as conexões, os recursos da máquina, a
concentração por número e a duração e cotas dos provedores reais.
