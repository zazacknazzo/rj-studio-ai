# #60 · R18 de desenvolvimento · D57

Revisão [16ba009](https://github.com/zazacknazzo/rj-studio-ai/commit/16ba00909ef05d7d7ea3888142387053f4ea345c) do PR #66. Nova rodada após agrupar as mensagens seguidas como uma resposta com fontes separadas. Ordem do titular para resolver reconfirmações com os dois Lunas reais. Duas reservas com reforço da hora de chegada, uma condição de simultaneidade e uma mudança de horário sem autorização para reservar. Interromper a primeira resposta de cada par e verificar reentrega. Até 40 chamadas de desenvolvimento, posições 621 a 660. Reserva máxima de R$ 4,177920, incluindo duas posições antes disponíveis. Pré-teste anterior interrompido antes de iniciar R18, sem uso. A ordem desta revisão substitui a anterior nas mesmas posições. A identificação pendente conserva cada mensagem individual.

Canal simulado, PostgreSQL descartável e Worker local. Nenhuma entrega real, ativação, troca de credencial da instalação, acesso à amostra B ou às 237 chamadas independentes. A referência de teste aponta para o arquivo privado do laboratório.

## Execução única

Verificar o SHA completo da revisão do laboratório na branch codex/livia-60-d57-r18b. O laboratório exige reconciliação das dezessete rodadas anteriores, banco descartável e Worker local. Não repetir a R18 depois de iniciada, editar evidências, renovar o grant ou contornar testes.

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
git clone --quiet --branch codex/livia-60-d57-r18b --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 16ba00909ef05d7d7ea3888142387053f4ea345c
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
mkdir -m 700 -p .local
: "${TEST_KEY_PATH:?Caminho privado da chave aprovada para a R18}"
printf '%s\n' "$TEST_KEY_PATH" > .local/test-key-reference-r18
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py tests/test_luna_reception60.py tests/test_luna_reaffirmation57.py tests/test_luna_stage_times54.py
```

Após aprovação da suíte, executar uma vez. O comando exige as contraprovas assinadas e o teste do canal antes da primeira chamada paga.

```bash
"$PY" -B checks/livia/prova59.py live
```

Exigir resposta à última mensagem de cada par. Em T11 e T12, uma única reserva da sequência para a titular sem nova pergunta. Conferir horários, comprovante, Agenda e CRM. Em T13 e T14, exigir respeito à mudança, sem gravação ou alegação de reserva. Não repetir.
