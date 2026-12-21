# Piloto supervisionado · #34

## CP0

Origem https://github.com/zazacknazzo/rj-studio-ai.git. Worktree exclusivo codex/livia-piloto-rj a partir da [#33 corrigida](TICKET-33.md) 850dd1492c0a853fb0e6e919a930df407edc198d. main 40025304d478bce94c3d2620663c48c39428d876 com #28 a0bee62 e #31 a0b52eb e 5a397a5 após CP4 a6b5e9a. Conferidos históricos, issues e reproduzido test_manual_reply em PG exclusivo. Ensaio merge-tree isolado da #33 gerou a própria árvore da candidata. Sem merge, deploy ou operação. Atualizações pelo conector GitHub com pai exato, comparação de árvore, avanço sem força, fetch e ls-remote. O Git local não tem login de escrita.

Antes de retomar garantir exclusividade, ler AGENTS.md e executar `git fetch origin && git status -sb && git rev-parse HEAD origin/main '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'`. Parar para conciliar divergências. Não transferir .local ou credenciais. Prosseguir CP1 com testes em PG descartável. #30 isolada. #29 e #32 adiadas. AUD-01 aberto e AR-02 restrito.

## CP1

CP0 verificado 001cf4bc72ecc7cbd217d929ce42257031288360. [Decisão e limites](../decisions/0040-piloto-supervisionado.md). Lista opt-in, verificação na configuração, ingresso, geração e elegibilidade, bloqueio sem prova remota. Revisões independentes identificaram descarte durante reserva, opt-out na pausa, recibo sem destinatário e rota legada. Ativação negada até CP2. Testar com `PYTHONPATH=src:tests python -m pytest -q tests/test_supervised.py` e executar test_pg_gateway com cluster exclusivo como no TICKET-33. Próximo passo CP2, provar vínculo no Worker e painel.

## CP2

CP1 ec966e0f4ff082bb395bd5c6b07bc7a03f8044b7 verificado. 18 testes de configuração e gateway passaram em CP1. Em CP2 passaram 11 testes PG de gateway/inbox e 18 do Worker com `cd infra/waha-authority && node --test test/ycloud*.test.mjs` em Miniflare local. Sem Cloudflare remoto. Próximo passo CP3, integrar os contratos e aplicar cenários de falha.

A lista passa por ChannelSettings sem herança de ambiente, _valid, instalação e chaves sem colisões, adapter, gateway, ChannelResponder, allows_customer, eligible, outbox vinculada ao inbound e rechecagem na entrega. A visão antiga de 50 mensagens e participant_control sem referência ficam exclusivas de um participante. No piloto o operador só usa a rota revisada. A janela por destinatário participa do snapshot compartilhado, com custo linear. Resolução e devolução exigem responsável. Callback sem vínculo pede retry 503, divergência 409. Aceite de envio no piloto exige os campos de correlação inclusive WABA, a confirmar com o provedor. Autoridade dedicada exige PILOT_ROSTER com hashes ordenados por escopo, vincula model e consume, assina-se manual com chave de operador. Política e contadores continuam globais. Sem autorização geral, áudio ou automação da retomada. ycloud_console é composição legada fora do gateway PG. Não usar para configurar este piloto. Rotas de envio não são expostas no gateway.

## CP3

CP2 290b3c958073b12f686d3c13ae16c3c311fd330f verificado. Executar `LIVIA_WORKER_TEST=1 LIVIA_PG_TEST=1 PYTHONPATH=src:tests python -m pytest -q -s tests/test_pg_pilot.py` somente com PG descartável e porta livre 59679. Instalar dependências de teste pelos locks em checks/livia e infra/waha-authority, com Chromium local. Neste Mac foi usado o override de cluster.LOCAL da #33 na porta exclusiva 59478. Testes sintéticos chamam a API ASGI, provedor falso e Worker executado em Miniflare local por stdio. Sem conta ou sessão operacional. A prova host-only é descartável.

Falhas observadas. Primeiro retry recriou timestamps com mesmo ID e deu 500. Corrigido o teste para repetir o envelope original. Tratar envelopes contraditórios como incidente. A primeira composição de teste usou o relógio padrão do orçamento. Ele fez HEAD sem autenticação ao endpoint de modelos da OpenAI para ler Date, contrariando o isolamento pedido. Sem inferência, credenciais ou conteúdo de atendimento. Uma reativação após reinício deu 409 não repetido isoladamente. Causa não comprovada. Injetado relógio local exclusivamente no teste, com bloqueio de conexão externa e repetição. Jamais substituir o relógio verificado na operação. Reinspeção independente levou à revalidação após reserva, supressão de ingresso durante entrega incerta e à permissão de pausa/emergência assinada com lista inválida. Worker local 19/19. Próximo passo CP4, recuperação e evidência consolidada. Não ativar.

## CP4

CP3 69291af926c1d749dee111c38af6077d61fa12bc verificado. [Resultados, desvios e checklist](../evidence/pilot34/README.md). 240 regressões offline, 19 testes do Worker. Repetição de 24 casos PG com novo monitor, turno integrado, disputa e restauração. Depois passaram test_shift com verificação do histórico efetivamente entregue ao modelo sintético e test_expiry com preço vencido. Não somar rodadas sobrepostas. Ruff e formatação passaram. Teste a frio com hashes e selo substituiu o ensaio Docker indisponível. Não instalar. Próximo passo CP5, consolidar decisões e pedir auditoria.

    LIVIA_WORKER_TEST=1 LIVIA_PG_TEST=1 PYTHONPATH=src:tests python -m pytest -q -s tests/test_pg_pilot.py tests/test_pg_pilot_restore.py

Requer initdb e pg_ctl compatíveis, dependências locais e cluster exclusivo. Não executar test_pg_cutover.py na instalação. Esse teste histórico referencia um contêiner fixo. Para reproduzir nesta máquina preparar outro diretório privado e laboratório sem credenciais. As conexões IP do ensaio integrado são restritas a loopback.

## CP5 · entrega para auditoria

CP4 verificado 765835506ec8ccc9080bcbcbc88d585c23cad37d. [Parecer, custos, decisões e procedimento](../operations/livia-piloto-34.md) e [evidências](../evidence/pilot34/README.md). Revisões independentes de arquitetura, segurança, UX, confiabilidade e operação foram estáticas. O integrador executou os testes. Além das provas anteriores, o clone descartável confirmou merge-tree da main 4002530 com CP4 igual à árvore c158669a288edf86d3326bd46db1dd3687b5d8ab. Reverter CP0–CP4 sem commit nesse clone produziu a árvore da #33 1b82c423afc38eb25c48bfff71a5ecb377637773 e reverter os cinco commits da interface produziu a da main 6cac0937293d3c1aee40dbada16aba9526a2c8ad. Sem merge em branch ou reversão de dados. CP5 somente documentação. Sete commits da #30 permanecem separados.

A ponta exata do CP5 deve ser obtida em origin e no pedido de auditoria da [#34](https://github.com/zazacknazzo/rj-studio-ai/issues/34). Próximo responsável, após confirmar exclusividade e ler AGENTS.md, executar

    git fetch origin && git status -sb && git rev-parse HEAD '@{u}' origin/main origin/codex/livia-ux-produto
    git rev-list --left-right --count 'HEAD...@{u}' && git diff --check origin/codex/livia-ux-produto...HEAD
    git ls-remote origin refs/heads/codex/livia-piloto-rj refs/heads/codex/livia-ux-produto refs/heads/main

Repetir a prova focada de CP4 em ambiente descartável com dependências locais antes de escrever. Nenhuma branch requer force. O laboratório temporário foi encerrado. A .local do laboratório e os arquivos de sessão não são entregáveis. Aguardando reinspeção do orquestrador e decisão explícita de corte. O aceite visual da #33 permanece válido. NO-GO para instalar, testar com titular ou abrir grupo agora. Permanecem pendentes a comprovação do contrato real de recibo, transição do escopo imutável, franquia e preços, cobertura de falhas longas, operador ausente, alerta independente, tutela de dados e prova do backup operacional. AUD-01 aberto, AR-02 restrito. Não ativar ou instalar com base no teste sintético.

## CP6 e CP7 · ordem de corte 7898314270

#33 integrada em main por avanço normal 4002530 → 850dd1492c0a853fb0e6e919a930df407edc198d. Reproduzidos atalho nos dois motores, disputa 200/409 e quatro testes PG. CP5 e8d9819a87114fcb4af8287a54571d27b314848a reproduzido em PG descartável, 12 testes de piloto/restauração e 19 do Worker. Trabalho exclusivo em codex/livia-corte-34. Transição no mesmo objeto com CAS, escopo financeiro original mais escopo imutável de público por revisão e aprovação local própria. Geral exige modo explícito e origem única de ancoragem. Retorno por revisão seguinte com um participante. Não substituir namespace, não usar PILOT_ROSTER nesse caminho. No Mac base 4002530, falha de autenticação confirmada. A chamada terminal preserva reserva integral, sem crédito, e só pode ser aposentada com fila segura. Credencial substituta validada sem inferência. Recebimento e dados operacionais continuam privados.

Reproduzir com PG exclusivo e Miniflare, variável LIVIA_WORKER_TEST=1 e LIVIA_PG_TEST=1, ajustando cluster.LOCAL como CP3. Passaram ambos os casos de `python -m pytest tests/test_pg_pilot.py -k 'migrate_in_place or expired_key'` com bloqueio de rede externa. Interrupção, reversão, recusa e troca de escopo testadas. Próximo passo após `git fetch origin && git status -sb && git rev-parse HEAD '@{u}' origin/main` é validar renovação, repetir regressão e preparar corte restrito. Sem deploy do Worker e sem terceiros. AUD-01 aberto, AR-02 restrito.

## CP8 · candidata de instalação

CP7 cb003cb661747653acf11a986c43bc28a56cd924 conferido em origin. [Operação, revisão de tarifas, fontes e saída](../operations/corte-34.md). Mantido perfil vigente, revisão adicional exige comando de operador, evidência e mesma autoridade. YCloud em coexistência confirmada e recibo histórico consultado com correspondência de todos os campos. Não confundir com teste novo. Pausa confirmada no painel e na autoridade. Pendência de geração por autenticação, sem submissão, cancelada via Assumir. Sem exclusão ou replay.

Regressão ampliada inicialmente 267 passaram e 3 falharam. Corrigido o tratamento de timeout legado que ganhou restrição indevida, atualizada a massa de validade no painel e executado o decodificador Linux em imagem sem rede com Knowledge montada. Passaram 194 em Mac sem o caso de prlimit, 22 de áudio em Linux, 19 Worker, 4 focados em migração, renovação, falha de chave e resposta manual. Rodadas sobrepostas. Ruff e formatação limpos. Próximo passo, conferir `git fetch origin && git status -sb && git rev-parse HEAD '@{u}' origin/main`, avanço normal, backup e ensaio no Mac exclusivo, instalação de src e preview com canal ainda pausado. Janela e teste autorizados somente na execução atual. Não reutilizar em outro turno.

## CP9 e CP10 · Mac instalado e recebimento real

SHA instalado e main 909cbd0b4bec6c564d78434d6e7ba7dea7dfef04. [Procedimento atualizado](../operations/corte-34.md). Segunda regressão Mac passou integralmente nos 269 casos selecionados, com prlimit executado à parte nos 22 de áudio Linux. Worker local 19. Sem mudança de esquema ou dependências. Pausa, tomada e cancelamento da saída sem tentativa confirmados. Cópia protegida e restauração PostgreSQL 17.7 sem rede e sem aplicação, segundo dump equivalente, hashes e decriptação verificados. Mesmos volume e autoridade, sem outra origem de emissão observada. Reversão de código preservada. Conferidos arquivos operacionais contra a árvore integrada, acesso, histórico, perfil publicado e rascunho, custos e envelope, canal restrito, credencial substituída e sonda. Sem alteração do Worker remoto.

Titular confirmou o recebimento. Duas entradas novas, duas respostas automáticas pelo canal real, duas entregas verificadas na base, no painel e por leitura individual na YCloud. Conferidos destino, chave externa, conta, ID e canal. Uma tentativa em cada, sem conflito. Tomada pelo botão Assumir no painel instalado com HTTP 200, pausa individual e campo humano confirmados. Não publicar texto, identificadores privados, credenciais, lista, valores ou cópias. CP10 ainda dentro da janela exclusiva desta sessão. Se interrompida, conferir e pausar imediatamente em Conexões e na autoridade. Sem autorização de retomada entre contas. Próximo comando após garantir exclusividade, `git fetch origin && git status -sb && git rev-parse HEAD '@{u}' origin/main`. Continuar conciliação privada e registrar posição de encerramento na #34.
