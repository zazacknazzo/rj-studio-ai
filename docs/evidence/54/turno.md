# Turno da equipe e virada supervisionada

**Parecer em 26/12/2026.** A Agenda manual da [revisão 8fe2aa1](https://github.com/zazacknazzo/rj-studio-ai/commit/8fe2aa1) passou em ensaios com dados fictícios. O Salon Soft continua oficial. Continuam pendentes o formato de origem, o inventário do salão, a conferência independente dos compromissos, o acesso remoto pelos aparelhos reais e a aprovação da janela de transição. Os procedimentos abaixo dependem de autorização para o destino e para as pessoas indicadas.

## Evidência de concorrência, acesso e separação

Num PostgreSQL 17.12 descartável com pgvector, executei os [testes de turno](../../../tests/test_turno54.py), o [ensaio anterior de corte](../../../tests/test_agenda_transition53.py) e a [restrição entre colunas e CRM](../../../tests/test_agenda_scope53.py). Os seis passaram juntos em 37,97 s.

| Prova | Resultado observado |
| --- | --- |
| Última vaga | Gerência e recepção disputaram a mesma visita composta. Uma gravação, um conflito, um recibo. Descartei os corpos das duas respostas, reiniciei a aplicação, fiz novos logins e repeti os mesmos comandos. Permaneceram uma ficha e uma reserva. |
| Remarcação | Uma terceira reserva ocupou o destino pretendido. O conflito ofereceu alternativas e preservou a visita anterior. A mudança seguinte gravou as duas etapas. O cancelamento, a pausa e as três entradas de histórico sobreviveram a outra reinicialização. |
| Acesso mínimo | A profissional viu só a etapa concedida. A perda da coluna retirou a visita da sessão aberta. A recepção perdeu permissão para reapresentar um comando anteriormente bem-sucedido. A conta suspensa recebeu 401 mesmo com o validador da última grade. |
| Ambientes | Duas instalações simultâneas com controle e banco próprios, no mesmo cluster descartável. O catálogo de permissões do PostgreSQL negou as oito combinações de acesso cruzado por papéis da aplicação. Um token de outra instalação recebeu 401. A Agenda manual recusou uma escrita de IA. |
| Trabalho paralelo | A recepção e um comando sintético da IA em captura reservaram o mesmo horário em empresas distintas. Nenhuma visita ou ficha cruzada. A fila da equipe ficou estável. A Agenda continuou aceitando reservas após desligar a captura e reiniciar só a equipe. Ainda falta provar a separação com a sessão do WhatsApp e os serviços nos destinos reais. |

## Carga e atualização da grade no celular

O [ensaio de carga](../../../tests/test_turno54_carga.py) abre três sessões com acessos diferentes e executa oito rodadas de três consultas simultâneas por cenário. Em cada cenário repete as 24 leituras com validação condicional e grava um bloqueio por API. O relógio da grade fica fixo durante a medida. Para dimensionar o corpo de resposta, repliquei em SQL mil visitas históricas com uma única cliente, uma etapa e histórico de alterações vazio. Essa aproximação reduz a diversidade e a quantidade de dados.

| Visitas | 24 GETs p50 / p95 | 24 revalidações p50 / p95 | Uma gravação | Corpo da recepção sem compressão | Corpo revalidado, sem mudança |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 40 / 73 ms | 40 / 64 ms | 26 ms | 1.640 bytes | 0 bytes |
| 1.001 | 59 / 108 ms | 47 / 86 ms | 47 ms | 396.191 bytes | 0 bytes |

O teste durou 10,45 s. O processo local de teste atingiu cerca de 241 MiB de memória residente, sem contar o servidor PostgreSQL. São medições de aplicação e banco no Mac, sem limite de 2 vCPU e 4 GB, latência de rede móvel ou TLS público. A confirmação do tamanho do servidor exige repetição com os limites contratados, o volume e o uso simultâneo esperados pelo salão.

A grade visível pede atualização a cada 3,5 segundos. Antes da mudança, faltava o ETag no primeiro GET. Agora o servidor valida a sessão e recalcula toda a visão permitida a cada pedido. O navegador mantém o validador só em memória. Recebe 304 sem corpo quando o conteúdo permanece igual e 200 com nova visão quando muda o minuto, a grade ou o acesso. As respostas preservam `Cache-Control: no-store`. A otimização reduz transferência. A leitura e a serialização continuam crescendo com o histórico.

Chrome e WebKit com toque emulado em 390 × 844 receberam a grade, mantiveram a visita durante uma revalidação e a removeram quando a recepção perdeu a coluna. O [ensaio de navegador](../../../checks/livia/browser54_poll.py) passou em 38,96 s. No servidor HTTP local, o Chrome registrou 200 → 200 → 304 → 200 e o WebKit registrou 200 → 304 → 200. A primeira tentativa por interceptação falhou porque o adaptador de teste do WebKit recusou simular 304. Repeti com Uvicorn e socket de loopback e conferi o status no servidor, pois o observador do WebKit indicava 200 na revalidação. Sem celular físico ou serviço externo.

## Reserva simultânea pela rota privada e pela recepção

Na [prova conjunta](../../../tests/test_turno54_paralelo.py) sobre o [CP6](https://github.com/zazacknazzo/rj-studio-ai/commit/4312ae3), usei o webhook YCloud assinado da persona em PostgreSQL temporário, o Worker local e respostas programadas para os dois papéis dos Lunas. A primeira mensagem consultou um corte, a segunda aceitou a oferta. Repeti cada evento antes e depois do processamento. O Worker contou oito autorizações de modelo e duas de submissão. Os dois textos capturados corresponderam às falas aprovadas, para o único destinatário fictício permitido. Dois eventos de entrega simulados atualizaram os dois recibos. Houve uma única reserva vinculada à ficha da persona.

O aceite e a gravação em uma segunda instalação manual começaram juntos. A recepção conseguiu reservar o mesmo dia e horário. As visitas e fichas tinham identificadores distintos. A ficha privada não apareceu no CRM da equipe e a fila permaneceu igual. A recepção registrou outra visita com o canal pausado. O teste passou em 19,47 s. Nenhum pedido chegou à OpenAI ou à YCloud. Permanecem pendentes o teste pessoal espontâneo, a entrega no aparelho e a conferência dos dois destinos em serviço.

## Autorização de saída sob revogação

No [teste do último controle de saída](../../../tests/test_turno54_canal.py), o Worker em execução local autorizou uma única submissão depois dos dois modelos simulados. Antes de consumir a permissão, a aplicação recusou tanto a troca do destinatário por terceiro fictício quanto a alteração do texto aprovado. Durante o retorno do Worker, removi o arquivo de confirmação da sessão. A verificação final bloqueou a saída. Após o ciclo de supervisão, aplicativo e Worker estavam em pausa. Repeti o mesmo evento assinado e processei novamente a fila. Os totais permaneceram em duas chamadas simuladas, uma permissão consumida e zero solicitações de envio. O caso passou em 15,23 s. Uma permissão consumida não comprova envio, aceite ou entrega. Os transportes externos foram substituídos por simulações e o processo de teste aceitou somente conexões locais.

### Repetir em cópia descartável

Usar uma árvore limpa com dependências do piloto e cluster exclusivo de testes configurado conforme [o ensaio de acesso da #53](../53/acesso.md). Nunca apontar para os bancos da instalação real. Os testes criam e removem seus próprios bancos e papéis.

```sh
export LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia
: "${LIVIA_PG_PORT:?defina a porta do cluster descartável}"
.venv/bin/python -m pytest -ra -o addopts='' -q tests/test_turno54.py \
  tests/test_agenda_transition53.py tests/test_agenda_scope53.py
.venv/bin/python -m pytest -ra -o addopts='' -q -s tests/test_turno54_carga.py
# Com Chrome, Playwright e WebKit instalados
LIVIA_BROWSER54=1 .venv/bin/python -m pytest -s checks/livia/browser54_poll.py
# Com as dependências fixadas de infra/waha-authority instaladas
LIVIA_WORKER_TEST=1 .venv/bin/python -m pytest -ra tests/test_turno54_canal.py tests/test_turno54_paralelo.py
```

## Ensaio da transferência e volta

Reutilizei o [roteiro sintético da #53](../../../checks/livia/transition53.py) em uma instalação manual vazia. Dois cadastros fictícios com nome e telefone iguais permaneceram distintos pelos identificadores. Uma referência repetida e uma linha duplicada foram recusadas. Reapresentar a primeira carga após descartar o mapa de IDs reconstituiu o vínculo pelos recibos.

Entre leituras a primeira visita perdeu a segunda etapa e a segunda foi cancelada. A liberação com diferenças falhou. Repetir os comandos atualizados preservou os resultados. Trocar os identificadores das clientes mantendo os mesmos totais por profissional também bloqueou a virada. Após liberar a nova agenda fictícia, outra reserva ocupou a etapa liberada. A volta com leitura anterior foi recusada. A revisão atual aplicou uma diferença e repetir a revisão aplicou zero. Foram preservadas as três visitas, inclusive a cancelada, e a Agenda recusou outra escrita após a volta.

O teste usa uma lista em memória, uma única rodada de mudanças e acesso exclusivo de manutenção. O controle da origem é simulado. Ele não comprova bloqueio do Salon Soft, importação do formato real nem conciliação financeira. A retomada da aplicação com a mesma chave foi comprovada por API. Se o navegador perdeu a chave ao fechar a aba, pesquisar e conferir a grade antes de tentar gravar novamente.

## Procedimento de corte e retorno da agenda oficial

1. **Preparação pela gerência.** Confirmar em privado profissionais, permissões por coluna e CRM, catálogo, variantes, preços, duração, expediente, intervalos, folgas e encaixes. Identificar responsável do turno e suplente, contatos de suporte, janela proposta e limites tolerados de perda e interrupção. Conferir leitura do histórico no sistema anterior. Verificar o caminho de exportação e obter só um cabeçalho ou exemplo inventado. Na ausência de exportação utilizável, escolher lançamento assistido. Não presumir correspondência por nome ou telefone.
2. **Ensaio separado.** Com a produção ainda fechada para a equipe, repetir o turno com dados fictícios em instalação de validação. Testar recuperação, revogação e concorrência no computador da recepção e em celular físico com dados móveis e o Mac desligado. Conferir restauração externa em destino limpo e medir o tempo. Nenhuma reserva fictícia deve permanecer na instalação definitiva.
3. **Primeira leitura autorizada.** A pessoa responsável lança e outra confere. Manter o Salon Soft como único destino dos pedidos da recepção. Para cada compromisso futuro, registrar em controle privado a referência de origem, revisão ou hora da leitura, identificador do destino e recibo. Em lançamento manual, consultar o mapa e a grade antes de repetir. Se faltar referência inequívoca, segregar para decisão em dupla. Comparar por dia e profissional até o último compromisso futuro.
4. **Relatório ao proprietário.** Apurar separadamente visitas ativas, cancelamentos, etapas, minutos ocupados, encaixes, bloqueios e valores previstos. Conferir também identidade, fuso, ordem, hora inicial e final, serviço e variante de cada etapa. Cruzar sinais e créditos com o controle financeiro. Uma anotação na agenda não comprova pagamento. Registrar divergências, correção, revisor, ponto de restauração conferido e disponibilidade do retorno. Apresentar tudo antes de pedir aprovação de data e janela.
5. **Janela aprovada.** Suspender gravações na origem em todos os dispositivos e confirmar com a recepção. Concentrar novos pedidos em um único registro temporário privado, com horário e responsável, sem prometer vaga. Aplicar somente as alterações finais conferidas, incluindo etapas retiradas e cancelamentos explícitos. Ausência de linha exige apuração. Repetir a conferência completa e recolher o aceite da recepção. Qualquer dúvida impede abrir o destino. Para adiar, confirmar que o destino está fechado e reconciliar os pedidos antes de voltar à origem.
6. **Primeiro turno.** Somente após as aprovações, abrir a Agenda da Lívia para as contas autorizadas e manter a origem em consulta. Confirmar a primeira gravação legítima em uma segunda conta, os direitos por profissional e o próximo backup válido. Acompanhar o turno, registrar erros e conferir as alterações ao encerrar. Manter IA e envio automático a clientes desativados.
7. **Falha ou retorno.** Fechar a escrita do destino em todos os aparelhos. Preservar a base, cópias, recibos e alterações desde a troca. Não substituir a base por cópia antiga antes de levantar o que mudou depois dela. Reconciliar criações, remarcações, trocas de etapa, valores, cancelamentos, bloqueios e pedidos manuais com a origem preservada, aplicando cada diferença uma única vez. A segunda pessoa relê a origem após cada lote e confirma equivalência completa. Só então reabrir a origem como única agenda gravável. Se não houver equivalência comprovada, manter o registro temporário e acionar os responsáveis. Preservar históricos e acesso ao Salon Soft.

Manter a planilha de conferência e os recibos exclusivamente no meio privado autorizado. No GitHub registrar somente a revisão, a data, os papéis responsáveis, totais agregados, falhas e o resultado do aceite.
