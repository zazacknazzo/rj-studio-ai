# #60 · R12 de desenvolvimento · D56

Revisão [9687111](https://github.com/zazacknazzo/rj-studio-ai/commit/96871112c194aa248e00a5ec6cd81ecbea13e529) do PR #66. Terceira rodada com ordem específica do titular e sem ampliação do teto. Duas reservas inéditas, interrupção de cada primeira confirmação e reentrega. Só o saldo de 20 chamadas, posições 421 a 440. Reserva máxima de R$ 2,088960. A R10 e a R11 anteriores usaram juntas 24 das 44 autorizadas.

Canal simulado, PostgreSQL descartável e Worker local. Nenhuma entrega real, ativação, troca de credencial da instalação, acesso à amostra B ou às 237 chamadas independentes. A referência de teste aponta para o arquivo privado do laboratório.

## Execução única

Verificar o SHA completo da revisão do laboratório na branch codex/livia-60-d56-r12. O laboratório exige reconciliação das onze rodadas anteriores, banco descartável e Worker local. Não repetir a R12 depois de iniciada, editar evidências, renovar o grant ou contornar testes.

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
git clone --quiet --branch codex/livia-60-d56-r12 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 96871112c194aa248e00a5ec6cd81ecbea13e529
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
mkdir -m 700 -p .local
: "${TEST_KEY_PATH:?Caminho privado da chave aprovada para a R12}"
printf '%s\n' "$TEST_KEY_PATH" > .local/test-key-reference-r12
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py tests/test_luna_reception60.py
```

Após aprovação da suíte, executar uma vez. O comando exige as contraprovas assinadas e o teste do canal antes da primeira chamada paga.

```bash
"$PY" -B checks/livia/prova59.py live
```

Exigir que chegue uma resposta para a última mensagem, com uma única reserva para a titular e dois serviços vinculados. Conferir o comprovante e os estados da Agenda e do CRM. Não repetir.
