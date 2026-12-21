# 0041 · Candidata de conversa no Mac · #35

Ensaio reversível, sem autorização comercial. Ler a [ordem](https://github.com/zazacknazzo/rj-studio-ai/issues/35), [P2](https://github.com/zazacknazzo/rj-studio-ai/issues/30#issuecomment-7878984019), ADR 0039 de c970012 e [#32](https://github.com/zazacknazzo/rj-studio-ai/issues/32). A 0039 da main trata da recepção, não da memória.

## Escolha

| Opção | Esforço e manutenção | Custo, risco e saída |
|---|---|---|
| V4.2 congelada | Imediata, servidor existente | Histórico curto, cinco exemplos fixos. Referência para reverter. |
| Perfil curto + projeção local + seleção lexical | Dias de engenharia estimados, sem serviço adicional | Uma Responses, teto de contexto e memória reconstituível. Requer regressões de negação e ambiguidade. Reverter pelo seletor, preservar diário local. |
| previous_response_id ou Conversations | Dias, recuperação e exclusão por sessão | Dependência de estado remoto, sem garantia de economia. Complica ramificação, esquecimento e portabilidade. |
| Embeddings externos ou ajuste fino | Semanas estimadas, curadoria e nova operação | Preço total desconhecido, duplicação de dados e risco de fatos vencidos. Reavaliar se houver lacunas medidas de recuperação ou voz. |
| Revisor obrigatório | Outra chamada e mais indisponibilidade | Dispensa-se sem ganho demonstrado. Mantêm-se os vetos do núcleo. |

O laboratório herda falha do disco local e dependência da OpenAI. Sem SLA. Engenharia deve rever antes de qualquer promoção. Estado pago incerto continua reservado. Não migrar memórias ou credenciais ao trocar conta.

## Hipóteses que orientam os testes

- [Escuta e venda adaptativa](https://doi.org/10.1016/j.jbusres.2019.04.048), [concretude](https://doi.org/10.1093/jcr/ucaa038) e [momento da linguagem](https://faculty.wharton.upenn.edu/wp-content/uploads/2016/11/When-Language-Matters.pdf) motivam usar o detalhe útil da cliente, alternar acolhimento e informação e deixar espaço. Não provam conversão neste salão.
- [LongMemEval](https://arxiv.org/abs/2410.10813) orienta atualização, tempo e abstenção. [OpenAI, estado](https://developers.openai.com/api/docs/guides/conversation-state) e [cache](https://developers.openai.com/api/docs/guides/prompt-caching) favorecem comparar contexto local limitado e prefixo estável com reutilização efetiva medida. [Instruções](https://developers.openai.com/api/docs/guides/prompt-engineering) e [avaliação](https://developers.openai.com/api/docs/guides/evaluation-best-practices) orientam separar evidência de exemplos e comparar pares em reserva.
- [Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) e [Sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol) conferidos em 21/12/2026 UTC. Manter low, tier default, limite 1024, sem temperature, mesma decisão estrita, store=false, preço padrão curto de lab/rates.py. Sem alterar preço operacional ou validade.

## Emenda V5.1 · somente laboratório

A [auditoria reproduzida da V5](../evals/livia35/v51/CAUSA.md) invalidou a premissa de que editar a voz bastaria. A instrução genérica do modo nativo incentivava cotação não pedida. Na candidata o adaptador recebe o mesmo contrato estrito, substitui o conteúdo developer por objetivo e limites, voz da empresa e evidência selecionada. A reserva e o transporte usam um único objeto. Sem transação operacional, classificador externo, catálogo de réplicas ou contratação. O único novo ponto de extensão do transporte é a entrega do pedido já construído ao método de submissão. A política de receio histórico é local, optativa por contexto de execução e desativada ao sair, inclusive em erro.

A seleção e a nota de interesse podem errar na pragmática. A alternativa de delegar tudo com todos os fatos recuperados teve uma troca de variante que o controle numérico anterior aceitaria. A combinação foi preferida na [comparação limitada](../evals/livia35/v51/README.md). Ainda exige manutenção do vocabulário, revisão de extremos, configuração de voz por empresa e autorização humana antes de qualquer promoção. Uma resposta elegante não comprova conversão. Para sair, escolher V5 ou parar apenas o laboratório novo, sem restaurar o contador de gastos nem transportar fila, diário ou assinatura de teste para outro ambiente.
