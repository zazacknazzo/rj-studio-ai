# Lívia · guia do produto e do piloto

A Lívia ajuda pequenas empresas a atender pelo WhatsApp. Ela usa o contexto da conversa e o conhecimento aprovado pela empresa para orientar o cliente, conduzir o próximo passo comercial e chamar uma pessoa quando precisa de ajuda. A equipe deve conseguir acompanhar a operação pelo celular, assumir uma conversa e decidir quando devolver o atendimento à Lívia.

**Objetivo imediato** — preparar um piloto pago e assistido com três empresas, uma de advocacia, uma agência de eventos e um escritório de contabilidade. A experiência do RJ Studio é o ponto de partida. Cada empresa terá sua própria operação sobre a mesma base de código.

Este guia registra direção de produto. A presença de uma funcionalidade aqui não comprova implementação, aprovação de uma versão ou disponibilidade em produção.

## Por onde começar

- **Antes de recomendar tecnologia ou arquitetura** — [comparar alternativas, custos futuros e reversibilidade](decisoes.md).

- **Produto e interface** — leia a jornada abaixo e o [roteiro de entrega](entrega.md).
- **Engenharia** — leia o [contrato de modularidade](modularidade.md) e o [AGENTS.md](../../AGENTS.md). Confirme a branch e a especificação aplicáveis antes de implementar.
- **Histórico** — [produto](../PRODUCT.md), [roadmap](../ROADMAP.md), [vocabulário](../CONTEXT.md) e [arquitetura da V0.1](../ARCHITECTURE.md). Verifique o código da referência escolhida antes de atribuir um recurso à versão atual.

## Decisão de escopo · 18/12/2026

A restrição de empresa única até a V7 continua sendo o contexto das versões históricas do salão. Para a nova frente do piloto, antecipamos a configuração e o isolamento mínimos entre empresas. A plataforma de autosserviço em escala continua fora desta etapa. A numeração S0–S5 organiza entregas do piloto e não renomeia as versões V0–V7.

Desenvolver no Mac com base no GitHub. O Acer e a instalação do salão ficam fora do escopo. Preservar o comportamento original como referência de regressão. Não importar bancos, conversas ou credenciais de produção. Não assumir que a branch padrão contém todas as funcionalidades.

## Experiência que queremos entregar

1. A implantação assistida configura o negócio, conecta o WhatsApp e valida personalidade, conhecimento e limites com a responsável.
2. A responsável instala o aplicativo web no celular, entra e vê se o atendimento está funcionando, o que requer ação e quando houve a última atualização.
3. Em **Conversas**, acompanha o histórico e assume quando necessário. Em **Pendências**, encontra motivo, horário e contexto suficiente para agir. Resolver uma pendência e devolver a conversa à IA são ações distintas.
4. Em **Conhecimento** e **Personalidade**, revisa serviços, regras e tom. Pode testar uma alteração antes de publicá-la para sua empresa.
5. Em **Conexões**, entende se o canal está ativo e o que fazer quando falha. Pausar e retomar devem ser ações claras e verificáveis.

Priorizar telas móveis, linguagem simples, acessibilidade e estados de carregamento, vazio, erro e desconexão. O atendimento deve ser natural, sem apresentação espontânea, sem fingir identidade humana e sem inventar condições comerciais.

## Como medir o piloto

Acompanhar por empresa a disponibilidade observada, mensagens sem tratamento, tempo de resposta, duplicidades, pendências em aberto, custo por conversa e resultado comercial definido com a responsável. Registrar o que ainda não pode ser medido. A meta é a operação diária autônoma após configuração assistida.

Cadastro, cobrança e suporte podem ser manuais no piloto. Lançamento público, checkout autônomo, aplicativos nativos e catálogo amplo de integrações ficam para decisões posteriores.
