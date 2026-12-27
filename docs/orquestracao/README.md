# Orquestração da Lívia

> **[D48 · interface e devolução da conversa](confirmacao-54.md#d48--retorno-ao-atendimento-automático).** 27/12. Após aprovar a evolução da voz, o titular solicitou revisar Agendamento, Conversas e ficha, incluindo o retorno à Lívia. Essa é a exceção ao congelamento visual nessas três telas. [PR #63](https://github.com/zazacknazzo/rj-studio-ai/pull/63) sobre #62 em [00d00ef](https://github.com/zazacknazzo/rj-studio-ai/commit/00d00efe89eaa97ca1ce701d72dbdce073bf2681). Sem nova ordem de gasto, reabertura, merge ou produção. D37 vigente.

> **[R05 encerrada · 27/12](confirmacao-54.md#r05-de-desenvolvimento).** D47 em [7f13184](https://github.com/zazacknazzo/rj-studio-ai/commit/7f13184f062dc52d44295c572bdda599c4936c91). Oito de dez jornadas completas, 26 respostas em 28 turnos executados, cinco reservas e um cancelamento. Dois bloqueios indevidos em identidade e orçamento. [Parecer](atendimento.md#parecer-da-r05). 328 de 400 chamadas de desenvolvimento usadas. As 72 restantes não são ordem de execução. Não repetir a rodada. B e avaliação independente intactas. Janela pessoal autorizada em separado, sem homologação nem produção.

> **[D47 · continuidade e decisão comercial](atendimento.md#voz-e-decisão-comercial).** 27/12. O titular aprovou os sete pontos no [PR #62](https://github.com/zazacknazzo/rj-studio-ai/commit/7f13184f062dc52d44295c572bdda599c4936c91), uma R05 inédita da #60 com até 120 das 152 chamadas de desenvolvimento e uma janela pessoal isolada da nova versão, em exceção à D38, após a avaliação. Ordens independentes, sem renovação. B lacrada, 237 reservadas, sem merge, homologação ou produção.

> **[D46 · saída só a pedido](atendimento.md#saída-só-a-pedido).** O titular rejeitou a enumeração de términos na D45. [PR #62](https://github.com/zazacknazzo/rj-studio-ai/pull/62) em [f98a12a](https://github.com/zazacknazzo/rj-studio-ai/commit/f98a12ae60f736293e3bd9e130fb3d08ee6a7667). O titular autorizou uma única troca de persona e versão na exceção pessoal, só no saldo e prazo restantes. [Reabertura verificada](confirmacao-54.md#d46--início-e-término). Sem autorização posterior, ampliação de público, rodada, merge ou produção.

> **[D45 · teste pessoal de horários](confirmacao-54.md#d45--teste-pessoal-de-horários).** O titular autorizou uma única janela pessoal antecipada em 518e696, com limites e expiração próprios. Abertura verificada em ambiente fictício. A exceção à D38 admite CI em andamento. Conferir estado e encerramento em privado. Sem nova ativação, ampliação de público, rodada da #60, merge ou produção.

> **27/12/2026 · [D43 · nova voz](confirmacao-54.md#d43--nova-voz).** [PR #62](https://github.com/zazacknazzo/rj-studio-ai/pull/62) em 417f0be sobre #59. Abertura pessoal antecipada verificada com nova persona fictícia, após encerrar D40. Conferir situação e expiração em privado. Sem reativação por este registro. D38 mantida para outras sessões. R01–R04 encerradas, B lacrada, produção suspensa e Salon Soft oficial.

> **27/12/2026 · [D40 e revisão independente](confirmacao-54.md#d40-e-revisão-independente).** O titular autorizou uma única sessão pessoal de desenvolvimento em [02d9314](https://github.com/zazacknazzo/rj-studio-ai/commit/02d9314782bcce92c1b999921b8624ff317f0f0e), antes da homologação. A abertura foi verificada em ambiente fictício. Conferir o resultado e o encerramento em privado. Não reabrir por este registro. D38 preservada para as próximas janelas. R01–R04 encerradas, B lacrada, produção suspensa e Salon Soft oficial.

> **#54 · 26/12/2026 · [D37](https://github.com/zazacknazzo/rj-studio-ai/blob/723463aa3a893fa570b3477991f00978bb785da7/docs/orquestracao/decisoes.md#L55-L57).** Produção suspensa. Preservar a interface e o Salon Soft. Retomar pelo [PR #59](https://github.com/zazacknazzo/rj-studio-ai/pull/59), pela [execução #60](https://github.com/zazacknazzo/rj-studio-ai/issues/60) e pela [D38](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/docs/orquestracao/homologacao-54.md). O CP20 foi reprovado na avaliação real. O [CP22](revisao-cp22.md) é a base. A [nova candidata](confirmacao-54.md) aguarda prova com os dois Lunas. O teste pessoal continua fechado.

**Comece pelo [estado atual](estado.md) e pelos [próximos passos](proximos-passos.md).** Confira as pontas remotas antes de dar um parecer. Se estiver numa branch antiga, leia a [versão desta pasta em main](https://github.com/zazacknazzo/rj-studio-ai/tree/main/docs/orquestracao).

A Lívia é a recepcionista de IA da empresa. Conversa pelo WhatsApp, conduz o atendimento até onde tem autorização, organiza o relacionamento e chama a equipe quando precisa de uma decisão. O RJ Studio é a primeira operação a validar. O resultado importa mais que a quantidade de telas ou de testes.

## O que cabe ao orquestrador

Investigar o problema, discutir alternativas com o responsável pelo produto, registrar as decisões, especificar a missão e auditar a entrega de forma independente. **O Codex executor implementa.** Quando o pedido for planejar ou auditar, mantenha esse limite. Separar a aprovação do visual, a integração do código, a implantação e a abertura do atendimento.

| Se você precisa… | Leia |
| --- | --- |
| Consultar o escopo original da #54, sujeito à D37 | [Missão #54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) · [Especificação e aceite](producao-agenda-whatsapp.md) |
| Executar a [#53](https://github.com/zazacknazzo/rj-studio-ai/issues/53) e validar as duas entregas | [Especificação da recepção e da agenda](missao-recepcao-agenda.md) |
| Retomar sem o chat anterior, identificar a branch e conferir a prova | [Estado, dependências e evidências](estado.md) |
| Entender o que foi escolhido, por quê e o que perdeu validade | [Registro de decisões](decisoes.md) |
| Julgar se a conversa está boa ou se uma resposta pode sair | [Personalidade, Arquitetura C e avaliação](atendimento.md) |
| Investigar onde o pedido se perde entre conversa, comprovação e entrega | [Parecer sobre a #52 e teste reproduzível](desenho-atendimento.md) |
| Avaliar o trabalho da recepção, a Agenda, as sugestões ou o CRM | [Jornadas da V2](produto-v2.md) |
| Entender canal, custos, controles, incidentes e limites de autorização | [Operação e riscos](operacao.md) |
| Preparar o acesso dos funcionários e a troca do Salon Soft | [Roteiro de operação da Agenda](agenda-equipe.md) |
| Preparar hospedagem, custos, carga e recuperação | [Infraestrutura](infraestrutura.md) · [Custos](custos-infra.md) · [Ensaio e migração](implantacao.md) |
| Priorizar UI/UX, site, login, produção ou expansão | [Sequência e decisões em aberto](proximos-passos.md) |
| Preparar uma missão, fazer auditoria ou passar para outra conta | [Protocolo e modelos](protocolo.md) |

## Como manter a memória

Em cada decisão importante, registre **o que mudou, por quê, quem decidiu, em qual escopo e com qual evidência**. Inclua correções de rumo, ideias adiadas, regressões, riscos aceitos e o que ainda precisa de prova. Atualize o [registro](decisoes.md), a página afetada e, se a situação mudou, o [estado](estado.md) e a [próxima ação](proximos-passos.md). Conserve a decisão anterior e aponte sua sucessora. Vincule a issue, a especificação, o ADR ou o handoff apropriado.

O repositório é público. Publique a síntese e use exemplos fictícios. Preserve em privado conversas brutas, identificação de clientes, credenciais, dados financeiros internos e evidências de produção que permitam identificar pessoas.

### Para iniciar outro chat

> Assuma a orquestração da Lívia em zazacknazzo/rj-studio-ai. Leia AGENTS.md e docs/orquestracao/README.md na main. Confira o estado remoto, as decisões e a próxima ação. Diga onde estamos, o que falta provar e o que você recomenda. Mantenha a documentação atualizada. Deixe a implementação com o Codex executor, salvo pedido explícito.
