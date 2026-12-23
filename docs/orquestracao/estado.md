# Estado da Lívia em 23/12/2026

[Início](README.md) · [Próximos passos](proximos-passos.md) · [Como atualizar](protocolo.md)

**A V2 integrada está disponível para avaliação local no Mac pelo PR #48.** Os dois PRs de produto continuam abertos nesta conferência. A próxima etapa é a revisão de interface e usabilidade pelo responsável pelo produto, acompanhada de uma auditoria das duas entregas. A situação ao vivo do WhatsApp do salão não foi verificada nesta atualização documental.

## Mapa de versões

| Referência verificada | Conteúdo | Alcance da prova |
| --- | --- | --- |
| [PR #43](https://github.com/zazacknazzo/rj-studio-ai/pull/43) e [PR #44](https://github.com/zazacknazzo/rj-studio-ai/pull/44) · [44fa333](https://github.com/zazacknazzo/rj-studio-ai/commit/44fa3333861abc645f808b6e01a523ed53c38bad) | Arquitetura C, Serviços, recepção, cálculo de totais e pedido de horário em Pendências | Integrados. A equipe ainda confere a vaga nessa linha. |
| [5131d1e](https://github.com/zazacknazzo/rj-studio-ai/commit/5131d1eff4ab7fccdaac1daeaa11e64e47ca8442) | Base de `main` verificada antes desta atualização de documentação | Adiou a importação de conversas antigas. Nenhuma mudança de aplicação nesse commit. |
| [#45](https://github.com/zazacknazzo/rj-studio-ai/issues/45) → [PR #46](https://github.com/zazacknazzo/rj-studio-ai/pull/46) · [d7e12e3](https://github.com/zazacknazzo/rj-studio-ai/commit/d7e12e37edc8819ca77a3f1e018007dbdb96657c) | `codex/livia-v2-agenda` → `main`. CP9, 13 commits sobre a base conferida | Agenda própria, equipe, visita composta, ficha e conversa com captura. Visual da Agenda aprovado. |
| [#47](https://github.com/zazacknazzo/rj-studio-ai/issues/47) → [PR #48](https://github.com/zazacknazzo/rj-studio-ai/pull/48) · [55ded52](https://github.com/zazacknazzo/rj-studio-ai/commit/55ded52fa4aa092180e7ce143e84ad2744092251) | `codex/livia-v2-crm-memoria` → `codex/livia-v2-agenda`. CP6, 7 commits adicionais | Inclui Agenda, Clientes, memória híbrida, oportunidades, fila e sugestão. Aguarda avaliação integrada. |

**Dependência crítica.** Avaliar o produto completo na ponta de #48. Para revisar as mudanças, comparar primeiro #46 com sua base e depois #48 com #46. Se houver autorização de integração dessas entregas, resolver a base da Agenda primeiro. Conferir novamente o destino, o diff e a CI de #48 após a integração de #46, sobretudo se houver squash ou exclusão da branch. As missões #45 e #47 terminam com PR para revisão. Não autorizam merge nem produção.

## Evidências que permitem retomar

| Entrega | O que consultar | Resultado publicado naquele SHA |
| --- | --- | --- |
| Agenda | [Handoff CP9](https://github.com/zazacknazzo/rj-studio-ai/blob/d7e12e37edc8819ca77a3f1e018007dbdb96657c/docs/handoffs/TICKET-45.md) · [13 jornadas](https://github.com/zazacknazzo/rj-studio-ai/blob/d7e12e37edc8819ca77a3f1e018007dbdb96657c/docs/evidence/agenda45/v2/README.md) · [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51370283287) | PostgreSQL 147 aprovados sem pulos. Worker local 20. Offline 3.080 aprovados e 22 ignorados. |
| Recepção integrada | [Especificação completa](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/specs/V2.md) · [Handoff CP6](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/handoffs/TICKET-47.md) · [Galeria](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/evidence/crm47/README.md) · [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51422900202) | PostgreSQL e pgvector 195 aprovados sem pulos. Worker local 20. Offline 3.109 aprovados e 27 ignorados. |
| Memória e canal | [Avaliação](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/evals/V2/README.md) · [Prova do canal](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/evidence/crm47/CANAL.md) | Embeddings locais reais. Extração por regras. Fotos representadas por texto, geração e auditoria simuladas, saída capturada. |

As duas execuções de CI terminaram com sucesso. Contagens vêm dos PRs e incluem seleções que se sobrepõem. Não somar. A homologação não mede a qualidade dos dois Lunas reais, o custo por atendimento, a entrega pelo WhatsApp ou a restauração comercial.

## Retomada no Mac

Abrir **Lívia V2.app** da entrega de #48. O atalho abre a sessão privada da gerência fictícia no endereço local `127.0.0.1:4247/#pendencias`. Em outra janela o endereço pode pedir login. A Agenda isolada de #46 usa a porta 4246. A instalação operacional documentada usa 4185. Mantenha as três separadas.

1. Em **Atenção necessária hoje**, abrir Bianca Ribeiro, uma cliente fictícia. Ver a sugestão antes de assumir. Editar, trocar de conversa e voltar. Conferir a escrita e a seleção.
2. Localizar uma tarefa de foto, uma oportunidade sem reserva e uma memória ligada a uma visita. Verificar o que é informação interna e o que a cliente pode receber.
3. No ensaio com escrita, usar outra cópia descartável. Disputar uma vaga, mudar uma preferência durante a edição e reiniciar. Confirmar uma única visita e nenhum envio duplicado.

A carga inicial tinha 45 fichas, 55 visitas, 7 conversas, 12 tarefas abertas e 6 sugestões. Datas e a janela de 24 horas avançam. Distinguir expiração de regressão. Os rascunhos valem na janela atual. A experiência completa foi apresentada como gerência. Validar o acesso de cada função antes de prometer o mesmo fluxo à recepção.

**Próxima verificação independente.** Partir do [CP6](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/handoffs/TICKET-47.md). Em ambiente de teste recém-preparado, executar `.venv/bin/python checks/livia/crm47.py` e depois repetir com `--browser webkit`, em série. Preservar a massa de avaliação. Conferir a [lista de lacunas](proximos-passos.md) antes de emitir o parecer.
