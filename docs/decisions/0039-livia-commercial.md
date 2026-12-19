# 0039 · Inteligência e ritmo da Lívia · [#30](https://github.com/zazacknazzo/rj-studio-ai/issues/30)

Experimento reversível, somente em laboratório. A operação preserva os ADRs 0026,
0027, 0035 a 0038. AUD-01 aberto, AR-02 restrito. Nenhum compromisso externo.

## Contratos observados em a0bee62

O gateway em livia_pg autentica e seleciona o canal dedicado. YCloudStore e
MessageBatchingMixin conservam originais, elegem líder e suprimem membros.
O líder usa uma geração. VersionedContext combina publicação, histórico visível
e fatos principais, mantendo referências recentes fora da prova numérica.
application chama o gerador, grounding.finalize_reply, política de handoff e
complete_generation. O perfil nativo usa o contrato OpenAI compacto e as orientações
da persona. Simulação usa PgStore, Simulator e CompanyCapture. O dialeto de
driver e schema001 reproduz o contrato de persistência e ordenação das migrations.

Há unicidade em messages.in_reply_to_message_id, outbound_deliveries.outbound_message_id,
submission_key e evidência YCloud por provider_message_id. Na entrega real,
_current_submission casa mensagem exata, escopo, revisão, tentativa e lease.
A permissão efêmera é consumida antes do POST. No contínuo, model e consume usam
logical_identity do mesmo inbound. O Durable Object em ycloud-witness.mjs exige
model:identity e recusa consume:identity já existente, inclusive após pausa.
externalId só correlaciona. Gerar chaves filhas no cliente violaria esse contrato.

## Opções e recomendação para o piloto

Sem preços novos contratados. Prazos e suporte em esforço relativo, horas e
custos reais desconhecidos. Manter o atual é imediato e fácil de reverter,
preserva segurança e custo, mas tem janela curta fixa, pouca continuidade
distante e só uma entrega. Preferir uma proposta tipada na inferência existente
(esforço médio, mais tokens e risco de recusa por tamanho). A IA decide a voz.
Validar plano e prefixos, recuar para o texto íntegro seguro antes de enviar.
Regras por pontuação custam pouco mas separam condições. Uma segunda geração
adicionaria latência, reserva, exposição e dependência sem ganho medido.

Usar banco e papel atuais por empresa, extensões aditivas só no banco sintético
(esforço médio, mais armazenamento, migração e backup por empresa). Busca vetorial
externa exigiria replicar isolamento, exclusão, índices, credenciais, manutenção
e exportação, com nova superfície de falha e privacidade. Rever com medição de
recall e custo de busca quando crescerem histórico ou conexões. Um cluster ainda
é domínio comum de falha. Nunca migrar o DDL do canal selado por efeito colateral.

Multibalão real requer novo contrato aprovado em separado (esforço alto).
Reservar contagem total atomicamente com teto, vincular ao mesmo model uma
única raiz imutável com escopo, revisão, quantidade, ordem e hashes exatos.
Testemunhar cada índice uma vez com autorização local e externa, reconciliar
tombstones legados como planos esgotados, correlacionar callbacks e evidências
por segmento, projetar só aceites no histórico e testar restauração, queda e
concorrência. Mudar também as unicidades e o selo em migração coordenada.
Sem isso manter um único envio. Digitação marca leitura e fica desligada.

Saída sob responsabilidade da engenharia antes de integrar com 2A. Congelar
escritas, comparar evidências e pendências, ensaiar dump e restauração isolada,
preservar diário e exclusões posteriores. Desligar seleção experimental e
reverter código sem regredir o banco, saldos ou rearmar unknown. Não promover
sem auditoria e aceite de cada capacidade. Sem #29.

Estudo: [saída estruturada](https://developers.openai.com/api/docs/guides/structured-outputs),
[avaliação](https://developers.openai.com/api/docs/guides/evaluation-best-practices),
[LongMemEval](https://arxiv.org/abs/2410.10813),
[aceite direto](https://ycloud.readme.io/reference/whatsapp_message-send-directly),
[leitura](https://nndocs.ycloud.com/reference/whatsapp_inbound_message-typing).
