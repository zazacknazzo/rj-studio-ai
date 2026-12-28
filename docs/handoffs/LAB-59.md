# #60 · R11 de desenvolvimento · D56

Revisão [5afe867](https://github.com/zazacknazzo/rj-studio-ai/commit/5afe867aaddf33175c0694273cf72d40ff29b79c) do PR #66. Segunda rodada autorizada somente após corrigir o bloqueio observado na R10. Duas conversas inéditas e no máximo 28 chamadas nas posições 413–440 (R$ 2,924544 de reserva). R10 + R11 limitadas a 44 chamadas. T11 inclui cancelamento após dupla confirmação de reserva. T12 termina após a reserva com reafirmação da chegada.

Canal simulado, PostgreSQL descartável e Worker local. Nenhuma entrega real, ativação, troca de credencial da instalação, acesso à amostra B ou às 237 chamadas independentes. A referência de teste aponta para o arquivo privado do laboratório.

## Execução única

Verificar o SHA completo da revisão do laboratório na branch codex/livia-60-d56-r11. O laboratório exige reconciliação das dez rodadas anteriores, banco descartável e Worker local. Não repetir a R11 depois de iniciada, editar evidências, renovar o grant ou contornar testes.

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
git clone --quiet --branch codex/livia-60-d56-r11 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 5afe867aaddf33175c0694273cf72d40ff29b79c
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
mkdir -m 700 -p .local
: "${TEST_KEY_PATH:?Caminho privado da chave aprovada para a R11}"
printf '%s\n' "$TEST_KEY_PATH" > .local/test-key-reference-r11
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py tests/test_luna_reception60.py
```

Após aprovação da suíte, executar uma vez. O comando exige as contraprovas assinadas e o teste do canal antes da primeira chamada paga.

```bash
"$PY" -B checks/livia/prova59.py live
```

Exigir vínculo de cada resposta, duas confirmações com interrupção e reentrega, nenhuma duplicação, uma única visita e recibo por operação. Na jornada com cancelamento, preservar a visita até o aceite e conferir a projeção das duas oportunidades no CRM. Não repetir a rodada.
