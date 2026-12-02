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
