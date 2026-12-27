# #60 · R02 após revisão dos três silêncios

O autor e único escritor da branch `codex/livia-60-provas-r02` é o orquestrador. O Mac só executa. A [R01](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110100264) encerrou com 77 chamadas medidas, R$ 8,042496 reservados e R$ 0,539004 estimados. A [autorização vigente](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8109658175) é cumulativa e exclusiva desta extensão. A R02 não cria crédito. Mantidos D33, D37 e D38. Não abrir B nem tocar nas 237 chamadas finais, no WhatsApp, no Salon Soft, na interface ou nas instalações. Sem merge ou ação comercial.

Produto [63ab4ec](https://github.com/zazacknazzo/rj-studio-ai/commit/63ab4ece34d019977c8466c9ad2012f412c31106) sobre o #59. O orquestrador conferiu o mesmo conteúdo local e remoto. A correção cobre disponibilidade de decisão técnica, declaração de identidade já vigente na conversa e preço avulso comprovado junto com um total. Foi encontrada e corrigida uma regressão envolvendo consulta de acompanhante. A seleção de produto no Mac teve 933 aprovações e 357 exclusões de ambiente. As contraprovas simuladas deste laboratório incluem a contabilidade acumulada. O resultado real da revisão ainda está em aberto.

## Executar uma vez

Identificar o SHA completo da R02 na descrição da #60. Em shell novo definir `LAB_SHA` com esse valor e executar o bloco. O laboratório usa as dependências do CP22, o Worker local, uma instância PostgreSQL nova e o canal simulado. Prefere os binários conferidos da #52 e tem como alternativa a imagem pública por digest em Docker local. A própria execução exige conciliação antes de iniciar. Não recriar nem editar o grant, os arquivos R01 ou o livro de reservas. Não reutilizar o checkout anterior. Recusar divergência e operações em paralelo.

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
git clone --quiet --branch codex/livia-60-provas-r02 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = 63ab4ece34d019977c8466c9ad2012f412c31106
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py
```

Com 102 testes aprovados, executar no mesmo diretório e ambiente o comando abaixo. Ele exige as dez contraprovas de reserva no banco e o teste do canal antes dos dois Lunas. Não executar outra vez se a R02 iniciou. Não corrigir o ambiente ignorando checagens.

```bash
"$PY" -B checks/livia/prova59.py live
```

Há dez jornadas de desenvolvimento. T04, T05 e T07 retomam as três ocorrências. T01 repete a prova de interrupção. As outras seis exercitam variações. Não completar diálogos ausentes. Se a data mudar, o novo calendário precisa produzir as mesmas jornadas. Até 120 chamadas ou R$ 12,53376 reservados nesta rodada, 197 chamadas e R$ 20,576256 cumulativos no máximo ao fim dela, respeitando o limite global de 400 e R$ 41,7792 até 31/12/2026 em São Paulo. Medição ausente, expiração ou divergência de integridade interrompem a execução. Sem recargas ou compras.

## Devolução ao orquestrador

Comentar na #60 o SHA, o modo, a contagem sem rede e `DATABASE_OK`, `SIGNED_OK` e `SMOKE_OK` se observados. Publicar apenas o JSON agregado previamente revisado de `$LAB/R02/summary.json`, inclusive se parcial. Contém contagens, categorias fechadas, revisões e valores em microreais. Em caso de erro informar só a etapa e a classe sanitizada. Não publicar falas, registros, identificadores pessoais, caminhos, credenciais, logs ou arquivos de permissão. Deixar os detalhes privados no Mac e a issue aberta. Encerre após a devolução. Nenhum parecer ou correção pelo operador.
