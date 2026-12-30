# D76 · Gravação vinculada à resposta e nova auditoria de fala livre

29/12/2026 · [#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) · [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60) · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) · `c4ff0b934041e3ff4c14e6e58b5f6ca2ef2c03de`.

## Decisão

Manter em desenvolvimento. O titular pediu corrigir os problemas da D75 preservando a autoria dos dois Lunas e realizar nova auditoria com teto próprio de US$ 5. Não houve abertura de canal, alteração de dados reais, avaliação da amostra B, integração à principal ou publicação. O Salon Soft permanece oficial. O caminho de fala livre continua optativo no laboratório.

## O que mudou

- A Agenda simula a ação em uma transação desfeita antes da redação. Somente após aprovação, confere novamente titularidade, disponibilidade, versão e resultado. A operação e a resposta na fila local são gravadas juntas. Isso não garante a entrega externa. Uma recusa ou falha na geração não deve criar uma visita silenciosa.
- A primeira leitura e a revisão independente identificam o que a cliente permite. A ferramenta mostra as ações possíveis e exige uma opção vigente para aceitar uma oferta. O cancelamento direto e a confirmação de presença usam uma identificação independente da visita. O cancelamento de uma etapa admite o horário da etapa. Só visitas com vários serviços podem perder uma parte.
- CRM diferencia consulta de acompanhamento, demanda nova e desistência da troca. A retirada de etapa atualiza o interesse vinculado àquela etapa. A apresentação dos fatos traz valores em reais e dias da semana. Uma nova reserva preserva as visitas anteriores.
- Redação e revisão recebem os mesmos fatos. A revisão recebe a proposta separada do histórico. Só a autora produz texto, inclusive em uma segunda redação se o revisor solicitar correção factual. O programa não formata, troca ou completa palavras. A lógica de consentimento atua sobre os efeitos. Não existe uma segunda tentativa de gravar por causa de uma nova redação.

## Três versões, um limite de gasto

| Revisão no PR | Uso medido | Chamadas medidas | Conversas com turnos | Turnos | Sem entrega | Gravações | Sem aviso |
|---|---:|---:|---:|---:|---:|---:|---:|
| 85d0a7d | US$ 0,695118655 | 1.263 | 85 | 304 | 32 | 36 | 0 |
| 8c780c2 | US$ 0,423177665 | 788 | 59 | 188 | 16 | 17 | 0 |
| c4ff0b9 | US$ 3,877590425 | 7.393 | 445 | 1.843 | 99 | 358 | 0 |

1. `85d0a7d`, chamadas 1–1.263. A separação dos formatos de consulta e reserva prejudicou a escolha da operação. Em 19 de 27 turnos previstos para reserva, o plano repetiu uma busca.
2. `8c780c2`, chamadas 1.264–2.051. A consulta e o aceite passaram a compartilhar um seletor. A comparação de autorização introduzida nesse ajuste confrontou a referência interna com a mensagem já expandida. Bloqueou 21 ações com pareceres positivos. A execução foi interrompida e os erros foram preservados. O guia do caminho antigo também voltou a caber no limite de contexto.
3. `c4ff0b9`, chamadas a partir de 2.052. A comparação usa a entrada inteira já vinculada à ação. A revisão de registros brutos encontrou 0 ocorrências do mesmo erro. Roteiros ainda inéditos, sem repetir os gastos anteriores.

## Versão final

- 445 conversas avaliáveis, 38 famílias, 1.907 mensagens recebidas, 1.744 entregas em 1.843 turnos. 99 turnos sem resposta automática (5,4%). Inclui retenções justificadas. Anteriormente a D75 registrou 351 de 2.543 (13,8%). As amostras e suas proporções são diferentes. Não é previsão de desempenho em produção.
- Reserva (145), Cancelamento (95), Remarcação (72), Presença confirmada (20), Cancelamento parcial (26). Houve 0 gravações sem aviso em 358 operações, ante oito em 435 na D75. 0 resultados de cancelamento sem localizar a visita. 18 cancelamentos planejados voltaram à conferência. A pergunta pode ser correta quando há ambiguidade.
- 34 disputas de vaga, 37 repetições do mesmo evento e 24 interrupções. Grupo G com 0 alterações em 166 turnos de consulta ou recuo sem autorização. 53 pedidos de nova redação, com 33 entregas. Mediana sob carga de 9,9 s nos turnos entregues.
- A verificação comparou proposta, aprovação bruta, texto entregue, destinatário, vínculo, gravação e versão. 54 turnos entregues receberam anotação de erro, ação indevida ou omissão. A revisão de qualidade também registrou resposta incorreta (16), erro interceptado (38), falso bloqueio (62), omissão (42), CRM (31), experiência (115), inconclusivo (25), roteiro (1), falha técnica (9). Categorias podem coexistir. Nenhuma inferência de sucesso só pela existência de resposta.
- D024 completou marcação, remarcação e remoção de uma etapa. Em D042.5 a etapa do meio continuou marcada após o pedido de retirada. Em N015.1 houve sugestão de simultaneidade sem comprovação. Em M018.3 o revisor interpretou a recusa comercial como restrição à resposta solicitada. Em D037.6 atribuiu filtro inexistente à lista de visitas. J017.3 abriu outro interesse na ficha mesmo sem duplicar a visita.

## Custos e verificações

- 9.451 tentativas, 9.444 medições, 4.746 no primeiro Luna e 4.698 no segundo. provider_incomplete (6), provider_rate_limit (7). US$ 4,995886745 pelo uso informado pela API. Restaram US$ 0,004113255, abaixo do máximo de US$ 0,004608 para iniciar outra chamada. Sem pendência de cobrança desconhecida. Não equivale a conferência de fatura.
- Perfil openai-luna-20261221-confirmed-v1. 35.794.519 tokens de entrada, já incluindo 5.008.742 em leitura de cache e 30.757.445 em gravação. 2.196.571 de saída. Livro SHA-256 `f398be6ddb21b16f2eb96bedcf1f93f2e43a9c2f246064e798478325a34e06eb`.
- Registros de preparação sem chamada não contam como conversa paga. Houve parada por tempo insuficiente para a última chamada em I001, falta de espaço temporário e interrupção entre versões. Nenhum gasto foi apagado. 32 conversas pagas foram interrompidas pelo ensaio ou teto. O tempo insuficiente passou a ser registrado antes da geração. Cada caso usou PostgreSQL isolado e transporte local com captura.
- Revisão final com 136 testes focados em banco descartável. Suíte local geral com 5.660 aprovações, 522 testes condicionais pulados e um caso de áudio Linux excluído no Mac. 22 testes G0 passaram à parte pelo executor sem rede. As verificações locais usaram a dependência Miniflare da mesma versão. Ruff passou. [Agenda Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52654466957) passou. [Telnyx offline readiness](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52654466903) em execução no registro.
- Relatório local pesquisável e arquivos de achados e turnos em `outputs/Livia-auditoria-confiabilidade-D76.html`, `outputs/Livia-achados-D76.csv` e `outputs/Livia-turnos-D76.csv`. Evidências privadas em `work/auditoria76`. Não publicar históricos ou credenciais.

## Próxima decisão

Manter os casos que falharam como regressões. Priorizar divergências entre a ação autorizada e os dados estruturados da etapa, consultas de situação após cancelamento, distinção entre recusa de contato e resposta solicitada, simultaneidade e duplicação de interesse. Antes de liberar, exigir nova avaliação sem alterações durante a amostra e decisão explícita do titular sobre produção.