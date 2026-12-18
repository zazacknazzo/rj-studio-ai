# Lívia S2 · integração local da interface S1

18/12/2026 · [Ordem #23](https://github.com/zazacknazzo/rj-studio-ai/issues/23)
· [Teste guiado de cinco minutos](livia-s2-teste.md)
· [Contrato das seis telas](../specs/LIVIA-S2.md)
· [Retomada e checkpoints](../handoffs/TICKET-23.md)

**Escopo de avaliação** — uma operação, um interlocutor de teste e um operador
local. A interface lê o SQLite do núcleo. O modelo e a aceitação de saída são
simulados. O histórico e a pausa persistem ao encerrar o processo. O aceite de
qualidade conversacional e a disponibilidade de canais reais ficam em aberto.

Base aprovada `codex/livia-piloto-s0-s1` em `42a147b679ce337a88f90cc582b0bb0ef2f335dc`.
Trabalho publicado em `codex/livia-piloto-s2-integracao`. O guia estratégico
do PR 21 foi consultado em `fb17f4e`. A página estática da S1 continua
disponível separadamente por servidor de arquivos.

## Iniciar ou encerrar no Mac

No checkout já preparado, abra **scripts/livia-s2.command** pelo Finder.
O atalho abre o arquivo de entrada. Clique em **Entrar na Lívia local**.
O navegador acessa somente [127.0.0.1:4183](http://127.0.0.1:4183/).
Em outra conta, use um clone limpo da branch, confirme a exclusividade antes
de escrever e prepare as dependências públicas na raiz, sem arquivos de operação.

```sh
python3 -m venv .venv
p=.venv/bin/python
"$p" -m pip install --no-deps -r requirements/ci.lock
"$p" -m pip install --no-deps --no-build-isolation -e .
"$p" -m pip check
./scripts/livia-s2.command abrir
```

O comando `./scripts/livia-s2.command iniciar` inicia sem abrir janela.
Para parar, use `./scripts/livia-s2.command parar`. A parada confere processo,
arquivo de lock desta cópia e escuta em loopback. Para diagnóstico em primeiro
plano com a porta livre, use `.venv/bin/python -I -m rj_studio_ai.livia_local`
e Ctrl+C. Os comandos não usam Docker para o atendimento.

O operador usa a credencial aleatória em `.local/s2/Entrar.html`, restrita
ao usuário do Mac. Cada aba deve entrar pelo arquivo. O fragmento é retirado
da barra e o bearer fica em sessionStorage. O servidor limita a sessão a oito
horas por processo. Ao expirar, pare e abra novamente. O arquivo e o banco
`.local/s2/synthetic.sqlite` são privados e ignorados pelo Git. Nunca publique
ou envie a pasta. Uma nova conta começa vazia, com a configuração sintética
versionada e sem importar a sessão anterior.

## O que passa pelo núcleo

1. **Entrada**. O navegador envia texto, operação e revisão de admissão. O
   servidor decide canal, origem, cliente e horário. Eventos canônicos passam
   por `record_webhook_events` com proveniência, deduplicação e supressão.
   A revisão de admissão invalida o envio de outra aba atravessando uma
   devolução. O corte temporal do núcleo continua valendo.
2. **Processamento**. `MessageBatchingMixin` mantém originais e líder durável.
   `ProcessingRunner`, `MessageResponder` e `VersionedContext` carregam histórico,
   fatos selecionados e instruções validadas de `livia_local/profile.json`.
   `OpenAIReplyGenerator` monta a solicitação Responses. O HTTPX usa
   `MockTransport` em memória e ignora proxies do ambiente. O dublê propõe
   referências e partes estruturadas. O núcleo aplica validação, composição,
   política de encaminhamento e persistência. Nenhum texto de resposta nasce
   no frontend. Não há cliente comercial configurável nesta composição.
3. **Captura**. `OutboundDeliveryRunner` reivindica e autoriza a saída.
   O adaptador de captura confere o par sintético e devolve um identificador
   local. Só uma saída aceita aparece no histórico. A aceitação não implica
   entrega externa. O navegador consulta o estado a cada 1,2 s, preserva
   rascunhos em memória e interrompe comandos ao detectar queda.
4. **Controle**. Assumir chama `change_automation` e invalida trabalho ainda
   cancelável. Uma resposta humana usa `HumanMessageObserved`. Resolver
   compara episódio e revisão por `release_operational_handoff`, sob pausa.
   Devolver só chama resume com confirmação explícita, revisão atual e
   liberação dos bloqueios. A aplicação não remove `.local/s2/PAUSA`, o
   bloqueio global do simulador. Não há administração de pausa comercial.
5. **Falhas**. IDs repetidos ou revisão incompatível geram HTTP 409 e exigem
   nova leitura. Resolver reserva o ID antes da transição. Uma interrupção
   pode consumir o ID sem resolver. Verifique a fila. A API local reúne leitura
   e controle no operador único. A API histórica do ADR 0013 mantém seu
   contrato próprio de permissões e devolução de recibos. Nenhum POST
   ambíguo é repetido pelo aplicativo.

## Evidência da jornada

Em cada largura, o teste criou uma base temporária privada. O Chrome fez
sete POST na aba principal. A primeira pergunta gerou uma captura com o
horário aprovado. O pedido de uma pessoa abriu pendência. Um clique duplo
assumiu sem resolver. O teste descartou a confirmação HTTP da resposta
manual após o servidor gravar e verificou uma única ocorrência. Resolver
esvaziou a fila e manteve o controle humano.

O teste encerrou o processo, iniciou outro sobre o mesmo arquivo e exigiu
uma nova sessão. Após reentrada, a pausa e as cinco mensagens continuavam
presentes. Cancelar a devolução não alterou o estado. Confirmá-la manteve
as cinco mensagens. Uma segunda aba teve seu POST retido durante a pausa e
liberado após a devolução. O servidor recusou essa entrada com 409. A nova
pergunta elegível elevou o histórico a sete mensagens. A simulação de perda
temporária de conexão desabilitou as ações e a consulta se recuperou sozinha.

| Verificação | Capturas sintéticas |
| --- | --- |
| Início | [Vazio desktop](../evidence/livia-s2/1366-inicio.png) · [Vazio móvel](../evidence/livia-s2/390-inicio.png) · [Contadores](../evidence/livia-s2/1366-painel.png) |
| Conversa | [Captura desktop](../evidence/livia-s2/1366-captura.png) · [Resposta móvel](../evidence/livia-s2/390-captura.png) · [Fila](../evidence/livia-s2/390-fila.png) |
| Intervenção | [Resposta manual](../evidence/livia-s2/390-manual.png) · [Sem confirmação](../evidence/livia-s2/390-incerta.png) · [Resolvida](../evidence/livia-s2/390-resolvida.png) |
| Recuperação | [Após reinício](../evidence/livia-s2/390-reinicio.png) · [Confirmação](../evidence/livia-s2/390-confirmar.png) · [Nova resposta a 320 px](../evidence/livia-s2/320-devolvida.png) |
| Leitura | [Personalidade](../evidence/livia-s2/1366-personalidade.png) · [Conhecimento](../evidence/livia-s2/1366-conhecimento.png) · [Conexões](../evidence/livia-s2/1366-conexoes.png) |
| Estados | [Carregamento](../evidence/livia-s2/390-loading.png) · [Erro](../evidence/livia-s2/390-erro.png) · [Desconexão](../evidence/livia-s2/390-offline.png) |

## Revisões independentes

### Standards

Engenharia apontou dois desvios. O servidor passou a informar o horário
observado e a priorizar executor morto mesmo com pausa. Dois pontos de
manutenção também foram corrigidos. A aplicação dos dados na tela agora
usa uma função comum e a validação das ações consulta a conversa sem
reconstruir o painel. A diferença de replay local está descrita acima.

### Spec

Contratos apontou três lacunas. O relógio foi corrigido. A conversa e Conexões
agora informam estado indisponível na queda. A pergunta sobre IA reproduziu
a marca histórica. A identidade do executor sintético passou a usar o contexto
local, inclusive no encaminhamento. A linha histórica mantém o padrão anterior.
Os testes de identidade verificam também as instruções enviadas ao dublê.

Dois desvios de padrões e três de contrato, com uma sobreposição no relógio.
Os pontos de maior impacto foram a falha de executor mascarada e a identificação
da operação errada, respectivamente.

### Segurança, confiabilidade e experiência

- Segurança identificou banco sem procedência e entrada atrasada de outra aba.
  A aplicação recusa links, verifica a marca SQLite LVS2 antes de migrar e
  exige revisão de admissão. A revisão posterior não encontrou bloqueador local.
- Confiabilidade também encontrou lock em torno da geração, motivo de pendência
  antiga e reuso de chave de resolução. A geração passou a liberar o lock
  durante a inferência. Um teste bloqueia o modelo e assume antes da conclusão.
  O motivo antigo é filtrado após devolução e a chave de baixa fica reservada.
- UX encontrou reentrada na mesma aba, desalinhamento, foco manual e risco de
  ação dupla. Corrigidos e revistos em tamanhos móveis. Em 320 px pode ser
  necessário rolar para ver a resposta. O primeiro teste com segunda aba
  precisou de um contexto Playwright explícito. O atalho foi retestado em
  shell separado depois de corrigir a duração do processo.

## Reprodução das verificações

Ambiente de 18/12/2026. Mac arm64, macOS 27.0.1, Python 3.14.7,
Node 26.10.0, Chrome 158.0.8127.108. Rode a partir da raiz preparada.
A instalação e as auditorias consultam registros públicos. Os testes de
mensagens usam somente tráfego sintético. A prova de navegador inicia e
encerra processos próprios em 4183. Encerre a sessão de avaliação antes.

```sh
p=.venv/bin/python
"$p" -m pip check
"$p" -m compileall -q src tests scripts
.venv/bin/ruff check .
.venv/bin/ruff format --check .
git diff --check 42a147b..HEAD
"$p" scripts/check_telnyx_offline.py --python "$p" -- -o addopts= -q \
  tests/test_ycloud_batching.py tests/test_independent_review_regressions.py \
  tests/test_waha_intake_supersession.py tests/test_waha_operational_intelligence.py \
  tests/test_eval_cli.py tests/test_g0_staging_smoke.py tests/test_ycloud_live.py \
  tests/test_livia_local.py
"$p" scripts/check_telnyx_offline.py --python "$p" -- -o addopts= -q \
  tests/test_livia_local.py tests/test_ycloud_audio.py -k 'not actual_decoder_bounds'
npm ci --prefix infra/waha-authority --no-audit --no-fund
npm test --prefix infra/waha-authority
"$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_waha_cloudflare_integration.py
npm ci --prefix checks/livia --no-audit --no-fund
npm test --prefix checks/livia
node checks/livia/integrated.js work/screens
.venv/bin/pip-audit
npm audit --prefix checks/livia --audit-level=low
npm audit --prefix infra/waha-authority --audit-level=low
gitleaks git --redact --log-opts=42a147b..HEAD .
```

Para repetir o Linux, use Docker Desktop com a imagem de verificação do
[relatório S0/S1](livia-s0-s1.md) ou construa-a seguindo o Dockerfile
ali registrado. Nesta máquina foi usada `livia-22-git:local` (f11338ceeaa0),
Python 3.12.16, FFmpeg 7.1.6 e prlimit 2.41.5. O trecho abaixo reproduz
a seleção em Bash. Cada grupo recebe um clone Git sem arquivos ignorados,
sem origin, rede desativada, tmpfs e bloqueio adicional de sockets em Python.
Somente loopback ativa, sem rotas IPv4 e IPv6. Há túneis inativos no Docker
Desktop, como na S0. O requisito mais estrito da CI não foi alterado.
Nenhum resultado local substitui a execução da CI remota.

```bash
set -eu
mkdir -p work
for part in 0 1 2 3; do
  files=$(git ls-files 'tests/test_*.py' | grep -v test_waha_cloudflare_integration.py |
    LC_ALL=C sort | awk -v p="$part" 'NR%4==p')
  temp=$(mktemp -d work/linux.XXXXXX)
  git clone --no-local --depth=1 --single-branch --no-tags . "$temp/code"
  git -C "$temp/code" remote remove origin
  COPYFILE_DISABLE=1 tar --no-xattrs -C "$temp/code" -cf - . |
    docker run --rm --network none -i --user 1000:1000 \
      --tmpfs /tmp:exec,mode=1777,size=2500m -w /tmp livia-22-git:local sh -ec '
        mkdir code && cd code && tar -xf -
        export HOME=/tmp
        git rev-parse HEAD
        git status --short
        ip -br link
        test -z "$(ip route)" && test -z "$(ip -6 route)"
        test "$(ip -br link show up | wc -l)" -eq 1
        ip link show up dev lo | grep LOOPBACK
        which ffmpeg prlimit
        python -m pip check
        python -m compileall -q src tests scripts
        ruff check .
        ruff format --check .
        git diff --check
        python scripts/check_telnyx_offline.py --python /usr/local/bin/python -- \
          -o addopts= -q "$@"' runner $files
done
```

## Resultados e alcance

- Baseline e contrato 7499fb6. 22 testes focados reproduzidos no Mac e
  2.878 na suíte Linux inicial. Sem alterações na branch S0/S1.
- Revisão d02ebd1. 128 testes focados no Mac. Depois da correção do teste
  de áudio, 33 passaram na seleção local e de áudio, com um teste positivo
  de decodificação reservado ao Linux. São seleções com sobreposição.
- 29 testes do Worker e 20 da ponte local em execução separada. Dois testes
  de modelo e três percursos Chrome da prévia S1 passaram. A porta 4182
  estava ocupada. A prévia foi testada em 4282 sem interferir no processo.
- Chrome integrado. Três percursos, a 1366, 390 e 320 px. Não houve erro
  JavaScript, tentativa de acesso externo da página, rolagem horizontal ou
  violação encontrada pelo axe nos critérios automáticos WCAG 2.0/2.1 A/AA
  selecionados. Sem certificação, leitor de tela ou aparelho físico.
- Ruff, formatação, compilação, verificação de dependências e sintaxe de
  scripts passaram. Auditorias npm e pip sem vulnerabilidade conhecida
  reportada. O pip-audit não pôde consultar o pacote local no PyPI.
- A varredura Gitleaks 8.30.1 da árvore exportada usou
  `scripts/check_gitleaks_report.py` para validar os três falsos positivos
  inalterados da base. Sem novos achados na faixa da S2.
- Em 5c590dd, Linux teve 2.887 aprovações e uma falha no novo teste de
  ausência de prlimit. O processo do decoder fixa seu próprio PATH, logo
  a tentativa de esconder a ferramenta no processo pai não funcionou.
  Uma repetição intermediária em d02ebd1 foi interrompida após reproduzir
  a falha. Em c571642, o teste negativo injeta FileNotFoundError na chamada
  de prlimit. A prova positiva continua usando o executável real no Linux.
  O decoder e seus limites permaneceram intactos.
- **Linux final em c571642bfa2354bb64096184c78f4f411fcf0505**.
  Os 137 arquivos Python fora da ponte foram distribuídos em quatro
  contêineres simultâneos pela seleção acima. Todos os **2.890 testes
  passaram**. Os grupos tiveram 743 em 202,82 s, 688 em 249,02 s, 742 em
  253,42 s e 717 em 246,69 s. Não houve mudança posterior em src ou tests.
- **Aplicação em c042ccc607b87cc96eb9dfb7558a5a74feddd995**.
  Abertura da entrada privada testada no Chrome, sem conversa pré-carregada.
  GET / retornou 200 e GET /api/state sem autenticação retornou 401.
  A segunda inicialização reutilizou o processo. A parada encerrou somente
  esta cópia. Alterações seguintes limitadas ao relatório e handoff.

## Pendências e riscos residuais

- A sessão local pressupõe uma conta de sistema confiável. O marcador LVS2
  evita abertura acidental de outro SQLite e não autentica restauração.
  O controle de processo único e o histórico completo no painel atendem a
  esta operação de teste. Não há prova de escala, isolamento multiempresa,
  retenção adequada para dados privados ou resistência a um atacante local.
- **AUD-01 continua aberto**. A prova de reinício é sobre o mesmo disco.
  Não comprova independência das raízes de recuperação ou resistência a
  rollback conjunto. **AR-02 segue restrito** à composição YCloud estrita.
  A captura sintética não concede autorização de envio. A equivalência
  de **f409755 permanece desconhecida**.
- O adaptador determinístico cobre propostas estruturadas de teste. Ele não
  mede compreensão livre. O núcleo histórico conserva regras e instruções
  internas da V1. Esta entrega não generaliza todas as políticas de domínio.
  A interface local é textual. Áudio sintético foi verificado no caminho
  protegido existente, com transcrição simulada e decoder real em Linux.
  Não há upload, inferência paga ou validação de voz física.
- Personalidade e Conhecimento continuam somente para leitura. Refinamento
  de UX registrado para revisão futura. Nenhuma configuração publicada.
- Sem acesso ao Acer, dados reais, chamadas comerciais, envio de WhatsApp,
  deploy ou merge. Aguardar avaliação do proprietário e auditoria do
  orquestrador. **S3 não iniciada.**
