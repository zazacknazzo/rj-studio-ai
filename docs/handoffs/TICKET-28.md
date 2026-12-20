# Missão 2A · #28 prevalece sobre #26

A0 · Exclusividade confirmada pelo proprietário. Base local e remota
39ee0328643630341793ddb372da53d60ede87f2, divergência 0/0. Preservadas e
revisadas mudanças locais nos dois filtros de identidade e testes de reentrega.
21 testes focados passaram no Mac com PostgreSQL e fronteiras simuladas.
Ruff passou no recorte. Sem envio, exposição ou aprovação financeira.
ADR 0037 proposto. Próximo passo após git fetch origin e comparar HEAD e @{u}

    LIVIA_PG_TEST=1 .venv/bin/pytest -q tests/test_pg_gateway.py tests/test_ycloud_continuous.py

Pendente composição contínua, cadastro, recuperação, portabilidade e validação
externa. Não publicar configuração privada. Ver também TICKET-26.md.

## A1 · Composição restrita e painel

Origin A0 confirmado em b1ecacafc97488cdba234711e60000b69637b2d4.
Ver docs/specs/LIVIA-2A.md. Autorização condicional do proprietário para
o pacote restrito. Sem exposição nem consumo. Condições não comprovadas.
Versão privada de conhecimento localizada, hash verificado e importação
pelo editor comum, empresa pausada. Exigir revisão pelo proprietário.
Leitura de metadados YCloud confirmou coexistência e uma rota ativa.
A configuração histórica apontada no Mac está ausente e o journal é anterior
ao handoff YCLOUD-CLOCK-SKEW-ACER. Compromissos documentados excedem o
novo teto. Não zerar o carry, não confiar na cópia anterior, não acessar
a outra máquina. Necessário snapshot privado atualizado e reconciliado com
o mesmo witness, prova de exclusão do emissor antigo e tarifa verificada.

Regressão inicial com sete erros nos contratos genéricos corrigida ao limitar
a política ao gateway restrito. Recorte ampliado passou 170 casos antes da
última mudança de orçamento. Reexecução posterior de 71 casos teve uma
falha por nome local em present, corrigida e repetidos os 7 de gateway e
produto com sucesso. 11 testes do witness passaram, inclusive concorrência.
Recortes sobrepostos. Chromium local confirmou
login, teto e desconexão em 375 e 1366 px, sem rolagem lateral.
Três entregas aceitas por transporte sintético, janela anterior expirada,
boot simulado, divergência e pausa. Sem prova de entrega real.
Próximo comando após conferência de origin

    LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_gateway.py tests/test_pg_product.py

## A2 · Base instalada, canal desligado

A1 remoto d62ef45086a6338e096ccb254f5ca16ce30e1c23. Docker Desktop com
início após login já habilitado. Compose próprio, painel em loopback 4185 e
PostgreSQL privado saudáveis. Restauro temporário sem rede com comparação
do dump lógico passou três vezes. Reinício do banco e recriação do painel
preservaram pausa, configuração financeira, versão editorial e leitura.
Validação offline da regra cloudflared passou com /api/state recusada.
Acesso local via menu Lívia RJ Studio. Ver [operação](../operations/livia-2a.md).

Próximo comando após confirmar exclusividade em outra conta

    git fetch origin && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'

Não operar com snapshot local anterior. Obter exportação atual por canal
privado sem acessar o Acer e validar política, saldos, revogações, Knowledge,
histórico e isolamento. Sem esse material não autorizar nem reinicializar
testemunha. Pendente jornada real, intervenção humana integrada, monitoramento
externo, backup fora do host e ensaio de corte. Não iniciar 2B ou #27.

## A3 · Nova ordem do titular, prevalece sobre A1 e A2

Base remota ad065a7e6dff06a4d80aa516a969cba551b2dda5, limpa e sincronizada.
Adoção do ADR 0038. Evidência anterior preservada em cofre privado. Autoridade
histórica revogada, chaves do Worker trocadas e recusadas, URL antiga desativada,
webhook desabilitado. Túnel nomeado e DNS novos. Ciclo dedicado configurado e
relido no Worker, saldo inicial integral, inativo. Não repetir provisionamento.
Primeiro recorte falhou durante recuperação do PostgreSQL de laboratório e
indisponibilidade do Docker. Após recuperação passaram 90 testes focados, Ruff
e 12 testes do Worker. Sem inferência ou envio real. Falta provar a troca da
chave da conta, franquia, canal local, webhook e jornada real. Não acessar o
Acer nem exigir histórico antigo. Sem merge. Após conferir origin e posse

    LIVIA_PG_TEST=1 .venv/bin/pytest -q tests/test_pg_gateway.py tests/test_pg_product.py

## A4 · Ativação no Mac e revisões de aceite

A3 remoto b9be5ddc4bf39c75c3dee9fabed7363e7a10ca56. Mesmo branch, sem
merge. A instalação fica fora do checkout. Não publicar dados da conta,
topologia privada, saldos históricos, comprovantes brutos ou segredos.

- Segurança. Credencial anterior recusada pelo provedor, substituta aceita,
  coexistência preservada. Chaves anteriores recusadas pela autoridade,
  histórico preservado, Worker antigo revogado e rota antiga fora de serviço.
  Webhook único reconfigurado e segredo rotacionado. Rever posteriormente
  credenciais trocadas por canal de conversa. AUD-01 aberto, AR-02 mantido.
- Orçamento. Teto adicional verificado na autoridade e no painel com saldo
  inicial integral. Franquia compartilhada vinculada pelo operador com base
  no registro anterior e na informação do titular sobre exclusividade de uso.
  Não recriar a política. Revisar o perfil de preços antes de 2027-01-02 UTC,
  sem alterar saldos ou expiração por edição direta.
- Isolamento. Canal PostgreSQL próprio sem histórico anterior. Publicação
  comparada à fonte privada. Painel de operador e leitura testados por API.
  A rota desconsidera notificações autênticas fora do escopo e dá 204 sem
  persistência para evitar retentativas. Segredo antigo e assinatura ausente
  deram 403, rotas privadas externas deram 404. Sem geração nem submissão
  para evento sintético de terceiro e mensagem anterior ao corte.
- Confiabilidade. Verificado ciclo ativo, pausa administrativa, boot pausado,
  retomada no painel e reinício dos três serviços com recuperação automática.
  A rota pública exigiu correção de DNS com configuração de túnel explícita.
  Sonda após login identificou a parada e a recuperação. Duas restaurações
  isoladas com dump lógico equivalente. Sem cópia externa, alerta remoto,
  ensaio de VPS nem comprovação de disponibilidade em dias diferentes.
- Testes. Ruff, sintaxe JS, 12 casos da autoridade e 2 de estado do painel
  passaram. O macOS não possui prlimit para o teste de áudio real. Repetidos
  190 testes de canal e produto no Mac sem esse caso e 22 de áudio no Linux
  isolado com prlimit e ffmpeg, todos verdes e com sobreposição. Áudio
  operacional continua desligado.

Primeiro texto solicitado ao titular. Até esta verificação ainda sem
confirmação de mensagem real. Não criar evento representando o proprietário
e não repetir tentativas ambíguas. Atendimento geral e #27 seguem desligados.
Ver docs/operations/livia-2a.md. Na retomada confirmar exclusividade e executar

    git fetch origin && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'

No diretório da instalação conferir o Compose, a última sonda e o estado
real em Conexões antes de qualquer modificação. Nunca executar setup de novo.

## A5 · Acesso de operador pelo aplicativo local

Base remota 6162ebaa9423c1147263f6ff4d77f8b1d8430430. O atalho anterior
pedia ao Finder que abrisse o arquivo de acesso. O proprietário recebeu
uma recusa de permissão. O aplicativo nativo lê o arquivo diretamente,
oculta a senha e permite copiá-la ou exibi-la sob demanda. Nenhuma senha
é incluída no pacote. A cópia fica na área de transferência local até a
próxima substituição. Preservar os arquivos privados e a senha atual.

As duas cópias entregues foram substituídas e verificadas. Login, papel
de operador, estado autenticado e encerramento da sessão de teste passaram.
Confirmados assinatura local e leitura com --check. Testes com dados fictícios
rejeitaram arquivo aberto ao grupo e link simbólico. Falta confirmação visual
do menu pelo usuário. Sem reinicialização dos serviços. Após comparar origin,
para reconstruir em destino novo no Mac com Command Line Tools

    infra/livia/build-access.sh "$INSTALACAO/.local" "$DESTINO/Livia RJ Studio.app"

INSTALACAO e DESTINO são caminhos absolutos. Não versionar o pacote compilado.

## A6 · Personalidade publicada e primeira conversa restrita

Base remota f8a9ffbac31012c5ccd2a2f9fd1e3368d8168ef7. Login confirmado.
Três entregas com uma tentativa cada. Uma geração normal e duas recusas
por invalid_structured_decision. A métrica não identifica o campo rejeitado.
A comparação anterior usava uma projeção incompleta da personalidade.
O formulário omitia response_mode e price_style. A busca por um termo do
serviço também deixava de selecionar a tabela relacionada. Ambos os problemas
foram reproduzidos localmente. Ver docs/operations/livia-2a.md.

Publicação 4 verificada campo a campo com a personalidade aprovada e os 40
itens. Redação integral sob autorização privada do canal restrito, conforme
ADR 0028. Modo e preço efetivos visíveis no bloco real. Associação limitada
a um serviço e uma tabela por pelo menos dois termos exclusivos do par.
Um valor presente em outra linha da tabela ainda pode ser mal atribuído.
O veto numérico não é garantia semântica. Sem alteração de público, áudio,
AR-02 ou AUD-01. Não há autorização de atendimento geral.

Testes de PostgreSQL, YCloud, contexto e decisão no Mac, 380 de 382 na
primeira execução. O ensaio de cutover passou ao usar o contexto Docker do
host e os 22 testes de áudio passaram em Linux offline com decodificador.
Teste adicional de isolamento entre duas empresas passou com PostgreSQL.
Ruff e oito verificações de renderização passaram. Canal pausado e autoridade
externa inativa durante backup, restauração isolada conferida. Retomada com
saldo e recibos preservados. A sonda avulsa sem CA falhou inicialmente.
Repetição com a CA do monitor passou. Pendência humana mantida, sem replay.
Aguardar revisão humana e nova mensagem voluntária do proprietário para
verificar a saída real da publicação 4. Ao retomar, comparar origin e rodar

    LIVIA_PG_TEST=1 .venv/bin/pytest -q tests/test_published_native.py tests/test_pg_gateway.py

Conferir publicação, pendência e entregas antes de qualquer alteração.

## A7 · Journal de 19/12/2026 · Continuidade comercial

Base conferida em 41238f37686893220d9df718377405ff655f9c0e. O teste de A6
foi realizado. O canal recebeu e entregou as respostas. A revisão mostrou
uma retratação sem fundamento depois de uma resposta curta sobre um dos
serviços de um pedido conjunto. Os valores informados constavam da publicação
vigente. A alteração solicitada cobre a busca e a continuidade comercial.

### Por que ocorreu

O histórico ainda continha a conversa. A busca usava os termos anteriores
apenas se a mensagem atual não tivesse correspondência no catálogo. Quando
a pessoa escolheu uma opção, essa palavra bastou para excluir o outro serviço.
A IA via as respostas anteriores sem as respectivas referências. As instruções
também não distinguiam uma seleção parcial de uma divergência confirmada.
Isso ajuda a explicar a retratação. O registro permite reproduzir o recorte
de fatos, sem presumir conhecer o raciocínio do modelo.

Exemplo fictício de regressão. A pessoa consulta encomendas, pede entrega
e embalagem e escolhe a opção premium. A Lívia precisa completar a escolha
da embalagem, preservar a entrega no pedido e evitar reabrir as encomendas.

### Correção e limites

Na redação integral do canal restrito, a mensagem atual tem prioridade.
Quando a busca não encontra um assunto direto, ela consulta as mensagens
visíveis do cliente da mais recente para a mais antiga. Recupera referências
complementares da publicação atual dentro do espaço restante, separadas
das evidências usadas pelo veto numérico. Assim um valor de encomendas não
autoriza uma cotação de embalagem. A seleção também reconhece termos curtos
acentuados e diferencia uma pergunta de preço de uma pergunta de localização.

As instruções orientam a interpretar a última resposta no pedido completo,
avançar no que ficou em aberto e só corrigir uma afirmação quando houver
evidência contrária para a mesma opção. Ver [operação e diagnóstico](../operations/livia-2a.md#continuidade-de-pedidos-com-vários-serviços)
e [regressões sintéticas](../../tests/test_published_native.py).

O recorte evita carregar o catálogo inteiro ou criar memória paralela.
Pode aumentar o consumo de entrada dentro dos limites vigentes. Sem chamada
extra de IA por turno, alteração de cadastro, mudança de modelo, novo banco
ou expansão de público. O veto numérico permanece limitado, sem certificação
semântica. O recorte pode perder assuntos antigos ou interpretar mal uma
referência ambígua. Em caso de regressão, pausar, reverter apenas o código
desta alteração, conferir saldos, entregas e autorização antes de retomar.
Preservar o banco atual, a publicação e os registros operacionais.

### Verificação e próximo passo

A reprodução local do pedido ao modelo passou de dois fatos principais para
dois principais e cinco complementares. A pergunta anterior continuou visível.
Sem chamada paga ou envio de teste. No Mac passaram 359 testes, com o caso do
decodificador executado no Linux isolado entre os 22 testes de áudio aprovados.
Ruff passou. Backup com restauração isolada conferida. Após a atualização,
publicação 4, 40 itens, personalidade e saldo preservados. Canal restrito ativo,
sonda externa aprovada, sem duplicatas, pendências ou entregas incertas.
AR-02 preservado e AUD-01 aberto.

Falta avaliar a redação produzida em uma nova conversa voluntária após A7.
Conferir a escolha, a continuidade do pedido e a ausência de retratação sem
fundamento. Não reproduzir eventos reais. Após comparar HEAD e origin, rodar

    LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_published_native.py tests/test_conversation_context.py tests/test_pg_gateway.py

## A8 · Journal de 19/12/2026 · Soma de serviços e consulta de horários

Base remota cb7d213f151c3478f3188e46dfbc85aac81b1a79 verificada. Na revisão
de A7 o pedido conjunto permaneceu no contexto e o provedor concluiu a geração.
O validador vetou uma afirmação crítica. O registro antigo não permite saber
qual trecho foi recusado. Duas falhas foram reproduzidas separadamente.
O validador só reconhecia valores literais do cadastro e podia interpretar
uma consulta sobre disponibilidade como confirmação.

Na redação integral do canal restrito, a IA pode usar o total calculado pelo
sistema para itens pedidos juntos. As variantes precisam estar identificadas.
A conta usa valores decimais da publicação ativa e preserva o preço inicial.
Exemplo sintético nos testes de entrega e embalagem. O valor de uma opção
não pode ser usado como o total dos serviços. Se o pedido é de preço e há
cálculo conhecido, um erro monetário detectado permite reconstruir e conferir
o orçamento sem aproveitar o texto recusado. Sem uma segunda chamada paga.
Perguntar pela disponibilidade não concede autorização para confirmar uma vaga.

A trace registra códigos locais de veto e recuperação sem copiar o rascunho.
O procedimento, os limites de combinação e os campos constam no
[guia de operação](../operations/livia-2a.md#orçamento-conjunto-e-agenda).
A associação de serviços e a detecção de afirmações são limitadas. Não
certificam toda a semântica da resposta. A revisão humana permanece para
pedidos explícitos, riscos e confirmações operacionais indevidas.

No Mac, 417 testes passaram. O caso de decodificação foi executado no Linux
isolado entre 22 testes aprovados. A seleção adicional de conversa e orçamento
passou em 131 casos com sobreposição. Ruff passou. Reprodução local do contexto
com propostas sintéticas antes e após instalação, sem inferência paga.
Backup e restauração isolada, canal e sonda externa conferidos. Publicação 5,
40 itens e saldo preservados. Somente o episódio revisado foi encerrado pelo
controle de operador, com conferência de revisão e identidade. Nenhum envio
ou reprocessamento. Canal restrito ativo sem pendências nem envios incertos.

Aguardar nova mensagem voluntária para observar a redação real. Sem ampliar
público, áudio ou poderes de agenda. AUD-01 permanece aberto e AR-02 preservado.
Comparar HEAD com origin e executar na retomada

    .venv/bin/pytest tests/test_native_quote.py tests/test_native_factual_guard.py tests/test_published_native.py
