# Como orquestrar e passar o trabalho a outra conta

[Início](README.md) · [Estado](estado.md) · [Registro](decisoes.md) · [AGENTS.md](../../AGENTS.md)

## Ao entrar

1. Ler o pedido atual, `AGENTS.md`, esta [porta de entrada](README.md) e o [estado](estado.md) em `main`. Uma branch antiga pode não ter a pasta. Carregar somente as páginas, a issue e comentários, a especificação, os ADRs e o handoff pertinentes.
2. Verificar repositório, origem, branch de trabalho, base e ponta do PR, divergência, CI e mudanças locais. Usar o conector GitHub quando o Git local não alcançar a origem. Comparar os SHAs completos. Não alterar uma cópia em uso para fazer a conferência.
3. Separar três perguntas. **O que o proprietário decidiu? O que o código daquela revisão faz? O que foi observado na instalação?** Uma fonte responde apenas à pergunta para a qual fornece evidência.
4. Informar em poucas linhas a etapa, o que foi comprovado, a principal incerteza e o próximo resultado útil. Perguntar somente quando houver uma decisão material pendente. Reunir dúvidas dependentes e manter o trabalho independente em andamento.

Verificação inicial em um clone, sem publicar nem alterar arquivos de trabalho.

```sh
git remote get-url origin
git status --short --branch
git fetch origin
git rev-parse HEAD origin/main
git log -1 --oneline origin/main
git show origin/main:docs/orquestracao/estado.md
```

Se existir uma branch remota de acompanhamento, conferir também `git rev-parse '@{u}'` e `git rev-list --left-right --count 'HEAD...@{u}'`. Diferenças exigem entender a origem antes da escrita. Não reproduzir credenciais da URL nos relatos.

## Quem decide e quem faz

- **Responsável pelo produto.** Define prioridades, comportamento, aceitação final e limites operacionais. Aprovação visual não implica autorização de despesas, integração, envio ou implantação.
- **Orquestrador.** Faz pesquisa, estratégia, especificação, revisão de arquitetura e experiência, auditoria independente e registro. Discute alternativas com custo de implantação, manutenção, dependências, risco, saída e reversão. Dá recomendação própria e explica divergências. Não começa a desenvolver a aplicação quando o pedido é de orquestração.
- **Executor.** Escolhe a engenharia dentro das decisões e invariantes, implementa, testa, documenta e demonstra. O proprietário prefere uma missão ambiciosa orientada ao resultado, checkpoints recuperáveis e avaliação ao final. Evitar paradas de rotina se a missão já concedeu autonomia.
- **Revisor.** Conferir as evidências originais, explorar casos que o executor não antecipou e reproduzir uma prova focada. Revisão de relatório, leitura de código e teste realizado pelo revisor devem aparecer separadamente.

## Quando as fontes divergem

A direção explícita mais recente do proprietário vale no escopo em que foi dada. Um texto sugerido pelo orquestrador não vira aprovação só porque apareceu no chat. Conflitos com uma especificação ou ADR merecem registro explícito da mudança antes de substituir a decisão. Para implementação, conferir o diff e os testes no SHA. Para produção, buscar a publicação e o estado real com acesso autorizado. Uma issue aberta pode ter código integrado e um PR aprovado pode continuar fora do ar.

[Guia de decisão do piloto](https://github.com/zazacknazzo/rj-studio-ai/blob/docs/livia-piloto-modular/docs/piloto/decisoes.md) · [Vocabulário](../CONTEXT.md) · [Especificações](../specs/README.md) · [ADRs](../decisions/README.md) · [Modelo de handoff](../handoffs/TEMPLATE.md)

## Onde registrar cada mudança

| Evento | Atualização mínima |
| --- | --- |
| Escolha, rejeição ou mudança de direção | Novo ID em [decisões](decisoes.md), referência à anterior, motivo, escopo, papel decisor, data e fonte. Atualizar o texto vigente da página temática. |
| Proposta, dúvida ou ideia adiada | [Próximos passos](proximos-passos.md) com impacto e gatilho de revisão. Usar [funcionalidades futuras](../funcionalidades-futuras/README.md) para ideias de longo prazo. |
| Nova missão autorizada | Issue com resultado, critérios observáveis, exclusões, limites e evidência esperada. Usar as [convenções de tickets](../agents/issue-tracker.md) quando aplicáveis. Versão requer especificação aprovada. Decisão estrutural merece ADR. |
| Entrega, mudança de base, merge ou novo bloqueio | Atualizar [estado](estado.md), [próxima ação](proximos-passos.md) e o handoff da missão. Vincular PR, SHA, CI e lacunas. Não duplicar todos os logs nesta pasta. |
| Incidente, custo, autorização ou risco | Registrar alcance e condição de revisão em [operação](operacao.md). Manter prova sensível em ambiente privado. Fechar risco apenas com evidência compatível. |

Ao fim de uma conversa que gerou decisão relevante, atualizar o GitHub no escopo autorizado. Se a publicação ficar pendente, registrar essa condição na passagem de trabalho. Não alegar memória automática entre chats. Uma conclusão sem mudança relevante não exige uma nova entrada.

### Modelo de decisão

```text
D<próximo número> · AAAA-MM-DD · título
Estado e escopo — proposta, aprovada, adiada ou substituída. Quem decidiu e onde vale.
Escolha — o que muda e por quê. Alternativas descartadas e consequências.
Origem — link público ou síntese datada da decisão privada, sem dados pessoais.
Evidência — proposta, código, CI, simulação, ensaio real ou operação observada.
Continuidade — decisão anterior, pendência, responsável, gatilho de revisão e reversão.
```

### Modelo de missão para o Codex

> Entregue [resultado observável] na Lívia conforme [issue e especificação]. Parta de [base conferida] na [branch exclusiva]. Preserve [decisões], respeite [escopo e limites] e escolha a melhor engenharia. Conclua a jornada inteira, revise de forma independente e corrija falhas materiais. Publique checkpoints e handoff, confira a ponta remota e entregue PR, evidências, custos, limitações e reversão. Deixe [experiência] pronta para avaliação no ambiente autorizado.

### Parecer e transferência

Para cada critério, registrar esperado, observado, ambiente, evidência, limite e veredito. Uma falha deve trazer reprodução, impacto e nova prova necessária. Concluir separadamente sobre produto, integração e operação. Informar qual ação é segura agora.

Antes de escrever, respeitar a exclusividade humana da branch. Usar cópia independente, preservar trabalho de outras contas, publicar sem força e conferir o SHA remoto. O handoff deve conter a base, a revisão verificável, o concluído, o trabalho local pendente, testes e falhas, limites, riscos, reversão e a próxima ação reproduzível. Não prever o hash do próprio commit. Na retomada, confirmar a ponta pela origem.

**Teste da passagem.** Um agente sem o chat consegue dizer qual versão examinar, que decisão mudou, o que já está provado, o que ainda está proibido ou incerto e qual é a próxima ação? Se faltar uma resposta, completar o registro antes de encerrar.
