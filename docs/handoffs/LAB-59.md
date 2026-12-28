# #60 · R07 de desenvolvimento · D54

Avaliação de [01ab022](https://github.com/zazacknazzo/rj-studio-ai/commit/01ab02265abe772737c657c23894c7554ec255bd) pelo orquestrador. Execução privada no Mac em canal simulado. Uma ordem do titular para até 71 chamadas, reservando no máximo R$ 7,415808. Mesmo livro da #60, com 329 de 400 chamadas de desenvolvimento já usadas. Sem tocar na amostra B, nas 237 chamadas independentes, nos canais pessoais ou comerciais.

A R06 parou por autenticação na primeira requisição. Conservar integralmente a reserva da tentativa 329, sem atribuir custo zero nem editar o registro. Nova ordem do titular só para o restante. A R07 usa uma nova credencial de teste, verificada em consulta de metadados. A referência local contém somente o caminho absoluto de um arquivo privado, nunca o segredo em si. Não reutilizar a chave da instalação. Qualquer nova incerteza de consumo encerra a rodada.

## Execução única

Verificar o SHA completo da revisão do laboratório na branch codex/livia-60-d54-r07. O laboratório exige reconciliação das seis rodadas anteriores, banco descartável e Worker local. Não repetir a R07 depois de iniciada, editar evidências, renovar o grant ou contornar testes.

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
git clone --quiet --branch codex/livia-60-d54-r07 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 01ab02265abe772737c657c23894c7554ec255bd
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
mkdir -m 700 -p .local
: "${TEST_KEY_PATH:?Caminho privado da chave aprovada para a R07}"
printf '%s\n' "$TEST_KEY_PATH" > .local/test-key-reference-r07
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py tests/test_luna_reception60.py
```

Após aprovação da suíte, executar uma vez. O comando exige as contraprovas assinadas e o teste do canal antes da primeira chamada paga.

```bash
"$PY" -B checks/livia/prova59.py live
```

Sete jornadas inéditas, 17 turnos. Conferir o histórico completo de resposta, interrupções, naturalidade, iniciativa comercial, contexto, pausas, horários, cancelamento, conflito e silêncios. Conferir efeitos no CRM, Agenda e recibos inclusive em falha. Registrar somente agregados e parecer em docs/orquestracao. Sem publicar falas do canal, identificadores, caminhos privados ou credenciais. Operação independente de homologação ou liberação pessoal.
