# #60 · R08 de desenvolvimento · D55

Revisão [2a0b5cc](https://github.com/zazacknazzo/rj-studio-ai/commit/2a0b5ccd02b69110fb39c4de88700372c8679f25) do PR #66. Uma jornada inédita com quatro turnos e cinco mensagens de entrada fictícias. Somente mediante ordem do titular. Até 18 chamadas de desenvolvimento e R$ 1,880064 de reserva. Das 400 chamadas acumuladas, 382 já foram consumidas. Preservar o valor integral da tentativa 329 sem uso informado. Interromper em qualquer nova incerteza de consumo.

Canal simulado, PostgreSQL descartável e Worker local. Nenhuma entrega real, ativação, troca de credencial da instalação, acesso à amostra B ou às 237 chamadas independentes. A referência de teste aponta para o arquivo privado do laboratório.

## Execução única

Verificar o SHA completo da revisão do laboratório na branch codex/livia-60-d55-r08. O laboratório exige reconciliação das sete rodadas anteriores, banco descartável e Worker local. Não repetir a R08 depois de iniciada, editar evidências, renovar o grant ou contornar testes.

```bash
set -eu
umask 077
: "${LAB_SHA:?SHA completo do laboratório}"
BASE="$HOME/Documents/Codex/2026-12-26/new-chat-3/work"
PY="$BASE/repo/.venv/bin/python"
LAB="$BASE/private/extension59"
test -x "$PY"
test -x "$BASE/repo/infra/waha-authority/node_modules/.bin/workerd"
command -v node >/dev/null
D="$(mktemp -d "${TMPDIR:-/tmp}/livia59.XXXXXXXX")"
git clone --quiet --branch codex/livia-60-d55-r08 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 2a0b5ccd02b69110fb39c4de88700372c8679f25
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
mkdir -m 700 -p .local
: "${TEST_KEY_PATH:?Caminho privado da chave aprovada para a R08}"
printf '%s\n' "$TEST_KEY_PATH" > .local/test-key-reference-r08
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py tests/test_luna_reception60.py
```

Após aprovação da suíte, executar uma vez. O comando exige as contraprovas assinadas e o teste do canal antes da primeira chamada paga.

```bash
"$PY" -B checks/livia/prova59.py live
```

Exigir uma única opção compatível na primeira resposta e nenhuma escrita de visita. Após a interrupção e reentrega, uma reserva única com dois serviços, mesma titular e ficha. A visita permanece ativa ao solicitar cancelamento. Exigir pergunta auditada, escolha vinculada e aceite posterior. No último turno, exigir comprovante da mesma visita cancelada, versão seguinte e CRM coerente. Conferir destinatário e relação causal das quatro saídas, ausência de revisão e consumo informado. Captura concluída não implica aprovação. Publicar apenas agregados. Não repetir a rodada.
