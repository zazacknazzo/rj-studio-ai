# 0038 · Nova instalação com autoridade independente

A ordem do titular para #28 substitui a exigência de importar o histórico
de teste do ADR 0037. Preservar a autoridade anterior revogada e seus saldos.
Reaproveitar o mesmo objeto misturaria duas autorizações financeiras. Apagar
seus contadores destruiria evidências. Criar um Worker com namespace próprio,
um identificador aleatório e escopo que vincula instalação, empresa, remetente,
participante e marco temporal. Nunca recriar ao iniciar ou transferir o host.

Em INGRESS_MODE=authority usar INSTALLATION_ID, INSTALLATION_SCOPE, COMPANY_BRL
e chaves privadas distintas. O perfil legado tem limite superior de 50, a
aprovação efetiva externa e local é 30. Conferir ambos. Configuração CAS única
com saldo inicial vazio. A operação bind_service_allowance vincula uma única
vez o uso anterior do número no mês, somente pelo operador, com escopo já
configurado, revisão e política atuais. Sem franquia verificada não há ativação.
Serviços de terceiros usando a mesma franquia exigem conciliação antes de operar.
Bloquear áudio, expansão de público, replay e saída com divergência. Preservar
AR-02 e AUD-01 aberto. Novo corte estrito a cada retomada, sem backlog.

Usar o [plano existente](https://developers.cloudflare.com/durable-objects/platform/pricing/)
sem upgrade. Custo de manutenção inclui rever preços antes do vencimento e
validar a [franquia](https://docs.ycloud.com/pt/documentation/pricing-and-billing/whatsapp-pricing-and-billing).
Sem estimativa de operação em escala. Na VPS transferir estado e conservar a
mesma autoridade. Reversão via pausa, reconciliação, cópia atualizada e rota
exclusiva. Nunca restaurar a autorização de teste. Ver também ADR 0026 e
[procedimento](../operations/livia-2a.md).
