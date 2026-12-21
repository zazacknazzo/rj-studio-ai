# #37 • Motor oficial da Lívia

Origem https://github.com/zazacknazzo/rj-studio-ai.git, main e branch exclusiva
codex/livia-luna-oficial em 4c233ecfb596ee0bcbd7013bb5753cf2474dd468.
Escritor único desta sessão. Reconfirmar exclusividade em troca de conta.
[Escopo e aceite](../specs/LIVIA-CONVERSA.md). Sem instalação comercial,
mudanças de pausa, público, Worker remoto ou uso de verba anterior.

CP0 • Base remota conferida, 0/0. Mac Python 3.14.7, PG 17.7 descartável,
dois testes de tests/test_pg_product.py passaram em 20,03 s. CI de PR,
sem deploy no workflow. Próximo comando após fetch e conferência de divergência
em clone isolado com dependências instaladas
`.venv/bin/pytest tests/test_openai_runtime.py tests/test_ycloud_continuous.py`.

CP1 • CP0 remoto conferido em 43727ee608cda4d1e2b012a3874408f67b4ab423.
Adaptador e tarifas Luna, perfil separado e replay legado. No Mac 260 passaram,
um teste de áudio encontrou o teto por empresa ausente no débito local de áudio.
Corrigido, 19 passaram na repetição focada incluindo esse caso. Decodificador
com prlimit depende do Linux. Worker local 34 passaram antes de atualizar o hash
da revisão de preço. Ruff passou. Próxima verificação
`npm test --prefix infra/waha-authority`. Falta integrar contexto, UI e captura.

CP2 • CP1 remoto 63ee559d5a63e15dec4a8aff576b5f588f337d9f.
Publicação da empresa, histórico agrupado, contrato nativo e veto sem reconstrução.
Worker local 34 passaram. Mac PG real descartável e HTTP sintético, 38 testes
de produto, contexto, preço e gateway passaram. Repetição de contexto e preço 28.
Cinco turnos no painel manual com cinco reservas, cinco chamadas simuladas
e igualdade inclusive na revisão DOM do Chrome e captura YCloud. Nenhuma
inferência paga. Teste de dump esperava o nome fixo do contêiner M1, falhou
e passou ao apontar docker exec ao contêiner descartável. Suíte PG em curso.
Reproduzir com PG e ponte local, CHROMIUM e NODE_PATH para Playwright
`LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 .venv/bin/pytest -s tests/test_pg_pilot.py::test_luna_turns`.
Pendente acesso isolado e CI.

CP3 • CP2 remoto 10e8607e1d1d06fbbd33b1818529546e5e3f5144, PR #38.
Mac PG 97 passaram, um restore frio exige initdb. Duas falhas corrigidas na
reprodução focada, nome Docker fixo no dump e origem de áudio agora em metadado.
Dump e restore passaram isolados. 18 passaram incluindo áudio, produto, reinício
e simulações do preflight que ainda emulavam Sol. Prova automática de lote,
histórico, pausa PARE e duas capturas passou. 30 testes de orçamento e linguagem
passaram. Corrigida falsa associação de faixa a outro serviço pela condição
de comprimento. Teste privado limitado ao operador e empresa indicados na
composição, consentimento por sessão, até nove tentativas cumulativas em PG
(entrada limitada em 32.768, saída 1.024, teto conservador de um real).
Nenhuma autorização concedida pelo código. Sem acesso do navegador à chave.
Sem alteração da operação. O perfil aprovado é publicado na instância privada
com a voz de knowledge/rj-studio-conversa-v6.json. Revisar preços antes do
vencimento. Não reutilizar uma autorização Sol para reservar Luna.

Próximo comando após conferir a ponta, com os recursos isolados do CP2
`LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 .venv/bin/pytest -s tests/test_pg_pilot.py -k luna`.
Definir LIVIA_TEST_PG_CONTAINER para reproduzir o dump em outro contêiner.
Aguardar CI do novo commit e confirmar main. Sem prova de qualidade de uma
geração paga. AUD-01 e AR-02 mantidos.

CP4 • CP3 remoto b104ce9bd9cb811f0632383b8a4fa308cfc31864.
Corrigida indicação de gratuidade da demonstração na tela Conexões quando
a instância privada tem acesso opcional à API. O teto local é independente
e cumulativo, não altera o orçamento comercial. Node --check passou. Restore
frio antes ignorado foi executado em cluster temporário de socket Unix com
PostgreSQL 17.7 e passou em 16,97 s. Próxima verificação após CI e integração
`git fetch origin main && git rev-parse FETCH_HEAD && git diff --exit-code HEAD FETCH_HEAD`.
Usar a main integrada no Mac, sem gateway ou canais. Reproduzir o CP3.

CP5 • CP4 remoto ba25fcbbd694ef30ba5300f9dba8051d6f7d3544.
A regressão Linux apontou uma expectativa antiga do teto acumulado no teste de
política persistente. Duas reservas de dez tokens de entrada e dez de saída
consomem dezesseis microUSD no perfil Luna, com arredondamento por reserva.
Atualizados o teto sintético e a asserção. Passaram 22 casos no Mac com
bloqueio de rede, incluindo esse contrato, CLI offline e preflight.
Próximo comando e limites do CP4 continuam válidos. Conferir os dois jobs do
PR na ponta atual antes do merge normal e reproduzir o CP3 na main.
