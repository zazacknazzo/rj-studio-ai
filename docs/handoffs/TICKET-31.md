# #31 · Recepção
Origin https://github.com/zazacknazzo/rj-studio-ai.git · base #28 codex/livia-s35-postgres-aud01 verificada a0bee62cc2914fe7447cef73a3601c335b361f23.
Escritor exclusivo desta sessão em codex/livia-ux-conversas-pendencias, worktree ux de clone separado. Coordenar troca humana antes de escrever. #30 independente. Sem operação, bancos, envio, deploy, merge ou integração. AUD-01 aberto e AR-02 restrito.

## CP0
Git fetch, status limpo, rev-parse e ls-remote coincidiram na criação. Inspeção estática de #28, #30, handoffs e LIVIA-S0-S1. Em preview/pilot/operations.js (164,291,296), realPanel repete o histórico sobre a simulação e o badge pode contar o real enquanto a fila lista exemplos. Em livia_pg/operation.py (47–107), endereço autorizado [0], 50 itens recentes com direção, corpo, hora e status. Saída não prova autor humano ou IA. Totais human_conversations e uncertain não identificam linhas. Há pausa, handoff, revisão, conversa, episódio e bloqueio de resolução/retorno sob entrega incerta ou em curso. Servidor resolve participante. Responder pelo celular na operação, painel sem envio manual.
Faltam na projeção lista paginada, autoria inequívoca, leitura por operador, atribuição, motivo estruturado, notas, resumo e mídia. Não inferir pelo texto. Simular em memória com contador derivado. Próximo passo criar preview/ux31 e testar no navegador.

## CP1 · parar para aprovação visual
CP0 remoto 425255a94fbc4cf2e225fa7b45347d7546d9ec9b. CP1 código, testes e capturas 392cfb2b7bd0f52bcf1c3cc0a7b0db6086f77431 verificado por fetch e diff vazio. Push HTTPS sem autenticação, SSH sem host conhecido. Publicado por commits sequenciais do conector GitHub, sem force. SHA final na #31. Sem alterações de configuração de acesso.

Na raiz, python3 -m http.server 59138 --bind 127.0.0.1 --directory preview/ux31 e open http://127.0.0.1:59138/ (trocar porta se ocupada). No Mac original outputs/Livia.command abre outra porta livre enquanto mantida a pasta work ao lado. Recarregar reinicia a memória. Capturas em docs/evidence/ux31/capturas.html, abrir localmente. Referências de layout consultadas em capturas de [WhatsApp Web](https://newsteknozone.blogspot.com/2015/01/tutorial-cara-menggunakan-whatsapp-web_21.html), [Intercom](https://community.intercom.com/inbox-9/im-looking-for-a-way-to-get-the-inbox-view-when-i-click-a-lead-user-1712), [Front](https://front.com/blog/how-a-shared-inbox-can-improve-your-sales-process) e [Linear](https://linear.app/now/how-we-redesigned-the-linear-ui). Lista contígua ao histórico, contexto lateral, responsável e hierarquia discreta. Marca, Avenir Next e verde do piloto. Fila ordenada pelo início fictício, relógio congelado em 14h36.

### Roteiro de dois minutos
- 0–30 s. Em Pendências alterne Clientes e Incidentes técnicos. Volte a Todas, abra Marina. Atender apenas abre. Veja transcrição e Detalhes, anote uma preferência.
- 30–60 s. Assuma, digite sem enviar, volte à fila, abra Camila e retorne a Marina. Confira a nota e o rascunho.
- 60–90 s. Envie o exemplo, resolva e confira a queda de oito para sete. Localize em Em atendimento humano e devolva à Lívia. Só mensagens futuras.
- 90–120 s. Assuma outra conversa, digite e escolha Demonstração → Entrega incerta. Verifique o bloqueio, confira a entrega. Recarregue para repetir.

### Validação
Mac, Node e Playwright em work, node test.cjs http://127.0.0.1:59138 com Chromium headless 1259. Falha inicial de timeout na confirmação nativa, substituída por dialog. Passaram 1366×800, 390×780 e 320×780. Fila, abrir, voltar, rascunho, Enter, resolver, devolver, bloqueios, entrega única, conflito, leitura em histórico longo com chegada, carga, busca vazia e Tab. Larguras sem transbordamento. Contraste calculado texto secundário sobre menta 5,16, aviso 6,66, botão 8,57. Inspeção visual por capturas. Sem hardware móvel, teclado virtual físico, leitor de tela ou auditoria completa. Áudio representado por transcrição sem reprodução. Conflito, entrega e notas só em memória. Sem testes de servidor ou suíte operacional por escopo.

### Proposta para decisão posterior
Estimativas de engenharia para atualização após existir API paginada, um engenheiro, sem custos medidos de infraestrutura.
- Manter snapshot, zero dias extras, baixo suporte, consulta repetida e lacunas após 50 itens. Inviável para fila multiempresa.
- Preferir polling incremental por cursor estável a cada 5 s no piloto, 2–4 dias, cerca de 12 consultas/min por aba ativa, suporte simples, atraso de um intervalo mais rede. Recuo em falhas, reconciliação ao voltar.
- [SSE](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events), 4–8 dias, conexão por aba, menor latência, maior custo de suporte com proxy, reconexão e retomada por ID. Revisar se atraso ou carga medidos prejudicarem o expediente. Custos monetários desconhecidos. Ambos sem fornecedor obrigatório, saída barata mantendo API de leitura comum.

CP2 exigirá escopo empresarial e autorização em cada consulta, paginação por conversa, autoria explícita, contador na mesma revisão, preservar âncora e rascunho local. CP3 só após aprovação, comandos com episódio, revisão e chave idempotente, reconciliação sem repetir em dúvida. Respostas reais continuam pelo celular. Suportar balões distintos da #30 em ordem, sem #29. Testar isolamento, duplicação, eventos perdidos e concorrência. Reversão por seletor de interface conservando histórico e revisões no servidor. Nenhum desses passos implementado.

## Retomada
Aguardar aprovação visual expressa. Na troca de conta confirmar exclusividade, git fetch origin codex/livia-ux-conversas-pendencias && git status -sb && git rev-list --left-right --count HEAD...FETCH_HEAD (esperado 0 0). Reler este arquivo e reproduzir com Playwright disponível e servidor isolado, na raiz, node docs/evidence/ux31/test.cjs http://127.0.0.1:59138 em cópia descartável (gera PNG no diretório corrente, CHROMIUM pode apontar ao executável local). Registrar resultado próprio. Sem aprovação continuar apenas revisão visual.

## CP1 revisado · autorização recebida para leitura CP2

Retomada em 8482b289, clone dedicado limpo, 0/0. #28 ainda em a0bee62c.
Reproduzi o teste original e a extensão em Chromium 1366, 390 e 320.
Ordem por instante e índice, fila por espera, consulta de escova, Abrir,
sugestão fictícia vinculada ao turno de Marina. Assumir simula nova revisão.
Edição, envio único, perda de confirmação, leitura, intervenção, mudança de
Knowledge, episódio e mensagem testados. Nenhum texto derivado de veto.
Sem login Git local para push. Usar GitHub Git Data API em fast-forward
com pai e SHA esperada, conferir fetch, árvore e ponta. Próximo passo
`git fetch origin && git diff --stat origin/codex/livia-s35-postgres-aud01`
e implementar consulta PostgreSQL exclusivamente pelo acesso autorizado.

## CP2a · leitura PostgreSQL

CP1 revisto em 121ec3c961544e7826b18161cd6cdeeebcf49c49 confirmado. #28 sem avanço.
POST de consulta /api/inbox, sem mutação. Empresa e papel fixados por access.
Escopo de participante e remetente, histórico 40 e lista 30, busca literal,
fila por início e incidente por conversa. Canal de homologação só nos testes.
A seleção inicial test_pg_inbox.py passou com PostgreSQL 17.7 isolado após
remover tentativa duplicada de criar ID já gerado pelo trigger. Repetição
ampliada em curso. Revisão de arquitetura pediu delta com reconciliação,
orçamento e data de recebimento. Segurança pediu conferir vínculo do canal,
incluído com teste de troca antes de repetir. Próximo passo na raiz,
com PostgreSQL descartável provisionado conforme docs/operations/livia-pg.md,
`LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_inbox.py`, depois conectar a UI.
Sem provedor real de sugestões, sem controles novos, AUD-01 aberto e AR-02 restrito.

## CP2b · leitura integrada e campo de resposta

CP2a remoto 7f91b032a72f67cac47c7b39675ffdfd8ce6d55c confirmado. #28 verificada de novo em a0bee62cc2914fe7447cef73a3601c335b361f23. O proprietário substituiu a cópia pela sugestão no campo. Digitar começa do zero, Editar aproveita o texto e a seta simula envio no exemplo já assumido. Enter vazio não aceita uma sugestão. Nenhum envio novo na operação. Ver [ADR 0039](../decisions/0039-livia-inbox.md) e [procedimento, evidências e limites](../evidence/ux31/CP2.md).

Abas operacionais passam pela API PostgreSQL do canal e autorização fixada por consulta. Busca literal por final do contato e histórico, páginas de 30/40, revisão comum, delta por prefixo e reconciliação. Indicadores de falha ou entrega incerta separados de status confirmado. A composição do laboratório usa somente fixtures e login sintético, sem saída. CP1 revisto outra vez. Validação de 74 testes PG, 94 offline, Ruff e duas jornadas Chromium em três larguras. Corrigidos foco, âncoras, vínculo do canal, motivo, revisão do texto e cabeçalho a 390 px. O primeiro atalho perdia o processo ao fechar a sessão, corrigido iniciando em sessão própria e testado após desligar apenas o laboratório. Falha inicial na preparação da pausa sintética resolvida completando o turno de teste com entrega já registrada antes da pausa.

Próxima ação antes de fechar o CP2, confirmar a ponta com `git fetch origin && git rev-list --left-right --count HEAD...@{u}`, publicar seleção de capturas sintéticas e pedir auditoria na #31. Sem CP3 nesta autorização. AUD-01 aberto, AR-02 restrito.

## Fechamento CP2 · aguardar auditoria do orquestrador

Código remoto confirmado em 40af09affe0b80529f1c7b2008ee1bc89cae0f05, árvore local igual, 0/0. Este checkpoint agrega [capturas](../evidence/ux31/CP2.md#capturas-sintéticas-finais). Consultar a SHA final na issue e em origin. A autorização de CP2 substitui a espera do CP1. #29, #30 e #32 fora do diff. Não realizar merge, deploy, ativação ou alterações de operação. Uma pessoa por branch, sem transferir pastas locais ou material privado.

Na retomada conferir exclusividade, AGENTS e comentários recentes. Próximo comando
`git fetch origin && git status -sb && git rev-parse HEAD '@{u}' origin/codex/livia-s35-postgres-aud01 && git rev-list --left-right --count HEAD...@{u}`.
Reproduzir o teste focado do relatório em PostgreSQL descartável. O atalho local da entrega depende do clone isolado e de work ao lado de outputs. Só os testes de laboratório usam login automático de exemplo. Nenhum dado operacional foi consultado. O plano abaixo exige autorização posterior.

### Plano CP3

1. Rever a ponta da #28 e o parecer da auditoria. Definir contrato de comando por empresa autenticada, papel, conversa opaca, episódio, revisão do controle, última mensagem revisada e chave idempotente. Não aceitar destino pelo navegador.
2. Ligar Assumir, Resolver e Devolver individualmente. Abrir continua leitura. Resolver mantém a pausa. Devolver exige confirmação e só libera novas mensagens. Testar corrida com o celular, mudança de responsável, ausência de atribuição e perda de sessão.
3. Persistir recibo e reconciliar por chave. Em conflito recarregar o histórico mantendo rascunho. Em dúvida bloquear repetição. Testar resposta perdida, concorrência, restart, restauração e ordenação de múltiplos balões sem incorporar a branch #30.
4. Avaliar, offline, saída interna separada na inferência principal conforme ADR 0039. Rejeitar alegações sem prova, vetos e revisões antigas. Envio real manual continua no celular até autorização específica e suporte de entrega, custo e reconciliação. Sem mudar AUD-01 ou AR-02.
5. Validar permissões servidor e UI, métricas de contenção, reversão sem perda de histórico e revisão independente. Parar para nova auditoria antes de implantação.

## CP3a · controles em homologação

Ordem #31 comentário 7886587558 e auditoria 7879798686. Integrador exclusivo no clone novo rj. CP2 remoto e local 43d89191734abf3c0378f644e1565ec9905a1fe5, 0/0, #28 a0bee62c. Reproduzi test_pg_inbox em 39,64 s após concluir instalação que faltava na primeira tentativa. PostgreSQL descartável 17.7 porta 59533, Python 3.14, conta de teste, sem gateway. Repetição com selo completo 1 passou em 67,92 s. Ruff passou. Corrigida colisão de nome no arranque do laboratório. Chromium 1259, controls.cjs passou a 1366 px para finais 0102 iguais, consulta, assumir, resolver, cancelar, devolver, rascunho. Usar uma pasta descartável nova por execução de aceitação, pois resolve uma pendência.

Abertura consulta. Recibo de pausa na revisão atual comprova responsável. Somente a composição de teste injeta controles. Sem permissão nova na operação. Homologação usa as portas 59533 e 59633 em lugar das de CP2. Em andamento CP3b, recibo de resolução, reconciliação, disputa, expiração, rascunhos, revisão e clique duplo. Revisão de segurança pediu eliminar acesso automático ao expirar, vincular sugestão no reinício, conferir visibilidade da última mensagem e medir selo sem duplicação. CP3c pendente. AUD-01 aberto, AR-02 restrito. Nenhum envio, merge ou deploy.

Após conferir exclusividade e 0/0, em clone isolado com requisitos do CP2 e PostgreSQL próprio na porta 59533, reproduzir
```sh
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59533); import pytest; raise SystemExit(pytest.main())' tests/test_pg_inbox.py
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python checks/livia/inbox_server.py
# Em outra janela com Playwright e CHROMIUM
node docs/evidence/ux31/controls.cjs
```

## CP3b · disputa, recibos e sessão

CP3a remoto confirmado db627fc42835ca4ecd12eef92f39feae27c2e727. Acesso fixado na transação de identidade, nova conferência após espera, recibo e ação na mesma transação do canal sintético. A consulta por chave sem recibo grava decisão negativa impeditiva para atrasos. Recibo sem conteúdo de mensagem. Rascunho vinculado à sessão da aba, removido na expiração. A chave de reconciliação é individual e sobrevive à troca na mesma aba. Fechar a aba pode perder a chave local. Banco de laboratório criado no CP3a deve ser preservado separado, pois não contém a aprovação inicial persistida do CP3b.

Ruff passou. PostgreSQL test_pg_inbox_controls passou em 74,63 s com duas empresas e disputa real de sessões, pausa do celular simulada, duplicação, confirmação perdida, expiração, reinício da aplicação e duas mensagens suprimidas, uma nova elegível. Chromium, controls.cjs e recovery.cjs passaram. Primeira reprodução do encerramento encontrou atualização sobre DOM limpo, corrigida e repetida com o contato 0106 no lugar do já assumido 0107. Nova revisão de UX apontou digitação durante busca, aviso sobre a resposta e desfazer da edição. Bloqueada edição apenas durante a busca e movido aviso. CP3c inclui descarte e regressão. Colocar cada execução completa em base sintética nova.

Próximo comando após conferir origin, exclusividade e divergência 0/0
```sh
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59533); import pytest; raise SystemExit(pytest.main())' tests/test_pg_inbox_controls.py
```
Em seguida medir polling, conferir bloqueios, larguras, evidências e revisão final de CP3. Escopo e restrições do CP3a mantidos.

## CP3c · parar para auditoria do orquestrador

CP3b confirmado b2ee7a8d3df900d976cb5a3a60452876ad12fd47. Origin e #28 conferidos de novo em 0/0 na branch de trabalho e a0bee62cc2914fe7447cef73a3601c335b361f23 na base. Obter a ponta final da #31 em origin e no comentário de auditoria. Integrador único nesta sessão. Próxima conta deve confirmar exclusividade humana, ler AGENTS e comentários novos, conferir branch e não transportar pastas privadas.

[Relatório, roteiro, comandos e 12 capturas](../evidence/ux31/CP3.md) · [ADR 0039](../decisions/0039-livia-inbox.md). CP3a, b e c executados em sequência. Simulação identificada, exemplo offline revisado, controles ligados somente no PostgreSQL de laboratório, sem gateway. Foram executados 74 testes PG de regressão, 94 offline, Ruff, foco ampliado de controles e contrato, prévia CP1, jornadas de caixa, descarte, controles e reconciliação. O gatilho recusou a fixture de unknown até ordenar a gravação da entrega antes da conclusão. Corrigidos espera pelo servidor, fechamento de interceptação e bloqueio indevido da edição em 390 px. Após revisão independente final, respostas atrasadas conferem a chave atual antes de removê-la. Repetidas inbox.cjs e recovery.cjs com sucesso. Sem teste determinístico de todas as intercalações possíveis. Em quatro clientes sincronizados o P95 da espera pela trava chegou a 1.039,13 ms. Manter selo completo.

Atalho local Livia-CP3.command e Roteiro-Livia-CP3.html em outputs no Mac da entrega. Para outra conta, reproduzir em banco descartável próprio pelos comandos do relatório. Não reusar a pasta .local do proprietário. Riscos remanescentes incluem escala, colisão de código curto, responsável indisponível, perda da aba, validação física, entrega externa e restauração conjunta. AUD-01 aberto, AR-02 preservado. #30 isolada. Sem #29, #32, CP4, merge, deploy, alteração de operação ou envio real.

Próximo passo é a auditoria. Conferir e reproduzir o teste focado na porta 59533 em ambiente preparado, registrar resultado próprio e aguardar nova autorização antes de avançar.

```sh
git fetch origin && git remote -v && git status -sb && git worktree list
git rev-parse HEAD '@{u}' origin/codex/livia-s35-postgres-aud01 && git rev-list --left-right --count 'HEAD...@{u}'
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59533); import pytest; raise SystemExit(pytest.main())' tests/test_pg_inbox_controls.py
```

## CP4 · auditoria independente e integração autorizada

Última ponta remota verificada antes do CP4 9ccb27026364f4a2c398e1bdb0951c5c21d22e75, base a0bee62cc2914fe7447cef73a3601c335b361f23, main af1c9eb862a4180ca6b9e537349e4f8abaa2bb29. Clone exclusivo, sem WIP herdado, um integrador. Proprietário autorizou CP4 da #31, merge na #28 e consolidação na main após os testes e auditoria integral. Sem autorização de deploy, canal externo, uso pago ou tickets paralelos.

[Relatório, falhas, riscos e rollback](../evidence/ux31/CP4.md) · [Execuções](../evidence/ux31/cp4/results.json) · [Contenção](../evidence/ux31/cp4/poll.json). Reproduzidos os controles do CP3 antes de editar. Preservados selo integral, AUD-01 aberto e AR-02 restrito. Corrigidos leitura repetida, expiração após projeção, título móvel e eventos tardios. Verificações no Linux isolado, Mac com PostgreSQL descartável, Worker local e Chromium. O módulo sem psycopg no Linux foi executado no Mac. Sem validação física ou operacional.

Antes de retomar, conferir as pontas e o registro na issue #31 para não repetir integrações. No clone exclusivo com o laboratório descartável do relatório, executar

    git fetch origin && git status -sb && git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59544); import pytest; raise SystemExit(pytest.main())' tests/test_pg_inbox.py tests/test_pg_inbox_controls.py

Na publicação deste checkpoint, resta verificar origin, integrar com dois pais, repetir as suítes, auditar a diferença integral e registrar as SHAs verificadas na [issue #31](https://github.com/zazacknazzo/rj-studio-ai/issues/31). O histórico remoto e o registro final indicam o que já foi concluído. Não alterar a instalação do proprietário.

### Integração e auditoria da consolidação

CP4 remoto a6b5e9ad65bd1b620525ec6e6e29beba23bfff9c. Merge da #31 na base da Lívia publicado em 141cb34a961dac3cbc83e7f3c4388025a536643a, pais a0bee62 e a6b5e9a. Conferido no GitHub em 0/0. [Testes repetidos](../evidence/ux31/cp4/integrada.json) e reversão do merge em clone descartável, com árvore idêntica à do primeiro pai. [Auditoria da consolidação](../evidence/ux31/Integracao.md).

Para identificar a ponta efetivamente publicada e seus pais, verificar o comentário final da #31 e executar

    git fetch origin && git ls-remote origin refs/heads/main refs/heads/codex/livia-s35-postgres-aud01 refs/heads/codex/livia-ux-conversas-pendencias
    git show -s --format='%H %P %T' origin/main
    git merge-base --is-ancestor 141cb34a961dac3cbc83e7f3c4388025a536643a origin/main

Sem autorização de implantação. Preservar AUD-01, AR-02 e os sete commits isolados da #30.

## Integração local do painel restrito

A partir de 2c06d073d3d8413ef4c8e8fa166dbe7a66afa9e3, o proprietário autorizou instalar a recepção no painel existente para testar usabilidade. A mudança acrescenta controles na conversa do único participante do canal restrito. A aplicação com gateway usa POST /api/real/inbox/action, exige operador autenticado e compara o cursor do histórico completo antes de delegar ao mesmo controle de Conexões. A confirmação é obrigatória. Resolver requer pausa prévia. O servidor confere episódio, revisão e situação da entrega. Uma resposta perdida exige conferir o estado na tela. Nenhum comando é repetido automaticamente. Os recibos de laboratório não são instalados. Sem envio manual, modelo adicional, ampliação de público ou alteração de schema.

Teste focado em PostgreSQL descartável, com provedor simulado, cobriu a sequência assumir, resolver e devolver, inclusive duplicação, conta diferente, leitura, confirmação ausente, expiração e cursor antigo. Chromium com respostas sintéticas verificou a confirmação, cancelamento e atualização nas larguras 1366, 390 e 320. No celular, retornar à lista para encontrar o link Painel.

Reprodução após conferir a base, usando exclusivamente o PostgreSQL de testes da seção CP4

    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59544); import pytest; raise SystemExit(pytest.main())' tests/test_pg_gateway.py::test_restricted_continuous tests/test_pg_inbox.py tests/test_pg_inbox_controls.py

Para desfazer a atualização de código, pausar o canal, confirmar a autoridade inativa e interromper túnel e painel. Recuperar os arquivos de interface e servidor do backup verificado anterior, mantendo dados, diário, aprovações, configurações, volumes e recibos atuais. Reconciliar antes de retomar pelo controle existente. AUD-01 aberto e AR-02 restrito.

## Resposta manual pelo painel original · 20/12/2026

O proprietário autorizou a resposta manual como recurso do RJ Studio, a publicação limitada na autoridade da instalação e a documentação no GitHub. Esta decisão substitui a orientação anterior de responder apenas pelo celular no painel atualizado. O ensaio CP4 continua simulado. Nenhuma autorização para ampliar o público, chamar IA para redigir ou disparar mensagens de teste.

No canal dedicado, o operador abre Conversas, assume o atendimento, revisa a mensagem mais recente e escreve. Enter ou a seta abre a revisão do destinatário e do texto. Somente Enviar agora solicita envio. A conversa permanece pausada até devolução explícita. A janela de atendimento exige mensagem autenticada do cliente nas últimas 24 horas. O operador pode cancelar mantendo o rascunho. Uma confirmação de aceite não prova entrega.

A rota POST /api/real/inbox/reply pertence ao painel autenticado e usa o mesmo provedor protegido. Não aceita endereço ou empresa no corpo. Confere empresa, sessão, conexão, publicação, perfil restrito, autorização do proprietário, recibo de pausa do operador, histórico completo e elegibilidade. A operação manual assinada consome a franquia compartilhada do número uma única vez. Não cria reserva de modelo. A autoridade recusa a chave de execução no comando manual. Mantidos os limites de serviço e financeiros, AUD-01 aberto e AR-02 restrito.

O diário autenticado mantém hashes de tentativa e aceite. O texto aceito integra human_message_context e aparece como Equipe. O estado de entrega vem dos eventos autenticados. O eco do mesmo identificador não duplica a resposta. Uma incerteza impede reenviar, devolver e retomar o canal após reinício. A recuperação automática exige evento autenticado com número, conta, destinatário, externalId, texto e hash da mensagem iguais e estado enviado, entregue ou lido. Sem prova correspondente, manter a pausa e investigar. Nunca apagar o diário, reinicializar a autoridade ou forçar reconciliação.

Validação em dados sintéticos. 77 testes PostgreSQL, mais 9 de gateway e recepção repetidos após incluir a recuperação por evento. 32 testes do Worker e 244 de canal e automação no Linux sem rede. No macOS faltou prlimit para o teste de áudio, executado com sucesso no Linux. A primeira montagem de teste Linux omitiu a pasta knowledge e foi corrigida. Chromium em 1366, 390 e 320 px com envio interceptado. Reproduzir com o PostgreSQL isolado da seção CP4 e tests/test_pg_gateway.py::test_manual_reply. Para a interface, iniciar checks/livia/inbox_server.py em base sintética e executar node checks/livia/manual.cjs com Playwright instalado.

Reversão. Pausar pelo controle original e confirmar autoridade inativa. Antes do primeiro envio manual, restaurar o código anterior do painel e a versão anterior da autoridade conservando todos os dados, segredos, escopo, identificador e namespace. Depois de uma tentativa manual, conservar a leitura do diário e a contagem das tentativas no servidor. Desabilitar a rota de envio e voltar somente a interface, mantendo o servidor compatível com o histórico. Reconciliar antes de retomar. Nunca restaurar um saldo anterior. Próxima verificação operacional após publicar a autoridade e atualizar o painel é consultar status e verificar a sessão de operador e a de leitura sem enviar.

## Continuidade na main · respostas humanas

O proprietário autorizou a inclusão permanente do código no GitHub e na main em 20/12/2026. Esta autorização substitui a limitação de publicar somente a explicação. A base é 2c06d073d3d8413ef4c8e8fa166dbe7a66afa9e3. Os commits a0b52eb e 5a397a5 incluem os controles na conversa e o envio manual com confirmação, o Worker, a recuperação, os testes e as instruções de operação. Não há migração de banco. A instalação do RJ Studio já foi verificada após a retomada, com as sessões de operador e de leitura, a versão da autoridade, o histórico e os contadores preservados. Não houve mensagem de teste a clientes.

Nas próximas atualizações, conferir a presença dos dois commits na main. Manter o suporte a manual_version=1 na autoridade dedicada e preservar diário, namespace, cotas e recibos. A integração Git não requer uma nova ativação do canal. O ensaio abaixo deve usar apenas PostgreSQL descartável configurado como na seção CP4 e o provedor simulado.

    git fetch origin
    git merge-base --is-ancestor 5a397a5c9e75d7ae177f9edb2459554f694934ac origin/main
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59544); import pytest; raise SystemExit(pytest.main())' tests/test_pg_gateway.py::test_manual_reply
    (cd infra/waha-authority && npm test)

Conferir a SHA do merge e as evidências finais na [issue #31](https://github.com/zazacknazzo/rj-studio-ai/issues/31). A orientação de reversão da seção anterior permanece válida para a instalação que já tiver registrado envios manuais.
