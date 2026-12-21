# 0042 · Lívia V5.2 em laboratório

**Decisão experimental da [#36](https://github.com/zazacknazzo/rj-studio-ai/issues/36).** Manter F para avaliação humana. Não há autorização de operação. A [avaliação](../evals/livia36/README.md) distingue o que ficou melhor e o que regrediu.

## Por que mudar

O estado intermediário da V5.1 acertava os exemplos conhecidos e ainda assim escondia a única cotação útil para duas abreviações. Se a fonte não chega à inferência, o modelo não tem como corrigir o erro. A nova hipótese é enviar a conversa aceita e toda a publicação pequena e pedir a escolha das evidências junto com a fala.

1. O núcleo conserva consentimento, janela, pausa, PARE, operador, idempotência, política de envio e validação. Nada acessa o canal. A extensão local antecipa pedidos humanos explícitos. O adaptador padrão continua delegando à mesma validação nativa.
2. A camada de contexto lê mensagens visíveis, até 20 anteriores, limitadas também pelo orçamento do construtor. Mantém papel e ordem. A mensagem atual prevalece. Os sinais de recusa são apenas restrições de saída. O caminho ativo dispensa classificação regex de interesse, resumo comercial, busca por palavras e ranking da tabela.
3. Publicação sintética versionada com 40 fatos e formas revistas de preço. Conflito aberto, dependência ausente ou perfil fora do limite interrompem a composição. Os limites locais não autorizam substituir o catálogo por outro sem validar seus formatos, dependências e políticas.
4. Uma decisão Luna escolhe IDs e, quando necessário, um complemento. O modelo tem liberdade de redação. Preço, mínimo, condições e categoria derivam da mesma linha. Referência inacessível é erro. Um complemento nulo só pode produzir resposta com evidência. Os identificadores são locais à publicação do turno.
5. O montador agrupa faixas da mesma tabela, publica preços condicionais e pode descartar por inteiro um complemento monetário redundante. Não aproveita dele valor ou autorização. Os vetos financeiros, factuais e de ação continuam depois da composição. A captura compara proposta, saída e motivo. O aplicativo não expõe credencial, raciocínio privado nem entrada do provedor.
6. O mesmo módulo e o mesmo Pump executam ensaio e interface. Capture encerra o transporte. Pareamento explícito usa dois ramos e duas decisões isoladas. Correções não treinam o modelo e não entram automaticamente no prompt.

## Alternativas e saída

A continua acessível. B é a referência de manutenção mais simples. C não justificou exemplos permanentes. D custa mais que B no ensaio inicial e criou duas titulares de um mesmo corte. A projeção revogável fica só para pesquisa. E provou a vinculação de preços. F estende a ideia para políticas e deixa de exigir texto adicional. O perfil mais curto provocou falsos vetos. Proibir dígitos no decodificador produziu texto corrompido. O custo de F é manter formatos, renderização e testes de integridade. Não há índice vetorial, ajuste fino, roteamento de modelo, avaliador em produção ou segunda chamada de conserto.

Voltar pelo seletor ou pelas worktrees antigas, sem restaurar o contador. Para considerar integração futura, validar o cadastro autorizado e conflitos em separado, demonstrar paridade com o canal simulado, repetir famílias inéditas, tratar falhas críticas e obter aceite humano e autorização específica. A versão não conhece disponibilidade, histórico externo ou mídia. As restrições lexicais são parciais e ainda admitem paráfrases inesperadas.

## Pesquisa aplicada criticamente

- [Context engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) e [cache da OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching) motivaram a publicação estável no início e o diálogo variável no fim. O custo do catálogo completo foi medido. A vantagem pode sumir com um cadastro maior e tráfego esparso.
- [Rastreamento do diálogo](https://aclanthology.org/2021.tacl-1.34/) e [LongMemEval](https://arxiv.org/abs/2410.10813) motivaram D, correções, abstenção e tempo de validade. Uma citação válida pode sustentar o nome do serviço e ainda errar a pessoa. Não há evidência suficiente para memória automática permanente.
- [Clark e Brennan](https://www.cs.cmu.edu/~illah/CLASSDOCS/Clark91.pdf), [escuta em vendas](https://www.sciencedirect.com/science/article/pii/S0148296319303017) e [linguagem concreta no atendimento](https://academic.oup.com/jcr/article/47/5/787/5873524) orientaram o uso de detalhes já dados, a retomada após desvios e a economia de perguntas. Este ensaio não mede conversão.
- [Prompting](https://developers.openai.com/api/docs/guides/prompt-engineering), [efeito da ordem de exemplos](https://aclanthology.org/2022.acl-long.556/) e [Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) informaram B/C e o esforço baixo. Uma única seleção de três exemplos não permite rejeitar toda aprendizagem por exemplos.
- [Saídas estruturadas](https://developers.openai.com/api/docs/guides/structured-outputs) sustentam referências e complemento anulável. A conformidade de forma não prova verdade, pertinência ou boa escrita. A falha da restrição de dígitos é um contraexemplo local.
- [Avaliações da OpenAI](https://developers.openai.com/api/docs/guides/evaluation-best-practices), [erros acumulados em diálogos](https://arxiv.org/abs/2505.06120) e [simulação aberta do τ²-bench](https://github.com/sierra-research/tau2-bench/blob/main/data/tau2/user_simulator/simulation_guidelines.md) inspiraram separação de prefixos, trajetórias, intervenções e comparação cega por caso. Cenários conhecidos e leitores repetidos limitam a generalização.
