# Exceção temporária para WAHA comercial supervisionado

Status: autorizada pelo proprietário em 02/12/2026, depois da exposição específica
da limitação de restauração conjunta AUD-01/AR-02. Resposta explícita:
“assumo o risco, pode viabilizar a operação comercial”.

Esta decisão altera a exigência operacional do ADR 0023 somente para a janela
temporária do RJ Studio, sob a aceitação expressa acima. Não declara correção de
AUD-01/AR-02, independência administrativa, prontidão SaaS ou produção irrestrita.

O mesmo pipeline canônico e a autoridade local com HMAC são usados nos dois modos.
Modo, audiência e aceitação de risco integram o escopo autenticado. A autorização
comercial é um registro separado no ledger, nunca inferida da aceitação do risco
de restrição do provedor nem de uma simples variável de audiência.

Limites da janela: no máximo uma hora por autorização explícita, 20 chamadas e
20 intenções acumuladas, 500 mil tokens e US$ 1 de reserva acumulada. Iniciar,
reiniciar, parear, mudar de modo ou reconectar não renova prazo nem consumo.
O perfil de WhatsApp permanece o mesmo ao mudar apenas o modo; bancos e ledgers
anteriores são preservados. Boot fecha os controles; emergência invalida o prazo.

Somente mensagens individuais autenticadas, iniciadas pelo Customer, podem gerar
AI Reply. Cada envio exige o inbound e a resposta persistidos, binding exato de
conta/destinatário/corpo, permissão de uma tentativa e verificação atual da conta.
Sem envio avulso, campanha, grupo, broadcast, retry de unknown ou relaxamento de
opt-out, intervenção humana, isolamento, autenticação e privacidade.

Pausar a Conversation antes da resposta manual continua sendo o procedimento
seguro; echo pode faltar. Echo próprio exige ID exato da entrega persistida.
Resultado ambíguo bloqueia novas permissões, sem retry automático. A aceitação de
restauração conjunta não autoriza apagar ou reconstruir evidência ambígua.

O aceite comercial é estritamente supervisionado e limitado. Conversa/recibo,
qualidade, latência e uso reais devem ser observados; testes offline não os provam.

## Continuidade: opção local persistente preparada

A missão de continuidade de 02/12 autorizou preparar controles cotidianos e o
proprietário dispensou obter custódia independente nesta etapa. A implementação
adiciona uma autorização local persistente distinta da janela acima: conta e
escopo explícitos, tetos absolutos cumulativos, consumo e revogações preservados,
boot pausado e emergência revogando a política. Nenhum registro de autorização
persistente é criado pela instalação; sua ativação exige aprovação específica do
escopo, dos tetos e do risco de restauração conjunta pelo proprietário.

A política é uma entrada autenticada e ancorada nos registros locais existentes,
sem trocar a identidade do escopo ou reinterpretar autorizações antigas. Não há
renovação horária nem reset diário. Os grants de uma tentativa continuam breves e
consumíveis uma única vez. O limite absoluto de 200 intentos contém o crescimento
do ledger local de snapshots; ampliar capacidade exige nova evolução, sem apagar
inventário de deduplicação. Optou-se por essa exceção local limitada, sujeita ao
aceite residual, enquanto a custódia externa foi dispensada pelo proprietário.
AUD-01/AR-02 permanecem abertos. Isso não altera a autoridade Cloudflare B3 nem
atribui independência administrativa a diretórios, HMAC ou contas do mesmo dono.
