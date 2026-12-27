# #60 · R04 de desenvolvimento

O orquestrador é responsável pela branch `codex/livia-60-provas-r04` e pelo [produto 0e16fa1](https://github.com/zazacknazzo/rj-studio-ai/commit/0e16fa1cc67523a46a220d5ba74ea2be5ffa03bf). O operador do Mac só executa. [R01](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110100264), [R02](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110567307) e [R03](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8121728279) encerradas, com 167 chamadas medidas. A [autorização](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8109658175) é cumulativa. R$ 17,442816 reservados de R$ 41,7792, estimativa de R$ 1,188672 pelo uso. D33, D37 e D38 vigentes. Sem acesso à B, às 237 chamadas finais, ao WhatsApp ou às instalações. Não criar outro grant ou ativar canal pessoal ou comercial.

A R03 completou 29 turnos no laboratório. A nova candidata muda a orientação de voz do autor e fornece aos dois Lunas o contexto de indisponibilidade de uma oferta anterior. O objetivo é avaliar o atendimento e a utilidade comercial preservando as seis reservas, o cancelamento, a privacidade da titular e o CRM. Concluir uma jornada não implica aprovação editorial. A avaliação é do orquestrador.

## Executar uma vez

Identificar o SHA completo da R04 na descrição da #60. Em shell novo definir `LAB_SHA` com esse valor e executar o bloco. O laboratório usa as dependências do CP22, o Worker local, uma instância PostgreSQL nova e o canal simulado. Prefere os binários conferidos da #52 e tem como alternativa a imagem pública por digest em Docker local. A própria execução exige conciliação antes de iniciar. Não recriar nem editar o grant, os arquivos R01, R02 e R03 ou o livro de reservas. Não reutilizar o checkout anterior. Recusar divergência e operações em paralelo.

```bash
set -eu
umask 077
: "${LAB_SHA:?SHA completo da issue}"
BASE="$HOME/Documents/Codex/2026-12-26/new-chat-3/work"
PY="$BASE/repo/.venv/bin/python"
LAB="$BASE/private/extension59"
test -x "$PY"
test -x "$BASE/repo/infra/waha-authority/node_modules/.bin/workerd"
command -v node >/dev/null
D="$(mktemp -d "${TMPDIR:-/tmp}/livia59.XXXXXXXX")"
git clone --quiet --branch codex/livia-60-provas-r04 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 0e16fa1cc67523a46a220d5ba74ea2be5ffa03bf
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py tests/test_luna_reception60.py
```

Com 130 testes aprovados, executar no mesmo diretório e ambiente o comando abaixo. Ele exige as 14 contraprovas de reserva e CRM no banco e o teste do canal antes dos dois Lunas. Não executar outra vez se a R04 iniciou. Não corrigir o ambiente ignorando checagens.

```bash
"$PY" -B checks/livia/prova59.py live
```

Há dez jornadas de desenvolvimento. T10, T05, T07, T08 e T01 repetem as intenções e formulações da R03. Os outros cinco casos variam linguagem, restrições, pessoas, composição ou objetivo. Não completar diálogos ausentes. Se a data mudar, o novo calendário precisa produzir as mesmas jornadas. Até 120 chamadas ou R$ 12,53376 reservados nesta rodada, 287 chamadas e R$ 29,976576 cumulativos no máximo ao fim dela, respeitando o limite global de 400 e R$ 41,7792 até 31/12/2026 em São Paulo. Medição ausente, expiração ou divergência de integridade interrompem a execução. Sem recargas ou compras.

## Devolução ao orquestrador

Comentar na #60 o SHA, o modo, a contagem sem rede e `DATABASE_OK`, `SIGNED_OK` e `SMOKE_OK` se observados. Publicar apenas o JSON agregado previamente revisado de `$LAB/R04/summary.json`, inclusive se parcial. Contém contagens, categorias fechadas, revisões e valores em microreais. Em caso de erro informar só a etapa e a classe sanitizada. Não publicar falas, registros, identificadores pessoais, caminhos, credenciais, logs ou arquivos de permissão. Deixar os detalhes privados no Mac e a issue aberta. Encerre após a devolução. Nenhum parecer ou correção pelo operador.
