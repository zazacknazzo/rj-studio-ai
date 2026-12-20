# YCloud exige autorização no transporte; risco AUD-01 aceito pelo proprietário

Aceito em 05/12/2026 pelo pedido explícito de fechar AR-02 e dispensar AUD-01
como pré-requisito da operacionalização YCloud. Escopo: RJ Studio, composição
YCloud desta branch. Não promove Telnyx/WAHA, SaaS ou disponibilidade contínua.
Complementa ADR 0023: a independência administrativa ali exigida não foi
implementada; a exceção aceita seu risco para esta operação, sem encerrar AUD-01.

Uma função `eligible` injetável e o CAS genérico não provavam autorização de
todo envio. A autorização YCloud agora pertence ao store estrito e ao transporte:
claim/lease/tentativa, processamento, ordem, proveniência, revisão/pausa/handoff,
janela e escopo são verificados contra a resposta exata. O marcador durável
precede uma permissão efêmera de uso único, que não é reconstruída no boot.
O store genérico e o caminho legado negam YCloud. O runner exige store/sender
correspondentes e o cliente público não admite mutações HTTP arbitrárias.

O transporte consome a permissão e o witness externo antes do POST, ligando o
hash aos mesmos bytes enviados. Revalida após a resposta externa. O lock local
não impede uma pausa durante o witness; cobre somente as verificações locais e
a fronteira final de HTTP. A perda da permissão ou resposta exige reconciliação,
mesmo quando isso sacrifica uma resposta que talvez nunca tenha sido enviada.
Não recriar chave nem reenviar automaticamente. `externalId` é correlação.

AUD-01 permanece aberto porque operador/conta podem restaurar todas as raízes.
O proprietário aceitou esse risco, não alegou sua solução. Mantêm-se o journal,
witness, boot pausado, limites e evidências. A política de uma hora não é renovada
por este fechamento, e operação contínua ainda precisa de configuração própria.

Aceite técnico: testes negativos na composição real, regressões do núcleo e CI
do commit publicado. Este desenho não pretende isolar código hostil executado
com as credenciais do próprio processo.
