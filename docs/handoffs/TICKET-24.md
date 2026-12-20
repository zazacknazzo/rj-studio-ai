# Retomada #24 · Lívia S3

Origin https://github.com/zazacknazzo/rj-studio-ai.git
Base codex/livia-piloto-s2-integracao em 2651a2e0d6fd56b27fa8aa7a140cfb512ce93b1d.
Escritor exclusivo confirmado nesta sessão para codex/livia-piloto-s3-isolamento.
Somente simulação sintética no Mac. Sem Acer, S2.5, clientes, tráfego comercial,
deploy, merge, force push ou S4. Nunca transferir .local. AUD-01 aberto, AR-02
restrito. Na troca de conta confirmar exclusividade humana e ler AGENTS,
#24, [spec](../specs/LIVIA-S3.md), guia PR 21 e último checkpoint abaixo.

```sh
git fetch origin && git remote -v && git status -sb && git worktree list
git rev-parse HEAD origin/codex/livia-piloto-s3-isolamento
git rev-list --left-right --count HEAD...origin/codex/livia-piloto-s3-isolamento
```

Parar se houver divergência ou WIP concorrente. Consultar SHA atual no origin.
Em clone limpo preparar .venv conforme [S2](../operations/livia-s2.md).
Reproduzir e registrar antes de editar em nova sessão.

```sh
p=.venv/bin/python
"$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_livia_local.py
```

## CP0

18/12/2026. Origin, status limpo, worktree, base 0/0 e ausência de branch
confirmados antes da criação. Nova referência conferida na base. Mac arm64
Python 3.14.7, ci.lock e editable, pip check OK, 12 testes em 17,32 s.
Guia fb17f4e, mapa na spec e ADR 0033. Git HTTPS local sem login de escrita,
publicação pelo conector GitHub com pré-condição de SHA e verificação da árvore.
Implementação pendente. Próximo comando após conferência e reprodução acima
`cat src/rj_studio_ai/livia_local/__init__.py preview/livia/integrated.js` para CP1.

## CP1

CP0 confirmado em e98a5d484e06dbe8e36e7ef42e513ec60411e624.
Seis credenciais efêmeras, verificação de vínculo, canal, validade, leitura,
limpeza da interface e defesa contra respostas antigas. Composição ainda
sem escrita, execução ou inicialização de entrega. Não usar bancos deste
checkpoint para o CP2. Mac, 13 testes passaram em 14,96 s. Sintaxe JS OK,
Ruff corrigido após SIM102. Revisão independente de arquitetura recomenda
vincular admissão e captura, preservar pausas e contar cada tentativa.
Próximo comando para CP2 e regressão de S2
`.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_livia_companies.py tests/test_livia_local.py`.

## CP2

CP1 verificado em eecb2b0a93fb038d29591620aa268361eef2b0eb. Canal, operador,
perfil, admissão, telefone fictício, consumo por tentativa, pausa, controle e
captura isolados. Resumo de mensagens opcional em Conexões. Mac 15 testes
em 25,24 s, 2 de modelo, Ruff e sintaxe OK. Revisores apontaram troca de
sessionStorage e toque duplo. Corrigidos após essa rodada, navegador pendente.
Inicializador S3 em WIP. Ainda sem defesa de restore, usar somente bases
temporárias. Próximo comando para CP3 após conferência
`.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_livia_companies.py`.

## CP3 · falhas

CP2 confirmado em a0c6cd637d28a4b919ab16fa4d94540379be48f5. ADR 0034.
Revalidado vínculo após espera e isoladas falhas de migração. Testado no Mac
o arquivo de empresas em duas seleções, 3 em 10,60 s e 4 em 13,98 s.
Replay concorrente, pausa em voo, timeout, falha de escrita, unknown, fila
válida após reinício, restauração obsoleta e testemunha ausente passaram.
Ruff e formatação OK. Teste focado repetível no comando CP2. Ainda pendentes
carga, Linux integral, Chrome e revisão final. Não importar arquivo do CP2.
Próximo comando `docker image inspect livia-22-git:local` e rodar os quatro
grupos conforme relatório S2 neste commit.

## CP3 · carga e revisão

Verificado 2499c217112c3af0fc180d03dfdaad547ae048a3. Linux local nessa revisão
671 + 672 + 749 + 805 = 2.897 aprovações. Seleção do Mac 137 passaram, 1
positivo de prlimit reservado ao Linux. Auditorias npm e pip sem alertas
conhecidos, exceto pacote local fora do índice. Worker 29 e ponte 20 OK.
Revisão de estabilidade identificou fila que sobreviveria ao aumento da
quota e contenção de leitura. Suprimidos turnos ainda não iniciados sem saldo,
reutilizada a conexão na leitura, tratada a parada do executor por falha
de escrita, isolado link inválido. 21 testes em 47,09 s antes da verificação
rápida de fila ociosa. Duas cargas HTTP sob concorrência de outras suítes
com 54 aceites cada, 3,54 e 4,81/s, sem erro. JSON em docs/evidence/livia-s3.
CP4 em andamento local. Chrome S3 passou a primeira rodada. S2 perdeu foco
após toque duplo. Correção em validação. Repetir Linux, Mac e carga isolada.
Próximo comando com porta 4184 livre `.venv/bin/python scripts/livia_s3_load.py`.

## CP4 · regressões e navegador

CP3 verificado em 6e38925bc08b046cf0e072d568436ef0f90f0183.
Mac 139 passaram em 63,10 s e 2 negativos adicionais em 2,36 s (revogação
após middleware e perda de testemunha no transporte). Carga com Linux já
encerrado, 54/54 em 11,396 s, pico 112,16 MiB. Um teste de navegador tentou
reservar a porta ainda ocupada pela carga e recusou iniciar, repetido em
sequência. Chrome prévia e S2 OK nas três larguras após corrigir foco no
segundo mousedown. S3 três abas, troca de sessão e reinício passaram antes
da extensão do teste de revisão e controle humano. Repetição móvel, suíte
Linux e entrega ainda pendentes. Próximo comando com 4184 livre
`node checks/livia/companies.js work/screens3 --mobile`.

## CP4 · evidência visual

Código conferido em ef14a0eb8e5cb84adfaf1bec7d1e8e32af2599a4.
Chrome 158 com abas no mesmo contexto e nova execução com emulação de toque
móvel passaram, inclusive o percurso ampliado de B e axe nas telas verificadas.
Capturas sintéticas selecionadas em docs/evidence/livia-s3. Roteiro em
docs/operations/livia-s3-teste.md. Sem tokens. Linux final e carga de 12
contatos por empresa em curso. Próximo comando após liberar 4184
`./scripts/livia-s3.command iniciar`. Verificar seis entradas e parada.

## CP4 · entrega para auditoria

Evidência visual conferida em c7eefcd30d16b601868c61406d6179e40ecabbcd.
Código final ef14a0eb8e5cb84adfaf1bec7d1e8e32af2599a4, Linux 2.901
aprovações nos quatro grupos, áudio protegido. Carga de 144 capturas em
26,55 s sem erro. Aplicação 4184 iniciada, segunda inicialização reutilizada,
parada e reinício testados. Seis acessos verificados em Chrome e seis
anteriores recusados. A entrega usa bases vazias. [Relatório e comandos](../operations/livia-s3.md)
e [roteiro](../operations/livia-s3-teste.md). Nenhum WIP de código.
Sem autorização de ativação, S4 ou merge. AUD-01 aberto e AR-02 restrito.
O último commit registra documentação e métricas. Obtenha a SHA do origin.

Próxima ação após confirmação humana, conferência do topo deste arquivo e
reprodução do teste da S2 em clone preparado
`.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_livia_companies.py`.
Registrar a própria execução. Aguardar avaliação do orquestrador.
