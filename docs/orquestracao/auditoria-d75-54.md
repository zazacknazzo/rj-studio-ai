# D75 · Confiabilidade da fala livre antes de novas correções

29/12/2026 · [#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) · [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60) · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) · `a16c26677334f192f2d4a8244668f1de75d89caa`.

## Decisão

Não liberar para o RJ Studio. Isaac pediu uma auditoria ampla com os dois Lunas, consumo de US$ 5 em testes reais e apresentação dos erros antes de corrigir. Nenhuma mudança de produto, prompt, modelo ou permissão nesta etapa. Manter a liberdade de redação. Salon Soft continua oficial.

## Ensaio

- Perfil de desenvolvimento com fala livre da D74. Dois papéis de GPT-6 Luna reais. Primeiro interpreta e redige. Segundo revisa o plano e o texto. Conferência posterior de texto, entrega, gravações, comprovantes e ficha. Sem filtros de linguagem adicionais.
- Fluxo local de entrada, processamento e entrega capturada. PostgreSQL temporário separado por conversa. Catálogo de seis serviços com Eva e Dara em dias e turnos conhecidos, intervalos e bloqueios. Dados fictícios, sem canal externo, sem dados de cliente real e sem uso de amostras de homologação. Não equivale a uma nova homologação cega.
- 721 jornadas com chamadas, das quais 708 tiveram ao menos um turno avaliado. 2640 mensagens de entrada em 2543 turnos. 330 chegaram ao fim previsto com resposta em cada turno, o que não implica acerto. 2192 entregas. 351 silêncios. 40 ensaios interrompidos pelo laboratório ou teto, 13 deles sem primeiro turno completo. Etapas não executadas ficam fora dos resultados.
- Cobertura de marcação, troca, comparação de destinos, recuo, duas e três visitas, orçamento, limite de tempo, interrupção, recusa comercial, titularidade, cancelamento total e parcial. Os planos reúnem variações de famílias. A taxa não é estimativa para o salão.
- 89 disputas simuladas, 24 interrupções durante processamento e 15 reentregas de evento idêntico. Nenhuma duplicidade de entrega identificada. Mediana de atendimento entregue 10.4 s e percentil 95 de 14.6 s sob concorrência.

## Contabilidade separada da D74

- Ordem exclusiva de US$ 5 para esta auditoria. Livros anteriores da D74 preservados. 9.894 tentativas de API com 9.886 medições, das quais 4.966 no primeiro Luna e 4.920 na revisão. 8 recusas por limite de uso sem geração medida e 8 gerações incompletas com uso. Sem chamadas em aberto.
- US$ 4,995497840 pelo uso retornado e perfil openai-luna-20261221-confirmed-v1. Diferença de US$ 0,004502160, abaixo do máximo protegido de US$ 0,004608 por chamada. Não houve arredondamento por requisição nem enchimento de contexto para gastar. Não se trata de conferência de fatura.
- 34705394 tokens de entrada incluindo 5208704 em leitura de cache e 29467032 em gravação. 2514132 tokens de saída. Limite conferido em cada evento com chamadas em curso incluídas.
- Incidentes do ensaio incluídos no mesmo teto. Uma disputa na criação de bancos levou à serialização do preparo. Em S019 a repetição inicial alterou o instante do evento e a identidade conflitante foi rejeitada. Os testes seguintes repetiram o mesmo evento integral. Os registros incompletos entram no consumo. O limite do provedor levou à redução da concorrência. Sem reaplicar jornadas pagas.

## Achados que impedem liberação

1. 330 reservas, 50 remarcações, 34 cancelamentos totais e 21 parciais gravados. Oito operações sem aviso, seis por veto do texto e duas por limite da API. Casos A021.2, B046.3, B049.2, C053.2, E076.5, E082.2, R048.4, S065.1. Em A021 e C053, a revisão criticou uma pergunta que não estava na confirmação. Em E076, o cancelamento ocorreu e a revisão vetou o encerramento. Não repetir automaticamente a operação.
2. 34 tentativas de cancelamento com identificador de visita presente na entrada da leitura devolveram `missing_visit`. R095, E060, B099 e S041 são exemplos. O identificador presente não prova que todos os outros parâmetros eram válidos. Investigar a consulta, o escopo e a etapa da visita sem assumir a causa.
3. 9 planos de remarcação em consultas chegaram à Agenda e falharam por oferta expirada ou ausente. Casos A020.3, A020.4, B068.6, B091.5, B129.4, V008.1, V010.1, V022.1, V041.1. O grupo suplementar teve 50 turnos de recuo ou consulta após oferta disponível, sem troca indevida gravada. Em V038 a revisão impediu o avanço da troca.
4. 31 apontamentos de respostas incorretas entregues e 28 de omissões. B041 comunicou a manicure meia hora antes da opção. B055 e S036 confundiram nova visita com remarcação obrigatória. V028 trocou o dia da semana. Valores multiplicados em L004, R064 e E111 foram interceptados.
5. 30 apontamentos de ficha, inclusive interesses recriados depois de desistência e recusa geral tratada parcialmente em R108 e R109. Sem teste de disparo ou campanha. 178 notas de experiência. Não presumir que toda nota corresponda a um defeito único.
6. 126 silêncios na revisão da leitura, 170 na revisão do texto, 30 técnicos e 25 em outras verificações. Leitura posterior das evidências encontrou 114 falsos bloqueios e 108 erros interceptados. Casos ambíguos ficam separados. Em V003 a mensagem aprovada pelos dois Lunas foi retida pela validação final. Um veto pode evitar um erro sem resolver o atendimento.

## Continuidade

- Primeiro apresentar achados a Isaac. Não houve correção nesta auditoria. Priorizar reconciliação entre gravação e comunicação, autorização real, cancelamento por visita e coerência da oferta. Evitar mecanismos de reescrita ou policiamento linguístico.
- Relatório local pesquisável e arquivos de achados e turnos em `outputs/Livia-auditoria-confiabilidade-D75.html`, `outputs/Livia-achados-D75.csv` e `outputs/Livia-turnos-D75.csv`. Evidências privadas no diretório de trabalho `work/auditoria75`. SHA-256 do registro da rodada `d7db396936404cfcf38d40055bcdf853f5d195e18ca498fa1dd459dd1f27b937`. Não publicar transcrições, identificadores de canal ou credenciais.
