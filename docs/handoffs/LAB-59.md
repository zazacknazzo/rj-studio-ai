# #60 · R03 em desenvolvimento

O orquestrador assina a branch `codex/livia-60-provas-r03` e o [produto c264d73](https://github.com/zazacknazzo/rj-studio-ai/commit/c264d73650ede73f1c5f42f512d8c94afbbe2df7). O operador do Mac só executa. [R01](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110100264) e [R02](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110567307) encerradas, 84 chamadas medidas, R$ 8,773632 reservados e R$ 0,597456 estimados. A [autorização vigente](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8109658175) é cumulativa. Não criar outro grant. D33, D37 e D38 vigentes. Sem acesso à B, às 237 chamadas finais, ao WhatsApp ou às instalações. Nenhuma ação comercial.

A R02 parou na T01 com uma visita de três serviços e dois vínculos. Uma condição na consulta fez o CRM omitir um interesse. Uma nova reserva própria agora vincula a composição salva na transação. A R03 também inclui a correção da desistência prematura. O leitor local acrescenta uma consulta somente de leitura à cópia descartável do simulador verificado. Compara as oportunidades no banco e a ficha exibida separadamente. Essa evidência permanece privada.

## Executar uma vez

Identificar o SHA completo da R03 na descrição da #60. Em shell novo definir `LAB_SHA` com esse valor e executar o bloco. O laboratório usa as dependências do CP22, o Worker local, uma instância PostgreSQL nova e o canal simulado. Prefere os binários conferidos da #52 e tem como alternativa a imagem pública por digest em Docker local. A própria execução exige conciliação antes de iniciar. Não recriar nem editar o grant, os arquivos R01 e R02 ou o livro de reservas. Não reutilizar o checkout anterior. Recusar divergência e operações em paralelo.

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
git clone --quiet --branch codex/livia-60-provas-r03 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
test "$(git rev-parse HEAD^)" = c264d73650ede73f1c5f42f512d8c94afbbe2df7
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py tests/test_luna_resume60.py tests/test_crm_booking60.py tests/test_luna_decisions54.py
```

Com 125 testes aprovados, executar no mesmo diretório e ambiente o comando abaixo. Ele exige as doze contraprovas de reserva e CRM no banco e o teste do canal antes dos dois Lunas. Não executar outra vez se a R03 iniciou. Não corrigir o ambiente ignorando checagens.

```bash
"$PY" -B checks/livia/prova59.py live
```

Há dez jornadas de desenvolvimento. T04, T05 e T07 retomam as três ocorrências. T01 repete a prova de interrupção e vínculo. T06 verifica preservação de interesses durante a comparação. Mais cinco variações completam a rodada. Não completar diálogos ausentes. Se a data mudar, o novo calendário precisa produzir as mesmas jornadas. Até 120 chamadas ou R$ 12,53376 reservados nesta rodada, 204 chamadas e R$ 21,307392 cumulativos no máximo ao fim dela, respeitando o limite global de 400 e R$ 41,7792 até 31/12/2026 em São Paulo. Medição ausente, expiração ou divergência de integridade interrompem a execução. Sem recargas ou compras.

## Devolução ao orquestrador

Comentar na #60 o SHA, o modo, a contagem sem rede e `DATABASE_OK`, `SIGNED_OK` e `SMOKE_OK` se observados. Publicar apenas o JSON agregado previamente revisado de `$LAB/R03/summary.json`, inclusive se parcial. Contém contagens, categorias fechadas, revisões e valores em microreais. Em caso de erro informar só a etapa e a classe sanitizada. Não publicar falas, registros, identificadores pessoais, caminhos, credenciais, logs ou arquivos de permissão. Deixar os detalhes privados no Mac e a issue aberta. Encerre após a devolução. Nenhum parecer ou correção pelo operador.
