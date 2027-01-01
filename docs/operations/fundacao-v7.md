# Validação da Fundação Tribel

A [especificação](../specs/V7.md) separa a autorização para construir do
aceite de uma instalação. Esta avaliação usa somente material fictício e
resultados agregados. Não armazenar neste repositório o inventário da
instalação real, seus identificadores, dados ou diagnósticos privados.

## Escopo e riscos antes de ampliar

| Área | Evidência reproduzível | Decisão |
| --- | --- | --- |
| Concorrência | `test_agenda_stability_v7` disputa dez vezes a mesma vaga e repete os pedidos, inclusive após fechar a aplicação | Uma reserva, uma entrada no histórico. Conteúdo divergente com a mesma chave gera conflito |
| Atendimento | `test_ycloud_batching`, `test_luna87_channel` e `test_turno54_canal` exercitam rajadas, mudança de intenção, interrupção da última revisão e permissão retirada | Preservar o texto aprovado. Só efetivar a operação se a decisão e a vaga ainda forem atuais |
| Canal e custo | `test_luna_finance` e `test_ycloud_transport_v7` cobrem resultado ambíguo, perda de recibo e separação entre autoridades | Sem repetição de envio ou crédito por inferência. Repetir apenas a liquidação comprovada |
| Permissões | `test_google_login`, `test_pg_identity`, `test_agenda_team53` e `test_luna87_online` | Conta e sessão conferidas no servidor. Gerência, Agenda restrita e administração são escopos distintos |
| Agenda, CRM e memória | `test_luna87_channel`, `test_memory*` e `test_agenda_team53` | O canal conectado possui a única Agenda operacional. A perda da confirmação final deve reverter a transação antes do envio |
| Interface | `browser53*`, `browser54*`, `browser_grid54`, `browser_sequence`, `browser_*52` | Verificar teclado, toque, grade, agrupamento, escopo, revogação e preenchimento. Usar Chrome e WebKit |
| Distribuição | [Pacote Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53075520999) e `test_agenda_monitor_v7` | Cópia, integridade, partida com Google declarado, congelamento, TLS local, retorno em quarentena. Testar alerta real em separado |
| Custódia | `checks/livia/restore_v7.py` valida captura física com atendimento fictício em andamento e uma alteração posterior | A cópia contém credenciais privadas. A restauração não inclui a aprovação local necessária ao envio. Manter sem aplicação e sem saída de rede até conciliar os três bancos e o diário com a autoridade independente |
| Medição | `test_luna87_metrics` aplica uma janela com fuso explícito e uma entrada durante a pausa | Nenhum telefone, mensagem ou identificador de cliente no resumo. Contar cobrança desconhecida separadamente e nunca interpretar supressão como sucesso |

## Carga da base

Em PostgreSQL 17.12, pgvector 0.8.2, três perfis de equipe, com o provedor
substituído por respostas locais e outras suítes em execução no mesmo Mac

| Trabalho | Volume | P95 | Observação |
| --- | ---: | ---: | --- |
| Uma empresa conectada, oito leitores concorrentes | 100 leituras | 111 ms | 1,325 s no conjunto, duas sessões e duas travas persistentes |
| Agenda manual com 1 visita | 24 leituras | 52 ms | Escrita isolada em 26 ms |
| Agenda manual com 1.001 visitas | 24 leituras | 107 ms | Escrita isolada em 76 ms e resposta sem compressão de 396.213 bytes |
| Validação condicional com 1.001 visitas | 24 consultas | 116 ms | Economiza transferência, ainda há leitura e processamento |

O primeiro ensaio usa a 95ª leitura em ordem crescente. A Agenda manual
usa o quantil inclusivo interpolado. A amostra não mede latência da operadora,
geração externa ou entrega a um aparelho.

A modalidade integrada mantém uma sessão gravadora para o perfil e outra
para o canal. Uma réplica literal para 100 empresas manteria pelo menos
200 sessões ociosas, sem contar autorização, manutenção e métricas.
Em um cluster com 100 conexões e três reservadas a superusuários isso
ultrapassa o limite antes da primeira mensagem. O perfil de latência de
uma empresa também não dimensiona uma carteira de 100 empresas.

## Reprodução isolada

Preparar o ambiente descartável de [infraestrutura](infra87.md).
Nunca apontar os ensaios para um cluster de atendimento. Os scripts de
recuperação nativa exigem PostgreSQL 17 com utilitários, pgvector, Node,
Restic e permissão para iniciar um novo cluster exclusivo em socket local.
As provas do Worker exigem as dependências instaladas em `infra/waha-authority`.
O navegador precisa de Chrome, Playwright e WebKit compatíveis. Preparar o
modelo de memória conforme o script de CI antes dos testes sem rede.

```sh
export PYTHONPATH=src:tests:checks/livia LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1
python -m pytest -q -s checks/livia/footprint_v7.py tests/test_turno54_carga.py
LIVIA_RESTORE_TEST=1 python -m pytest -q -s checks/livia/restore_v7.py
LIVIA_BROWSER53=1 LIVIA_BROWSER54=1 python -m pytest -q checks/livia/browser*.py
LIVIA_SEMANTIC_TEST=1 bash scripts/ci_agenda.sh "$(command -v python)"
```

## Parecer e promoção

`known_microbrl` e `reply_microbrl` somam apenas etapas rastreadas no
recorte. Sugestões pagas e interrupções sem rastreio podem ficar de fora.
Para fechar o orçamento conferir também o valor reservado, a estimativa
liquidada (`confirmed_estimated_microbrl`) e as pendências de liquidação
(`pending_usage_settlements`) da sonda da instalação. Nunca tratar um
valor ausente como custo zero.

Não usar o volume de testes como escore de naturalidade. São necessárias
jornadas autorizadas, denominadores, amostra de qualidade por segmento e
avaliação humana. Medir o período, o P95 do fluxo padrão, o custo estimado
com sua cobertura e a disponibilidade por um mês. A decisão de implantação
depende ainda de uma cópia externa, custódia separada, alerta recebido, janela,
reversão ensaiada e conciliação das operações posteriores à captura.

Consultar o [diário](../handoffs/TICKET-V7.md) para as decisões e revisões de
cada etapa. O ato de abrir a etapa de desenvolvimento multiempresa não libera
a operação de um segundo cliente.

## V7 · atendimento interrompido e conciliação

Se a saída ficar incerta, deixe a linha pausada e a conversa com a equipe.
Uma confirmação do cliente só autoriza a última proposta do mesmo ciclo quando
a prova de entrega ou leitura já existia antes da resposta. Hora ambígua,
mudança de disponibilidade, confirmação com pedido adicional e conflito entre
recibos pedem conferência humana. Um contato que optou por parar continua
bloqueado. A devolução da conversa começa sem o histórico anterior na IA.

1. Confira o estado do diretório e a expiração da autorização independente.
   A tarefa de revogação é persistente. Aguarde a baixa da época no Worker.
   Uma linha pausada não deve transmitir nem reenfileirar texto antigo.
2. Use `recovery.pending` com a empresa da operação e confira também o custo
   reservado. Um zero em gasto local não comprova que o Worker recebeu a baixa.
   Sem tentativa local correspondente, preserve a quarentena e recupere a
   instalação correta. Não emita nova autorização para resolver divergência.
3. Comprove o resultado por evidência do provedor em ambiente reservado.
   O resumo assinado deve distinguir tentativa que não começou, custo de IA
   comprovado em milionésimos de real, rejeição comprovada ou aceitação com a
   referência externa. Não trate falta de recibo como rejeição. Quando houver
   mutação na Agenda ou em pedidos, consulte o resultado existente antes de
   falar com a pessoa. Nenhuma conciliação volta a aplicar a mutação.
4. Registre o SHA-256 da evidência privada, sem o material original. Prepare
   com `recovery.stage`. O ensaio exige exclusão da execução já iniciada,
   canal pausado e prova compatível nos dois bancos. Na aceitação, confira
   a consulta da mesma mensagem, conta, origem, destinatário e referência.
   O operador confere o resumo e assina com `recovery.sign` em outra estação.
   Ainda é possível corrigir antes de aplicar. Uma nova proposta invalida
   a assinatura da anterior e preserva a trilha de revisão.
5. Aplique com `recovery.apply`. Só depois da segunda conferência o Worker
   baixa a reserva de forma definitiva. Se a comunicação cair, repita a aplicação
   da mesma decisão. A tentativa local só é encerrada após os dois bancos
   confirmarem suas transações. Falha de entrega posterior à aceitação fica
   separada. A hora da conciliação fica fora da amostra de latência.
6. Confira a ausência de tentativas abertas, o total local e remoto, a ficha,
   a grade ou o pedido e o histórico da conversa. A equipe deve resolver os
   conflitos e revisar o contexto antes da devolução. Nova autorização exige
   solicitação do titular e aprovação separada do operador. Um novo texto
   precisa de iniciativa e contexto novos.

O ensaio técnico usa exclusivamente transportes em memória. Uma chave ou um
cliente HTTP normal são recusados como substitutos. Para reproduzir em ambiente
de testes com PostgreSQL descartável e Worker local preparados, execute
`LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q
tests/test_tribel_recovery.py tests/test_tribel_dispatch.py`.

## Ensaio de cem empresas

Somente em cluster PostgreSQL 17 descartável, extensão vector instalada,
segredo de teste em `.local/pg-owner`, porta de teste em `LIVIA_PG_PORT`,
dependências de teste do repositório, Worker local preparado e Restic no PATH.
Não usar cluster de trabalho compartilhado. O ensaio cria e remove bancos e
papéis aleatórios dentro do laboratório. As integrações são fictícias.

```sh
export PYTHONPATH=src:tests:checks/livia
export LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_RESTORE_TEST=1
export LIVIA_WORKER_TEST=1 LIVIA_CAPACITY_TEST=1
python -m pytest -q -s checks/livia/capacity_v7.py
TRIBEL_LAB_MODEL_MS=1500 TRIBEL_LAB_INTERVAL_MS=500 TRIBEL_LAB_WORKERS=8 \
    python -m pytest -q -s checks/livia/capacity_v7.py
```

O [ADR de capacidade](../decisions/0066-capacidade-de-atendimento.md) registra a
carga, o limite de conexões e os resultados. Conservar a linha CAPACITY e o
resultado do teste. Não considerar uma execução interrompida como aprovação.
Para comparar sem reuso, repetir com `TRIBEL_LAB_SESSIONS=0`. Uma amostra
reduzida usa `TRIBEL_LAB_COUNT` e não atesta o limite de cem empresas.

## Do cadastro à primeira visita

A [jornada de ponta a ponta](../../tests/test_tribel_journey.py) usa uma
instalação nova para cada navegador. Requer o PostgreSQL descartável já
preparado, workerd e navegadores locais. A caixa de entrada, as assinaturas
comerciais e os serviços externos são de teste. Não fornecer credenciais de
provedor. No diretório do projeto, com o ambiente virtual ativo, executar

```bash
export LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 LIVIA_BROWSER54=1
PYTHONPATH=src:tests:checks/livia python -m pytest -ra tests/test_tribel_journey.py
```

Exigir dois casos executados e aprovados, com Chromium e WebKit. A prova
passa pelas telas da proprietária e da recepção. A aprovação do contrato e
a leitura dos totais usam a API da administração, exercitada também pelo
[navegador administrativo](../../tests/test_tribel_admin_ui.py). O registro
do pedido na autoridade exige a estação com chave própria. A prova simula
essa estação fora da aplicação.

1. Verificar e-mail, abrir demonstração de beleza, criar assinatura mensal
   fictícia, personalizar Lívia, cadastrar corte, profissional e acesso de
   Agenda. Aprovar o ensaio da empresa.
2. Verificar o número controlado, pedir ativação e cancelar. Processar a
   revogação e conferir a recusa de uma aprovação tardia. Solicitar e
   autorizar de novo. Nenhuma dessas etapas deve gerar resposta à cliente.
3. Processar o pedido, conferir a Agenda vazia, entregar ao receptor duas
   cópias da mesma confirmação e verificar um único agendamento. Conferir
   conteúdo e recibos sintéticos, retenção após intervenção da equipe,
   visitas, saldos e limites. Conferir o acesso separado da recepção e
   a ausência dos textos nos indicadores da Tribel.
4. A entrega de um telefone ao outro, o login Google real, a qualidade de
   geração, o envio de e-mails externos e a aprovação de pagamento real
   continuam dependendo de homologação específica.

## Reservas, recusas e concorrência entre empresas

Usar o ambiente descartável da seção de cem empresas. Este teste usa o
processo real da fila e os limites dos serviços. Os dois provedores externos,
a estação de autorização e os comprovantes são locais e fictícios.
A aprovação de um ensaio reduzido na integração contínua não mede a taxa
sustentável de uma instalação.

```sh
export LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 LIVIA_CAPACITY_TEST=1
export PYTHONPATH=src:tests:checks/livia
TRIBEL_LAB_COUNT=100 TRIBEL_LAB_WORKERS=8 TRIBEL_LAB_MODEL_MS=1500 \
    TRIBEL_LAB_INTERVAL_MS=1000 python -m pytest -q -s checks/livia/booking_v7.py
```

- Cada grupo de dez inclui oito confirmações, uma ocupação concorrente pela
  recepção com perfil restrito à Agenda e uma interrupção solicitada pela
  pessoa. Alternar a disputa entre uma vaga tomada antes do aceite e
  uma gravação da recepção durante a revisão da confirmação. No segundo
  caso, esperar o recibo da Agenda antes de devolver a avaliação ao
  executor. O mesmo telefone, identificadores de mensagem, chave de gravação
  da recepção e horário são reutilizados entre empresas. Variar o preço.
- O primeiro turno é um pedido. Conferir que nenhuma empresa tem ficha ou
  visita criada antes de a pessoa aceitar. Registrar a leitura da proposta.
  O segundo turno só começa após a conferência de todo o lote inicial.
  Repetir os dois eventos em todas as empresas e a gravação da recepção.
- Exigir uma visita por confirmação válida, somente a visita da recepção
  nos horários disputados e nenhuma para quem pediu interrupção. Conferir
  data, serviço, profissional, início, fim, preço, quantidade de itens,
  origem, vínculo com a ficha e conversa, fila, saldos, textos por empresa,
  recibos, relatórios e revisão humana.
  Uma falha em qualquer um desses pontos reprova o ensaio.
- Interromper uma leitura de supervisão após a primeira coleta. As
  estatísticas antigas continuam disponíveis. Exigir o sinal de cobertura
  incompleta e a ocorrência da empresa, e recusar o relatório como prova
  atual. Na coleta seguinte exigir todas as empresas, resolução dessas
  ocorrências e igualdade dos indicadores de atendimento de cada conta
  com o respectivo banco.
- Conservar a linha `BOOKING` junto do resultado do teste. O tempo de resposta
  vai da entrada local até o aceite do provedor simulado. Registrar também
  o atraso de admissão e a espera na fila. Contar separadamente conflitos e
  recusas. Eles não geram confirmação automática nem entram nesse percentil.
  Os dois lotes medem a carga de cada turno, sem simular um dia de operação.
