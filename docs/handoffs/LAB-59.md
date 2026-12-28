# #60 · R10 de desenvolvimento · D56

Revisão [952b12e](https://github.com/zazacknazzo/rj-studio-ai/commit/952b12e6958486dfd61554ee5d394b91a27f3eb5) do PR #66. Validação com os dois Lunas. T11 consulta, reserva com confirmação interrompida e reentrega, pergunta de cancelamento e aceite. T07 começa com uma reserva fictícia vinculada e testa os dois turnos de cancelamento de outra cliente. Máximo de 26 chamadas de desenvolvimento das posições 397 a 422, R$ 2,715648 de reserva. O preparo simulado não conta como inferência real. Exigir ordem privada da R10 em separado e verificar a retenção da R06 e a R09 parcial. Não repetir.

Canal simulado, PostgreSQL descartável e Worker local. Nenhuma entrega real, ativação, troca de credencial da instalação, acesso à amostra B ou às 237 chamadas independentes. A referência de teste aponta para o arquivo privado do laboratório.

## Execução única

Verificar o SHA completo da revisão do laboratório na branch codex/livia-60-d56-r10. O laboratório exige reconciliação das nove rodadas anteriores, banco descartável e Worker local. Não repetir a R10 depois de iniciada, editar evidências, renovar o grant ou contornar testes.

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
git clone --quiet --branch codex/livia-60-d56-r10 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 952b12e6958486dfd61554ee5d394b91a27f3eb5
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
mkdir -m 700 -p .local
: "${TEST_KEY_PATH:?Caminho privado da chave aprovada para a R10}"
printf '%s\n' "$TEST_KEY_PATH" > .local/test-key-reference-r10
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py tests/test_luna_reception60.py
```

Após aprovação da suíte, executar uma vez. O comando exige as contraprovas assinadas e o teste do canal antes da primeira chamada paga.

```bash
"$PY" -B checks/livia/prova59.py live
```

Na preparação, exigir uma ficha, uma visita confirmada, duas oportunidades, dois envios simulados e um comprovante de reserva. No primeiro turno real, confirmar preservação da visita e pergunta de cancelamento autorizada. Somente depois do aceite, conferir versão, comprovante de baixa, destinatário, horário, projeção do CRM e conteúdo das duas respostas. A captura não comprova aprovação.
