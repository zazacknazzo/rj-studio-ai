# Handoff — conciliação de usage e eficiência nativa

- Repository/origin: zazacknazzo/rj-studio-ai, GitHub.
- Baseline aprovado: `296eb846d4c9a87b5f117f8049a051c5e85b11fd`;
  evolução Acer incorporada por fast-forward até `d7c0ef9`.
- Branch autorizada: `codex/ycloud-continuous-budget-20261205`, escritor exclusivo Mac.
- Acer conserva `codex/ycloud-live-20261205`; este chat não escreve nela nem na main.
- Escopo: liberar sobra de novas reservas após usage confirmado, depois reduzir
  tokens sem cortar personalidade, fatos ou conversa. Preservar AR-02, teto,
  expiração, destinatários, dados/segredos, named Tunnel/VPC e Mac aposentado.
- SHA remoto anterior verificado: `296eb846d4c9a87b5f117f8049a051c5e85b11fd`.
  Para o checkpoint desta entrega, consultar origin: nunca prever o próprio hash.

## Checkpoints

| CP | Trabalho | Verificação executada | Situação |
| --- | --- | --- | --- |
| CP1 | Baseline Acer reproduzida; spec/ADR0028 | 15 testes contínuos passaram | concluído |
| CP2 | Reserva vinculada, confirmação durável, crédito remoto/local idempotente, retomada financeira no boot | Journal, composição e workerd: conflito, pausa/emergência, cache/write, reinício, mês original, concorrência e teto líquido | implementado |
| CP3 | Schema nativo de seis campos, fatos compactos sem perda, developer prefix estável | Runtime HTTP mock, handoff, histórico/fatos/editorial; contrato constrained/eval preservado | implementado |
| CP4 | Medição offline, sem inferência | Snapshot privado com40 fatos:4.679→3.422 tokens proxy na saudação;26,86%; cinco casos:26,72–26,86% | executado; não é medidor do servidor |
| CP5 | Bateria offline integral | 2.738 testes passaram em263,98s; alterações finais recebem repetição focada e CI da SHA exata | CI/implantação verificar na entrega |

## Riscos e limites

Não há inferência paga nem mensagem real nesta tarefa. Não se comprovou qualidade
probabilística/cache real pelo benchmark offline. Modelo, raciocínio low, saída
1024, personalidade publicada e campos factuais/histórico permanecem. O ganho
de aproximadamente27% é proxy o200k_base sobre JSON completo, não desconto prometido na fatura.
`scripts/measure_openai_payload.py` usa tiktoken opcional, fora do runtime/lock.

O levantamento read-only da Cloudflare encontrou8 reservas/5 submissões,
R$30,031788 comprometidos e operação pausada; não são valores faturados. A cópia
Mac histórica contém apenas2 reservas YCloud. WAHA arquivado contém32 reservas
e27 métricas, sem vínculo inequívoco por reserva; não houve crédito legado.
O Acer tem o histórico atual e deve preservar todos esses dados. A nova lógica
concilia reservas criadas com vínculo, sem aplicar crédito ao carry antigo.

Instalar o Worker antes do runtime para que novas reservas tenham metadados
remotos. Verificar status `usage_settlement_profile=openai-sol-20261202-confirmed-v1`.
Não usar configuração antiga de Quick Tunnel. Preservar namespace, segredos,
VPC service/binding, política e counters. Status não ativa nem gera cobrança.
Perda de recibo mantém valor local mais restritivo e prova para retry financeiro;
nunca repetir geração/envio para conciliar dinheiro. Rollback antigo pode bloquear
o journal por reserva bruta; não editar nem apagar registros para desbloqueá-lo.

## Próxima ação exata no Acer

Com posse exclusiva da branch Acer, `git fetch origin`, conferir status/origin e
divergência, ler este handoff no checkpoint Mac publicado e reproduzir
`.venv/bin/pytest -q tests/test_ycloud_usage.py tests/test_openai_native_efficiency.py tests/test_ycloud_continuous.py`.
Incorporar o checkpoint Mac por merge normal, preservando avanços Acer e WIP.
Nunca reset/force/rebase nem copiar estado aposentado do Mac sobre o Acer.
Antes da atualização, usar o procedimento de parada/backup já instalado para
backend/console e preservar DB, journal/witness, publicação, .env e filas.
Atualizar o runtime systemd existente; não reinstalar WSL, Docker, tarefa Windows,
conector ou Tunnel. Boot permanece pausado e concilia apenas provas pendentes.
Conferir ready, perfil do witness, contadores/saldos, fila/inteligência v11 e
único emissor. Não enviar mensagem, fazer inferência de teste, retomar atendimento
ou ampliar destinatários só para validar esta alteração. Registrar o resultado
real no handoff Acer e publicar sua branch normalmente.
