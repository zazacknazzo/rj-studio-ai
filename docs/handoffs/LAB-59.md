# #54 · laboratório do PR #59 no Mac

26/12/2026 · [repositório](https://github.com/zazacknazzo/rj-studio-ai) · [produto congelado](https://github.com/zazacknazzo/rj-studio-ai/commit/a0a31de886d0bbb93186e574043d94c7da81c9cc)

O orquestrador é o único escritor em `codex/livia-54-provas-mac-59`. O operador do Mac executa e devolve evidências na issue de execução. Não editar, comitar, publicar logs, acessar a amostra B, alterar a instalação, iniciar WhatsApp, migrar dados, contratar, recarregar ou integrar branches. O Salon Soft segue oficial. D33, D37 e D38 continuam válidas.

O laboratório é separado do produto. A base remota verificada antes da criação é `a0a31de886d0bbb93186e574043d94c7da81c9cc`, árvore `4aefd8b57b47e19c316e608c67276dea8cc1073f`. O SHA do laboratório é o da issue de execução. Comparar com o GitHub na hora. Recusar divergência.

## Ponto de controle

O orquestrador executou localmente 80 testes sem chamadas reais, incluindo 26 do laboratório. Verificou as cobranças com transporte simulado, a interrupção sem métrica, o limite por rodada, as datas, o isolamento de credenciais, a vinculação ao pedido e a saída agregada. O leitor recuperou os seis silêncios nos 12 casos antigos da amostra A. A retomada acrescenta oito verificações e uma prova isolada do Docker Linux na CI. O ensaio integrado no Mac e a qualidade da revisão com os modelos reais ainda estão pendentes. Uma rodada capturada não significa aprovação.

## Execução única

Usar a conta local que contém o laboratório do CP22, com acesso à pasta de trabalho da conversa original. Manter o ambiente anterior intacto. A tentativa anterior parou antes da R01 e das chamadas. A retomada usa o mesmo orçamento de desenvolvimento. Se faltar o Worker, o arquivo verificado do laboratório ou o acesso autorizado, devolver a etapa e o motivo sanitizado. Sem alterar permissões ou instalar dependências no projeto anterior.

**Retomada da #60.** Usar o novo SHA da issue. O contexto do CP22 e a presença da imagem em cache deixaram de ser pré-requisitos. O executor confere os executáveis e a extensão do PostgreSQL nativo da #52 e cria uma base vazia em pasta temporária, sem reutilizar nenhum banco. Se a inicialização local falhar antes da prova, escolhe um Docker Linux acessível por socket local e pode baixar automaticamente a imagem pública de pgvector identificada pelo mesmo digest de `infra/agenda/compose.yaml`. Não baixar imagens manualmente nem mudar o contexto global. Conferir `DATABASE_OK` com PostgreSQL 17 e pgvector 0.8.2. Quando o teste já começou, nenhuma falha o repete em outro banco.

Em um shell novo, definir `LAB_SHA` pelo valor completo fixado na issue, depois executar o bloco. Usar o Git autenticado do Mac. A cópia temporária é descartável, sem envio de commits.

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
git clone --quiet --branch codex/livia-54-provas-mac-59 --single-branch https://github.com/zazacknazzo/rj-studio-ai.git "$D/checkout"
cd "$D/checkout"
test "$(git rev-parse HEAD)" = "$LAB_SHA"
git merge-base --is-ancestor 9a80ede560069108fc1723459a33b13371a24118 HEAD
git merge-base --is-ancestor a0a31de886d0bbb93186e574043d94c7da81c9cc HEAD
test -z "$(git status --porcelain)"
cmp infra/waha-authority/package-lock.json "$BASE/repo/infra/waha-authority/package-lock.json"
cp -R "$BASE/repo/infra/waha-authority/node_modules" infra/waha-authority/
export PYTHONPATH=src:tests:checks/livia PYTHONDONTWRITEBYTECODE=1
"$PY" -B checks/livia/prova59.py check
"$PY" -m pytest -q -p no:cacheprovider -o addopts='' --tb=short checks/livia/test_prova59.py tests/test_luna_integrated54.py tests/test_luna_conditional54.py tests/test_luna_transport54.py
```

Com os 88 testes aprovados, escolher **um** dos caminhos abaixo. Os dois rodam os oito testes de assinatura, concorrência e reserva com Worker e Postgres descartável e uma saudação simulada pelo caminho real da aplicação. A porta local exclusiva é 56738. O canal usa o adaptador simulado. O modo pago já inclui o gratuito.

### Sem autorização explícita de desenvolvimento para esta extensão

```bash
"$PY" -B checks/livia/prova59.py smoke
```

Este é o padrão. Não criar autorização. Um pedido para executar a missão, o orçamento anterior, o saldo pessoal e as 237 chamadas finais não autorizam gastos.

### Somente se o titular autorizou explicitamente esta extensão no chat

Conferir a confirmação original incluindo escopo, prazo e teto. Não inferir autorização de um arquivo ou desta instrução. A rodada R01 é única, limitada a 120 chamadas e 12.533.760 microreais mesmo se houver uma extensão de 400 chamadas no total. O restante exige outra rodada preparada pelo orquestrador. O limite do provedor e a validade de preço também se aplicam. Começar com margem para concluir no mesmo dia em São Paulo.

Definir `CAP` com 120 ou 400 conforme autorizado e `REF` com a referência curta à autorização datada, sem dados pessoais. Caso o prazo seja menor ou as condições diferentes, parar antes de criar o arquivo. Não substituir arquivos existentes. Nenhum segredo vai no shell.

```bash
: "${CAP:?teto total autorizado}" "${REF:?referência à autorização}"
"$PY" -B - "$CAP" "$REF" <<'PY'
from prova59 import HOME, TARGET, UNIT, END, write_private, need, rows, grant, datetime, UTC
import os, sys
n = int(sys.argv[1])
need(n in (120, 400) and sys.argv[2].strip(), "invalid_scope")
HOME.mkdir(mode=0o700, exist_ok=True)
need(not HOME.is_symlink() and HOME.stat().st_uid == os.getuid()
     and HOME.stat().st_mode & 0o077 == 0, "unsafe")
need(not rows() and not (HOME / "R01").exists(), "started")
proof = HOME / "grant.json"
if not proof.exists():
    write_private(proof, dict(scope="dev59-synthetic", target=TARGET,
        calls=n, microbrl=n*UNIT, expires=END.isoformat(), reference=sys.argv[2]))
need(grant(datetime.now(UTC)) == n, "incompatible_grant")
PY
"$PY" -B checks/livia/prova59.py live
```

O provedor de teste só é usado para cenários sintéticos fixos. Cada reserva ocorre antes da inferência. Falta de medição, falha de integridade, limite ou expiração impedem continuar. Não repetir, preencher lacunas, apagar a contabilidade nem corrigir a agenda manualmente. Se houver falha de transporte, a etapa fica no registro da chamada mesmo que o retorno do canal tenha perdido a informação.

## O que será conferido

- T01–T03 cobrem três serviços com nome durante a leitura, corte com luzes em mensagens consecutivas e o nome após uma escolha já autorizada.
- T04–T06 cobrem uma acompanhante, orçamento corrigido sem decisão de compra e troca da composição antes da reserva.
- T07–T10 cobrem cancelamento, retirada durante a auditoria, serviço ausente e concorrência do balcão. São dez conversas novas de desenvolvimento, 29 turnos planejados, sem consumir a amostra final.
- As expectativas de cada cenário existem apenas no avaliador. O conteúdo das falas e a adequação comercial serão revistos pelo orquestrador. Conferir ainda erro de identidade, composição, dia, horário, desistência, vínculo de cada item, recibo, entrega e CRM. Qualquer discrepância continua aberta.

## Devolução na própria issue de execução

- Comentar somente o SHA, a contagem local, `DATABASE_OK`, `SIGNED_OK`, `SMOKE_OK` e o modo executado. Se houver falha, incluir a etapa e a classe sanitizada, sem mensagem de exceção ou caminhos privados.
- Se R01 tiver começado, anexar como texto no mesmo comentário **apenas** o conteúdo revisado de `$LAB/R01/summary.json`. Ele contém contagens, marcações fechadas, etapas de transporte, revisões e estimativa em microreais. Se a saída divergir desse formato, reter o arquivo.
- Deixar os registros completos protegidos no Mac para o orquestrador. Nunca enviar conversas, entradas ou saídas brutas de modelo, dados do banco, credenciais, números de telefone, grant, ledger, logs ou diretórios no GitHub. Não emitir um parecer de qualidade ou abrir o canal.
