"use strict";
const $ = (id) => document.getElementById(id);
const state = {
  csrf: "",
  scopeEdited: false,
  scopeKey: null,
  view: "overview",
  summary: null,
  knowledge: null,
  editor: null,
  base: null,
  dirty: false,
  selectedVersion: null,
  conversation: null,
  renderedConversation: null,
  renderedMessages: null,
  automation: null,
  handoffReview: null,
  feedbackMessage: null,
  qrUrl: null,
  refreshing: false,
  busy: 0,
  verifiedAfterPair: false,
  consentScopeKey: null,
};
const categoryNames = {
  identity: "Institucional",
  location: "Localização",
  channel: "Canal oficial",
  hours: "Horários",
  service: "Serviço / disponibilidade",
  price: "Preço / condição",
  professional: "Profissional",
  policy: "Política",
  handoff_condition: "Encaminhamento",
};
const reviewAspects = {
  naturalness: "Naturalidade",
  empathy: "Empatia",
  consultative_diagnosis: "Diagnóstico consultivo",
  commercial_persuasion: "Persuasão comercial",
  objections: "Tratamento de objeções",
  personalization: "Personalização",
  contextual_continuity: "Continuidade contextual",
  factual_accuracy: "Precisão factual",
  next_step: "Condução para avaliação ou agendamento",
  human_handoff: "Transferência apropriada para a equipe",
};
const deliveryNames = {
  pending: "Aguardando envio",
  sending: "Envio em andamento",
  accepted: "Aceita pelo provedor",
  sent: "Enviada",
  delivered: "Entregue",
  read: "Lida",
  unknown: "Resultado desconhecido · sem reenvio",
  failed: "Falha",
  cancelled: "Cancelada",
  retryable: "Aguardando avaliação",
};
const errors = {
  executor_failure_requires_review_and_restart:
    "Um executor parou. Revise a falha e as entregas pendentes; reinicie o serviço pausado antes de retomar.",
  review_scope_unavailable: "Não foi possível verificar o escopo desta avaliação. Confira o provedor e tente novamente.",
  monthly_budget_requires_current_paused_policy:
    "Pause a operação e confira a política vigente e as pendências antes de aplicar o teto.",
  monthly_budget_clock_unverified:
    "Não foi possível conferir a data com o provedor. Novas chamadas permanecem bloqueadas.",
  monthly_budget_clock_rollback:
    "A data verificada retrocedeu. O consumo foi preservado e precisa de conferência.",
  monthly_budget_prices_require_review:
    "A tabela de preços e a conversão precisam ser revistas antes de novas chamadas.",
  monthly_budget_exhausted:
    "O saldo mensal não cobre outra chamada. As reservas permanecem registradas.",
  backend_unavailable:
    "O backend está parado ou indisponível. Confirme o escopo e use Testar conexão para inicializá-lo.",
  pair_whatsapp_first:
    "Conecte e escaneie o QR Code antes de testar o backend.",
  connected_account_does_not_match:
    "A conta conectada não corresponde ao número esperado. A Lívia permanece pausada.",
  qr_not_available:
    "O QR ainda não está disponível. Aguarde a inicialização ou use Reconectar.",
  independent_witness_required_AUD_01_AR_02:
    "O atendimento comercial exige uma testemunha independente validada (AUD-01 / AR-02). A seleção não libera envios.",
  private_test_activation_denied:
    "A janela terminou, o limite foi atingido ou há entrega sem reconciliação. Nenhum envio foi liberado.",
  configure_private_scope_or_independent_authority:
    "Confirme o número e um contato de teste privado antes de ativar. O modo comercial depende da autoridade independente.",
  source_authority_anchor_mismatch:
    "Os registros locais e a autoridade precisam de reconciliação. Nada foi apagado ou liberado.",
  previous_scope_requires_reconciliation:
    "Este escopo anterior precisa de reconciliação para preservar uso e revogações. A troca foi bloqueada.",
  invalid_or_unapproved_knowledge_document:
    "Revise o documento: IDs únicos, fontes, políticas relacionadas e validação técnica são obrigatórios.",
  knowledge_revision_conflict:
    "A versão publicada mudou. Recarregue o Knowledge e confira as alterações antes de publicar.",
  draft_parent_is_no_longer_active:
    "Este rascunho foi criado sobre outra versão. Reconcile as alterações com a versão publicada.",
  unresolved_source_conflicts:
    "Existem conflitos entre fontes sem resolução registrada. Revise antes de publicar.",
  explicit_bounded_private_authorization_required:
    "A nova janela exige a autorização explícita de teste privado, incluindo a limitação de restauração conjunta.",
  private_test_resume_required:
    "A conta precisa ser revalidada antes da ativação.",
  configure_OPENAI_API_KEY_in_private_env:
    "A credencial OpenAI não está configurada no backend privado.",
  local_service_operation_failed:
    "Não foi possível concluir a operação local dos serviços. Os controles permanecem fechados.",
  backend_start_failed:
    "O backend não iniciou. Confira as ocorrências operacionais; as sessões foram preservadas.",
  activation_cancelled_by_operator:
    "A ativação foi cancelada por uma pausa ou desligamento emergencial.",
  source_safety_integrity_failed:
    "A integridade dos registros anteriores precisa de verificação. A operação foi bloqueada.",
  safety_integrity_failed:
    "A verificação dos registros falhou. A Lívia permanece bloqueada até a reconciliação.",
  unknown_delivery_requires_reconciliation:
    "Há envio com resultado desconhecido. É necessário reconciliar a evidência antes de uma nova janela.",
  handoff_episode_conflict:
    "O encaminhamento mudou ou existe envio pendente. Atualize e revise a conversa antes de encerrar.",
  causal_acceptance_receipt_required:
    "Não existe confirmação original verificável deste envio. O bloqueio permanece, sem reenvio.",
  causal_acceptance_message_not_found:
    "A confirmação não foi encontrada no histórico recente do WhatsApp. O bloqueio permanece, sem reenvio.",
  reconciliation_evidence_unverified:
    "Os dados do provedor não comprovaram o envio original. Nenhuma mensagem foi reenviada.",
  local_usage_unverified:
    "Não foi possível validar o consumo acumulado no journal, ledger e testemunha locais. Os registros foram preservados.",
  conversation_metrics_unavailable:
    "O histórico de consumo do modelo está indisponível. Valores desconhecidos não representam consumo zero.",
  explicit_persistent_scope_authorization_required:
    "A política persistente exige confirmar esta conta, os tetos cumulativos e o risco de restauração conjunta.",
  invalid_persistent_policy_caps:
    "Os tetos devem ser inteiros, respeitar os máximos técnicos e cobrir todo consumo anterior. Atualize o painel e revise os valores.",
  persistent_policy_revision_conflict:
    "Os controles mudaram durante a autorização. Atualize e revise o estado antes de autorizar novamente.",
  persistent_policy_requires_explicit_reauthorization:
    "Este escopo possui política persistente. Para mudar seus tetos, selecione a opção persistente e autorize explicitamente.",
  emergency_requires_new_explicit_window:
    "A emergência revogou a autorização anterior. É necessário um novo aceite explícito de escopo e limites.",
};
function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined && text !== null) n.textContent = String(text);
  if (cls) n.className = cls;
  return n;
}
function button(text, fn, cls) {
  const b = node("button", text, cls);
  b.type = "button";
  b.addEventListener("click", fn);
  return b;
}
function date(value) {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(+d)
    ? ""
    : new Intl.DateTimeFormat("pt-BR", {
        dateStyle: "short",
        timeStyle: "short",
        timeZone: "America/Sao_Paulo",
      }).format(d);
}
function number(value) {
  return new Intl.NumberFormat("pt-BR").format(value || 0);
}
function codeMessage(code) {
  return (
    errors[code] ||
    errors[String(code).replaceAll("-", "_")] ||
    "Operação não concluída. Código: " + code
  );
}
function notice(text, error = false) {
  $("notice").textContent = text;
  $("notice").className = "notice" + (error ? " error" : "");
  $("notice").hidden = false;
}
async function api(path, data) {
  const response = await fetch(path, {
    method: data === undefined ? "GET" : "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers:
      data === undefined
        ? {}
        : { "Content-Type": "application/json", "X-Livia-CSRF": state.csrf },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const value = await response.json();
  if (!response.ok) {
    if (response.status === 401) showLogin();
    throw new Error(value.error || value.detail || "request_failed");
  }
  return value;
}
async function work(label, fn) {
  state.busy++;
  $("busy-label").textContent = label;
  $("busy").hidden = false;
  try {
    return await fn();
  } catch (e) {
    notice(codeMessage(e.message), true);
    return null;
  } finally {
    state.busy--;
    $("busy").hidden = state.busy === 0;
  }
}
function showLogin(message) {
  $("application").hidden = true;
  $("login").hidden = false;
  if (message) $("login-message").textContent = message;
  clearQR();
}
async function login() {
  const fragment = new URLSearchParams(location.hash.slice(1));
  const code = fragment.get("login");
  if (code) {
    history.replaceState(null, "", location.pathname);
    try {
      state.csrf = (await api("/admin/login", { code })).csrf;
    } catch {
      showLogin(
        "O acesso temporário expirou. Abra novamente pelo aplicativo Lívia Operação.",
      );
      return;
    }
  } else {
    try {
      state.csrf = (await api("/admin/session")).csrf;
    } catch {
      showLogin();
      return;
    }
  }
  $("login").hidden = true;
  $("application").hidden = false;
  await refresh();
}
function setBadge(id, text, tone = "neutral") {
  $(id).textContent = text;
  $(id).className = "badge " + tone;
}
function clearQR() {
  if (state.qrUrl) URL.revokeObjectURL(state.qrUrl);
  state.qrUrl = null;
  $("qr-image").removeAttribute("src");
  $("qr-image").hidden = true;
  $("qr-placeholder").hidden = false;
}
async function loadQR() {
  if (document.hidden || state.summary?.connection.status !== "SCAN_QR_CODE")
    return;
  try {
    const r = await fetch("/admin/qr", {
      credentials: "same-origin",
      cache: "no-store",
    });
    if (!r.ok) return;
    const blob = await r.blob();
    const old = state.qrUrl;
    state.qrUrl = URL.createObjectURL(blob);
    $("qr-image").src = state.qrUrl;
    $("qr-image").hidden = false;
    $("qr-placeholder").hidden = true;
    if (old) URL.revokeObjectURL(old);
  } catch {
    /* Next poll can request a fresh QR. */
  }
}
function activity(id, item, empty) {
  $(id).textContent = item?.body || empty;
  $(id + "-at").textContent = item
    ? date(item.at) +
      (item.delivery
        ? " · " + (deliveryNames[item.delivery] || item.delivery)
        : "")
    : "";
}
function renderSummary(s) {
  state.summary = s;
  const selected = s.provider_management?.selected || "waha";
  $("provider-select").value = selected;
  $("provider-description").textContent = selected === "ycloud"
    ? "API oficial YCloud selecionada. WhatsApp Business preservado no celular. Atendimento restrito aos contatos autorizados."
    : "Somente um provedor pode responder por vez. A troca exige pausa e diagnóstico da conta.";
  for (const action of ["reconnect", "disconnect"]) {
    document.querySelectorAll('[data-action="' + action + '"]').forEach(b => {
      b.disabled = selected === "ycloud";
    });
  }
  $("operation-mode").disabled = selected === "ycloud";
  $("operation-mode").querySelector('[value="private"]').textContent = "Teste privado no WhatsApp";
  $("participant-label-text").textContent = "WhatsApp autorizado para o teste";
  $("commercial-heading").textContent = "Operação comercial supervisionada";
  $("open-activation").textContent = "Ativar Lívia";
  $("open-activation").disabled = false;
  const consentScopeKey = [s.scope, s.operation_revision].join("|");
  if (consentScopeKey !== state.consentScopeKey) $("risk-ack").checked = false;
  state.consentScopeKey = consentScopeKey;
  const connected = s.connection.status === "WORKING";
  const status = {
    STOPPED: "Desconectado",
    STARTING: "Conectando",
    SCAN_QR_CODE: "Aguardando leitura do QR",
    WORKING: "WhatsApp conectado",
    FAILED: "Conexão interrompida",
    UNAVAILABLE: "Provedor indisponível",
    UNVERIFIED: "Conexão ainda não verificada",
  };
  setBadge(
    "connection-badge",
    status[s.connection.status] || s.connection.status,
    connected ? "good" : s.connection.status === "FAILED" ? "bad" : "neutral",
  );
  setBadge(
    "backend-badge",
    s.backend
      ? "Backend disponível"
      : s.backend_available
        ? "Backend disponível · não pronto"
        : "Backend indisponível",
    s.backend ? "good" : "neutral",
  );
  $("livia-state").textContent = s.active
    ? "A Lívia está atendendo."
    : connected
      ? "WhatsApp conectado. Lívia pausada."
      : "Vamos preparar o atendimento.";
  $("state-description").textContent = s.active
    ? s.mode === "supervised"
      ? s.persistent_policy
        ? "Comercial supervisionado local com autorização persistente, tetos cumulativos e risco residual de restauração conjunta."
        : "Comercial supervisionado temporário: somente conversas individuais iniciadas pelos clientes."
      : "Teste privado ativo dentro da janela e dos limites autorizados."
    : connected
      ? "Confira a identidade e o escopo antes de ativar as respostas."
      : "Conecte o WhatsApp e confira a conta antes de ativar as respostas.";
  $("phone-label").textContent =
    s.connection.number || "Número ainda não identificado";
  $("provider-label").textContent =
    "Provedor " +
    s.provider +
    " · " +
    (s.connection.identity_verified
      ? "identidade verificada"
      : "identidade pendente");
  $("primary-connect").hidden = connected;
  $("open-activation").hidden = !connected || s.active;
  $("qr-area").hidden = !["STARTING", "SCAN_QR_CODE"].includes(
    s.connection.status,
  );
  if (s.connection.status !== "SCAN_QR_CODE") clearQR();
  else loadQR();
  const scopeKey = [s.connection.expected_number, s.participant, s.mode].join(
    "|",
  );
  if (!state.scopeEdited && state.scopeKey !== scopeKey) {
    $("expected-phone").value = s.connection.expected_number || "";
    $("test-participant").value = s.participant || "";
    $("operation-mode").value = s.mode;
    $("supervised-risk-ack").checked = !!s.commercial_risk_exception;
    state.scopeKey = scopeKey;
    modeDescription();
  }
  $("commercial-state").textContent = s.persistent_policy
    ? "Política local persistente registrada com aceite explícito do risco residual. Tetos acumulados e revogação permanecem ativos; AUD-01/AR-02 continuam abertos."
    : s.commercial_risk_exception
    ? "Exceção temporária autorizada: atendimento individual iniciado pelos clientes, com supervisão, limites acumulados e risco de restauração conjunta registrado. AUD-01/AR-02 permanecem abertos."
    : "A operação comercial exige autoridade independente ou aceite explícito da exceção temporária, com escopo e limites registrados.";
  $("activation-title").textContent =
    s.mode === "supervised"
      ? "Ativar comercial supervisionado"
      : "Ativar teste privado";
  $("activation-description").textContent =
    s.mode === "supervised"
      ? "A Lívia responderá somente a clientes que iniciarem conversas individuais no WhatsApp do salão. A equipe deve supervisionar e pausar a conversa antes de assumir manualmente."
      : "A Lívia responderá apenas ao contato de teste confirmado, pelo WhatsApp verdadeiro.";
  $("activation-consent").textContent =
    s.mode === "supervised"
      ? "Autorizo uma hora de atendimento comercial supervisionado, dentro dos limites acumulados, e aceito especificamente a limitação de restauração conjunta acima. Sem disparos ou mensagens espontâneas."
      : "Autorizo uma hora de teste privado com esse contato e aceito especificamente a limitação de restauração conjunta acima.";
  activity("last-inbound", s.last_inbound,
    s.conversation_records_available === false ? "Histórico indisponível." : "Nenhuma mensagem registrada.");
  activity("last-reply", s.last_reply,
    s.conversation_records_available === false ? "Histórico indisponível." : "Nenhuma resposta registrada.");
  activity("last-delivered", s.last_delivered,
    s.conversation_records_available === false ? "Histórico indisponível." : "Nenhuma entrega confirmada.");
  $("usage-calls").textContent =
    s.calls_reserved == null ? "Não verificado" : s.calls_reserved;
  $("usage-progress").hidden = s.calls_reserved == null;
  if (s.calls_reserved != null) $("usage-progress").value = s.calls_reserved;
  $("usage-tokens").textContent =
    s.usage?.input_tokens == null || s.usage?.output_tokens == null
      ? "Não verificado"
      : number(s.usage.input_tokens + s.usage.output_tokens);
  $("usage-cost").textContent =
    s.cost_reservation_microusd == null
      ? "Não verificado"
      : new Intl.NumberFormat("pt-BR", {
          style: "currency",
          currency: "USD",
        }).format((s.cost_reservation_microusd || 0) / 1e6);
  $("knowledge-pill").textContent = "Knowledge v" + s.knowledge_version;
  const diagnostics = s.operation_diagnostics;
  const limits = diagnostics?.limits;
  $("usage-call-cap").textContent = "chamadas reservadas de " + (limits?.calls?.maximum ?? 20);
  $("usage-progress").max = limits?.calls?.maximum ?? 20;
  $("usage-limit-description").textContent = "Reserva conservadora pela tabela versionada do projeto; faturamento não reconciliado. Tetos acumulados: " +
    number(limits?.tokens?.maximum ?? 500000) + " tokens e " + new Intl.NumberFormat("pt-BR", {
      style: "currency", currency: "USD",
    }).format((limits?.reserved_microusd?.maximum ?? 1000000) / 1e6) + " reservados.";
  const remaining = (name) => limits?.[name]?.remaining == null
    ? "não verificado" : number(limits[name].remaining);
  $("usage-remaining").textContent = limits
    ? "Saldo dos limites acumulados: " + remaining("calls") + " chamadas, " +
      remaining("intents") + " intenções e " + remaining("tokens") + " tokens reserváveis."
    : "Limites restantes não verificados.";
  $("usage-financial-remaining").textContent = limits?.reserved_microusd?.remaining == null
    ? "Saldo financeiro reservado não verificado."
    : "Saldo de reserva: " + new Intl.NumberFormat("pt-BR", {
      style: "currency", currency: "USD",
    }).format(limits.reserved_microusd.remaining / 1e6) + " de reserva disponível. Não representa faturamento.";
  $("operation-blockers").replaceChildren(
    ...(diagnostics?.blockers || []).map((b) => node("li", b.message)),
  );
  const monthly = s.monthly_ai_budget;
  const reais = (amount) => amount == null ? "não verificado" : new Intl.NumberFormat("pt-BR", {
    style: "currency", currency: "BRL",
  }).format(amount / 1e6);
  $("monthly-budget-state").textContent = monthly
    ? monthly.period + ": " + reais(monthly.reserved_microbrl) + " comprometidos de " +
      reais(monthly.limit_microbrl) + ". Saldo " + reais(monthly.remaining_microbrl) +
      (monthly.released_microbrl == null ? "" : ". Sobra liberada: " + reais(monthly.released_microbrl) +
        ". Consumo confirmado estimado: " + reais(monthly.confirmed_estimated_microbrl) +
        (monthly.pending_usage_settlements ? ". Conciliações pendentes: " + monthly.pending_usage_settlements : "")) +
      ". Conversão conservadora R$10/US$ + 20%; cobrança efetiva ainda não reconciliada." +
      (monthly.block_reason ? " " + (errors[monthly.block_reason] || "Novas chamadas bloqueadas; confira as pendências.") : "")
    : "Teto mensal de R$50 ainda não configurado neste ambiente.";
  $("configure-monthly-budget").disabled = !s.paused || !s.backend_available ||
    !s.persistent_policy || s.persistent_policy.revoked;
  $("operation-diagnostics").hidden = !(diagnostics?.blockers || []).length;
  $("continuous-requirements").replaceChildren(
    ...(s.continuous_operation?.requirements || []).map((r) => node("li", r.message)),
  );
  $("continuous-state").textContent = s.persistent_policy
    ? s.persistent_policy.revoked ? "Política persistente revogada" : "Política persistente local autorizada"
    : "Operação persistente local preparada";
  $("continuous-description").textContent = s.persistent_policy
    ? "Autorização local com tetos acumulados, sem expiração horária. Boot permanece pausado e cada tentativa tem prazo curto. AUD-01/AR-02 continuam abertos: não há proteção comprovada contra restauração conjunta."
    : "A opção persistente exige aceite explícito da conta, dos tetos totais e do risco residual. Instalar esta opção não autoriza ativá-la.";
  $("persistent-scope").textContent = "Conta: " + (s.connection.expected_number || "não verificada") + ". Somente clientes que iniciam conversas individuais.";
  $("persistent-usage").textContent = "Consumo anterior: " + (s.calls_reserved == null ? "não verificado" : number(s.calls_reserved)) +
    " chamadas; " + (s.token_reservation == null ? "não verificado" : number(s.token_reservation)) + " tokens reservados; " +
    (s.test_intents == null ? "não verificado" : number(s.test_intents)) + " intenções.";
  $("window-state").textContent =
    s.persistent_policy
      ? s.persistent_policy.revoked ? "Política persistente revogada." : "Política local sem expiração horária; tetos acumulados preservados."
      : s.test_expires_at && s.test_expires_at > Date.now()
      ? "Janela autorizada até " + date(s.test_expires_at)
      : "Nenhuma janela de teste vigente.";
  $("errors-list").replaceChildren(
    ...(s.errors || []).map((e) => node("li", codeMessage(e))),
  );
  $("errors-panel").hidden = !(s.errors || []).length;
  $("last-refresh").textContent =
    "Atualizado às " +
    new Intl.DateTimeFormat("pt-BR", {
      timeStyle: "short",
      timeZone: "America/Sao_Paulo",
    }).format(new Date());
  if (
    connected &&
    !s.connection.identity_verified &&
    !state.verifiedAfterPair &&
    !state.busy
  ) {
    state.verifiedAfterPair = true;
    runAction("test");
  }
  if (!connected) state.verifiedAfterPair = false;
  authorizationDescription();
  if (s.provider === "YCloud") renderYCloudAuthorization(s);
}

function renderYCloudAuthorization(s) {
  const commercial = s.audience === "customer_initiated";
  const states = {
    idle: ["A Lívia está disponível, aguardando mensagens.", "Atendimento autorizado no escopo atual."],
    active: ["A Lívia está atendendo.", "Há uma resposta em preparação ou entrega."],
    generating: ["A Lívia está preparando uma resposta.", "Geração em andamento. Aguarde a conclusão; não é uma pausa."],
    manual_pause: ["A Lívia está pausada.", "Pausa registrada pelo operador ou pela inicialização."],
    operational_failure: ["A Lívia precisa de uma verificação.", "Há uma pendência operacional. Confira os bloqueios antes de retomar."],
    budget_exhausted: ["Novas gerações bloqueadas pelo orçamento.", "As reservas foram preservadas. Confira o saldo e os limites mensais."],
    uncertain_delivery: ["Há uma entrega com resultado incerto.", "Não reenvie. Consulte a reconciliação e preserve o bloqueio."],
    human_handoff: ["Há conversas com a equipe.", "Essas conversas permanecem pausadas até a retomada individual."],
    connection_lost: ["A conexão com a YCloud precisa de verificação.", "O backend está disponível; a última verificação da conta falhou."],
    authorization_blocked: ["O atendimento está bloqueado.", "Confira a política, a janela e os controles operacionais."],
  };
  const observed = states[s.operational_state];
  if (observed) {
    $("livia-state").textContent = observed[0];
    $("state-description").textContent = observed[1];
  }
  $("open-activation").hidden = !s.paused || s.generation_in_progress || s.executor_failure;
  const d = s.connection_diagnostics || {};
  const observations = [
    ["Backend", s.backend_available], ["Conta YCloud autenticada", d.ycloud_authenticated],
    ["Número comercial validado", d.business_number_validated],
    ["Webhook público", d.webhook_public_available], ["Cloudflare", d.cloudflare_available],
    ["OpenAI disponível", d.openai_available], ["Atendimento autorizado", d.attendance_authorized],
  ];
  $("connection-diagnostics").hidden = false;
  $("connection-diagnostics").textContent = observations.map(([label, value]) =>
    label + ": " + (value === true ? "confirmado" : value === false ? "não disponível" : "não verificado")
  ).join(" · ") + ". Testar conexão atualiza a observação da conta por 60 segundos.";
  $("audit-state-title").textContent = "AR-02 concluído · risco AUD-01 aceito";
  $("audit-state-description").textContent = "Cada envio exige autorização vinculada à mensagem e de uso único. O proprietário aceitou o risco de restauração conjunta; a independência administrativa permanece pendente.";
  if (s.operation_mode !== "continuous") return;
  $("provider-description").textContent = commercial
    ? "API oficial YCloud. Atendimento comercial às clientes que iniciarem contato. WhatsApp Business preservado no celular."
    : "API oficial YCloud. WhatsApp Business preservado no celular. Atendimento contínuo restrito aos contatos autorizados.";
  $("operation-mode").querySelector('[value="private"]').textContent = commercial ? "Atendimento comercial" : "Contatos autorizados";
  $("participant-label-text").textContent = "WhatsApp autorizado para atendimento";
  $("mode-description").textContent = commercial ? "Novas clientes podem iniciar atendimento. Pausas individuais e opt-out continuam válidos." : "Lista de contatos preservada, com autorização contínua e orçamento mensal.";
  $("commercial-heading").textContent = "Autorização do atendimento";
  const monthly = s.monthly_ai_budget;
  const policy = s.persistent_policy;
  const revoked = policy?.revoked;
  if (!observed) $("state-description").textContent = "Confira o estado operacional antes de retomar.";
  $("commercial-state").textContent = (commercial ? "Atendimento comercial autorizado para entradas de clientes. " : "Escopo restrito aos contatos já autorizados. ") + "Teto de IA: R$50 por mês. AR-02 concluído; risco AUD-01 aceito pelo proprietário.";
  $("open-activation").textContent = "Retomar Lívia";
  $("open-activation").disabled = !s.continuous_policy_ready || !monthly?.available;
  $("usage-call-cap").textContent = "chamadas históricas · " + (monthly?.models_reserved ?? "não verificado") + " de 1.000 neste mês";
  $("usage-progress").max = 1000;
  $("usage-progress").value = monthly?.models_reserved ?? 0;
  $("usage-limit-description").textContent = "Limites mensais: R$50 de IA, até 1.000 chamadas e 1.000 respostas. O consumo confirmado libera a sobra da reserva; uso incerto conserva a reserva integral. O histórico permanece registrado.";
  $("usage-remaining").textContent = monthly ? "Trava mensal: " + monthly.models_reserved + " de 1.000 chamadas. O saldo financeiro é verificado antes de cada chamada." : "Orçamento mensal ainda não configurado.";
  $("usage-financial-remaining").textContent = monthly ? "Saldo de reserva mensal: " + new Intl.NumberFormat("pt-BR",{style:"currency",currency:"BRL"}).format(monthly.remaining_microbrl/1e6) : "Saldo mensal não verificado.";
  $("continuous-state").textContent = revoked ? "Política contínua revogada" : policy ? "Política contínua registrada" : "Política contínua pendente";
  $("continuous-description").textContent = "Autorização sem prazo horário, com orçamento mensal e lista de contatos preservada. Reiniciar mantém a operação pausada.";
  $("window-state").textContent = policy ? revoked ? "Política revogada pela emergência." : "Sem vencimento horário. Perfil de preços válido até " + date(policy.monthly_budget.valid_until) + "." : "Aguardando configuração da política contínua.";
}
async function refresh() {
  if (state.refreshing || !state.csrf) return;
  state.refreshing = true;
  try {
    renderSummary(await api("/admin/summary"));
    if (state.view === "conversations") await loadConversations();
  } catch (e) {
    if (e.message !== "administrative_session_required")
      notice(codeMessage(e.message), true);
  } finally {
    state.refreshing = false;
  }
}
async function runAction(action, data = {}) {
  if (["activate", "resume"].includes(action)) data = {
    ...data, operation_revision: state.summary?.operation_revision,
    confirmed_scope: state.summary?.scope,
  };
  return work(
    action === "test"
      ? "Verificando conta e backend…"
      : "Aplicando controle do WhatsApp…",
    async () => {
      const result = await api("/admin/action/" + action, data);
      if (["activate", "resume"].includes(action))
        $("activation-dialog").close();
      notice(
        {
          connect: "Conexão solicitada. Escaneie o QR quando aparecer.",
          reconnect: "Reconexão solicitada. A Lívia permanece pausada.",
          disconnect: "Sessão do WhatsApp parada. Pareamento preservado.",
          pause: "Lívia pausada. O WhatsApp continua pareado.",
          emergency:
            "Desligamento emergencial aplicado. Um envio já em trânsito ainda pode concluir.",
          test: "Identidade e backend verificados. A ativação continua sob seu controle.",
          activate: "Lívia ativada no escopo autorizado.",
          resume: state.summary?.operation_mode === "continuous" ? "Política contínua retomada." : "Janela autorizada retomada.",
        }[action],
      );
      await refresh();
      return result;
    },
  );
}
async function view(name) {
  state.view = name;
  for (const id of ["overview", "conversations", "intelligence"])
    $(id).hidden = id !== name;
  document
    .querySelectorAll(".nav")
    .forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  $("page-title").textContent = {
    overview: "Atendimento",
    conversations: "Conversas reais",
    intelligence: "Inteligência da Lívia",
  }[name];
  if (name === "intelligence" && !state.knowledge) await loadKnowledge();
  if (name === "conversations")
    await work("Carregando conversas…", loadConversations);
}
function intelTab(name) {
  document
    .querySelectorAll(".intel-tab")
    .forEach((t) => (t.hidden = t.id !== name + "-tab"));
  document
    .querySelectorAll("[data-intel]")
    .forEach((b) =>
      b.setAttribute("aria-selected", String(b.dataset.intel === name)),
    );
  if (name === "imports") loadImports();
}
function dirty() {
  state.dirty = true;
  $("draft-status").textContent = "Alterações locais aguardando salvamento.";
}
async function loadKnowledge() {
  const data = await api("/admin/knowledge");
  state.knowledge = data;
  state.base = data.active.id;
  state.editor = structuredClone(data.active.document);
  state.dirty = false;
  $("active-version-label").textContent = "Publicada v" + data.active.id;
  $("draft-status").textContent = "Nenhuma alteração pendente.";
  renderFacts();
  renderPersonality();
  renderVersions();
}
function renderFacts() {
  const q = $("fact-search").value.toLocaleLowerCase("pt-BR");
  const facts = state.editor.facts.filter((f) =>
    (f.statement + " " + f.topic + " " + f.id)
      .toLocaleLowerCase("pt-BR")
      .includes(q),
  );
  $("fact-count").textContent = facts.length + " fatos";
  $("facts-list").replaceChildren(
    ...facts.map((f) => {
      const card = node("article", null, "panel fact-card"),
        content = node("div"),
        meta = node("div", null, "fact-meta");
      meta.append(
        node("span", categoryNames[f.category] || f.category),
        node(
          "span",
          f.status === "approved" ? "Aprovado" : "Pendente de revisão",
          "badge " + (f.status === "approved" ? "good" : "neutral"),
        ),
        node("span", f.id),
      );
      content.append(
        meta,
        node("p", f.statement),
        node("small", "Fonte: " + f.source),
        node(
          "small",
          f.status === "approved"
            ? "Aprovado por " + f.approved_by + " · " + f.reviewed_at
            : "Publicação exige aprovação explícita.",
        ),
      );
      card.append(
        content,
        button("Editar", () => editFact(f)),
      );
      return card;
    }),
  );
}
function editFact(f = null) {
  $("fact-form").reset();
  $("fact-id").value = f?.id || "";
  $("fact-id").readOnly = !!f;
  $("fact-category").value = f?.category || "service";
  $("fact-type").value = f?.fact_type || "operational_commercial";
  $("fact-topic").value = f?.topic || "";
  $("fact-statement").value = f?.statement || "";
  $("fact-source").value = f?.source || "";
  $("fact-consultation").checked = !!f?.requires_human_consultation;
  $("fact-policies").value = (f?.mandatory_policy_ids || []).join(", ");
  $("validator-joelma").checked = f?.validated_by?.includes("Joelma") || false;
  $("validator-rogerio").checked =
    f?.validated_by?.includes("Rogério") || false;
  factFields();
  $("fact-dialog").showModal();
}
function factFields() {
  $("technical-validation").hidden = $("fact-type").value !== "technical";
  $("fact-policies-label").hidden = $("fact-category").value !== "service";
  $("fact-consultation").parentElement.hidden =
    $("fact-category").value !== "service";
}
function renderPersonality() {
  const p = state.editor.personality;
  $("persona-tone").value = p.tone;
  $("persona-emojis").value = p.emojis;
  $("persona-length").value = p.length;
  $("persona-price-style").value = p.price_style || "catalog";
  $("persona-response-mode").value = p.response_mode || "constrained";
  $("persona-strategy").value = p.strategy;
  $("persona-expressions").value = p.expressions;
  renderExamples();
}
function readPersonality() {
  Object.assign(state.editor.personality, {
    tone: $("persona-tone").value,
    emojis: $("persona-emojis").value,
    length: $("persona-length").value,
    price_style: $("persona-price-style").value,
    response_mode: $("persona-response-mode").value,
    strategy: $("persona-strategy").value,
    expressions: $("persona-expressions").value,
  });
}
function renderExamples() {
  $("examples-list").replaceChildren(
    ...state.editor.personality.examples.map((ex, i) => {
      const row = node("div", null, "example-row"),
        a = node("label", "Cliente"),
        b = node("label", "Lívia"),
        input = node("textarea"),
        output = node("textarea");
      input.value = ex.customer;
      input.maxLength = 600;
      output.value = ex.response;
      output.maxLength = 800;
      input.addEventListener("input", () => {
        ex.customer = input.value;
        dirty();
      });
      output.addEventListener("input", () => {
        ex.response = output.value;
        dirty();
      });
      a.append(input);
      b.append(output);
      row.append(
        a,
        b,
        button(
          "Remover exemplo",
          () => {
            state.editor.personality.examples.splice(i, 1);
            dirty();
            renderExamples();
          },
          "quiet",
        ),
      );
      return row;
    }),
  );
}
async function saveKnowledge() {
  return work("Salvando versão de revisão…", async () => {
    readPersonality();
    const saved = await api("/admin/knowledge/save", {
      base: state.base,
      document: state.editor,
      note: "Edição pelo console",
      actor: "operador-local",
    });
    state.base = saved.id;
    state.editor = structuredClone(saved.document);
    state.dirty = false;
    state.knowledge = await api("/admin/knowledge");
    $("draft-status").textContent =
      "Rascunho v" + saved.id + " salvo. Ainda não publicado.";
    renderFacts();
    renderVersions();
    notice(
      "Versão v" +
        saved.id +
        " salva para revisão. O WhatsApp continua usando a versão publicada.",
    );
    await selectVersion(saved.id);
    intelTab("versions");
    return saved;
  });
}
function renderVersions() {
  const comparison = $("compare-against"), previous = comparison.value;
  comparison.replaceChildren(new Option("Versão publicada atual", ""),
    ...state.knowledge.versions.map((v) => new Option("Versão " + v.id, String(v.id))));
  if ([...comparison.options].some((o) => o.value === previous)) comparison.value = previous;
  $("versions-list").replaceChildren(
    ...state.knowledge.versions.map((v) => {
      const row = node("div", null, "version-row");
      row.append(
        button(
          "Versão " + v.id + (v.published ? " · publicada" : " · rascunho"),
          () => selectVersion(v.id),
        ),
        node("small", date(v.created_at)),
        node("small", v.note),
      );
      return row;
    }),
  );
}
async function selectVersion(id) {
  const against = $("compare-against").value;
  const data = await api("/admin/knowledge/" + id + (against ? "?against=" + against : ""));
  state.selectedVersion = data.snapshot;
  $("version-title").textContent =
    "Versão " +
    id +
    " · " +
    (data.snapshot.published ? "já publicada" : "em revisão");
  $("version-diff").textContent =
    data.diff || "Esta versão coincide com a versão " + data.compared_with + ".";
  $("approval-area").hidden = false;
  $("publish-confirm").checked = false;
  $("publish-version").hidden = data.snapshot.published;
  $("rollback-version").hidden =
    !data.snapshot.published || id === data.snapshot.active_version;
  $("pending-approvals").replaceChildren(
    ...data.snapshot.document.facts
      .filter((f) => f.status !== "approved")
      .map((f) => {
        const label = node("label", null, "checkbox"),
          input = node("input");
        input.type = "checkbox";
        input.dataset.approve = f.id;
        label.append(
          input,
          node("span", "Aprovar: " + f.statement + " (" + f.id + ")"),
        );
        return label;
      }),
    ...data.snapshot.document.conflicts.map((c) => {
      const div = node("div", null, "help-block"),
        label = node("label", null, "checkbox"),
        input = node("input"),
        text = node("textarea");
      input.type = "checkbox";
      input.checked = c.resolved;
      input.dataset.conflict = c.id;
      text.value = c.resolution;
      text.placeholder = "Registre a resolução e a fonte que prevalece.";
      text.maxLength = 1200;
      text.dataset.resolution = c.id;
      label.append(input, node("span", "Conflito revisado: " + c.description));
      div.append(label, text);
      return div;
    }),
  );
}
async function publish(rollback) {
  const selected = state.selectedVersion,
    actor = $("approval-actor").value.trim();
  if (!actor || !$("publish-confirm").checked) {
    notice(
      "Informe a pessoa responsável e confirme a revisão antes de publicar.",
      true,
    );
    return;
  }
  await work(
    rollback ? "Restaurando versão publicada…" : "Publicando versão aprovada…",
    async () => {
      let version = selected.id;
      const conflicts = structuredClone(selected.document.conflicts);
      if (conflicts.length) {
        for (const c of conflicts) {
          c.resolved = document.querySelector(
            "[data-conflict='" + CSS.escape(c.id) + "']",
          ).checked;
          c.resolution = document.querySelector(
            "[data-resolution='" + CSS.escape(c.id) + "']",
          ).value;
        }
        const doc = structuredClone(selected.document);
        doc.conflicts = conflicts;
        version = (
          await api("/admin/knowledge/save", {
            base: version,
            document: doc,
            actor,
            note: "Resolução de conflitos",
          })
        ).id;
      }
      const approve_ids = [
        ...document.querySelectorAll("[data-approve]:checked"),
      ].map((i) => i.dataset.approve);
      const result = await api("/admin/knowledge/publish", {
        version,
        revision: selected.revision,
        actor,
        approve_ids,
        rollback,
        confirmed: true,
      });
      await loadKnowledge();
      notice(
        "Versão " +
          result.id +
          " publicada. A Lívia está pausada; confira e retome quando desejar.",
      );
      await refresh();
    },
  );
}
async function loadImports() {
  try {
    const imports = await api("/admin/imports");
    $("imports-list").replaceChildren(
      ...imports.map((item) => {
        const section = node("section", null, "panel import-card");
        section.append(
          node("h3", "Importação · " + date(item.created_at)),
          node(
            "p",
            item.proposals.length +
              " propostas. Nenhuma publicação automática.",
            "muted",
          ),
        );
        for (const p of item.proposals) {
          const div = node("article", null, "proposal");
          div.append(
            node(
              "span",
              p.conflicts.length
                ? "Conflito para revisão"
                : p.kind === "confirmation"
                  ? "Confirmação vinculada à pergunta"
                  : "Proposta pendente",
              "badge",
            ),
            node("h3", p.question),
            node("p", p.answer),
            node("p", p.source, "source"),
          );
          if (p.related_fact_ids.length)
            div.append(
              node(
                "p",
                "Fatos relacionados: " + p.related_fact_ids.join(", "),
                "small muted",
              ),
            );
          for (const c of p.conflicts)
            div.append(
              node(
                "p",
                "Cadastro anterior (" + c.fact_id + "): " + c.previous,
                "help-block",
              ),
            );
          div.append(
            button("Preparar informação para revisão", () => {
              editFact({
                id: "tally-" + p.id.toLowerCase().replace(/[^a-z0-9-]/g, "-"),
                category: "policy",
                fact_type: "operational_commercial",
                topic: p.question,
                statement: p.kind === "confirmation" ? "" : p.answer,
                source: p.source,
                validated_by: [],
              });
              $("fact-id").readOnly = false;
            }),
          );
          section.append(div);
        }
        return section;
      }),
    );
    if (!imports.length)
      $("imports-list").append(
        node("p", "Nenhuma resposta importada neste ambiente.", "empty"),
      );
  } catch (e) {
    notice(codeMessage(e.message), true);
  }
}
async function loadConversations() {
  const rows = await api("/admin/conversations");
  $("conversation-list").replaceChildren(
    ...rows.map((c) => {
      const b = button(
        c.customer_address.replace("@c.us", "").replace("@lid", " · LID"),
        () => selectConversation(c.id),
        c.id === state.conversation ? "selected" : "",
      );
      b.append(
        node(
          "small",
          (c.handoff
            ? "Com a equipe"
            : c.paused
              ? "Pausada"
              : "Automação disponível") +
            " · " +
            c.messages +
            " mensagens",
        ),
        node("small", date(c.last_at)),
      );
      return b;
    }),
  );
  if (!rows.length)
    $("conversation-list").append(
      node("p", "Nenhuma conversa neste escopo.", "empty"),
    );
  if (state.conversation) await selectConversation(state.conversation, false);
  const pending = await api("/admin/reconciliation");
  $("reconciliation-panel").hidden = pending.length === 0;
  $("reconciliation-list").replaceChildren(
    ...pending.map((item) => {
      const row = node("div", null, "help-block");
      row.append(node("p", "Envio " + item.id + " · " + date(item.at)));
      row.append(
        node(
          "p",
          item.causal_receipt
            ? "Existe recibo original para verificar no WhatsApp."
            : "Sem recibo original de aceitação. Bloqueio preservado; não reenvie.",
        ),
      );
      if (item.causal_receipt)
        row.append(
          button("Verificar confirmação", () =>
            work("Verificando o envio original…", async () => {
              await api("/admin/reconciliation/" + item.id, {
                confirmed: true,
              });
              notice(
                "Envio original verificado. Nenhuma mensagem foi reenviada.",
              );
              await loadConversations();
            }),
          ),
        );
      if (item.provider === "ycloud" && item.state === "unknown" && item.possible_submission && item.reconcilable_identity) {
        const label = node("label", "ID original da mensagem na YCloud");
        const input = document.createElement("input");
        input.type = "text";
        input.maxLength = 200;
        input.autocomplete = "off";
        label.append(input);
        row.append(label, node("p", "Copie o ID do envio original na YCloud. A consulta deverá confirmar destinatário, texto e referência exatos. Ausência de prova mantém o bloqueio."));
        const verify = button("Consultar evidência do envio original", () =>
          work("Consultando evidência na YCloud…", async () => {
            await api("/admin/reconciliation/" + item.id, {
              confirmed: true, provider_message_id: input.value.trim(),
              control_revision: state.summary?.control_revision,
            });
            notice("Evidência conferida. Nenhuma mensagem foi reenviada; a pausa foi preservada.");
            await refresh();
            await loadConversations();
          }),
        );
        verify.disabled = !state.summary?.paused;
        row.append(verify, node("small", "A verificação exige pausa global local e externa."));
      }
      return row;
    }),
  );
}
async function selectConversation(id, scroll = true) {
  state.conversation = id;
  const data = await api("/admin/conversations/" + id);
  state.automation = data.automation;
  $("release-handoff").hidden = !data.automation.handoff_active;
  $("release-handoff").disabled =
    data.automation.unresolved_delivery || data.automation.in_flight_possible;
  $("pause-conversation").disabled = data.automation.paused;
  $("resume-conversation").disabled = !data.automation.paused;
  $("conversation-header").hidden = false;
  $("conversation-name").textContent = "Conversa no WhatsApp";
  $("conversation-state").textContent = [
    data.automation.paused ? "Pausada" : "Automação disponível",
    data.automation.handoff_active ? "Encaminhamento humano ativo" : "",
    data.automation.unresolved_delivery ? "Entrega exige reconciliação" : "",
    data.automation.in_flight_possible ? "Pode haver envio em trânsito" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  const fingerprint = JSON.stringify(data.messages);
  if (
    state.renderedConversation === id &&
    state.renderedMessages === fingerprint
  )
    return;
  state.renderedConversation = id;
  state.renderedMessages = fingerprint;
  const box = $("message-list"),
    oldScroll = box.scrollTop,
    nearBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
  const openDetails = new Set(
    [...box.querySelectorAll("article[data-message-id] details[open]")].map(
      (details) => details.closest("article").dataset.messageId,
    ),
  );
  box.replaceChildren(
    ...data.messages.map((m) => {
      const el = node("article", null, "message " + m.direction);
      el.dataset.messageId = String(m.id);
      el.append(node("p", m.body));
      const meta = node("div", null, "message-meta");
      meta.append(
        node("span", m.source === "human" ? "Equipe" : m.direction === "inbound" ? "Cliente" : "Lívia"),
        node("span", date(m.created_at)),
      );
      if (m.delivery)
        meta.append(node("span", deliveryNames[m.delivery] || m.delivery));
      if (m.latency_ms != null)
        meta.append(node("span", m.latency_ms + " ms · modelo"));
      el.append(meta);
      if (m.direction === "outbound" && m.source !== "human") {
        const details = node("details"),
          summary = node("summary", "Fatos, intenção e versão"),
          t = m.trace;
        details.open = openDetails.has(String(m.id));
        details.append(summary);
        details.append(node("p", "Modelo: " + (m.model || "não registrado") +
          (m.model_provider ? " · " + m.model_provider : "")));
        details.append(node("p", "Tokens observados: " +
          (m.input_tokens == null ? "não registrados" : number(m.input_tokens) + " entrada") +
          (m.output_tokens == null ? "" : " · " + number(m.output_tokens) + " saída")));
        details.append(node("p", m.estimated_cost_microusd == null
          ? "Custo por resposta não reconciliado. A reserva acumulada está em Atendimento."
          : "Custo estimado da resposta: " + new Intl.NumberFormat("pt-BR", { style: "currency", currency: "USD" }).format(m.estimated_cost_microusd / 1000000) +
            " · faturamento não reconciliado"));
        details.append(node("p", "Tentativas de envio: " +
          (m.delivery_attempts == null ? "não registradas" : number(m.delivery_attempts)) +
          (m.delivery_block_reason ? " · " + m.delivery_block_reason : "") +
          (m.status_conflict ? " · conflito de status; exige revisão" : "")));
        if (t) {
          details.append(
            node(
              "p",
              "Intenção: " + (t.intents.join(", ") || "não registrada"),
            ),
            node(
              "p",
              "Decisão: " +
                (t.decision === "human_handoff"
                  ? "Encaminhar à equipe"
                  : "Resposta preparada") +
                (t.reason ? " · " + t.reason : ""),
            ),
            node(
              "p",
              "Knowledge v" +
                t.knowledge_version +
                " · Personalidade v" +
                t.personality_version,
            ),
          );
          const unverified = t.factual_verification === "not_performed" || t.response_mode === "llm";
          details.append(node("p", unverified
            ? "Redação livre do modelo: sem certificação factual semântica. Confira valores, condições e serviços nas referências."
            : t.selected_facts ? "Fatos validados na resposta:" : "Referências registradas nesta resposta histórica:"));
          for (const f of (t.facts || []))
            details.append(node("p", f.statement + " · " + f.id));
          if (unverified && (t.model_declared_refs || []).length)
            details.append(node("p", "Referências declaradas pelo modelo (não comprovadas): " + t.model_declared_refs.join(", ")));
          if (t.selected_facts) {
            const candidates = node("details");
            candidates.append(node("summary", "Fatos de referência fornecidos ao modelo"));
            for (const f of t.selected_facts)
              candidates.append(node("p", f.statement + " · " + f.id));
            details.append(candidates);
          }
        } else
          details.append(
            node(
              "p",
              "Metadados não disponíveis para esta resposta histórica.",
            ),
          );
        el.append(
          details,
          button(
            "Avaliar resposta",
            () => {
              state.feedbackMessage = m.id;
              $("feedback-form").reset();
              renderReviewScores();
              $("feedback-dialog").showModal();
            },
            "text-button",
          ),
        );
      }
      return el;
    }),
  );
  if (scroll || nearBottom) box.scrollTop = box.scrollHeight;
  else box.scrollTop = oldScroll;
}
document
  .querySelectorAll("[data-view]")
  .forEach((b) => b.addEventListener("click", () => view(b.dataset.view)));
document
  .querySelectorAll("[data-intel]")
  .forEach((b) => b.addEventListener("click", () => intelTab(b.dataset.intel)));
document
  .querySelectorAll("[data-close]")
  .forEach((b) =>
    b.addEventListener("click", () => $(b.dataset.close).close()),
  );
document
  .querySelectorAll("[data-action]")
  .forEach((b) =>
    b.addEventListener("click", () => runAction(b.dataset.action)),
  );
$("open-activation").addEventListener("click", () => {
  if (state.summary?.provider === "YCloud" && state.summary?.operation_mode === "continuous") {
    return runAction("resume");
  }
  $("risk-ack").checked = false;
  if (state.summary?.persistent_policy) $("authorization-type").value = "persistent";
  authorizationDescription();
  $("activation-dialog").showModal();
});
function authorizationDescription() {
  const persistent = $("authorization-type").value === "persistent";
  $("persistent-policy-form").hidden = !persistent;
  $("window-limit-description").hidden = persistent;
  $("activation-consent").textContent = persistent
    ? "Autorizo a política local persistente para a conta e os tetos totais acima. Aceito especificamente que a restauração conjunta de banco, journal e ledger pode perder revogações, consumo e tentativas de envio. Não há custódia independente; AUD-01/AR-02 permanecem abertos. Sem disparos."
    : state.summary?.mode === "supervised"
      ? "Autorizo uma hora de atendimento comercial supervisionado, dentro dos limites acumulados, e aceito especificamente a limitação de restauração conjunta acima. Sem disparos ou mensagens espontâneas."
      : "Autorizo uma hora de teste privado com esse contato e aceito especificamente a limitação de restauração conjunta acima.";
  $("confirm-activation").textContent = persistent
    ? "Autorizar política e manter pausada" : "Autorizar janela e ativar";
  $("confirm-activation").disabled = persistent && state.summary?.mode !== "supervised";
}
$("authorization-type").addEventListener("change", () => {
  $("risk-ack").checked = false;
  authorizationDescription();
});
for (const id of ["policy-calls", "policy-tokens", "policy-usd", "policy-intents"])
  $(id).addEventListener("input", () => { $("risk-ack").checked = false; });
$("confirm-activation").addEventListener("click", () => {
  if (!$("risk-ack").checked) {
    notice(
      "A autorização exige o aceite explícito do escopo, limites e risco apresentados.",
      true,
    );
    return;
  }
  if ($("authorization-type").value === "persistent") {
    const ids = ["policy-calls", "policy-tokens", "policy-usd", "policy-intents"];
    if (ids.some((id) => !$(id).reportValidity())) return;
    return work("Registrando política local persistente…", async () => {
      await api("/admin/persistent-policy", {
        confirmed: true, confirmed_scope: state.summary?.scope,
        operation_revision: state.summary?.operation_revision,
        acknowledge_joint_rollback: true, persistent_operation_authorized: true,
        caps: {calls: Number($("policy-calls").value), tokens: Number($("policy-tokens").value),
          microusd: Math.round(Number($("policy-usd").value) * 1e6), intents: Number($("policy-intents").value)},
      });
      $("risk-ack").checked = false;
      notice("Política registrada com os tetos totais aprovados. A Lívia continua pausada. Use Retomar autorização vigente para iniciar.");
      await refresh();
    });
  }
  runAction("activate", {
    authorize_window: true,
    acknowledge_joint_rollback: true,
  });
});
$("scope-form").addEventListener("submit", (e) => {
  e.preventDefault();
  work("Preservando registros e configurando o escopo…", async () => {
    await api("/admin/configure", {
      phone: $("expected-phone").value.trim(),
      participant: $("test-participant").value.trim(),
      mode: $("operation-mode").value,
      confirmed: true,
      acknowledge_joint_rollback: $("supervised-risk-ack").checked,
    });
    state.scopeEdited = false;
    state.scopeKey = null;
    notice(
      "Conta e escopo configurados. O consumo acumulado foi preservado. Conecte e teste antes de ativar.",
    );
    await refresh();
  });
});
function modeDescription() {
  const supervised = $("operation-mode").value === "supervised";
  $("mode-description").textContent = supervised
    ? "Comercial supervisionado: somente clientes que iniciaram conversas individuais, com limite acumulado de 20 chamadas e janela de até uma hora. Nenhum disparo ou envio espontâneo."
    : "Teste privado com um contato autorizado e limites acumulados preservados.";
  $("supervised-risk-line").hidden = !supervised;
  $("participant-label").hidden = supervised;
  $("test-participant").required = !supervised;
}
$("scope-form").addEventListener("input", () => {
  state.scopeEdited = true;
});
$("operation-mode").addEventListener("change", () => {
  state.scopeEdited = true;
  modeDescription();
});
$("logout").addEventListener("click", async () => {
  await api("/admin/logout", {});
  state.csrf = "";
  showLogin();
});
$("add-fact").addEventListener("click", () => editFact());
$("fact-category").addEventListener("change", factFields);
$("fact-type").addEventListener("change", factFields);
$("fact-search").addEventListener("input", renderFacts);
$("fact-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const id = $("fact-id").value.trim(),
    original = state.editor.facts.find((f) => f.id === id),
    isService = $("fact-category").value === "service",
    technical = $("fact-type").value === "technical";
  const fact = {
    ...(original || {}),
    id,
    category: $("fact-category").value,
    fact_type: $("fact-type").value,
    topic: $("fact-topic").value.trim(),
    statement: $("fact-statement").value.trim(),
    source: $("fact-source").value.trim(),
    status: "pending",
    reviewed_at: new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Sao_Paulo",
    }).format(new Date()),
    approved_by: null,
    validated_by: technical
      ? [
          ...($("validator-joelma").checked ? ["Joelma"] : []),
          ...($("validator-rogerio").checked ? ["Rogério"] : []),
        ]
      : [],
    requires_human_consultation: isService && $("fact-consultation").checked,
    mandatory_policy_ids: isService
      ? $("fact-policies")
          .value.split(",")
          .map((x) => x.trim())
          .filter(Boolean)
      : [],
  };
  const index = state.editor.facts.findIndex((f) => f.id === id);
  if (index < 0) state.editor.facts.push(fact);
  else state.editor.facts[index] = fact;
  dirty();
  renderFacts();
  $("fact-dialog").close();
  notice(
    "Informação adicionada ao rascunho. Salve e aprove a versão antes de usar no WhatsApp.",
  );
});
document
  .querySelectorAll(".save-knowledge")
  .forEach((b) => b.addEventListener("click", saveKnowledge));
for (const id of [
  "persona-tone",
  "persona-emojis",
  "persona-length",
  "persona-price-style",
  "persona-response-mode",
  "persona-strategy",
  "persona-expressions",
])
  $(id).addEventListener("input", () => {
    readPersonality();
    dirty();
  });
$("add-example").addEventListener("click", () => {
  if (state.editor.personality.examples.length >= 12) return;
  state.editor.personality.examples.push({ customer: "", response: "" });
  dirty();
  renderExamples();
});
$("publish-version").addEventListener("click", () => publish(false));
$("rollback-version").addEventListener("click", () => publish(true));
$("tally-file").addEventListener("change", (e) =>
  work("Importando respostas como propostas…", async () => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 500000) throw new Error("request_too_large");
    await api("/admin/imports/tally", JSON.parse(await file.text()));
    await loadImports();
    notice(
      "Importação salva como propostas pendentes. Nenhum fato foi publicado.",
    );
    e.target.value = "";
  }),
);
for (const operation of ["pause", "resume"])
  $(operation + "-conversation").addEventListener("click", () =>
    work("Aplicando controle da conversa…", async () => {
      await api(
        "/admin/conversations/" + state.conversation + "/" + operation,
        { revision: state.automation.revision },
      );
      await selectConversation(state.conversation, false);
      notice(
        operation === "pause"
          ? "Conversa pausada. A equipe pode assumir."
          : "Conversa retomada para novas mensagens elegíveis. Pendências de entrega e encaminhamento continuam protegidas.",
      );
    }),
  );
$("release-handoff").addEventListener("click", () => {
  state.handoffReview = {
    conversation: state.conversation,
    revision: state.automation.revision,
    episode: state.automation.handoff_episode,
  };
  $("handoff-dialog").showModal();
});
$("confirm-handoff-release").addEventListener("click", () =>
  work("Encerrando o encaminhamento revisado…", async () => {
    const review = state.handoffReview;
    if (!review) return;
    await api(
      "/admin/conversations/" + review.conversation + "/release-handoff",
      {
        revision: review.revision,
        episode: review.episode,
        confirmed: true,
      },
    );
    state.handoffReview = null;
    $("handoff-dialog").close();
    notice(
      "Encaminhamento encerrado. Pausas manuais foram preservadas; somente novas mensagens são elegíveis.",
    );
    await loadConversations();
  }),
);
$("feedback-form").addEventListener("submit", (e) => {
  e.preventDefault();
  work("Registrando avaliação…", async () => {
    await api("/admin/feedback", {
      conversation_id: state.conversation,
      message_id: state.feedbackMessage,
      rating: $("feedback-rating").value,
      ideal: $("feedback-ideal").value,
      note: $("feedback-note").value,
      scores: Object.fromEntries([...document.querySelectorAll("[data-review-score]")]
        .filter((input) => input.value !== "")
        .map((input) => [input.dataset.reviewScore, Number(input.value)])),
    });
    $("feedback-dialog").close();
    notice(
      "Avaliação salva para revisão e regressão. O Knowledge não foi alterado.",
    );
  });
});
function renderReviewScores() {
  const fieldset = $("feedback-scores");
  fieldset.querySelectorAll("label").forEach((label) => label.remove());
  for (const [key, name] of Object.entries(reviewAspects)) {
    const label = node("label", name), select = node("select");
    select.dataset.reviewScore = key;
    select.append(new Option("Sem nota / não se aplica", ""),
      ...[1, 2, 3, 4, 5].map((score) => new Option(String(score), String(score))));
    label.append(select);
    fieldset.append(label);
  }
}
$("compare-against").addEventListener("change", () => {
  if (state.selectedVersion) selectVersion(state.selectedVersion.id).catch((error) => notice(error.message));
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) clearQR();
  else refresh();
});
window.addEventListener("pagehide", clearQR);
window.addEventListener("beforeunload", (e) => {
  if (state.dirty) {
    e.preventDefault();
    e.returnValue = "";
  }
});
setInterval(() => {
  if (!document.hidden && !state.busy) refresh();
}, 5000);
login();

$("configure-monthly-budget").addEventListener("click", () => work(
  "Aplicando teto mensal de R$50…", async () => {
    await api("/admin/monthly-budget", {
      method: "POST", body: {
        confirmed_scope: state.summary.scope,
        operation_revision: state.summary.operation_revision,
      },
    });
    await refresh();
    notice("Teto mensal registrado. A operação continua pausada.");
  },
));

$("edit-selected-version").addEventListener("click", () => {
  if (state.dirty) {
    notice("Salve as alterações locais antes de abrir outra versão.", true);
    return;
  }
  const v = state.selectedVersion;
  state.base = v.id;
  state.editor = structuredClone(v.document);
  renderFacts();
  renderPersonality();
  intelTab("facts");
  $("draft-status").textContent =
    "Editando versão " + v.id + ". Salvar cria um novo rascunho.";
});

$("provider-select").addEventListener("change", () => work(
  "Conferindo provedor e exclusividade…", async () => {
    const provider = $("provider-select").value;
    if (provider === "telnyx") {
      $("provider-description").textContent =
        "Telnyx: base dos 13 tickets preservada. Provisionamento e liberação de envio ainda pendentes. O provedor ativo foi mantido.";
      $("provider-select").value = state.summary?.provider_management?.selected || "waha";
      return;
    }
    try {
      await api("/admin/providers/select", {provider});
      state.scopeEdited = false;
      state.scopeKey = null;
      await refresh();
      notice("Provedor selecionado. Confira a conexão antes de ativar.");
    } finally {
      $("provider-select").value = state.summary?.provider_management?.selected || "waha";
    }
  },
));
