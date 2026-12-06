# Handoff — conciliação e pedido nativo no Acer

- Repository/origin: `zazacknazzo/rj-studio-ai`, HTTPS GitHub.
- Branch autorizada e escritor exclusivo: `codex/ycloud-live-20261205`, este chat
  Acer, por autorização do proprietário em06/12/2026 (arquivo e “aplique”).
- Baseline operacional encontrada: `5ee4b3a960229941c74815e5d410457879e1faa7`,
  checkout limpo em `codex/v1-final-review-20261206`. A branch Acer estava em
  `d7c0ef9e7c7b125f61d3689a6c471e78061939dd`, igual ao origin.
- Checkpoint incorporado: `928c0518a3980a1a02abce4009bee2beb680af80`.
  CI47702499533 inspecionado via API: SHA exata, jobs `offline` e
  `cloudflare-fixtures` concluídos/success.
- Preservar dados/segredos, publicação v11, política financeira, carry,
  autorização comercial já existente, controles humanos, AR-02 e aceite AUD-01.
  Não retomar atendimento, ampliar público, testar mensagem/inferência paga,
  escrever na branch Mac/revisão/main ou reescrever histórico.
- Últimos SHAs remotos efetivamente lidos antes do merge: baseline operacional,
  baseline Acer e checkpoint acima. Consultar origin para o checkpoint atual.

## Checkpoints

| CP | Trabalho e situação | Verificação própria |
| --- | --- | --- |
| 1 | Fetch, AGENTS, spec/ADR/handoffs lidos; checkpoint isolado no Linux | Runner offline:38 testes de usage/native/continuous passaram em64,66s |
| 2 | Estado real capturado, pausa explícita local/remota, serviços backend/console parados, backup privado integral | 63 arquivos comparados por SHA256; integridade e foreign keys dos dois SQLite passaram |
| 3 | Branch Acer avançou por merge normal até a baseline operacional; merge normal do checkpoint Mac preserva ambas as evoluções | Seis conflitos resolvidos mantendo audience/cutoff/locks/política factual e accounting em ordem |
| 4 | Integração ajustada e testes adicionais de reinício/settlement comercial | Primeiro recorte:100 passaram/3 falharam; fixtures adaptadas ao batching e hook de replay; os3 casos mais novo teste passaram (4/4 em22,12s) |
| 5 | Contrato real auditado em memória, sem inferência | v11/40 fatos/personalidade/histórico preservados; seis campos, developer prefix, explicit-only; gpt-6.1-sol/low/1024;19.286→14.299 bytes (25,86%) |
| 6 | Checks locais de código | Ruff, format500 arquivos, compileall e pip check passaram; primeiro npm26/27, falha de enroll em fixture durante contenção; repetição sequencial e CI integral pendentes neste checkpoint |

## Estado real e limites

O serviço estava ATIVO na chegada; a fotografia8 reservas/5 submissões do
handoff Mac já era histórica. A manutenção pausou deliberadamente via
`POST /ops/pause`, sem revogar/reconfigurar o público comercial aprovado.
Baseline pausada:10 reservas locais,9 remotas,6 submissões remotas; seis
deliveries delivered e três cancelled, sem pending/unknown/failed. Nenhuma
chamada/envio de teste foi executado por este chat.

Compromisso local bruto/líquidoR$32,184348; witnessR$31,108068; diferença
conservadoraR$1,076280 já existia antes da atualização. Carry anteriorR$23,091288
preservado. As10 reservas locais são legadas sem vínculo novo; não recebem
crédito automático, nem se atribui essa diferença a consumo faturado.
Nenhum journal/counter foi editado, apagado ou zerado.

Witness autenticado já devolve
`usage_settlement_profile=openai-sol-20261202-confirmed-v1` e a mesma política
e autorização de público local. Worker, namespace, binding VPC/named Tunnel,
segredos, tarefa Windows e supervisão não foram reinstalados/alterados.
Mac aposentado permaneceu fora da operação.

O ganho aproximado27% em tokens pertence à medição offline do checkpoint Mac.
No Acer foram medidos bytes; tokenizador opcional ausente, sem nova medição de
tokens, cache real, fatura ou qualidade probabilística.

Backup e provas completas ficam somente na raiz privada existente, fora do Git.
Baseline lógica de todas as tabelas dos dois bancos foi capturada antes do boot.

## Comandos e próxima ação exata

Executados como `livia` na distribuição `Livia-Acer`:

```sh
git fetch origin
git fetch origin refs/heads/codex/ycloud-continuous-budget-20261205:refs/remotes/origin/codex/ycloud-continuous-budget-20261205
git switch codex/ycloud-live-20261205
git merge --no-edit 5ee4b3a960229941c74815e5d410457879e1faa7
git merge --no-ff --no-commit 928c0518a3980a1a02abce4009bee2beb680af80
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python -m pip check
```

Os testes Python passaram pelo `scripts/check_telnyx_offline.py` com o Python
da `.venv`, ambiente sem credenciais e bloqueio de sockets IP. O snapshot Mac
e cada recorte têm diretórios novos em `work/usage-*`, sem dados reais.

Concluir repetição sequencial do npm/protocolo, publicar somente a branch Acer,
verificar CI da SHA exata, iniciar os serviços systemd existentes pausados e
comparar todas as tabelas/configuração/prefixo do journal com a baseline.
Registrar resultado final e próximo comando, sem inferência nem ativação.
