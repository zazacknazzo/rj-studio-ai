# Lívia V6 · conversa natural · #40

Responsável nesta execução, Codex na branch exclusiva codex/livia-conversa-natural
de zazacknazzo/rj-studio-ai. Base verificada origin/main e96d01d6daaee30301ed2bb18bf599129c6eba48.
Conferir exclusividade com o proprietário antes de retomar, este arquivo não é lock.
Sem deploy, mensagem externa, Worker remoto ou autorização experimental herdada.

## CP1

Conferi a publicação 6 por leitura PG, 40 itens, rascunho igual ao ativo e voz da base.
Texto livre para publicação da empresa, com validação e sinalização operacional local.
Removidos o formulário, a alternativa e os roteiros por palavra na geração publicada.
Mantidos contratos anteriores dos caminhos sem publicação PG. No Mac passaram 76 testes
de referência antes da alteração, 158 focados depois e sete com PG, navegador e Worker
locais, incluindo as cinco variantes de correção. Transporte e modelo simulados.
Pendente perfil, prova de publicação e CI. Após git fetch origin e conferência de
HEAD e upstream, executar `.venv/bin/pytest tests/test_published_prose.py`.

## CP2

CP1 verificado em e354e68212750f70a6f72d429b45ac4ae8b0391d. Nova voz com
sete exemplos e limites técnicos para canal sem agenda ou visão. Em cópia isolada,
publiquei a voz pela API do produto, confirmei conflito de revisão desatualizada,
restaurei, republiquei e reiniciei. Os 40 itens permaneceram iguais. O adaptador
interceptado recebeu a voz nova e o histórico literal de três turnos. Captura
idêntica, sem inferência externa. Worker local passou 35 testes. Em sugestões,
a primeira rodada expôs falso veto da negativa de vaga e ausência de cálculo
após uma negativa sobre foto. Corrigida a primeira. Para a segunda, manter o
bloqueio da soma sem comprovação e cotar individualmente. Repetição PG em curso.
Próximo comando com PG descartável e Chrome configurados
`LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 .venv/bin/pytest tests/test_pg_pilot.py -k luna`.

## CP3

CP2 remoto 36230289b3c696b5ae4ba000fff4213c3cf865ba. Passaram 174 testes
focados no Mac e Ruff. A instância privada vazia carregou publicação local 3,
voz SHA-256 canônica a88a0328399ca7e00796e207b53f8c87a642264ca7021258dd08f89cc4a70f43
após reinício. A publicação comercial permaneceu intocada. Sem avaliação
linguística paga. Procedimento e regressão do CP2 em
[Conversa](../specs/LIVIA-CONVERSA.md). Conferir resultados PG e CI da ponta
no PR antes de integração. Para retomar, verificar `git fetch origin && git
status -sb && git rev-parse HEAD '@{u}'` e reproduzir o comando do CP2.

## CP4 · PR #41

CP3 remoto dcdbf27222fb1f387666937545495ee7e9e4fc00. Na execução de sugestões,
19 turnos em cinco conversas com respostas HTTP sintéticas passaram com igualdade
entre proposta, validação, painel e captura local, inclusive negativa de vaga,
foto indisponível e soma quando conferida. Ajustada no teste PG a expectativa
antiga de uma frase editorial obrigatória em outra empresa. Acrescentada prova
de publicação, conflito, reinício e reversão com fatos preservados. Repetição
dos três testes de produto passou em 54,36 s. Chrome confirmou acesso privado,
consentimento dispensado, zero conversas, nove tentativas disponíveis. Conferir
a CI do último SHA do PR e os resultados locais no relatório de entrega. Após
verificar a ponta, reproduzir `LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_product.py`
em PG descartável. Sem autorização para atualizar o canal.
