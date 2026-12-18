# Lívia · relatório local da issue 22

## S0 · comparação no Mac

Mac arm64, macOS 27.0.1, CPython 3.14.7, Node 26.10.0. Origem
`zazacknazzo/rj-studio-ai`. Cada árvore saiu de `git archive <ref>`.
Comparação com dependências da candidata, sem usar ambientes ou bancos antigos.
Os testes de main usaram pytest 9 da candidata, fora da faixa dev antiga.
Os demais usaram o bloqueio de rede Python de scripts/check_telnyx_offline.py.
Colunas de commits exclusivos no sentido referência / candidata.

| Referência | SHA | Exclusivos | Diff para f78977f | Testes executados |
|---|---|---|---|---|
| main | af1c9eb | 0 / 251 | 586 arquivos | 29 passaram, diretório tests |
| codex/waha-operations-20261202 | 9734017 | 0 / 33 | 124 arquivos | 28 passaram, test_waha_continuity e test_waha_operational_intelligence |
| codex/ycloud-continuous-budget-20261205 | 928c051 | 0 / 20 | 97 arquivos | 87 passaram, test_ycloud_live, test_ycloud_continuous e test_ycloud_usage |
| codex/v1-final-review-20261206 | cdcfb30 | 2 / 2 | 19 arquivos | 37 passaram, 1 falhou, test_independent_review_regressions, test_ycloud_batching e test_ycloud_audio |
| codex/livia-continuity-20261209 | f78977f | 0 / 0 | nenhum | base da comparação integral |

Reproduzir com `git merge-base REF f78977f`, `git rev-list --left-right --count REF...f78977f`
e `git diff --shortstat REF f78977f`. Também são ancestrais 966d684 (WAHA aberto)
e df0b81d (YCloud live). Revisão final e continuidade compartilham 6a1ba2b.
7a17f8e e cdcfb30 só documentam áudio. c54d8bc acrescenta recuperação e testes.
A escolha preserva esse código sem importar configurações operacionais.

Não encontrei f409755 nos objetos locais nem pelo endpoint de commits do
GitHub (422). A busca por comportamento encontrou 7e9c640 (handoff durável),
2072810 (pausa por atividade humana) e 6054ecd (controle, histórico e revisão).
O console permite revisar e liberar handoff e pausar/retomar conversa. Não
encontrei baixa de pendência independente com o contrato da prévia no runtime.
Não se pode afirmar equivalência integral sem o objeto original.

## Inventário do núcleo

Verificado significa exercitado com fixtures locais. Não há prova de disponibilidade externa.

| Capacidade | Estado local e evidência | Limite |
|---|---|---|
| Pendências humanas | Parcial. conversation_handoffs, test_human_handoff, test_waha_console | Resolver mantendo a pausa é simulado em S1 |
| Personalidade e conhecimento | Verificado em test_knowledge_versions, publicação com revisão, histórico e reversão | Conteúdo e políticas ainda assumem salão |
| Memória | Verificada em test_ycloud_live e test_waha_open_inbound | Contexto por conversa, sem prova entre empresas |
| Agrupamento e fila | Verificados em test_ycloud_batching e test_independent_review_regressions | Sem teste de carga real |
| Áudio | Parcial. test_ycloud_audio, mídia sintética | Util-linux prlimit obrigatório pelo ADR 0031, indisponível no macOS nativo. Sem inferência paga |
| Canal e disponibilidade externa | Desconhecida. Testes locais de adaptadores, timeouts e executores | Nenhuma conta conectada pela prévia |
| Retomada | Parcial. test_ycloud_continuity e supervisor, pausa e restart | Sem teste físico ou de disponibilidade contínua |
| Orçamento | Verificado em test_ycloud_usage e test_ycloud_continuous | Reservas simuladas. Nenhuma fatura validada ou alteração de teto |
| Restauração | Parcial. test_offline_recovery e test_g0_staging_smoke | AUD-01 aberto |
| Deduplicação | Verificada em test_ycloud_live e test_waha_cloudflare_integration | Replay local bloqueado, sem prova contra rollback simultâneo |
| Isolamento entre empresas | Ausente nesta etapa | S3, fora da autorização |

AUD-01 continua aberto. O laboratório detecta restaurações parciais, mas
não demonstra independência administrativa das duas raízes. O teste
test_stale_restore_remains_quarantined_and_exposes_legacy_aud01_gap mostra o
limite do store legado. AR-02 tem proteção específica na composição YCloud
estrita (test_ycloud_live, permissão de uso único, bytes, dono, lease, pausa,
witness e ambiguidade). O resultado não se estende ao store genérico ou
a outros canais. Nenhuma exceção comercial histórica foi transferida.

## Correção de ordenação

Antes, três dos quatro casos novos da issue 19 falharam. A ordem local de
inserção cancelava a resposta sem submissão por uma mensagem suprimida
dez minutos mais antiga, entre fragmentos ou com horário igual ao último.
Agora o recibo da correção e os de todos os fragmentos precisam de evidência
temporal válida e a correção deve ser estritamente posterior. Mantidos o
caminho de mensagens elegíveis para geração, a transação, o lock, as revisões
e os marcadores de submissão. Cinco regressões novas incluem replay, horário
ausente, outra conversa e correção posterior. Nenhuma alteração de esquema.

## Dependências da operação original e pontos de extensão

O console atual agrupa ativação, canal, orçamento e ocorrências em Atendimento,
controle e reconciliação em Conversas reais e versões, importações e avaliações
em Inteligência. A prévia fica separada e usa apenas dados em memória.
A marca do console, livia_persona.py, salon_knowledge.py, appointment_intake.py,
as condições de grounding e as regras de comprimento/preço em
operational_intelligence.py ainda dependem do contexto original. O catálogo,
as aprovações e o vocabulário dos testes V1 não são uma base genérica pronta.

Em discussão futura, separar conteúdo e tom na configuração versionada,
sistemas externos nos adaptadores e preservar no núcleo a pausa, ordenação,
memória e deduplicação. Antes de S3 faltam escopo autenticado e verificação
do destino no ingresso e na saída, segregação de bancos, busca, credenciais,
filas, anexos, caches, auditoria e orçamento, com testes de isolamento e
restauração. Não há registro de módulos, seletor ou backend multiempresa.

## S1 · como avaliar

Na raiz do checkout, com Python 3 instalado, execute o comando abaixo e abra
[Início](http://localhost:4182/). O servidor escuta somente na interface local.
Use Ctrl+C para encerrá-lo.

```sh
python3 -m http.server 4182 --bind 127.0.0.1 --directory preview/livia
```

A prévia é estática e não requer login, instalação de pacotes ou acesso à API.
Há cinco conversas fictícias. Abra Pendências e escolha Ana. Confira motivo,
espera e histórico. Ao assumir, fica “Com você”. Resolver reduz a fila de
três para duas e mantém três conversas com IA pausada. Cancele a devolução
com Escape. Confirme em seguida e confira no Início três conversas com
Lívia e duas pausadas. Nenhuma mensagem foi acrescentada. Para experimentar
uma pausa manual, assuma Davi em Conversas. Em telas pequenas, Mais dá
acesso às três prévias de leitura. “Dados fictícios” permite testar estados
ou reiniciar. Recarregar perde as alterações locais.

O relógio de espera começa ao abrir a prévia com intervalos fictícios.
Não representa tempo de resposta medido. A tela não envia mensagens, não
edita dados reais e não indica a disponibilidade do serviço instalado.
Não há integração com o núcleo nesta etapa.

### Verificação da interface

Chrome 158.0.8127.108 no Mac via Playwright. Larguras de 1366, 390 e
320 px, com toque e emulação móvel nas duas menores. Testes de teclado
com Enter, Tab, Espaço e Escape, resolução, cancelamento e confirmação da
devolução, conservação do histórico, contadores e estados de erro, vazio,
carregamento e desconexão. Uma sobreposição da navegação sobre o seletor
de estados foi encontrada e corrigida. Os três percursos passaram sem
rolagem horizontal, erros JavaScript ou requisições externas da página.
Axe não reportou violações nos critérios automáticos WCAG 2.0/2.1 A e AA
selecionados a 1366 e 390 px. Não houve certificação de acessibilidade,
leitor de tela ou aparelho físico.

Com o servidor acima ativo, execute em outro terminal, na raiz do checkout,
com Node 26 e Google Chrome instalados.

```sh
npm ci --prefix checks/livia --no-fund --no-audit
npm test --prefix checks/livia
node checks/livia/browser.js work/screens
```

[Início no desktop](../evidence/livia-s1/1366-inicio.png) ·
[Conversa](../evidence/livia-s1/1366-conversa.png) ·
[Início no celular](../evidence/livia-s1/390-inicio.png) ·
[Fila](../evidence/livia-s1/390-pendencias.png) ·
[Resolução](../evidence/livia-s1/390-resolvida.png) ·
[Devolução](../evidence/livia-s1/390-devolvida.png) ·
[Desconexão](../evidence/livia-s1/390-offline.png) ·
[Tela de 320 px](../evidence/livia-s1/320-conversa.png)

## Reproduzir S0

Use um checkout Git limpo, sem variáveis de serviço, credenciais ou arquivo
.env. Não execute o backend nem conecte um canal. Comece na raiz, em um
ambiente novo. Os testes Python usam um processo sem credenciais com bloqueio
de sockets IP. A suíte de ponte usa também um processo Node com loopback local.

```sh
python3 -m venv .venv
p=.venv/bin/python
"$p" -m pip install --no-deps -r requirements/ci.lock
"$p" -m pip install --no-build-isolation --no-deps -e .
"$p" -m pip check
.venv/bin/ruff check .
.venv/bin/ruff format --check .
"$p" -m compileall -q src tests scripts
git diff --check f78977f..HEAD
"$p" scripts/check_telnyx_offline.py --python "$p" -- -o addopts= -q tests --ignore=tests/test_waha_cloudflare_integration.py
npm ci --prefix infra/waha-authority --no-audit --no-fund
npm test --prefix infra/waha-authority
"$p" scripts/check_telnyx_offline.py --python "$p" -- -o addopts= -q tests/test_waha_cloudflare_integration.py
```

No macOS, espere a limitação do teste de decodificação. Não remova os limites
nem instale um substituto de prlimit. Para repetir a suíte completa com o
decoder em Linux no próprio Mac, use Docker Desktop em modo Linux e o bloco
abaixo em uma branch com as mudanças já commitadas. A preparação da imagem
baixa dependências públicas. O diretório temporário recebe um clone raso
local, sem .env, sem origem remota e sem copiar dados ignorados.

```sh
set -eu
temp=$(mktemp -d)
mkdir "$temp/build"
cp requirements/ci.lock "$temp/build/"
cat > "$temp/build/Dockerfile" <<'DOCKER'
FROM python:3.12-slim
RUN apt-get update -qq && apt-get install -y --no-install-recommends ffmpeg util-linux git iproute2
COPY ci.lock /tmp/ci.lock
RUN python -m pip install --no-cache-dir --no-deps -r /tmp/ci.lock
DOCKER
docker build -t livia-22-check "$temp/build"
git clone --no-local --depth=1 --single-branch --no-tags . "$temp/code"
git -C "$temp/code" remote remove origin
COPYFILE_DISABLE=1 tar --no-xattrs -C "$temp/code" -cf - . | docker run --rm --network none -i --user 1000:1000 --tmpfs /tmp:exec,mode=1777,size=2500m -w /tmp livia-22-check sh -ec '
mkdir code
cd code
tar -xf -
export HOME=/tmp
git rev-parse HEAD
git status --short
ip -br link
test -z "$(ip route)"
test -z "$(ip -6 route)"
test "$(ip -br link show up | wc -l)" -eq 1
ip link show up dev lo | grep LOOPBACK
python -m pip check
python -m compileall -q src tests scripts
ruff check .
ruff format --check .
git diff --check
python scripts/check_telnyx_offline.py --python /usr/local/bin/python -- -o addopts= -q tests --ignore=tests/test_waha_cloudflare_integration.py'
```

O Docker Desktop deste Mac lista também interfaces de túnel inativas. A
asserção Linux de CI que exige somente a existência de lo falhou nesse
ambiente e permanece inalterada. Na execução local foi conferido que somente
lo estava ativa, sem rotas IPv4 ou IPv6, além de --network none e do bloqueio
em Python. Não é atestado de CI remoto. O workflow telnyx-offline não inclui
esta branch no gatilho de push.

## Resultados e limites de 18/12/2026

- Base f78977f no Mac, árvore exportada. 2.871 passaram e 2 falharam em
  783,42 s. O dry-run chama git rev-parse HEAD e falhou sem .git. O teste de
  áudio sinalizou audio_decoder_unavailable sem prlimit. A instalação no
  checkout passou em pip check, lint e formatação antes da correção.
- Após a correção, exportação do núcleo em Linux. 2.877 passaram e 1 falhou
  em 570,08 s. O decoder com limites passou. Persistiu somente o dry-run sem Git.
- Worktree no Mac em 6233930. 116 passaram em 65,37 s na seleção abaixo.
  Inclui as oito regressões da revisão independente, a ordenação com efeitos
  já persistidos, o dry-run, o risco do store legado e a composição estrita.
- Testes separados no Mac. 29 passaram no Worker e 20 na ponte local.
  Os conjuntos têm sobreposição de comportamentos. Não somar as repetições.
- Ruff, formatação, compileall, pip check, git diff --check, pip-audit e npm
  audit passaram nas verificações locais. Gitleaks 8.30.1 detectou somente os
  três falsos positivos já catalogados no repositório, verificados por
  scripts/check_gitleaks_report.py. Nenhum achado novo na faixa da branch.

```sh
p=.venv/bin/python
"$p" scripts/check_telnyx_offline.py --python "$p" -- -o addopts= -q \
  tests/test_ycloud_batching.py tests/test_independent_review_regressions.py \
  tests/test_waha_intake_supersession.py tests/test_waha_operational_intelligence.py \
  tests/test_eval_cli.py tests/test_g0_staging_smoke.py tests/test_ycloud_live.py
.venv/bin/pip-audit
npm audit --prefix infra/waha-authority --audit-level=low
npm audit --prefix checks/livia --audit-level=low
gitleaks git --redact --log-opts=f78977f..HEAD .
```

## Parecer

**S0 · apta para avaliação local com ressalvas.** No checkout Git do núcleo
5a356b2736265d609dbee21f919dd64e732f3348, a suíte offline em Linux local
com Python 3.12, FFmpeg e prlimit passou integralmente, 2.878 testes em
899,44 s reportados pelo pytest, sem a ponte executada à parte. Não houve
alteração posterior em src, tests ou scripts. Nenhuma falha nova observada.
O teste positivo de decodificação exige Linux. Permanecem a lacuna de
restauração, o limite de AR-02, a equivalência desconhecida de f409755
e a necessidade de validar disponibilidade e isolamento em etapas próprias.

**S1 · pronta para avaliação do proprietário.** Prévia 6233930 com dados
genéricos, controle humano simulado e restrições de leitura visíveis.
Sem integração, envio, implantação ou aceite operacional. O próximo passo é
a avaliação do proprietário. Não avançar para S2 sem aprovação.
