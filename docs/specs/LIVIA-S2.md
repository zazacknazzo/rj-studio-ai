# Lívia S2 · contrato local

Ordem aprovada pelo proprietário em [#23](https://github.com/zazacknazzo/rj-studio-ai/issues/23),
sobre 42a147b. Direção do [PR 21](https://github.com/zazacknazzo/rj-studio-ai/pull/21).
Uma operação sintética no Mac. Sem S3, segmentos, configurações comerciais,
Acer, envio, implantação ou alteração da composição instalada.

| Tela S1 | Referência no console atual | Contrato S2 |
| --- | --- | --- |
| Início | estado observado e /admin/conversations | GET /api/state traz contagens e relógio da consulta |
| Conversas | /admin/conversations/{id} e /ops/conversations | histórico local, apenas saídas aceitas, controles e revisão opaca |
| Pendências | conversation_handoffs e release-handoff | episódio, motivo, espera, assumir, baixa independente e devolução |
| Conexões | diagnóstico de execução | saúde do executor local, modelo simulado, WhatsApp indisponível |
| Personalidade | /admin/knowledge | preferências do mesmo snapshot de VersionedContext, leitura |
| Conhecimento | /admin/knowledge | fatos sintéticos aprovados do snapshot, leitura |

## Lacunas e critérios observáveis

O console existente compõe serviços de canal e orçamento. A S2 terá entrada
separada em loopback, sessão privada de operador e SQLite próprio. Sem
importar Settings comerciais ou montar o console. Prévia estática separada.
Validar sessão, origem, concorrência e persistência pela API e pelo Chrome.
Sem dados demonstrativos de reserva no modo integrado. Estados de espera,
vazio, erro e reconexão devem manter a navegação S1 em desktop e celular.

POST /api/action identifica o comando. Ingresso com proveniência sintética,
MessageBatchingMixin, ProcessingRunner, MessageResponder, contexto versionado,
validação e entrega do núcleo. Simular somente as fronteiras de canal e modelo.
Inspecionar requisição ao modelo para provar fatos, histórico e personalidade.
Verificar agrupamento, atrasos, duplicatas e áudio no caminho protegido existente.
O teste não mede qualidade de geração nem entrega comercial.

Assumir usa pause. Texto humano entra como HumanMessageObserved. Resolver
libera somente o episódio revisado sob pausa operacional. Devolver exige
confirmação e revisão atual, sem bloqueios, com resume apenas para mensagens
futuras. Exercitar em duas abas, recusa de sessão inválida, escrita falha,
confirmação perdida, pausa global e reinício. Não repetir POST ambíguo.
A S1 não tinha persistência, autenticação, captura ou baixa real.

Backlog aprovado para depois da S2 — refinar UX de Personalidade e Conhecimento.
Sem edição ou publicação aqui. AUD-01 aberto, AR-02 restrito, f409755 desconhecido.
