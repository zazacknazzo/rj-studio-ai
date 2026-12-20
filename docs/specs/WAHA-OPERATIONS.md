# Console operacional da Lívia

Status: approved
Implementação autorizada pela missão do proprietário de 02/12/2026.
Baseline remota conferida: `46504b0f92eef0359d1ced5be9f7217d18b98c19`.
Escritor: checkout e branch exclusivos `codex/waha-operations-20261202`.

Esta fatia reabre expressamente a superfície conversacional do issue #12 e a
operação WAHA, reutilizando adapter, banco, grounding, modelo e autoridades.
Não autoriza merge, fatos novos inferidos, disparos, contratação ou fechamento
de AUD-01/AR-02 sem a evidência externa exigida pelo ADR 0023.

Atualização autorizada em 02/12: após a explicação específica de restauração
conjunta, o proprietário aceitou esse risco e autorizou viabilizar o comercial.
Aplica-se o [ADR 0024](../decisions/0024-temporary-supervised-waha.md): uma exceção
temporária limitada e supervisionada, sem declarar os riscos resolvidos.

## Contrato

- Console PT-BR responsivo, privado no loopback, com sessão administrativa,
  proteção de origem/CSRF e QR em memória sem cache. Credenciais do WAHA e da
  OpenAI nunca chegam ao navegador. Sem playground ou envio de mensagem avulsa.
- Conectar/reconectar/parar sessão são operações reais. Pausar a automação
  conserva o pareamento. Emergência fecha autorização antes de parar workers.
  Identidade esperada e identidade observada devem coincidir antes de ativar.
- Teste privado usa allowlist e limites preservados, com autorização explícita
  para a janela limitada. Comercial supervisionado exige autoridade independente
  validada ou a autorização específica e autenticada da exceção ADR 0024. A mera
  seleção de audiência ou uma autorização privada nunca o libera. Não renovar prazo nem zerar uso
  como consequência de start, reconnect, restart ou mudança de modo.
- Preservar perfis e todos os bancos/journals/ledgers anteriores. Mudança de
  conta cria escopo isolado, inicialmente pausado, conservando consumo acumulado.
  Encerrar handoff exige revisão explícita do episódio atual, sem desfazer pausa
  manual nem recuperar mensagens suprimidas. Reconciliação no painel consulta o
  recibo original autenticado e a evidência do provedor, sem novo envio.
- Editar Knowledge produz snapshots imutáveis; publicação é ação administrativa
  explícita, com fonte/aprovação e CAS. Alteração de fato aprovado retira sua
  aprovação. Pending/draft e conflitos não viram fatos confiáveis. Rollback
  seleciona uma versão publicada, sem apagar histórico.
- Separar disponibilidade de serviço de preço: somente fato aprovado da
  categoria serviço confirma oferta. Os 22 fatos da baseline permanecem intactos.
- Importar Tally produz propostas e conflitos, sem publicação automática.
- Personalidade e exemplos aprovados alteram o contexto do pipeline canônico;
  limites, identidade, grounding, handoff e ações disponíveis continuam trusted.
- Agrupar fragmentos com espera adaptativa limitada, preservando cada Message,
  idempotência e um único líder/resposta por grupo. Intervenção humana pausa a
  Conversation; echoes de envios próprios exigem correlação exata.
- Mostrar conteúdo/entrega, fatos efetivamente finalizados, Intent, latência e
  versões. Nunca reasoning, prompts brutos ou credenciais. Feedback é evidência
  de avaliação e regressão, nunca aprovação de Salon Knowledge.

## Aceite

Testes de auth/origem/QR, lifecycle sem apagar sessão, identidade errada,
isolamento/replay/echo/opt-out, unknown sem retry, agrupamento, publicação/CAS/
rollback/importação e aplicação da versão na geração. Inspeção visual desktop e
mobile. Pareamento e conversa/ACK reais dependem do aparelho do proprietário e
devem ser registrados separadamente de testes sintéticos. A exceção comercial
supervisionada pode operar somente dentro da autorização específica do ADR 0024;
produção irrestrita continua dependendo dos gates externos.

## Continuidade operacional autorizada em 02/12/2026

A missão de continuidade do proprietário autoriza evoluir a mesma interface,
sem merge em main, preservando sessão, histórico, quotas e fatos aprovados.

- Diagnóstico distingue serviço acessível, ingresso pronto e autorização de
  saída; falha ao observar uso deve aparecer como desconhecida, nunca zero.
  Mostrar tetos reais, saldos conservadores e bloqueadores específicos.
- O modelo pode propor realização linguística opcional de uma célula simples
  de preço. Um parser determinístico de gramática restrita deve recuperar
  exatamente serviço, comprimento e valor aprovados. Qualificadores, condições,
  fatos complexos e propostas fora dessa linguagem conservam a declaração
  aprovada literal. Isso não habilita paráfrase factual geral nem novas ações.
- Mensagem nova durante geração invalida somente resposta ordinária ainda não
  finalizada; preservar originais no histórico. Nova entrada antes de submissão
  cancela somente entrega comprovadamente não submetida. Handoff/opt-out,
  pedidos humanos, unknown e trabalho já submetido mantêm as cercas existentes.
- Telemetria distingue fatos candidatos, referências propostas e fatos realmente
  emitidos após grounding; falha de finalização não conta como resposta enviada.
- AUD-01/AR-02 continuam abertos sem raiz administrativa independente. O
  proprietário informou que não existe custodiante independente e dispensou
  providenciá-lo nesta etapa. Isso não equivale a prova contra restore conjunto.
  Não ampliar prazo, renovar autorizações nem redefinir uso implicitamente.
  Qualquer nova autorização operacional deve apresentar escopo, limites e
  risco residual concretos antes da ativação.

### Política local persistente, preparada sem ativação

Preparar opção operacional supervisionada local, revogável, sem prazo horário,
com tetos ABSOLUTOS cumulativos de chamadas, tokens reservados, reserva em USD e
intentos (máximo de 200 intentos no ledger local de snapshots). Nenhum período
redefine totais; alteração de tetos é nova autorização explícita, não renovação
automática. O risco de restauração conjunta e a ausência de custódia independente
continuam visíveis no aceite. Esse modo não fecha AUD-01/AR-02 e não usa B3 como
prova de independência. Implantar código não autoriza habilitar este modo.

Política e revogação integram o journal/ledger autenticados existentes, vinculados
a conta, escopo e revisão. Toda reserva e consume aplicam os mesmos caps. Kill
revoga a política; boot/restart conserva política e consumo mas fica pausado.
Pausa normal pode ser retomada só após revalidar identidade e política atual;
resume concorrente não desfaz emergência. Cada tentativa continua com TTL curto,
um único marcador antes de HTTP, nenhum retry de unknown. Mudança de conta/modo
não herda autorização persistente nem apaga consumo anterior. UI mostra tetos,
totais e diferença entre permissão persistente e grant transitório. Aprovação do
escopo e limites concretos pelo proprietário é obrigatória antes de ativar.

Limite da supressão nesta fatia: respostas que já aplicaram efeitos de coleta de
agendamento mantêm a entrega ordenada. Cancelá-las sem uma compensação
transacional consumiria perguntas/recuperação que o Customer nunca recebeu.
Essa compensação continua pendente; a supressão cobre respostas sem esses efeitos.

## Personalidade consultiva e preços conversados — alteração aprovada

O proprietário aprovou explicitamente, após encenar o atendimento, uma voz mais
acolhedora e próxima. Não transformar carinho, emojis, CTA ou perguntas em frases
obrigatórias. Acolher o receio, aproveitar detalhes já informados e conduzir um
próximo passo útil sem interrogatório. A publicação desta mudança altera apenas
preferências editoriais; preços, fatos, capacidades e políticas permanecem iguais.
Os valores e recomendações do roleplay não constituem aprovação de fatos novos.

A preferência versionada `price_style=conversational` exige preço em frase, sem
formato `serviço: valor`. Se uma tabela ainda tem variantes não determinadas,
perguntar o detalhe pertinente antes de despejar valores. Modelo escolhe o texto;
validação continua comparando o fato aprovado. Fallback de preço simples deve
ser uma frase fiel, nunca voltar ao catálogo. Fatos condicionais conservam suas
condições; tabelas complexas não são reduzidas a mínimo/máximo inferido.
Snapshots antigos continuam legíveis com `price_style=catalog`. Expor a opção
no editor existente e aplicá-la ao contexto fixado para cada geração. Manter
handoff, controle de perguntas de agendamento, sessão e autorização persistente.

## Resposta integral pelo modelo — alteração explicitamente autorizada

Em 02/12 o proprietário reportou repetição de esclarecimento e pediu liberdade
ao LLM, aceitando expressamente risco de erro e alucinação. O modo editorial
versionado `response_mode=llm` envia o `reply_text` completo do modelo, sem
montagem por frases/fatos, parser de equivalência, pergunta automática ou
substituição por catálogo. Cadastro aprovado e histórico orientam o modelo,
mas o texto deste modo não recebe certificação factual determinística.

O modelo conduz a conversa e a coleta de preferências livremente; neste modo
não há contador de perguntas, recovery obrigatório ou conclusão automática de
intake. Registros de intake existentes são preservados. A conversa não realiza
reservas, cancelamentos nem pagamentos. Pedidos humanos explícitos e os gatilhos
de risco já existentes continuam abrindo handoff; geração não concede ações.
Autenticação, opt-out, intervenção humana, quotas, sessão, pausa, isolamento,
deduplicação e tentativa única não são alterados. A aceitação de alucinação não
autoriza fingir identidade humana nem ampliar limites financeiros/operacionais.

Snapshots anteriores conservam `response_mode=constrained` por padrão. O editor
permite escolher os modos. Instruções do modo livre não devem conter regras
contraditórias dizendo que `reply_text` é descartado ou exigindo phrases/facts.
Trace distingue referências declaradas pelo modelo de fatos verificados;
nenhum trecho do texto livre é apresentado como fato validado pelo finalizador.
