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
