# ADR0028 — Conciliar reservas YCloud e compactar o pedido nativo

- Data: 2026-12-06
- Status: aprovado pelo proprietário no chat operacional

O teto mensal anterior conservava o máximo pré-reservado mesmo após usage
confirmado. O proprietário pediu liberar essa sobra e reduzir tokens mantendo
comportamento e contexto. O journal e o witness continuam autoridades conjuntas.

Cada nova reserva vincula ID lógico, digest, política, mês e limites. O journal
registra usage validado duravelmente; o witness aplica um único crédito atômico;
só seu recibo exato libera a reserva local. Repetir a mesma prova é idempotente;
provas conflitantes, incertas, acima do limite ou sem vínculo não liberam fundos.
Falha de rede retém a reserva local e a confirmação para conciliação no próximo
boot/chamada. O crédito nunca retoma atendimento ou apaga/rearma intenção.
O replay local aplica créditos em ordem, antes de verificar a reserva seguinte.

O saldo passa a controlar compromisso líquido: reservas brutas menos sobras
conciliadas. Chamadas, tokens e reserva bruta histórica não diminuem. Custos
confirmados são estimativas sob o perfil aprovado, não fatura: entrada $2/M,
cached $.10/M, write $5/M, saída $10/M, arredondamento para cima e conversão
R$10/US$ +20%. Expiração e limite R$50 não mudam. Histórico legado sem vínculo
não ganha crédito automaticamente. Rollback para código que ignora créditos
pode bloquear por reserva bruta; jamais reescrever o journal para contornar isso.

Somente OpenAI em `response_mode=llm` usa o wire compacto: os seis campos úteis
continuam validados; o adapter preenche os metadados vazios já exigidos nesse
modo. Removem-se definições de planos/intake sem uso. Todos os campos factuais,
personalidade, histórico, modelo, reasoning e teto de saída são preservados.
Instruções estáveis passam ao primeiro developer message, antes do histórico.
Cache explicit-only termina nesse material reaproveitável; histórico, pergunta
e aviso variável de histórico incompleto ficam fora da escrita de cache.
Modo constrained, Anthropic e pedido do harness congelado conservam o contrato.
Não há inferência paga nem afirmação de ganho real de cache nesta alteração.

Implantar primeiro o Worker compatível, preservando namespace, segredos e VPC;
depois atualizar o Acer com estado preservado e validar pausado. O Mac aposentado
não volta a ser remetente. Aprovação não amplia a lista de contatos.

Fonte do desenho de cache: [OpenAI Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching).
