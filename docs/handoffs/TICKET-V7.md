# Fundação Tribel · V7

Repositório zazacknazzo/rj-studio-ai. Escritor exclusivo deste chat na branch
`codex/tribel-fundacao`, atribuído pelo titular. Não confundir o registro com
um bloqueio entre contas. [Escopo, aceite e limites](../specs/V7.md).
Sem alteração da main, de outras branches ou da instalação ativa.
Base conferida em origin/codex/livia-login-ux e no serviço implantado
`e5a670a9acbeb0fd316431ea3edbb47e87885ab3`. Remoto da nova branch
ausente antes do primeiro envio. Verificar a ponta em cada retomada.

## CP0 · contrato e linha de base

Em cópia isolada sobre a base acima, 9 testes de produto e implantação
passaram em PostgreSQL 17.12 com pgvector 0.8.2. Worker local 37/37.
Verificação de dependências Python passou. Suítes ampliadas em execução.
Uma falha marcada na regressão offline aguarda diagnóstico. Recuperação
externa e monitoramento exigem evidência de campo. Manter fechada a etapa 2.

Próximos comandos em cópia limpa após conferir exclusividade e divergência,
com ambiente de testes descartável e variáveis preparadas conforme
[procedimento](../operations/infra87.md).

```sh
git fetch origin && git status -sb && git rev-parse HEAD '@{u}'
LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_pg_product.py tests/test_agenda_deploy87.py
npm test --prefix infra/waha-authority
```

## CP1 · concorrência e falhas operacionais

Sobre 357772b, teste em banco descartável com dez cadastros disputando uma
vaga. Uma reserva, nove conflitos e uma cliente. Dez repetições e a retomada
depois do reinício recuperaram o mesmo recibo, com uma alteração no histórico.
Sessão antiga recusada. Mesma chave com outros dados recusada.

A sonda de partida rejeitava o contexto atual com Google. Agora exige a
correspondência exata com o arquivo instalado. O monitor integrado nunca
solicita reinício e continua verificando os demais sinais se faltar a cópia.
O recibo do Restic deixa de ser escrito na árvore capturada e passa a exigir
correspondência da identificação e da etiqueta. A idade só é atualizada ao
fim. O teste de restauração Linux agora inclui a opção Google. Nada instalado.

- Ensaios de contrato, implantação e simulação offline 17/17. Ruff passou
  incluindo o ajuste de formatação no ensaio de sequência.
- Na cópia inicial sem histórico, 6189 passaram e 560 foram pulados.
  As duas falhas eram a revisão ausente para simulação e a falta de
  `prlimit` Linux para áudio. A primeira passou em checkout. A segunda
  permanece para o ambiente Linux, sem relaxar o limite de recursos.
- Navegadores e memória com modelo local 54 passaram. Os cinco testes
  pulados pelo seletor do navegador foram repetidos com ele ativo, 5/5.
  Em andamento as demais regressões e a prova do cofre em quarentena.

Próximos comandos após comparar HEAD com a ponta remota.

```sh
gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao
LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_agenda_stability_v7.py tests/test_agenda_monitor_v7.py
```

## CP2 · recuperação física e regressões ampliadas

Pacote 2873f9e [aprovado no ensaio Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53075520999).
Em máquinas descartáveis, o modo manual retomou a saúde em 16 s após
restaurar. O modo integrado recuperou os três bancos e o diário em quarentena.
O cofre S3 era local. O script novo complementa esse ensaio com o fluxo
assinado do Worker e dados variados dos três bancos. Inicia um cluster
exclusivo por socket, copia enquanto atende, recusa senha de cofre errada,
verifica os dados com Restic e o manifesto com PostgreSQL. Compara conteúdo
e esquema nas duas pontas e mantém a reserva mais nova só na origem.
O primeiro teste procurou a grade no perfil. Corrigido o teste para o banco do
canal, escritor único da instalação integrada. Ensaio local de 69.393.578
bytes, 7,03 s de cópia, 2,52 s de restauração e conferência, idade ao fim de
11,78 s. Nenhum envio. Uma amostra sintética não comprova o tempo do serviço
externo, a retomada do atendimento ou a existência de cópia em produção.

Em 17 casos adicionais de navegador, 15 passaram e dois esperavam que
uma busca sem filtro escolhesse a primeira coluna. A grade atual começa
com a equipe. Ajustado o teste para exigir a única profissional habilitada,
a recusa da incompatível quando selecionada e a busca ampliada. Chrome e
WebKit 2/2 em nova execução. Nenhuma alteração na interface.

A [auditoria de dependências](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53075508844)
reprovou a ferramenta local do Worker. Atualizado só o pin transitivo de
`ws` para 8.23.4. Nova auditoria local sem alertas, Worker 37/37 e protocolo
20/20. Repetir a CI completa. Ainda sem aprovação para migrar a instalação.

Após comparar o remoto, com PostgreSQL 17, pgvector, Restic, Node e as
dependências do projeto instaladas, em diretório privado de testes, executar

```sh
LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_RESTORE_TEST=1 LIVIA_COMPOSE=0 PYTHONPATH=src:tests python -m pytest -q -s checks/livia/restore_v7.py
npm audit --prefix infra/waha-authority --audit-level=low
gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao
```

## CP3 · medição e transporte

Sobre 59d9871. Na instalação PG a conexão de execução com a autoridade
agora pode ser reutilizada por até 30 segundos de inatividade. A cada
comando continua sendo criada e assinada uma requisição nova. Sem repetição
automática, sem cookies de autorização, com outro cliente para a operação
administrativa. Limpeza também em falha de conciliação na partida. A economia
em tempo de rede depende do destino. Não alteramos regras de reserva, modelo,
quantidade de avaliações ou redação.

O diagnóstico por instalação agrega no PostgreSQL uma janela de até 31 dias.
Distingue entradas agrupadas e últimas suprimidas, pendências, retomadas,
aceite do provedor, tempo para a fila e depois dela, tentativas com custo
incerto e reservas atuais por origem. A entrada define o período da resposta,
o primeiro evento o da reserva. Edição posterior pode mudar a situação.
Custo estimado pelos traços não é fatura nem substitui a reserva oficial.
A duração externa das próximas etapas fica separada da duração completa.
Sem exportar conteúdo ou dados de acesso.

- Transporte, agrupamento de cinco fragmentos com mudança de intenção,
  medição e regressões offline 103/103. Assinatura, aprovação, interrupções,
  duas operações paralelas, retomada e liquidação 21/21 em PG e Worker local.
- Cenário de métricas 1/1 em PG. A primeira tentativa de simular uma pausa
  sobre uma entrada já respondida foi recusada pelo banco. Ajustado o ensaio
  para receber uma nova entrada durante a pausa, conservando as restrições.
- Agenda manual com 1.001 visitas, três perfis simultâneos, P95 em 24 leituras
  107 ms, 24 sondas condicionais 116 ms, uma escrita 76 ms. Medida local com
  outras suítes em execução. Não inclui canal conectado ou internet.
- A primeira execução de Linux validou o áudio e 4.937 testes offline
  (159 pulos). Permanecem em validação a execução conjunta e o perfil de
  carga. Não aferimos as metas em produção. O cofre externo foi adiado.

Após comparar HEAD com origin, repetir em ambiente descartável

```sh
gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao
LIVIA_WORKER_TEST=1 LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_luna87_metrics.py tests/test_luna87_channel.py
```

## CP4 · parecer de engenharia para o desenvolvimento da V7

Base c9547b3. **Aprovada a implementação isolada da etapa 2. Implantação
e migração não aprovadas.** Critérios e evidências na
[matriz de validação](../operations/fundacao-v7.md). O fluxo crítico revisado
incluiu identidade, falha de modelo, dois canais com participante coincidente,
permissões, histórico, memória, disputa por vaga e reinício. A primeira
execução local de importação recusou a porta aleatória da bancada. Novo
cluster descartável numa porta de laboratório permitida, sem afrouxar o
teste. As 22 provas focadas passaram juntas. Ensaio com importação repetida,
divergência rejeitada e retorno de cópia individual. Worker corrigido também
passou na [nova execução Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53076954704).

A revisão não encontrou falha crítica sem tratamento no conjunto acima.
Continuam as regressões ampliadas sobre a versão de referência e a nova CI.
Reabrir o parecer se surgir falha crítica. As metas de qualidade real,
resposta e disponibilidade não estão comprovadas. As latências de campo
exigem nova validação. Não contratar serviços nem usar dados de campo em
ensaios. A decisão de adiar a cópia externa permanece válida.

Medição isolada da base conectada em 100 requisições, oito simultâneas,
P95 111 ms, dois gravadores permanentes por empresa. A
[ADR 0059](../decisions/0059-fundacao-v7.md) define o acesso por operação,
o limite compartilhado e o caminho de saída, preservando os bancos atuais.

Próxima fatia após verificar o remoto, identidade, criação e segregação
de empresas. Conferir também as execuções abertas

```sh
gh run view 53076954704
PYTHONPATH=src:tests LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 python -m pytest -q -s checks/livia/footprint_v7.py
```

### CP4b · parecer independente sobre o núcleo

O revisor leu as mudanças e os testes sintéticos sem executar ações no RJ.
Corrigidos o denominador de mensagens em lote atendidas pela mensagem líder,
inclusive entre períodos, a contagem de visitas vigentes e o estado de
prontidão com teto esgotado ou entrega incerta. A observação distingue uma
reserva em andamento de uma nova autorização para gastar. Delimitada a
cobertura de custos. A recuperação desafia agora a prova de canal da
instalação anterior e não recebe autorização por ter restaurado os arquivos.

- 24 testes com PostgreSQL descartável em `test_luna87_metrics`,
  `test_luna87_budget`, `test_luna87_online`, `test_ycloud_operational_states` e
  `test_ycloud_commercial`. Repetição de `checks/livia/restore_v7.py` passou.
- Linux offline e Worker passaram em
  [53076954704](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53076954704).
  PostgreSQL amplo continua em acompanhamento. A execução local longa da base
  antiga tem falhas a separar por ambiente antes do fechamento.
- Próximo passo em laboratório, criar bancos e autenticar sessões com novos
  testes `python -m pytest -q tests/test_tribel_*.py`. A revisão final da
  plataforma continua obrigatória. Nenhuma alteração de produção.

### CP5 · isolamento e provisionamento

Implementado o banco de controle e um banco PostgreSQL por empresa.
O provisionador exclusivo usa o administrador do cluster. Os papéis de execução
não podem criar tabelas nem editar a identidade da base. A instalação tem chave
própria e só aceita a sequência de migrações conferida por digest,
papel e vínculo esperados. Uma trava por banco protege a escrita da Agenda.
Congelamento local impede novas conexões de aplicação.

Em PostgreSQL descartável, quatro testes passaram. Incluem duas empresas com o
mesmo ID interno de evento, arquivo de conexão trocado, acesso cruzado negado
pelo banco, repetição após falha, chave perdida, adulteração de trilha e nove
gravadores disputando três vagas. A capacidade é por processo. Nenhum teste
autoriza usar uma única credencial compartilhada na implantação.

A suíte PostgreSQL da base Linux em 53075508844 passou em 3.306 testes, sem
pulos. As seis falhas em
cenários de navegador da base local antiga reproduziram ausência do pacote
Node Playwright. Repetição com o pacote em pasta de ensaio passou nos seis
cenários e nos quatro testes de isolamento. Os quatro passaram novamente
após normalizar o final dos arquivos SQL.

Próximo passo, vincular identidade verificada a uma única empresa por sessão.
Repetir no laboratório com `LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q
tests/test_tribel_*.py`. A suíte também entra no fluxo Linux descartável.

### CP6 · entrada, empresa e concessões

Uma identidade por e-mail comprovado. Código aleatório de oito dígitos atado
à solicitação, dez minutos, cinco tentativas e limites por origem, endereço
e serviço. Google valida assinatura, emissor, público, nonce de uso único,
verificação e identificador estável. Na V7 também aceita Workspace quando o
domínio declarado e o e-mail concordam. O piloto preserva o padrão Gmail.
Sessão de até 12 h. A troca de empresa substitui o token sem estender o prazo.
A sessão Tribel exige também uma chave do operador, expira em até 30 min e
não abre a operação privada. Não há convite automático ou disparo de teste.

O cadastro nasce pendente, com limite de vagas no servidor, repetição por
chave e demonstração sem saldo de IA. Concessões são validadas sob bloqueio
até o fim de cada operação e conferidas sempre pela versão do vínculo.
Recepção só entra quando Agenda está disponível. Cadastro público desativado
por padrão. 13 testes com banco descartável passaram, incluindo o teste do
login Google do piloto. Nenhum segredo ou mensagem real utilizado.

A execução ampla local antiga também coincidiu com cinco minutos antes da
virada de competência. A janela fictícia foi recusada corretamente na criação
pelo orçamento. Repetir dentro de um único mês com `python -m pytest -q
tests/test_luna_booking54.py -k test_return_answers_without_reusing`.
Em seguida validar `tests/test_tribel_*.py` com Agenda e CRM reais do núcleo,
em dados sintéticos.

### CP7 · operação autorizada de quatro segmentos

A mesma Agenda transacional atende a empresa e a recepção. O perfil de Agenda
recebe permissões de marcação calculadas no servidor e ignora concessões antigas.
Sem ficha, histórico, valor privado da observação, canal, encaixe ou bloqueio.
O CRM, as oportunidades e as Pendências reutilizam o núcleo. O editor controla
dados da empresa, autonomia, personalidade, fatos e publicação. Mudanças de
contexto invalidam a simulação. Sem conexão ou autorização de WhatsApp nesta
fatia.

Solicitações preservam proposta, origem, alterações, revisão anterior e decisão
humana. Em agência, contato e projeto são coisas diferentes. Duas campanhas do
mesmo contato permanecem distintas. Um novo relato gera uma só pendência e
não altera o escopo aceito. Havendo divergência é necessário conciliar. A
exportação CSV é explícita pelo titular e exclui propostas ainda não aprovadas.
Nos segmentos regulados, triagem geral e contato. Nenhuma decisão especializada.

Na primeira prova de três segmentos a criação de tarefa retornava o contador
anterior à inclusão. Corrigida a leitura após gravar, na mesma transação.
Passaram 34 testes de Agenda, tarefas, concessões e plataforma no ponto da
correção. Em seguida passaram os 21 testes V7 incluindo projetos. Os grupos
se sobrepõem. A retomada do piloto que coincidiu com o fechamento do mês
também passou ao ser repetida na nova competência, sem relaxar o orçamento.

Próximo passo, validar administração comercial e limites por empresa com
`python -m pytest -q tests/test_tribel_*.py`. Acompanhar também
`gh run view 53076954704`. Nenhum segmento foi homologado por cliente.

### CP7b · retomada fechada e controle comercial

Achado independente em 4144e27. Reabrir o diretório antigo sem o arquivo de
controle ou sem a base poderia criar um banco vazio. A criação de uma base
passa a ser exclusiva da primeira inicialização ou de um cadastro pendente.
Retomada exige vínculo local autenticado, papel, banco, identidade e revisão.
A ausência do vínculo em um laboratório V7 anterior exige conciliação
explícita. Não reconstruir automaticamente a partir de um diretório incompleto.

Passaram os seis testes de `tests/test_tribel_storage.py`, incluindo perda
do vínculo e das credenciais, remoção da base descartável e substituição por
banco vazio do mesmo nome, tanto no controle quanto em uma empresa. A migração
de controle acrescenta as tabelas de comprovantes, histórico comercial,
faturas e saúde. Não há operação financeira ou troca de ambiente nesta etapa.
Próximo comando no laboratório, `python -m pytest -q tests/test_tribel_*.py`.

### CP8 · administração comercial, proteções e fechamento da base original

[ADR 0060](../decisions/0060-assinaturas-e-acessos.md). A sessão Tribel
configura planos e segmentos, ativa, suspende, retoma, muda a próxima
mensalidade, confere e reabre faturas, sem ler fichas. A entrega desta
fatia é API. Não há cobrança externa.

- Corrigidos após revisão estática de CP7 o transporte indevido de histórico
  ao remarcar, o acesso indireto a módulos, a perda de tarefas quando a fonte
  de conversas está indisponível e a repetição de auditoria de tarefas.
  A aprovação exige conferir a ficha de novo e a exportação só considera
  versões aprovadas. O cadastro exige uma janela semanal que caiba no turno.
- Abertura revalida congelamento depois da espera, revisão legada e gatilhos.
  A sonda deixa livre o bloqueio de manutenção antes de esperar a chamada
  paga e o proxy. A publicação do resultado volta a conferir o contêiner.
- 32 testes V7 passaram. Os quatro testes da sonda usam um segundo processo
  que precisa conseguir o bloqueio durante a leitura.
- Execução longa da base antiga local em cluster descartável, 3.394 passaram,
  9 falharam e 2 não rodaram. Os onze passaram juntos em repetição com porta
  permitida, Playwright JS disponível, MiniLM e janela dentro de uma competência.
  A execução Linux 53076954704 de c9547b3 passou no Worker e offline.
  No grupo PostgreSQL 3.305 passaram e dois cenários de escolha coincidiram
  com a mesma restrição de horário. A fixture agora adia só o início do ensaio
  do titular nos últimos seis minutos do mês em São Paulo, antes de abrir o
  Worker. Nenhum desvio do relógio ou da autorização real. Os cenários passaram
  na repetição local de 24 testes de escolha, sonda e orçamento.

Próximos passos, repetir Linux e pacote, incluir contabilidade por empresa,
incidentes e limpeza periódica das sessões expiradas no operador V7.

```sh
gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao
gh workflow run agenda-release.yml --ref codex/tribel-fundacao
python -m pytest -q tests/test_tribel_*.py
```

### CP9 · custo por operação e sinais de saúde

O saldo mensal de cada empresa e o teto global da plataforma são reservados
atomicamente antes da chamada. O registro persiste após interrupção. A
estimativa usa o perfil de cálculo do núcleo e uso confirmado pelo provedor.
Valor desconhecido mantém a reserva e exige conciliação. A validação
independente de tarifa e de consumo fora da instalação é outra condição
para liberar uma chamada. Nenhum gasto nessa execução.

O observador expira sessões e desafios, reconcilia vencimentos e lê apenas
contagens por empresa. A contagem de conversões representa oportunidades
associadas a visitas válidas com data no mês local. Não é uma taxa de
aquisição. Um incidente pode ser reconhecido sem desaparecer. A ausência de
evidência de cópia ou de processo ativo produz alerta, inclusive quando a
última leitura é antiga. Falta conectar ao processo e testar o aviso externo.

Na primeira execução a liquidação tentou bloquear para edição uma reserva
imutável. Corrigido por trava da operação sem ampliar a permissão. 36 testes
V7 passaram, incluindo dez solicitações simultâneas para duas reservas,
consumo desconhecido e concorrência entre empresas. O [pacote do piloto em
79a9a2a](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53081021628)
passou em Linux com restauração isolada. Acompanhar
`gh run view 53081016679`. Próximo passo, autoridade de saída, canal e
simulação. Rodar `python -m pytest -q tests/test_tribel_*.py` no laboratório.

### CP10 · autorização externa de uma única operação

[ADR 0061](../decisions/0061-autoridade-v7.md). Objeto separado para a V7.
A autorização de operador não fica na VPS. A execução reserva antes do efeito
e concilia por comprovante, com teto por instalação e por empresa. Uma saída
incerta, uma recusa de contato ou uma referência repetida não podem ser
desfeitas por outra autorização.

Passaram os 40 testes do Worker em workerd local, inclusive concorrência,
rotação, retenção após interrupção e tetos. Passou também a comunicação do
Python com o Worker local usando chaves novas e perda de resposta injetada.
Nenhuma publicação, configuração de conta ou chamada externa.

Próximo passo, conectar o roteamento e a preparação de canal com
`python -m pytest -q tests/test_tribel_*.py` e
`npm test --prefix infra/waha-authority` no laboratório.

### CP11 · recebimento isolado e virada do mês

A nova entrada assinada exige número com coexistência, WABA e desafio pelo
verificador indicado, sem autorização de envio implícita. Não há seleção de
empresa pelo corpo do evento. Conteúdo e recebimentos ficam no banco da empresa.
O operador pode assumir a conversa e liberar apenas as próximas mensagens.
Interrupção prevalece sobre retomada. Na suspensão recebem-se só interrupções
e comprovantes. Imagem e áudio entram para revisão no aplicativo da empresa,
sem trazer anexos. O protocolo antigo mantém os padrões anteriores.

43 testes da plataforma passaram. Três provas iniciais encontraram gravação
dupla da identidade por conta do gatilho da Agenda. Corrigida e coberta também
a divergência de identificadores, além das entregas simultâneas entre empresas.
No Linux [53081016679](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53081016679)
o Worker passou, a bateria offline marcou 4.937 aprovações, 165 pulos e três
falhas. A preparação dos exemplos de virada dezembro/janeiro usava o mês
real, agora janeiro. O ensaio local reproduziu o problema. Quatro cenários
passaram a iniciar o relógio de orçamento em dezembro fixo, sem alterar a
data da revisão de preços. As 36 provas de uso e operação contínua passaram.
A decodificação exige prlimit e ffmpeg no Linux, indisponíveis juntos no Mac.
Nova execução Linux necessária. Nenhum envio ou instalação.

Próxima prova, exercitar os comandos de simulação com as quatro verticais em
`python -m pytest -q tests/test_tribel_*.py` com PostgreSQL descartável.

### CP11b · revisão independente do recebimento e autorização

Revisão estática de 4144e27 a 98ed3ee. Corrigidos os doze grupos apontados.
A programação de plano não muda a autorização vigente. A virada comercial
efetiva pausa a linha. Suspensão concilia ciclos vencidos mesmo sem o monitor.
Retirada de módulo não impede desconexão nem cria outra ficha na promoção
de um contato. Há uma única demonstração inclusive durante suspensão, histórico
de próxima oferta e conciliação paginada. As reservas de IA exigem linha ativa
da empresa e revisão de tarifa vigente, com conferência na liquidação.

A autoridade separada consome desafios inclusive quando nega o pedido.
Interrupções prevalecem em eventos antigos ou conflitantes e alcançam o CRM e
a fila. Evidências de leitura e falha simultâneas são preservadas e exigem
conciliação. Um eco de outro participante não fecha a entrega. As permissões
sobre projetos também valem nas tarefas e nos totais acessíveis à empresa.

41 provas locais no Worker e 53 no conjunto da V7 passaram. A primeira prova
da unicidade de demonstração esbarrou no limite legítimo de novos códigos.
Ela agora usa a sessão já verificada. Regressão do piloto ainda em execução.
Próxima prova, `python -m pytest -q tests/test_tribel_simulation.py` em
PostgreSQL descartável após integrar o ensaio e os comandos da assistente.
Aguardam-se ainda as validações da saída e das condições comerciais.

### CP12 · ensaio operacional por segmento

[ADR 0062](../decisions/0062-ensaio-e-confirmacao.md). Ensaio pelo titular
com comandos do produto e reversão obrigatória. Conferência do fluxo
principal, contexto de empresa, verificação adicional de exceção e revisão
expirável. Reserva de múltiplos serviços, remarcação, cancelamento integral
e pedido de briefing verificados em PostgreSQL real descartável. Um aceite
ambíguo, cadastro alheio, mudança de preço ou conflito de horário impede
a gravação da operação. Um teste previa transferência em vez de rascunho no
modo de redação assistida. A expectativa passou a verificar a rota correta.

67 provas V7 e 104 de regressão do CRM, tarefas e canal passaram localmente.
Na [repetição Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53082990022)
do CP11 passaram Worker e offline com 4.940 provas e 168 pulos offline.
A bateria PostgreSQL separada continua. Não há autorização ou custo novo.

Próxima prova, ligar o ciclo de autorização de uma instalação de exemplo,
`python -m pytest -q tests/test_tribel_activation.py` com workerd e banco
descartáveis. A redação e auditoria não fizeram inferência real.

### CP13 · autorização da linha e recuperação sem repetição

A aprovação do titular, a verificação da conta, o ciclo do processo e a
concessão da autoridade independente têm que coincidir. Reiniciar rotaciona
o ciclo e retém a fila antiga. Uma revogação local durável também invalida
aprovação remota tardia. O processo de execução nunca recebe a chave de
aprovação. A autorização é limitada pela validade da revisão de custo.

Cinco provas de ativação em PostgreSQL e workerd locais passaram após corrigir
a importação da fixture. Passaram as 42 provas do Worker, inclusive rotação
e bloqueio de autorização atrasada. O teste de pausa exercita perda de resposta
da autoridade antes da nova sincronização. Sem canal real.

Na trilha PostgreSQL Linux de 53081016679 houve 27 falhas e 3.315 aprovações.
A verificação de agenda exclusiva da recepção foi acessada em livros sintéticos
de IA construídos sem a permissão humana. Tornado explícito o ramo exclusivo
da equipe. As cinco suítes de cancelamento e a de autorização de Agenda
passaram localmente em 163 casos. A execução Linux do CP11, iniciada antes
dessa correção, ainda poderá reproduzir as falhas.

Próximo passo, provar o turno completo, corridas e reconciliação em
`python -m pytest -q tests/test_tribel_*.py` com autoridade local e API
simulada. Repetir CI Linux após integrar.

### CP14 · linguagem e prova de operação

Separados autoria, ferramentas de operação e avaliação independente da fala.
Somente a cena da empresa e da pessoa corrente é preparada para o modelo.
O ensaio local e o adaptador HTTP fictício não usam credenciais reais.
O programa não deve enviar o resumo técnico como mensagem escrita pela Lívia.
Retirada parcial exige voto específico da pessoa e preserva o restante da visita.
A [matriz de linguagem](../evals/V7/README.md) distingue a conferência funcional
da homologação real de linguagem, que continua pendente.

17 testes de simulação e linguagem e 36 testes de regressão do adaptador passaram.
A leitora fictícia vetou preço incorreto. A prova valida a retenção, sem
conclusão sobre a percepção de um modelo real.

Próxima prova, integrar fila e comprovantes com o adaptador de laboratório
em `python -m pytest -q tests/test_tribel_dispatch.py` com PostgreSQL e workerd.

### CP15 · do evento assinado à resposta com conferência

O processo reúne mensagens por pessoa, sela revisões, aplica limites locais e
independentes por chamada e solta as conexões antes da inferência. A redação
aprovada é encaminhada inteira. Um evento mais recente pode substituir um
trabalho sem efeito já confirmado. Quando há escrita, visita ou pedido, evidência
e saída são gravados na mesma transação. A transmissão tem nova verificação
de titularidade, evidências e consumo. Cada resposta de equipe também depende
de permissão ativa. A aceitação pelo provedor não prova entrega ou leitura.

17 casos de fila e 4 de intervenção/equipe passaram em PostgreSQL, autoridade
local e dois transportes HTTP simulados. Corrigidas colisão de nome na instalação
da rota e referência circular na gravação de resposta manual. Há provas de
interrupção no último instante, corrida de reserva durante a revisão,
consumo sem repetição, respostas incompletas, queda de rede e limite recusado.
Passaram também 86 regressões do canal original. Sem mensagem ou inferência real.

Próxima prova, recuperação das tentativas incertas e distribuição entre
empresas em `python -m pytest -q tests/test_tribel_dispatch.py
tests/test_tribel_recovery.py` com as mesmas restrições. Falta revisar o
conjunto de forma independente antes de integração comercial.

## CP16 · perda de confirmação, retomada e conciliação

Na revisão independente de 98ed3ee a 4aa0f01 surgiram cinco achados
prioritários e cinco complementares. Cobertos os caminhos relatados.
A primeira prova local de entrega precisa preceder o aceite na origem e na
entrada. Pausa retém o trabalho não submetido. Um envio em curso conserva
o resultado. A retomada aguarda o desfecho de resposta humana e separa o
histórico. A promoção preserva preferências sem revelá-las à IA. Propostas
multiatributo agora seguem a ordem do catálogo, inclusive após JSONB.

A autorização é reconferida antes da ativação. A integração de laboratório
aceita exclusivamente transportes em memória. Uma tentativa cuja resposta da
autoridade se perdeu fica visível, mesmo sem inferência. Separar reservas,
inícios, recusas, valores pendentes e comprovados. Só o operador independente
pode assinar uma resolução. A confirmação de aceitação incerta precisa dos
dados correspondentes na consulta do provedor. A aplicação é repetível,
auditada e incapaz de reativar ou reenviar.

Resultados locais em infraestrutura isolada. Worker 43/43, 33 integrações
iniciais, 10 novos casos específicos da revisão, 8 provas de interrupção
após o ajuste final, incluindo uma pausa entre envio aceito e gravação.
Ver [procedimento](../operations/fundacao-v7.md). Sem gastos ou tráfego real.
Antes deste último ajuste passaram os 108 testes da plataforma na mesma
configuração. Ainda estão pendentes distribuição da fila, cliente instalável,
migração, dimensionamento e parecer de integração. Próxima execução local
com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q
tests/test_tribel_*.py` em ambiente descartável.

## CP17 · atendimento entre empresas e supervisão

Em PostgreSQL e Worker descartáveis passaram 112 testes da plataforma e 25
casos focados após expor a situação agregada da linha no painel. A primeira
coleta não encontrou a fixture de linha após limpeza automática de importações.
Corrigido o registro e repetidas as provas. Em uma delas um modelo fictício
bloqueado não impediu dois atendimentos de outra empresa no mesmo processo.
Coincidência de referências de evento, remetente e mensagem não misturou
contextos. Conferidos recuperação de aviso perdido, revogação externa sem
mensagens novas, sinal de vida, atraso e entrega. A agenda de varreduras,
o denominador das métricas e os limites estão na [decisão 0063](../decisions/0063-distribuicao-e-medicao.md).

Não extrapolar para 100 operações simultâneas nem para latência de rede.
A interface instalável começou separadamente em preview/tribel e não integra
este checkpoint. Próximo passo em laboratório com PostgreSQL descartável e
navegadores, `LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 LIVIA_COMPOSE=0 python -m
pytest -q tests/test_tribel_surface.py` depois de integrar os arquivos
públicos e autenticação.

## CP17b · correção da revisão de recuperação sobre 289779d

Conferidos os cenários complementares do parecer estático. Antes de resolver,
o servidor ensaia a decisão nos dois bancos sob exclusão da empresa e exige
a pausa do canal. O operador assina a mesma referência no Worker. Uma mudança
prévia à aplicação invalida a aprovação e preserva o histórico. Não existe mais
a baixa direta do operador em canal ativo. Uma queda entre bancos conserva a
pendência até o fim da aplicação repetível. A consulta diferencia aceitação,
falha e leitura e não usa a hora da conciliação como latência normal.

A época acompanha a varredura mesmo sem tarefa adquirida. O pulso pode atualizar
a hora sem mudar a chave bloqueada pelo envio. O espelhamento da revogação
também exige a retenção local, inclusive após perda temporária de acesso ao banco.
Uma nova aceitação válida encerra os alertas correspondentes sem apagar histórico.
No laboratório, 43 testes do Worker passaram. A primeira prova de transporte
lento usava o método de leitura em vez do envio protegido. Corrigido o ponto
da simulação, passaram os 23 testes focados de autoridade, retomada e distribuição.
A suíte completa na cópia anterior à correção da simulação passou em 120
casos e falhou apenas nesse teste. Repetição integral iniciada. Após o envio,
conferir `git status -sb && git rev-parse HEAD '@{u}'` e prosseguir com o
cliente instalável ainda separado, incluindo o arquivo surface.py. Operação
real e migração do piloto continuam fora desta liberação.

## CP18 · instalação, acesso e preparação da empresa

O [fluxo anterior no Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53085672651)
passou em todos os trabalhos, incluindo 3.406 testes de banco sem pulos.
Na repetição integral do CP17b em cluster local passaram os 121 testes V7.
Em seguida passaram 133 testes V7 com o primeiro cliente instalável.
A prova de cadastro do profissional havia parado ao procurar o texto de uma
opção invisível, depois de salvar. A conferência pelo controle correto passou.

Implementados o pacote público limitado e versionado, página offline neutra,
Google em quadro próprio, código por e-mail, troca de empresa, Agenda
compartilhada, apresentação, catálogo, regras, equipe, conhecimento,
simulação transacional, confirmação da linha e leitura da assinatura.
[Decisão 0064](../decisions/0064-aplicativo-instalavel.md). O controle da
linha usa apenas provedor em memória no laboratório. A criação inicial
de empresa não autoriza atendimento ou cobrança. O CI de Agenda passou
a instalar os navegadores para não pular as novas provas.

Orientação do titular entre as rodadas: demais ramos são exemplos, sem
desenvolvimento de suas versões. Uma instalação nova habilita só beleza.
Amostras adicionais ficam ativas apenas em bases descartáveis de teste.
Após essa separação passaram 35 testes de interface, login, diretório,
armazenamento e administração. Mais uma prova WebKit passou com o único
ramo já selecionado. Usar `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_BROWSER54=1
LIVIA_COMPOSE=0 python -m pytest -q tests/test_tribel_surface.py
tests/test_tribel_setup_ui.py` em cluster descartável.

A navegação restante é trabalho em andamento. Próximo passo nas telas
comuns de clientes, funil, pendências e caixa de entrada, usando os contratos
de `python -m pytest -q tests/test_tribel_workspace.py tests/test_tribel_channels.py`
no mesmo ambiente. Administração, capacidade e recuperação por empresa ainda
exigem integração. Sem envio externo, R2, migração ou mudança do piloto.

## CP18b — evidência estável, retomada e sessão no navegador

Revisão estática sobre e2c831f. A revogação reconsulta o estado depois de interrupções, a ativação espera o anúncio de início, a supervisão repara resultados incertos mesmo depois do último fechamento e impede incidentes duplicados por geração antiga. O histórico de entrega corrige a mesma evidência, preserva todas as consultas e trava retrocessos de aceitação ou troca de recibo. Migração company-010 guarda a chave de verificação por entrega. As linhas antigas precisam da evidência original. No navegador, invalidar também a montagem da sessão, verificações e navegação ao sair. Cadastro respeita a elegibilidade, limite zero fecha a ativação e o ensaio distingue resposta, rascunho e encaminhamento.

Reprodução local com dados inventados. Falharam cinco casos iniciais de seis, mais três de três sobre recibo e pausa, e quatro de cinco sobre supervisão. Após as correções passaram os recortes de 57, 9, 5 e 96. No navegador passaram 31 e quatro precisaram de ajustes no próprio teste de CSP e importação. Os quatro passaram na repetição. Suíte V7 deste recorte com PostgreSQL 17, Worker local e navegadores passou 153/153 em 186 s. Sem operação externa ou mudança no RJ. Continuar as telas comuns com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_BROWSER54=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_tribel_care_ui.py tests/test_tribel_workspace.py` em cluster descartável. Revisão independente final, distribuição, carga integrada e recuperação individual ainda pendentes.

## CP19 — atendimento e relacionamento no aplicativo

Telas de clientes, campos internos, funil, Pendências, conversas e relatórios na empresa selecionada. O cadastro manual mostra a próxima visita mesmo sem vínculo de WhatsApp na V7. Reuso dos formulários do piloto com caminho original como padrão. A caixa usa paginação por chave com desempate, filtros no servidor e histórico privado auditado em blocos. Migração company-011 para os índices. O sinal de mudança não transporta a transcrição. Conferir antes de enviar, revalidar a versão na fila, separar rascunho de mensagem enviada e recusar retomada após interrupção solicitada.

Reproduzida a ausência da visita manual. Corrigida também a expectativa de lista no teste da fila. Passaram 44 casos de CRM e tarefas. A busca ausente retornava 405 antes da implementação. Passaram 21 testes de canal e ativação, incluindo paginação, empate e leitura cruzada recusada. Quatro jornadas em Chromium e WebKit cobriram conflito durante digitação, entrega simulada, conferência, retomada e interrupção. Suíte V7 em PostgreSQL 17 com Worker local e navegadores passou 161/161 em 205 s. Nenhuma mensagem externa. A seguir, testar o painel com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_BROWSER54=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_tribel_admin_ui.py tests/test_tribel_commercial.py tests/test_tribel_costs.py` em banco descartável. Distribuição e recuperação individual ainda pendentes.

## CP20 — administração operacional e comercial

O painel independente tem visão de empresas e referências, receita recorrente, valores em aberto, acerto de faturas com conferência integral, troca agendada, suspensão, incidentes e reconhecimento, consumo e indicadores agregados. Editores de planos e orientação comum. Preserva assinaturas existentes. Mostra ausência de leitura, horário de coleta, reservas incertas e responsabilidade pela conferência. Só o segmento de salão fica disponível por padrão. A conta administrativa não abre o conteúdo das empresas.

Reprodução com 312 incidentes abertos mostrou corte indevido em 200. Corrigido para limitar só os encerrados. Primeira rodada teve 13 êxitos e duas falhas porque o laboratório ativava quatro exemplos. O ensaio de instalação padrão usa a configuração inicial, sem essa alteração. Nova passagem integrada de 28/28 em PostgreSQL, Chromium e WebKit incluindo uso pendente, valor errado, acesso negado após retomada, alerta e duas empresas de mesmo nome. Nenhum custo ou alteração real. Prosseguir com revisão independente, custódia por empresa, migração, operação sob carga e empacotamento. Reexecutar `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_BROWSER54=1 LIVIA_COMPOSE=0 python -m pytest -q tests/test_tribel_*.py` em instalação descartável.

## CP20b — condições confirmadas, identidade e recibos

Sétima revisão independente sobre bb21f3f. A contratação agora confere a versão do plano sob bloqueio e a paginação respeita os botões já presentes. A atualização de nome, classificação ou vínculo da ficha invalida o atendimento pendente e o envio preparado. Migração company-012, conferência de gatilhos em cada abertura, exceção apenas para promoção no próprio turno confirmado. A consulta da conversa e a fila conferem a elegibilidade no canal. O pedido de interrupção fecha a revisão sem retomar e preserva o bloqueio. Uma entrega divergente traz o envio exato mesmo fora das últimas cem mensagens. O titular confere a referência do provedor. Tarefas canceladas ficam separadas das resolvidas.

A suíte do CP20 passou 166/166 em 233 s. Antes destas correções reproduzidas quatro falhas de paginação e preço e seis de identidade, elegibilidade e interrupção. Recortes após correção passaram 4/4 e 6/6. Nova suíte em duas execuções complementares, 169 testes gerais e 9 de atendimento com navegador, nenhum erro. A validação Linux 53090024183 de e2c831f terminou verde com 3445 PostgreSQL sem pulos e 4940 offline com 176 pulos. Continuar com custódia por empresa sem acesso ao RJ. Com PostgreSQL 17 descartável, pgvector, utilitários do próprio servidor e Restic locais, ensaiar `LIVIA_PG_TEST=1 LIVIA_RESTORE_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q checks/livia/restore_company_v7.py`. Não ativar a cópia externa de campo.

## CP21 — recuperação integral ou de uma empresa, sempre em quarentena

ADR 0065. Coleta lógica por base no PostgreSQL 17, hashes de conteúdo e índices autenticados, custódia separada e Restic. Restauração a partir da revisão instalada em outro cluster vazio sem TCP. Compara catálogo, sequências, chaves, quantidade e conteúdo antes de conter o tráfego. Remove sessões, cancela pendências de envio preservando incertezas e nega login aos papéis comuns. Bloqueios adicionais em disco. O painel distingue a cópia externa da prova integral ainda válida. A prova local não habilita operação externa.

A primeira extração detectou coluna de busca calculada. O destino passa a recalculá-la. A primeira checagem de destino ocupado falhou porque uma linha retornada sem colunas tinha valor lógico falso. Corrigido também no provisionamento e ao rejeitar o segundo envio preparado. Quatro regressões passaram. Laboratório novo com Restic 0.20 e dois clusters PostgreSQL sem TCP passou 4/4. Extração individual de 42 registros em 2,104 s, completa de 118 em 2,879 s. Tempo só da recuperação em bases pequenas. Provados recusa de destino ocupado, chave de custódia alheia, alteração de conteúdo, pasta ausente, ausência de reenvio e preservação de escritas posteriores. Outros 21 testes de uso, saúde, armazenamento e painel passaram. Sem R2 real, alteração de infraestrutura ou envio externo. Próximo passo, capacidade integrada com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 LIVIA_CAPACITY_TEST=1 python -m pytest -q -s checks/livia/capacity_v7.py` em cluster efêmero. A seguir migração da base ligada, distribuição, reversão e revisão final.

## CP21b — prova ligada ao cofre e isolamento desde o primeiro instante

A oitava revisão independente, sobre 77506d1, confirmou as correções anteriores e pediu quatro reforços prioritários na recuperação. O papel de quarentena nasce sem login e sem senha. O pedido retém o mesmo bloqueio de criação de bancos para todo o conjunto, até verificar o inventário final. O destino não recebe arquivo com a chave mestra. A prova assinada inclui o tipo e o identificador do cofre efetivamente lido. O formato 2 exige compatibilidade com as revisões do núcleo e da plataforma e valida os gatilhos na base recuperada. Uma simulação prévia perde validade. Falhas na pasta de trabalho também geram incidente. As cores do painel usam o mesmo critério do observador.

Passaram 9/9 ensaios Restic com PostgreSQL separado e 38/38 testes de contratos, acesso, catálogo, saúde e papéis. Incluídas queda após commit antes do marcador, colisão entre dois restauros no mesmo cluster, réplica com o mesmo snapshot em outro endereço, mudança no núcleo, gatilho inativo, encerramento de trabalhos em execução e envio incerto com tentativas preservadas. Não usar diretório de extração ou destino dentro de um repositório. Mantida a decisão de aguardar a custódia externa. A sonda de carga em elaboração encontrou atraso na rajada. Verificar a próxima etapa em base descartável com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_CAPACITY_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q -s checks/livia/capacity_v7.py`.

## CP22 — capacidade integrada e reuso isolado

Cem empresas com cem bancos operacionais, mesmo telefone de cliente, mesmos identificadores de mensagem e reserva, preços e respostas por empresa. O cadastro 101 recebeu espera. Na primeira medição houve uma passagem ociosa por mensagem antes do tempo de agrupamento e custo de novas sessões físicas em cada etapa. P95 local de 13,84 s no atendimento. O aviso passou a respeitar a espera da rajada sem atrasar interrupções. Reuso limitado com descarte de estado, autorização renovada e conexão exclusiva da mesma empresa. A ativação dessa opção no pacote de serviço ainda depende da distribuição.

Resultados e limites no ADR 0066. Repetição sem suíte concorrente, 100/100 reservas e 100/100 respostas fictícias, P95 de 108 ms na marcação e 6,68 s até o aceite. Com outra suíte pesada, 9,45 s. Ritmo de duas empresas por segundo com dois atrasos artificiais de 1,5 s e oito vagas, P95 de 5,55 s. Os dois cenários com cópia local passaram. Suítes de fila, atendimento e recuperação 80/80, armazenamento 12/12 e interrupção imediata 1/1. Sem cobrança ou medição real de provedor ou servidor. Inventário da origem sintética com duas visitas passou 1/1. O perfil traz a publicação e o canal ligado traz a Agenda. A seguir, migrar em quarentena com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q checks/livia/migration_v7.py` em cluster descartável. Continuam pendentes a distribuição, homologação de campo e revisão final.

## CP22b — sessões encerradas, capacidade de supervisão e evidência

Nona revisão independente sobre 8000f2a. Validação da conexão ociosa antes de iniciar a operação, idade máxima e recusa de credencial expirada. A fila preserva uma vaga para revogações e outra para supervisão. O agrupamento começa na gravação efetiva após obter a trava. Uma cópia em andamento impede outra de sobrescrever o seu estado. Passaram 24 testes de armazenamento e fila, inclusive encerramento de conexões ociosas e em uso, e dois de custódia concorrente, sucesso e falha em ordem inversa.

Nova prova de rajada com a meta local aplicada ao aceite registrado em banco. Cem empresas, P95 de 6,425 s com transporte simulado, 100 canais ativos durante a verificação e nenhuma pendência de operação ou custo. Os dois impedimentos de custódia externa permaneceram visíveis. Detalhes no ADR 0066. Em paralelo o leitor de migração em elaboração passou os testes isolados de vínculo e de origem congelada. Não faz parte deste checkpoint. Prosseguir com `LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 python -m pytest -q checks/livia/migration_v7.py` no laboratório descartável. Sem ação de campo.

## CP23a — cópia a frio de uma instalação conectada

Decisão e limites no ADR 0067. A origem sintética traz acesso, catálogo,
CRM, duas visitas, bloqueio, histórico de quatro mensagens, publicação,
saldo, equipe e uma interrupção sem conversa. A primeira empresa entra
em quarentena e não pode operar. Cinco provas passaram no PostgreSQL
descartável, inclusive adulteração do diário, vínculo incorreto, tentativa
de sobreposição, repetição e falha entre as duas transações. Trinta e seis
testes de armazenamento, operação, assinatura e custos passaram durante a
implementação. A nova repetição de capacidade com atraso simulado passou
100/100, conforme o ADR 0066. Em andamento a regressão do piloto.

Falta a conferência restrita da Agenda, o retorno, a decisão separada de
liberação e a prova de que o primeiro contato respeita a restrição antiga.
A próxima prova no laboratório é `LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_WORKER_TEST=1 python -m pytest -q checks/livia/migration_v7.py`.
Não houve congelamento ou transferência no serviço ativo.

## CP23b — conferência da grade e decisão de passagem

A prévia permite somente consulta da Agenda, com escopo conferido no servidor.
As decisões assinadas são independentes do pedido comercial do WhatsApp.
Detalhes no ADR 0067. A primeira simulação de liberação recusou um horário
incoerente no recibo fictício. Corrigido o relógio da prova para usar o início
da mesma transação do banco. O caminho real continua exigindo prova posterior
à migração. Foram aprovados em grupos focados os dois ensaios de assinatura,
retorno e permissões, os dois de conexão, saldo e acesso posterior e os dois
de navegador com as duas reservas visíveis. As simulações de autorização
usaram chaves temporárias e recibos fictícios no cluster descartável.

Passaram também 167 testes locais de regressão do piloto e de integrações da
V7 preparados no CP23a. A [CI da revisão ff4a2ec](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53093783543)
terminou com 3488 testes PostgreSQL sem pulos, Worker aprovado e 4940 testes
offline aprovados com 178 pulos naquela configuração. Em curso a regressão
ampla V7 e o novo ensaio de custódia. A duração do Linux se aproximou do
tempo limite. Separar os grupos e tornar obrigatória a prova de migração.
Reprodução em cluster descartável com navegadores já instalados,
`PYTHONPATH=src:tests:checks/livia LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 LIVIA_BROWSER54=1 LIVIA_WORKER_TEST=1 python -m pytest -q checks/livia/migration_v7.py`.
Sem decisão de campo. Seguem a revisão independente e a distribuição.

## CP23c — verificação separada em Linux

Os 3488 casos anteriores executaram em 42 min 15 s no mesmo grupo. Agora a
Agenda original e a V7 têm clusters descartáveis e resultados independentes.
A V7 inclui as onze provas de migração, com navegador e sem tolerar pulos.
YAML e sintaxe dos dois scripts conferidos. Passaram os onze ensaios de
cópia e recuperação em PostgreSQL separado com Restic local. A validação
remota desta mudança ainda precisa rodar em `telnyx-offline.yml`.

A revisão da migração identificou quatro casos adicionais. Conferir o
congelamento antes do commit, preservar o mês da captura, manter o vínculo
da conversa ao reconectar a linha e respeitar a limitação ao reativar uma
conta. Sem promoção. Próximo comando focado no laboratório preparado
`PYTHONPATH=src:tests:checks/livia bash scripts/ci_agenda.sh python v7`
com `LIVIA_BROWSER54=1` e porta de PostgreSQL descartável.

## CP23d — custódia, continuidade e revisão independente

Tratados os sete pontos da revisão de a89b195. Congelamento e testemunha
são conferidos antes da confirmação, o saldo respeita o período selado,
a reativação mantém as restrições originais e a edição do segmento aguarda
o fim da migração. A mesma conta empresarial reconectada preserva bloqueios,
recibos e deduplicação da conversa. As provas externas de cópia e exercício
passam por autenticação na captura, na aprovação e na liberação.

Laboratório isolado com PostgreSQL 17. Onze cenários anteriores e novos
casos totalizaram 15/15 de migração. Mais 38/38 de canais e custos, um
caso adicional de duas reconexões, 11/11 de cópia e restauração em
cluster separado. A bateria V7 anterior à revisão passou 186/186. Sem
atualização do RJ. Repetir as suítes completas com a revisão consolidada.
Próximo ensaio local com `python -m pytest tests/test_tribel_maintenance.py`
no ambiente de testes. Faltam empacotar a operação e comprovar uma atualização
interrompida. Cópia externa real permanece adiada.

## CP24 — manutenção e atualização por revisão

Implementado o procedimento da [decisão 0068](../decisions/0068-manutencao-da-plataforma.md).
A barreira aguarda a saída dos serviços e confirma identidades, pendências,
revogações e prova de custódia antes de mudar a estrutura. A pausa impede
novos pedidos e cadastros, permite terminar a baixa das concessões e não
reativa canais. As travas do executor aceitam arquivos somente para leitura.

Passaram 90/90 em manutenção, ativação, recuperação, agendamento do executor,
armazenamento e processamento. Uma falha entre os bancos manteve os dois
binários fechados. A retomada conservou o comprovante de agendamento.
A falha de SQL no banco empresarial deixou a edição anterior mesmo após a
segunda tentativa. Passaram também os 15/15 ensaios de migração, agora com
barreira entre importação, conferência e decisão. As provas de cofre desta
bateria são fictícias. A revisão anterior bb96b95 está no Linux em 53099632347.

Em andamento o empacotamento de serviços e comandos administrativos. Próxima
verificação local, em PostgreSQL descartável, `python -m pytest -q tests/test_tribel_runtime.py`.
Sem acesso novo ao servidor, instalação, cadastro de serviços ou envio.

## CP24b — proteção em profundidade após revisão de fa6f1c3

Antes de corrigir, quatro casos reproduziram gravação sem trava de serviço,
atualização por retomada comum, ativação posterior à cópia recuperada e
descarte de um comprovante tardio. Os quatro passaram depois das mudanças.
Cada transação e o executor adquirem proteção própria. A ativação e a troca
exigem prova individual da empresa nas duas operações. A hora é lida durante
a decisão. Corrigidos também os alertas residuais, a publicação de marcadores
e a continuidade de conversas já deslocadas antes da edição 014. O banco
empresarial 015 vincula apenas trajetórias com prova de origem.

Passaram 73/73 na bateria de ativação, pausa, armazenamento, empresa, custos
e manutenção, inclusive interrupção da publicação de arquivos, vencimento na
mesma transação e indisponibilidade da prova. Mais 15/15 na migração, incluindo
histórico na estrutura anterior. Onze ensaios de recuperação local passaram
com o novo inventário assinado antes da edição 015. Repetir após integrar a
distribuição. Sem dados ou custódia de campo. Próximo comando na base
descartável `python -m pytest -q tests/test_tribel_runtime.py`.

## CP25a — serviços da instalação

O [manual](../operations/tribel-v7.md) registra a entrada executável, a
separação de responsabilidades e o procedimento de atualização dos bancos.
Os dois serviços HTTP usam sockets privados distintos, aceitam um único IP
fornecido pelo proxy e mantêm a trava até o final do processo. O processo
de atendimento requer autoridade, credencial própria e nova autorização de
canal. Entrada de produção separada das dependências de laboratório.

O primeiro teste de socket tentou negociar TLS novamente no trecho local e
falhou duas vezes. Ajustado o teste para simular a terminação no proxy com
origem HTTPS preservada. Passaram os dois casos e os 20/20 de entrada,
configuração e painel em laboratório. Ainda falta validar o proxy com o
pacote Linux. Próximo ensaio `python -m pytest -q checks/livia/restore_company_v7.py`
em dois clusters locais com Restic. Sem verificação ou alteração em campo.

## CP25b — passagem isolada da cópia

Separada a retirada de um snapshot com Restic da restauração no PostgreSQL
sem rede. A transferência tem manifesto autenticado por instalação, repositório,
empresa selecionada e snapshot. Revalidar os arquivos antes de abrir o banco.
A captura periódica é um comando explícito do pacote, sem agendamento ou
execução real. Revisar duração, operações e custo antes de autorizar.

Passaram 13/13 exercícios em clusters isolados. Incluídas restauração
individual e completa pelo comando, proibição de chamadas externas ao cofre
na carga, alteração do manifesto, chave e empresa divergentes, tentativa de
reutilização da saída e devolução da prova. Os dados decifrados existem só
no espaço privado de ensaio. Continua pendente o teste externo, adiado pelo
titular. Em andamento a estação de decisão. Próximo comando
`python -m pytest -q tests/test_tribel_operations.py` com o Worker local.

## CP25c — operação independente da Tribel

Separadas as configurações do servidor, do Worker e da estação do responsável.
A estação confirma a solicitação exata, nunca a partir de acesso ao banco.
Implementados os comandos de migração a frio, decisão de prévia, concessão
e conciliação de efeitos. Compilação local do descritor próprio do Worker
confirmou a ligação com o Durable Object e saiu sem publicar. Incluída
a mesma compilação na verificação do GitHub.

A primeira simulação de perda da resposta parou antes da chamada por teto
fictício insuficiente. Repetida com saldo de laboratório, a decisão liquidou
uma vez, sem reabrir o canal ou enviar. Uma recusa intermitente de conexão
à base recém-criada motivou aguardar o encerramento apenas antes de ler e
revalidar antes do commit. Os 16/16 ensaios de migração passaram, incluindo
a recusa de conexão adicional e aprovação de prévia pelos dois comandos.
Passaram 58/58 testes relacionados à operação. A execução 53099632347 de
bb96b95 encerrou com 3310 casos da Agenda e 203 da plataforma em PostgreSQL,
4940 offline com 178 pulos e Worker aprovado. Sem alteração no piloto.

Em andamento o retorno a outra instalação após falha de atualização e
antes de novas escritas. Próximo comando no laboratório com Restic
`python -m pytest -q checks/livia/restore_company_v7.py -k rollback`.

## CP25d · Retorno à edição anterior em servidor distinto

A [decisão 0069](../decisions/0069-retorno-a-frio.md) cobre falha com
mudança parcial e nenhuma reabertura. A ordem de atualização vincula a
chave de decisão e o cofre. Reconstituir apenas a captura final em destino
novo isolado sem login. A decisão da estação é específica da impressão
conferida. Uma única baixa definitiva na origem pode produzir o recibo.
Revalidar o destino e admitir sob barreira. Manter o atendimento fechado.
Sem caminho de promoção para uma cópia comum ou mais antiga.

Passaram 57/57 testes de serviços, manutenção, autoridade e canais. O
ensaio separado de retorno em três agrupamentos descartáveis passou com
Restic local, indicação externa simulada e duas empresas. Incluiu falha
de SQL, cópia antiga, decisão de outro destino ou expirada, repetição,
alteração da estrutura após revisão e interrupção depois do LOGIN. Na
primeira rodada, o limite de repetição do login permaneceu ativo e barrou
a entrada imediata. O teste simula o decurso desse prazo apenas no banco
descartável e confere a recusa da sessão antiga e o novo acesso válido.

Em andamento a suíte completa de custódia e a CI Linux 53103053818 no
checkpoint anterior. Nenhum cofre, mensagem, migração ou alteração real.
Próximo comando de laboratório `python -m pytest -q checks/livia/restore_company_v7.py`.
Seguem avisos operacionais, empacotamento e nova conferência independente.

## CP25e · Conferência das saídas e da evidência independente

A revisão estática de 3c0c269 confirmou oito correções anteriores e
identificou lacunas adicionais. Antes de transferir, conferir caminho real
e disponibilidade da saída. Recusar diretórios de ambas as instalações
e ascendentes com marcas de estado, inclusive em extração sem raiz explícita.
A decisão de migração exige a impressão do relatório aprovado. O teste novo
primeiro expôs a ausência do campo no formulário. Passou com substituição
do arquivo e operação divergente recusadas, além de saídas sobre links,
arquivos existentes e áreas protegidas. Foram 1/1 teste de transferência
selecionado, 7/7 de operação e serviço e 3/3 de restauração selecionados.
A suíte anterior de custódia encerrou com 14/14.

Pendentes da revisão a conferência de permissões no retorno, o último
trecho pelo socket em processo novo, a retomada após perda da confirmação,
contenção entre rotinas periódicas e a supervisão pelo comando instalado.
Próximo comando `python -m pytest -q checks/livia/restore_company_v7.py -k rollback`.
Nenhuma alteração na instalação conectada ou em provedor.

## CP25f · Permissões do receptor até a última abertura

Centralizada a política de privilégios. A conferência recusa acesso a outro
banco de empresa, permissão sobre coluna ou tabela de histórico, criação de
objetos e desvio nos perfis. A verificação vale também na barreira comum.
No retorno, a ordem permanece pendente até uma abertura própria sem TCP.
A admissão após perda da confirmação reconhece o recibo e confere novamente
o destino. A barreira comum recusa esta abertura.

O laboratório passou no ensaio de retorno com perda de resposta após remover
a quarentena, desvio de privilégios antes e depois da habilitação, nova
interrupção na abertura final e dois processos independentes pela CLI.
Passaram 57/57 casos do conjunto de serviços com a política centralizada.
Depois de incluir a conferência também na manutenção comum, passaram 12/12
de manutenção e novamente o retorno integrado. Sem intervenção na instalação
conectada, mensagens ou cofre real.

Próximo comando `python -m pytest -q tests/test_tribel_runtime.py`. Fechar a
contenção de rotinas periódicas apontada na revisão e acrescentar o serviço
de supervisão e avisos fora do processo principal.

## CP25g · Distinguir o processo interno do PostgreSQL de uma conexão extra

Na rodada Linux 53103053818 da revisão 222eb38, 223 casos da V7 passaram
e um recusou a conferência final de ociosidade na origem ao decidir a
reversão do ensaio de troca de mês. O log não identificava a sessão.
Em PostgreSQL 17 descartável, reproduzi a mesma rejeição com manutenção
automática de uma tabela. O papel da aplicação via tipo nulo tanto para
o trabalhador de manutenção quanto para um cliente administrativo.

A [decisão 0068](../decisions/0068-manutencao-da-plataforma.md) registra
a distinção. O operador de migração consulta apenas estatísticas a partir
do banco administrativo. Uma conexão da aplicação ou administrativa na
origem continua proibida. O ensaio real com VACUUM automático e conexão
adicional no mesmo intervalo passou nas duas modalidades de observação.
Passaram os 2 casos selecionados de isolamento e recuperação. Sem acesso
a dados do piloto ou mudança de configuração em instalações existentes.

Em andamento a repetição dos 16 casos locais da migração. Próximo comando
de Linux `bash scripts/ci_pg_fixture.sh v7` pelo fluxo manual na branch.
A causa precisa no executor anterior não foi observada diretamente.
Seguem contenção, supervisão e distribuição.

## CP25h · Cadastro e captura no mesmo servidor

O teste novo reproduziu a parada do cadastro ao disputar a trava de cópia.
Classificar a contenção antes do início separadamente de erros de um envio.
O cadastro mantém a fila e sinaliza espera. O serviço de cópia recusa
outro responsável pelo mesmo diretório, aguarda de forma limitada, registra
adiamento quando necessário e evita repetir de imediato um envio incerto.
Os comandos avulsos continuam mostrando que a instalação está ocupada.

Passaram 42/42 testes do conjunto de manutenção, operação, armazenamento,
serviços e custo. A repetição dedicada passou em 2/2 também com a recusa de
um segundo agendador. Os 16/16 ensaios locais de migração passaram após a
distinção do VACUUM. A repetição Linux 53104662304 e os ensaios completos de
custódia ainda estão em execução. Nenhuma cópia externa ou envio real.

Em andamento a passagem de sinais agregados para um processo de aviso
isolado. Próximo comando `python -m pytest -q tests/test_tribel_monitor.py`.

## CP26a · Supervisão pelo comando de operação

A rotina `observe` resolve a lacuna apontada na revisão. Executa a coleta
dos serviços, renovação e manutenção de acesso da instalação, publica sinais
agregados e verifica também as empresas cobertas pelas provas. A estrutura
011 registra amostras por minuto com falhas e lacunas distintas. O painel
mostra as últimas 24 horas e os meses com leitura. Conferida a capacidade do
banco também para usuários diferentes. Ver [0070](../decisions/0070-supervisao-da-plataforma.md).

Passaram 64/64 casos de manutenção, operação, monitoramento, custo,
assinaturas, armazenamento e ativação. Após acrescentar a linha do tempo
passaram 12/12 de supervisão e administração, incluindo Chromium e WebKit.
Conferi as duas larguras. A suíte anterior de custódia passou em 15/15.
Ficam em execução as suítes integradas do novo esquema e o Linux sobre
20b3048. Nenhum e-mail, débito ou rotina real.

Próximo comando `python -m pytest -q tests/test_tribel_notice.py`. Implementar
o emissor isolado com envio explícito sob configuração, proteção de repetição
e tratamento da perda de sinal.

## CP26b · Emissor separado, sem credenciais da plataforma

O processo opcional recebe categorias e contagens e guarda a tentativa
antes do SMTP. Rejeita a montagem da instalação e a troca do destinatário
no mesmo histórico. Limita repetições entre reinícios, espera evidência de
recuperação e acompanha o coletor mesmo se o banco parar. O painel distingue
o teste de transporte do recebimento confirmado por uma pessoa.

Um caso entre 14 falhou inicialmente porque a leitura futura podia se tornar
válida sem uma coleta nova. O emissor passou a reter também a impressão
recusada. Passaram 29/29 casos de aviso, acesso e supervisão, 22/22 na
repetição com retorno de estado ao painel e um ensaio de SMTP local com
STARTTLS, certificado sem confiança recusado e entrega em caixa efêmera
após fixar o certificado de laboratório. Sem relay ou transmissão externa.
Passaram 15/15 ensaios de custódia com o esquema 011. A rodada Linux em
20b3048 fechou o conjunto V7 com 225/225, inclusive a transferência.

A execução integrada local segue em curso. Próximo comando de validação
do pacote isolado `bash infra/tribel/release HEAD DIRETORIO_NOVO` no Linux
após implementação. Pendentes distribuição, conferência de carga e novo
parecer. Sem ativação de serviços no piloto.

## CP26c · Repetir a recuperação e separar instalações na supervisão

- Revisão independente 13 de `f44fc61`. Conferir uma instalação e um
  serviço por desafio local assinado, com um observador por instalação.
  Um segundo destino de sinais não autoriza execução concorrente.
- Proteger a própria pasta de uma instalação alheia e o preparo de cópias
  locais. Conferir privilégios inclusive de papéis externos na manutenção.
  Repetir a confirmação final sem abrir uma manutenção posterior.
- Reconciliar o incidente de validade mesmo após a remoção do número.
  Priorizar um incidente crítico novo após um envio incerto, preservando
  as cotas e a reserva prévia.
- 233 provas integradas anteriores passaram no Mac. Após a revisão, passaram
  46 de operação, manutenção e avisos, 16 de canal e 15 de restauração.
  A primeira tentativa falhou ao interpretar a pasta vizinha `quarantine`
  como uma marca no volume que não diferencia maiúsculas. Conferir também
  a estrutura da pasta resolveu os dois casos. A repetição integral levou
  170 s, com agrupamentos descartáveis e cofre local. Nenhum envio externo.
- Próximo passo em Linux descartável, preparar `bash infra/tribel/release
  HEAD "$RUNNER_TEMP/tribel"` e ensaiar operação e recuperação pelas imagens.
  Guardar a edição anterior para testar mudança de estrutura entre pacotes.
  Não há autorização para alterar o piloto ou iniciar o cofre externo.

## CP27a · Candidato de instalação Linux

- Instalar um conjunto independente do piloto com origem Git por seleção
  explícita, 52 distribuições Linux identificadas e Restic 0.20.0. Procedimento
  em [0071](../decisions/0071-pacote-linux-v7.md).
- Composição privada e conectada validadas no Compose 5.7.1 sem executar
  contêineres no Mac. Conferidos o identificador da estrutura, 39 recursos e
  cinco páginas na seleção de fontes. O primeiro filtro de caminhos recusava
  o próprio Dockerfile por não ter extensão. Corrigido com nome explícito.
- Próximo comando `gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.
  O ensaio constrói o pacote a partir do commit e roda só com dados fictícios.
  A imagem da Tribel e os volumes são temporários. Aceite Linux pendente.
  Manter o RJ fora do ensaio. Não liberar o executor, os avisos nem o cofre.

## CP27b · Revisão de operação e repetição da restauração

- [Primeiro ensaio](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53107875037)
  na revisão 3797c70 passou em imagem, TLS privado, cadastro, supervisão,
  congelamento, retomada e preparação da transferência. O processo do
  receptor isolado não permaneceu ativo. O teste não reteve diagnóstico
  suficiente para afirmar a causa. Inicializar explicitamente pelo binário
  do PostgreSQL com seu UID e passar apenas o arquivo do socket ao receptor.
- Revisão independente 14. Não misturar imagens, testar o observador ativo,
  proteger o acesso ao cofre, montar origem para leitura e aceitar somente
  campos fixos de operação. Consulta e parada independentes de configuração
  danificada ou envio longo. Retomada do início precisa de prova de identidade
  e catálogo vazio. Cadastro e drenagem sincronizados. Teste de aviso sem
  aceitação não devolve código de sucesso. Cinco controles do host e 44
  testes locais de manutenção, avisos, serviços e operação aprovados.
- Próximo passo `gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.
  Pendente a recuperação no Linux e revisão final. Ensaio de carga simultânea
  em andamento separado. O piloto e sua configuração permanecem intactos.

## CP28 · Operação concorrente em cem empresas

- [Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53108653381)
  passou nas duas trilhas em d59f4bc. Cópia e restauração da nova plataforma
  em PostgreSQL desconectado, por socket, com um cadastro sintético.
- Três execuções do [ensaio](../decisions/0066-capacidade-de-atendimento.md)
  com monitor, provisionador e cópia local concorrentes concluíram 300
  jornadas. A 2 entradas/s com dois atrasos de 1,5 s, P95 até aceite de
  5,50 s. Com 10 entradas/s, 32,47 s. O limite de desempenho não vale para
  sobrecarga. Não extrapolar para a VPS, modelos ou cofre real.
- Migração separada em preparação. Próximo comando
  `python3 -I checks/livia/package_v7.py` e validação Linux do leitor
  em quarentena. Produção e ativação permanecem fora do ensaio.

## CP29a · Comprovar a passagem entre dois servidores PostgreSQL

- O pacote requer uma cópia física verificada e temporária, sem rede, em
  servidor diferente do destino. [Critérios](../decisions/0067-migracao-da-agenda.md)
  e [procedimento](../operations/tribel-linux-v7.md) atualizados.
- Ensaio nativo com `TRIBEL_LAB_COLD_COPY=1` em
  `checks/livia/socket_migration_v7.py` passou em 15,02 s. Inclui cópia e
  verificação, dois atendimentos agendados, bloqueio de contato, repetição e
  recusa com sessão concorrente. As duas composições passaram no Compose.
  Seis verificações do gerenciador passaram sem contêineres no Mac.
- Próximo comando `gh workflow run agenda-release.yml --ref codex/tribel-fundacao`
  para verificar a etapa no pacote Linux. Fixture e assinante de teste
  em executor descartável, sem despacho. Não houve transferência real.

## CP30 · Recuperação conjunta das cem empresas

- Dois ensaios em `checks/livia/scale_restore_v7.py`, com 3 e 100 empresas
  sintéticas, passaram. Usar somente com binários locais de PostgreSQL 17,
  pgvector, Restic, dependências de teste e Worker local, em cópia de
  laboratório. [Resultados](../decisions/0065-custodia-por-empresa.md).
- 101 bancos, 8.535 linhas e conferência após reinício em equipamento de
  desenvolvimento. Nenhum login ou envio liberado. A classificação de
  custódia local impediu a falsa aprovação de cobertura externa.
- [Regressão](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53107269693)
  em 29eb6f3 aprovada nas quatro trilhas, 3.310 testes na Agenda e 255 na V7.
- Revisão 15 em andamento para recuperação da manutenção, atestado da
  origem, parada, consulta de decisões, início dos serviços e sobreposição
  de carga. Próximo comando `python3 -I checks/livia/package_v7.py`.
  Manter o piloto intacto e sem uso de serviços externos.

## CP31a · Resolver pausas interrompidas durante a manutenção

- [Prova Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53110075148)
  passou em d2049cf. Recusou a falta de manifesto, repetiu a transferência
  em outro PostgreSQL e abriu só a prévia assinada. A origem fictícia
  permaneceu idêntica. Sem sessão, trabalho pendente ou canal na V7.
- Revisão 15. Com a autoridade local simulando perda de confirmação, o
  [procedimento](../decisions/0068-manutencao-da-plataforma.md) concluiu
  a revogação após parada sem reativar o executor. Verificação de parada
  de emergência durante remoção de contêiner temporário incluída.
- Passaram 61 testes de manutenção, acesso à autoridade, conciliação,
  serviços, operações e distribuição. Sete controles do host passaram.
  Próximo comando `python3 -I checks/livia/package_v7.py` após incluir
  o tratamento de parada incompleta do leitor. Pendentes prova final da
  origem, início de opcionais e nova medição da sobreposição em carga.
  Não usar a prévia como autorização de corte.

## CP31b · Distinguir inicialização, decisão gravada e término

- Revisão 15. A consulta `cut-status` verifica o comando assinado gravado,
  inclusive depois de uma repetição recusada. A parada incerta do leitor
  recebe indicação separada. Na partida, o gerenciador aguarda o sinal da
  execução atual. A existência de um arquivo antigo não é suficiente.
- Passaram 38 testes de operação, observação e avisos, o teste da estação
  com assinatura e conferência da prévia e oito controles do host. Duas
  composições validadas sem execução no Mac. A implantação requer conferência
  externa independente dos serviços.
- Próximo comando `gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.
  Continuar prova de origem e carga. A versão operacional permanece intacta.

## CP31c · Fila concentrada e sobreposição efetiva

- [Segundo ensaio Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53111121504)
  aprovado em bdbfd41, com a consulta do comprovante sem pasta da origem.
- Nove verificações da sonda de capacidade em três processos independentes.
  A interseção medida de entrada, despacho e cópia foi de 3 a 9,84 segundos.
  P95 da rajada sem atraso de 8,09 s, acima da meta. Duas execuções de
  [distribuição](../decisions/0066-capacidade-de-atendimento.md), com 5 e
  100 empresas. Um canal concentrou 24 contatos e bateu P95 de 74,25 s.
  As outras 99 empresas ficaram em 5,54 s. Asserção específica de ordem
  para 99 empresas acrescentada para a repetição.
- Em revisão a continuidade do congelamento da instalação conectada.
  Próximo comando `python3 -I checks/livia/package_v7.py`. Avaliar aviso
  de fila em crescimento. Não usar esses dados para declarar capacidade
  real da VPS, SLA comercial ou autorização de corte.

## CP32a · Prova da instalação congelada e aprovação independente

- A revisão 15 encontrou risco de uma cópia antiga ser autorizada após a
  origem voltar a operar. Implementado [0072](../decisions/0072-conferencia-da-origem.md)
  com observação do host antigo e decisão final vinculada à prévia.
  Controle 012. A prévia sem evidência agora só pode ser revertida.
- Dez testes de host, 18 de estação e manutenção, sete de transição
  incluindo mudança de mês e retirada da barreira e três verificações
  adicionais da conferência, assinatura e data passaram. A prova exige
  custódia real e separada e não comprova por si só tráfego do provedor.
- Próximo comando `gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.
  Repetir no pacote com contêineres descartáveis e diretório de origem
  parado. Em seguida testar avanço da estrutura entre edições. Nenhuma
  coleta na instalação real, emissão de convite ou liberação de canal.

## CP32b · Ligar a primeira leitura da origem à cópia recebida

Revisão de 1165be0 encontrou uma lacuna antes da primeira observação.
O pacote recebe somente uma imagem completa do PostgreSQL encerrado de
forma limpa. O leitor compara a árvore temporária com o selo inicial e
devolve o resultado ao gerenciador. Cada fase incorpora esse resumo e os
bytes da configuração à identidade da cópia. O responsável na origem
recalcula o conjunto do servidor antigo a cada pedido. A assinatura e a
aplicação também exigem o SHA-256 da serialização integral da importação.
O ensaio de distribuição passa a produzir um host fictício parado a partir
de uma restauração e a recusar uma mudança anterior à primeira observação.
Ver decisões 0067 e 0072. A autoridade na estação e o bloqueio contínuo
no provedor e na origem continuam indispensáveis.

O pacote anterior passou no Linux 53112077177. Para estas mudanças passaram
10 testes do gerenciador, 5 cenários de assinatura e decisão, uma cópia
física nativa entre dois PostgreSQL 17 com recusa de banco ou configuração
diferente, os dois planos Compose, sintaxe e Ruff. A seleção completa de
migração está em execução. Próximo comando na branch exclusiva
`gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.
Revalidar no Linux, conferir serviços opcionais encerrados e tornar as
medidas de simultaneidade e ordem de atendimento mais rigorosas. Sem
instalação real, liberação ou transferência de dados privados.

## CP32c · Cobertura do gerenciador e medições com concorrência

21 casos de migração e operação passaram, assim como os dois trabalhos
Linux de 0ad72e6 em 53113084128. A distribuição recusou alterações entre
a origem, o leitor e a primeira observação. O gerenciador grava agora a
intenção antes de partir opcionais. Uma saída inesperada reprova a
checagem até recuperação ou parada seletiva confirmada. Não há partida
automática. Passaram 11 testes do gerenciador e as conferências de sintaxe.

O ensaio de carga considera intervalos efetivos e a sequência do
transporte. Quatro testes de medição passaram, inclusive o intervalo
ocioso e duas tarefas coletadas em ordem inversa. Primeira rodada com
100 empresas, P95 de aceite de 5,54 s e cópia de laboratório concorrente
com 31 amostras. Ver 0066 para limites e correção das leituras anteriores.
A rajada está em curso. A observação de fila e o filtro seguem em
desenvolvimento separado, três testes locais direcionados passaram.
Próximo comando para o pacote `python3 -I checks/livia/package_v7.py` e
nova rodada de Linux após integração dos indicadores. Sem uso de canal
ou credenciais de produção.

## CP32d · Consultar um recibo anterior e invalidar sondas de processos trocados

A revisão de a421dd8 confirmou os quatro ajustes anteriores e apontou
duas condições adicionais. A consulta de recibos agora reconhece a
assinatura anterior a 0ad72e6 na revisão 012 e informa
`previous_format`. É somente leitura. Assinar ou aplicar esse formato
é recusado. Uma prévia antiga deve ser revertida com a edição original
antes de iniciar novo ensaio. O gerenciador compara também identificador
e instante de início dos contêineres antes e depois das sondas.

Passaram 12 testes do gerenciador e dois casos em PostgreSQL descartável
com estação, assinatura anterior e atual, adulteração, consulta e recusa
de reaplicação. Sem migração real. Próximo comando para repetir
`python -m pytest -q checks/livia/migration_v7.py -k 'older_decision or workstation'`
no ambiente isolado. Reexecutar o pacote Linux após incorporar as mudanças
da fila em desenvolvimento. Repetir a revisão sobre a edição final.

## CP33 · Mostrar conversas esperando e antecipar acúmulo de fila

Visão geral, relatório e Conversas separam mensagens e conversas aguardando.
O filtro abre a primeira entrada ainda pendente de cada contato em ordem
crescente de recebimento. O aviso inicial de três conversas e oito segundos
de espera cede lugar ao incidente crítico de um minuto. O painel central
mostra apenas os agregados da coleta. Uma leitura antiga não encerra um
incidente novo. Sem mudança de conversa, permissões ou velocidade do canal.

Passaram os testes de fila, paginação com empate, empresa distinta, acesso
Somente Agenda, resolução, consulta anterior, visualização em Chromium e
WebKit e navegação da administração sem acesso a conversas. O primeiro
teste do painel pediu outro código durante a espera obrigatória. O cenário
corrigido reaproveita a sessão já verificada do laboratório e passou junto
com a conferência de custos. Ver 0066 para os três ensaios de cem empresas
e a rodada mista de 123 respostas. No último, aviso confirmado enquanto
havia 20 conversas em fila. A lentidão concentrada continua relevante.

Próximo comando `gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.
Prosseguir com comparação de concorrência entre empresas e atualização de
uma edição anterior em PostgreSQL descartável. Não aplicar no piloto.

## CP34a · Atualização com código de duas revisões da própria plataforma

O ensaio extraiu 9c5724c do Git local, iniciou do zero dois negócios
fictícios na estrutura 011, fez backup e restaurou em agrupamento separado.
Criou um contato após essa captura e obrigou a nova cópia no congelamento.
Interrompeu a atualização após o controle, reiniciou o PostgreSQL, repetiu
a atualização 012 e conferiu as tabelas e sequências dos dois negócios.
As provas antigas ficaram desatualizadas. As duas gerências entraram com
históricos separados e a terceira empresa foi criada sem conteúdo.

A tentativa inicial de entrar pelos titulares foi limitada pelo intervalo
entre códigos recém-emitidos. A prova usa o primeiro login da gerência
registrada na revisão anterior, sem reduzir a proteção. Passou em 24,07 s
no laboratório local com cofre Restic e indicação de ambiente externo
simulada. Não certifica um cofre externo. Ver 0068 para reprodução.
Próximo comando no laboratório `python -m pytest -q -s checks/livia/capacity_v7.py`
com as variáveis da rodada em preparação. Conferir a jornada integrada
do cadastro à reserva e rodar toda a versão candidata.

## CP34b · Limites de simultaneidade em cem empresas

Ampliar somente o laboratório até 16 vagas com uma reserva explícita de
sessões. A versão distribuída conserva 8 vagas e máximo de 10. Sete novas
rodadas completas de quatro verificações cada, sem falha. Incluem eventos
e reservas repetidos, revisão de saldos, observador e captura simultânea.
Ver comparação no ADR 0066, inclusive a medição anterior de referência.

Com entradas a cada 250 ms, o P95 de aceite foi 19,02 s com oito vagas
e 11,96 s com dez. Três repetições experimentais com dezesseis vagas
ficaram entre 5,52 s e 5,55 s. A cada 100 ms, mesmo dezesseis vagas
chegaram a 14,27 s. Não promover esse limite. A ocupação da máquina,
a distribuição por contato, o volume de dados e os serviços externos
exigem ensaios próprios. A cópia continuou restrita ao laboratório.

Em paralelo, a prova nova do cadastro à reserva e o ajuste da tela de
conexão seguem em revisão no diretório de trabalho. Próximo comando
no ambiente descartável com navegador e Worker local
`python -m pytest -q tests/test_tribel_journey.py`.

## CP35 · Primeira reserva sem trocar a instalação de teste

Executamos o mesmo roteiro em Chromium de 1.366 px e WebKit de 390 px
com acesso por código, cadastro da empresa, contrato pelo painel via API,
personalização, catálogo, equipe e simulação. A primeira tentativa de
preparar o domingo no navegador usava o seletor errado. Corrigida a prova,
os dois percursos passaram, inclusive no ensaio final de 76,37 s com
capturas locais. Mais duas verificações da migração em modo consulta
passaram. A repetição de 16 provas selecionadas da jornada e da ativação
passou. A seleção ampliada de navegador continua em execução.

Durante a leitura das telas encontramos uma ação de pausa em uma linha
ainda aguardando ativação. A tela agora oferece cancelar a solicitação.
A prova cancela, processa a revogação, tenta aprovar o pedido antigo e
comprova recusa. Em seguida o pedido novo é autorizado pelo controle
independente do laboratório. A primeira mensagem não ocupa horário.
Duas cópias da confirmação produzem uma visita. O provedor simulado
recebe uma proposta e uma confirmação. Uma nova pergunta após a gestora
assumir fica retida sem inferência. A recepção consulta a visita. A
administração recebe os totais sem os textos. Ver
[procedimento](../operations/fundacao-v7.md#do-cadastro-à-primeira-visita).

Somente dados de teste, sem ativação do RJ. Próximo comando após conferir
a revisão publicada `gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao`
e o mesmo para `agenda-release.yml`, se o repositório continuar público
e sem cobrança. Repetir o parecer independente e avaliar o perfil de
carga com histórico e catálogo maiores.

## CP36a · Consistência entre a fila apresentada e os alertas

A revisão estática de a421dd8 a 8c0beb1 não encontrou bloqueador e apontou
duas falhas de acompanhamento que reproduzimos, além de lacunas de prova.
Em uma fila com 60 conversas, a tela continuava exibindo 60 após a saída
das primeiras 20. A primeira correção ficou apenas com as últimas 20.
Agora troca a página inteira com o total obtido na mesma leitura e volta
ao início quando a fila encolhe. As quatro provas da tela passaram em
Chromium e WebKit, com retorno, atualização, busca e pausa entre páginas.

Reproduzimos também duas falhas ao intercalar uma coleta independente com
outra coleta ou com um incidente externo. O supervisor regular já tinha
exclusão de processo. Serializamos também as leituras individuais por
empresa e protegemos alertas de falha posteriores à amostra. Passaram
31 testes do agendador, custos e monitor. Repetimos seis casos após
ajustar o horário de encerramento. A jornada da primeira visita passou
nos dois navegadores com varredura forçada após intervenção e conferência
das cinco chamadas fictícias e dos dois envios após encerrar o executor.
Os limites da observação periódica constam no ADR 0070.

A instalação Linux do CP35 passou em [53116247386](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53116247386).
A execução maior ainda está em curso. Próximo comando no laboratório de
recuperação `TRIBEL_LAB_UPGRADE=1 python -m pytest -q -s checks/livia/upgrade_v7.py`.
Ampliar a conferência dos recibos antigos no controle. Exercitar o
vínculo de cliente existente pelo navegador e medir o catálogo maior.

## CP36b · Preservação do controle em atualização interrompida

O ensaio nativo agora confronta nove tabelas de controle antes e depois
da passagem 011 a 012, além dos dois bancos completos. Inclui contrato,
acessos, bloqueio de contato, saldo de origem, fatura, pedido retirado,
recibos e dois eventos históricos com provas e sequência preservadas.
O campo novo dos dois eventos permanece nulo. Conferimos a interrupção
também pelo acesso de gerência.

A montagem inicial da massa pelo papel da aplicação foi negada, como
deve ser. Mantivemos a proibição e usamos somente o proprietário do
agrupamento efêmero no preparo das linhas históricas. Duas execuções
passaram em 20,36 e 20,15 s com as versões extraídas do Git e o cofre
local. A indicação de serviço externo continua simulada.

Em andamento, o ensaio pelo navegador de cliente previamente cadastrada.
Próximo comando no laboratório de interface e Worker
`python -m pytest -q tests/test_tribel_care_ui.py -k existing_appointment`.

## CP37 · Conferência de identidade entre WhatsApp e Agenda

Reproduzimos nas duas rotas a aceitação de um vínculo entre a conversa
e uma ficha de outro número. A assistente retinha o caso, mas a ficha
já aparecia associada. A lista agora restringe a escolha ao telefone
correto e diferencia cadastro ausente, já vinculado e número partilhado.
A verificação no servidor acontece na própria transação, inclusive ao
transformar contato provisório em ficha. Divergência desfaz a gravação
e seu recibo. Uma nova tentativa correta com a mesma chave funciona.
A equipe pode atender manualmente. A devolução à assistente exige
identidade conferida, revisão e uma nova mensagem. O procedimento está
no [manual](../operations/tribel-v7.md).

Na primeira execução o navegador síncrono conflitou com a chamada
assíncrona do ensaio. A etapa seguinte do modelo fictício passou para
depois do fechamento do navegador. Depois da correção, 69 testes de
canal, despacho e atendimento passaram. A rodada complementar de sete
testes confirmou, entre outros, reserva prévia, duas fichas com o mesmo
número em celular e divergências pelas duas rotas. Sem envio externo.

Um experimento com 150 serviços e 100 orientações extensas aprovou a
simulação apesar de exceder o limite da etapa de interpretação. Próxima
verificação no laboratório com PostgreSQL dedicado
`python -m pytest -q tests/test_tribel_simulation.py`. Verificar ainda as
condições do serviço na consulta e o custo de ler muitos cadastros.

## CP37b · Titularidade atual e retornos preservados

A revisão estática sobre b29600c identificou uma corrida durante a
conferência. Reproduzimos sete aceitações indevidas antes do ajuste
nas rotas de Agenda, CRM e Contatos. A V7 agora exige a revisão da
conversa, a confirmação da titularidade e as versões das fichas na
transação de vínculo. O nome de uma nova cliente exige a mesma
conferência no CRM. Contato interrompido não admite vínculo ou promoção.
O telefone de uma ficha vinculada aceita formatação equivalente e
continua protegido inclusive após a criação. A mesma chave pode ser
repetida após um erro sem introduzir uma segunda mudança.

Oportunidades em aberto para o mesmo serviço em ambas as fichas exigem
conciliação da equipe. Um teste adicional confirma a permanência do retorno,
do encerramento anterior e do histórico após vincular duas vezes. A autoria
da transferência da pendência passa a ser a pessoa que resolveu o vínculo.

Passaram 11 casos focados, 77 de canal, despacho e atendimento na primeira
rodada integrada, quatro no navegador, seis de revisão e duas repetições
específicas de oportunidades após o ajuste de histórico. Dois cenários
anteriores do CRM também passaram. Regressão anterior maior em andamento.
A revisão também levantou uma retomada aceita em linha antiga apesar da
recusa em outra. Reproduzido 200 sem envio. Migração 016 em preparo.
Próxima verificação `python -m pytest -q tests/test_tribel_channels.py`
em agrupamento descartável. Pendentes a ficha ausente no histórico,
a leitura incompleta de saúde, a identidade do número no ensaio de
atualização e o dimensionamento do catálogo.

## CP37c · Recusa por empresa nas linhas sucessivas e atualização 016

A retomada da conversa em linha anterior respondeu 200 no ensaio inicial,
mesmo com o envio bloqueado. Um único procedimento agora trata a recusa
em todas as linhas da empresa e também concilia uma repetição do evento.
A retomada verifica o registro de interrupção mesmo quando um cadastro
anterior aparenta permitir revisão. A migração por empresa 016 trata as
projeções antigas sem reenviar mensagens ou resolver entregas incertas.
Passaram 15 casos focados e 64 de canal e despacho. O outro negócio com o
mesmo participante continuou independente. Passaram 39 regressões do
núcleo de Agenda e CRM anteriores à revisão de histórico e seus dois casos
focados após a mudança.

O teste entre versões agora usa a identidade real da linha fictícia,
derivada de empresa, telefone e conta empresarial. A primeira comparação
falhou nos dois bancos pois o ensaio comparava o próprio histórico de
migrações como imutável. Agora conferimos separadamente os bytes completos
das 15 e 16 linhas esperadas, as 15 revisões comuns e todos os demais
arquivos e sequências sem ajuste. A passagem de versão interrompida,
reiniciada e repetida passou em 22,61 s. A prova inclui acesso do titular
por credencial local de teste, recusa de duas trocas e continuidade da
conversa com a linha verificada. Oito testes de acesso também passaram.
Nenhum contato ou armazenamento externo.

A retenção de um bloqueio na tabela de estatísticas reproduziu estado
saudável em coleta parcial. Correção em teste. Próximo comando
`python -m pytest -q tests/test_tribel_monitor.py -k blocked_statistics`.
Depois, conferir a recuperação manual de conversas históricas sem ficha e
o dimensionamento para interpretação do catálogo.

## CP37d · Saúde com cobertura incompleta

O ensaio com a linha de estatísticas bloqueada retornou saúde positiva
antes do ajuste. O observador registra agora uma ocorrência crítica de
cobertura em transação separada quando uma empresa fica sem leitura ou
publicação. Ela entra no resumo anônimo, mantém a saúde degradada em
coletas incompletas sucessivas e se resolve com leitura integral.
Passaram 32 testes de monitor, agendador e custos. Nenhum alerta externo.

Próxima verificação no agrupamento descartável
`python -m pytest -q checks/livia/migration_v7.py -k released_calendar`.
Tratar o caso de mensagem sem ficha na origem e depois retomar o catálogo.

## CP37e · Retomada de conversa importada sem ficha

Um teste com mensagem anterior à migração, recebida sem cadastro, reproduziu
a falta de caminho para a equipe. A ação explícita de criar uma ficha
provisória exige a prova original do histórico, permissão de CRM e
Conversas, revisão atual e ausência de ficha, interrupção ou pendência de
entrega. A criação preserva o modo humano. O evento de auditoria e o
recibo ficam no banco da empresa. O botão de retomar continua separado.

Passaram quatro ensaios de migração com agrupamentos descartáveis. Incluem
o ensaio anterior de permissões, titularidade, outra mensagem durante a
conferência, repetição da mesma chave, recusa pelo contato e criação pela
cogerente em WebKit de 390 px. Não houve envio ou nova reserva.

Próximo comando `python -m pytest -q tests/test_tribel_language.py`.
Conferir condições públicas e limites de interpretação antes da aprovação
de uma empresa para uso do canal.

## CP38a · Termos da oferta na interpretação, redação e segunda leitura

O ensaio inicial com variações confirmou que a prova de preço não incluía
as condições oficiais. Uma projeção explícita do catálogo agora preserva as
descrições, inclusões, exclusões, condições da variação escolhida e restrições
em cada etapa. Nomes sob consulta e indisponíveis são distintos e não
recebem referência utilizável nas ferramentas. Orientações comerciais internas,
notas de profissional, fichas inativas e preços não publicados ficam fora.
O formulário permite conferir e editar as condições também pelo celular.

Passaram quatro testes de linguagem, 53 na rodada com ensaio, despacho e
jornada e dois de edição das variações repetidos em Chromium e WebKit.
Uma medição sem inferência com 150 serviços, 60 orientações de 320 caracteres e
16 mensagens ultrapassou o limite atual. Preservar o limite e o texto completo
ao verificar os cadastros grandes.

Os dois fluxos de [regressão](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53116247600)
e [distribuição](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/53116247386)
anteriores em 8c0beb1 terminaram verdes. O núcleo PostgreSQL executou 3.310
testes e a plataforma 272, ambos sem pulos. O independente confirmou as sete
correções até efc89ed. Apontou ainda revisão ao mudar plano, um alerta legado,
um retorno manual para o mesmo destino e um ensaio com intervenção entre
as empresas. Próximo comando `python -m pytest -q tests/test_tribel_channels.py
-k 'downgrade or clearing_an_identity or same_destination'` em banco descartável.

## CP38b · Conferência atual e restrição de destino

A revisão encontrou a possibilidade de salvar uma conferência antiga após
uma mensagem ou perda do módulo de conversas. Reproduzi os dois casos em
ficha provisória e definitiva. A versão da conversa, a decisão da equipe
e o acesso atual são verificados juntos. Uma recusa também protege o mesmo
número nas fichas sem vínculo da empresa. O teste abrange a recusa durante
suspensão e uma recusa herdada. Uma empresa independente continua livre.
A restrição é do destino e jamais identifica a pessoa.

O retorno automático deixou de aparecer como tarefa ou ação disponível.
A tela de histórico mantém a ação cancelada. Tarefa interna continua válida
com aviso. A edição exige encerramento explícito para um retorno bloqueado.
As primeiras execuções identificaram quatro falhas de comportamento e
premissas antigas sobre o acesso após suspensão e a quantidade de fichas
restritas. Atualizei os cenários e confirmei 117 testes em PostgreSQL,
Worker, Chromium e WebKit, inclusive uma recusa durante a conferência.
Próximo comando `TRIBEL_LAB_UPGRADE=1 python -m pytest -q
checks/livia/upgrade_v7.py` em laboratório de recuperação a frio.

## CP38c · Queda entre duas empresas

O ensaio entre a versão 9c5724c e esta agora cria um retorno pendente,
uma revisão aberta e um recibo junto de uma recusa ainda não refletida
na conversa. A empresa com esse desvio é sempre a primeira atualizada.
Interrompi depois do controle e depois da primeira empresa, com reinício
a frio do PostgreSQL e tentativa de reabrir em cada parada. Ambas foram
recusadas. No segundo reinício, uma empresa já estava em 016 e a outra
ainda em 015. A 016 encerrou a revisão, retirou a proposta e adicionou uma
única revisão à conversa. A repetição manteve até os instantes exatos.
Todas as demais tabelas de negócio, sequências e recibos preservados.

O ensaio passou duas vezes em 23 s com dados fictícios e Restic local
simulando o atestado externo. Próximo comando `python -m pytest -q
tests/test_tribel_language.py tests/test_tribel_simulation.py` no laboratório.

## CP38d · O ensaio precisa caber no atendimento

Na prova com 150 serviços, 60 orientações longas e histórico de 16
mensagens, o maior limite calculado de entrada caiu de 66.946 para 56.929,
preservando todos os valores, referências e falas. Mantive o teto de
64.000 e a conferência individual em cada fase. O ensaio mede as três
entradas com a mesma montagem do executor e exige margem antes de aprovar.
Simulações antigas perdem a validade. Cadastros grandes podem ser corrigidos
sem apagar ou cortar automaticamente os textos. Ver [ADR 0073](../decisions/0073-contexto-do-atendimento.md).

Passaram 84 casos de linguagem, despacho, configuração, operação, jornada,
ativação e contratos. Uma bateria adicional com três casos comprovou a
recusa por tamanho, a orientação apresentada no celular e a nova simulação.
Histórico extremo reteve apenas a conversa afetada, sem despesa. Ainda
precisamos de avaliação humana do modelo real. Próxima prova em laboratório
`LIVIA_CAPACITY_TEST=1 python -m pytest -q -s checks/livia/volume_v7.py`
após montar a empresa com muitos registros fictícios.

## CP38e · Troca de telefone, conferência e valor da variação

A revisão identificou um retorno que passava para o novo telefone se a
equipe corrigisse a ficha antes de abrir a fila. Reproduzi nas duas ordens.
Agora corrigir o número anula o retorno e preserva o histórico imediatamente.
Uma ação nova exige a versão atual do contato. Dez testes cobrem CRM,
Agenda, cadastro, reenvio do comando, formatação e primeira consulta da fila.

Na tela, confirmar uma identidade com nome preenchido deixou de tentar
um segundo cadastro que impedia o vínculo. A edição de preço conserva as quebras de
linha das condições. Quatro falhas reproduzidas em Chromium e WebKit,
seguidas de 24 testes focados aprovados. O ensaio também mede a maior prova
comercial e a confirmação. O caso extremo passou de 54.376 na entrada para
66.674 na redação sem histórico e foi recusado antes da aprovação. Oito
testes de contexto e simulação passaram. Uma bateria ampliada segue em
execução. Próximo comando `LIVIA_CAPACITY_TEST=1 python -m pytest -q -s
checks/livia/volume_v7.py` em PostgreSQL descartável.

## CP39a · Consultas com histórico de cinco mil visitas

A rodada ampliada anterior aprovou 147 testes. Em uma empresa fictícia
com 5.001 clientes e 5.001 visitas, consultar uma vaga antes carregava
os cadastros e o histórico duas vezes. Separei as leituras da assistente
das operações de escrita. A mediana de consulta caiu de 129,24 ms para
6,24 ms no ensaio local descrito na [decisão 0066](../decisions/0066-capacidade-de-atendimento.md).

Passaram 113 testes e mais duas comparações diretas com a Agenda completa.
Corrigi uma expectativa do próprio ensaio sobre uma sessão que atravessava
o almoço. A Agenda sempre preservou o intervalo. Os testes incluem a
última data da busca, horário fora da grade de 15 minutos, reagendamento
distante, reservas de terceiros, autorização, identidade e recibos.
A verificação periódica repetida da tela ainda demorou 374,33 ms.
Próximo comando `python -m pytest -q tests/test_tribel_surface.py -k etag`
no laboratório antes de medir a atualização incremental.

## CP39b · Conferir a grade aberta sem reconstruir o histórico

A consulta condicional relê a identidade, as permissões da coluna e as
revisões da empresa na mesma transação. O aplicativo recebe o minuto
em separado. A troca do dia, de acesso ou de uma ficha ainda substitui
a grade. Sem cache de conteúdo privado. A [decisão 0066](../decisions/0066-capacidade-de-atendimento.md)
registra a comparação de 374,33 para 25,69 ms com 5.001 fichas e visitas.

Passaram 54 testes de telas, permissões, jornada e leitura reduzida, mais
cinco verificações de atualização e o ensaio de volume. Ajustei o cenário
da herança e passei a observar o servidor de teste e a hora de fato exibida
nos dois navegadores. O ensaio de acesso alheio e versão expirada que antes
parava no primeiro erro agora verifica os três caminhos e ausência de
escritas, cobrindo um apontamento da revisão. Próximo comando
`python -m pytest -q tests/test_tribel_dispatch.py -k last_authority_grant`
no laboratório com Worker para conferir as opções perto do envio.

## CP39c · Conferir as alternativas até o envio

Reproduzi os outros dois achados da revisão. Perto do limite de 366 dias,
a busca oferecia o dia seguinte. Quando a recepção ocupava a primeira opção
durante a última autorização de envio, a resposta ainda saía no simulador.
Agora a busca e a confirmação usam o mesmo horizonte. Cada preparação
automática fica vinculada em memória ao trabalho, ao texto verificado e,
se houver alternativas ou ausência de vagas, à consulta e aos fatos
usados na redação. A conferência final sob a trava da empresa compara
as opções novamente sem chamar modelo. Se mudarem, a resposta fica retida
para a equipe. Não cria proposta nem reserva, não reenvia e não pausa
as outras conversas. Não há garantia de vaga depois do envio.

Os três casos que falharam na reprodução passaram. A reserva em outro
horário continuou permitindo a resposta. Conferi também uma remarcação
e o cancelamento que abre vaga antes da resposta negativa. A suíte local
com PostgreSQL descartável, autoridade local e provedores fictícios
passou 104 testes. Próximo comando `LIVIA_CAPACITY_TEST=1 python -m pytest -s
checks/livia/volume_v7.py` no laboratório descartável com WebKit.

## CP39d · Custo da primeira tela com histórico

Duas execuções mediram a abertura no WebKit de 390 px. Também naveguei
até uma visita antiga e outra futura. A primeira tentativa dependia de
um relógio que só aparece durante o expediente. Passei a observar o botão
Agendar e o segundo quadro da página após o login, respeitando a política
de conteúdo e a recarga da sessão. O conjunto final de três ensaios passou.
As fichas fictícias da recepção continuaram sem notas e preferências. A
[decisão 0066](../decisions/0066-capacidade-de-atendimento.md) traz os limites.
Próximo comando `python -m pytest -q tests/test_tribel_scheduler.py -k
breakdown` no laboratório com Worker. A média por etapa de cada resposta
ainda não aparece no relatório.

## CP40a · Separar as etapas da demora

O controle da Tribel e a empresa passaram a receber médias sobre a mesma
amostra completa de respostas. O tempo inclui a primeira entrada da rajada
mesmo que o mês mude antes do aceite. Registros sem cronômetro continuam
fora das médias por etapa. A [decisão 0063](../decisions/0063-distribuicao-e-medicao.md)
detalha os limites e a edição 017 de empresa.

Passaram 116 testes de despacho, custo, manutenção, armazenamento, supervisão
e recuperação, além da jornada nas duas telas e da atualização desde a
edição 015 com duas interrupções. A simulação inseriu atrasos conhecidos
individualmente e conferiu que os agregados não levavam texto ao controle.
A exibição de tempos menores que um centésimo foi refinada após a captura.
O ensaio associado ao consentimento e a nova revisão de concorrência seguem
à parte. Próximo comando `python -m pytest -q tests/test_tribel_channels.py
-k 'stop or opt_out or suspension_receives'` no laboratório descartável.

## CP40b · Interrupção de contato em mensagem composta

Nove falhas reproduzidas, incluindo agradecimento separado do comando de
parada, variação de espaços e evento tardio. Uma verificação comum atende
canal, CRM, retomada e retornos. A conferência em atualização V7 lê só
mensagens de clientes. A migração mantém as revogações do diário e
considera também o histórico de entrada. Não interpreta falas de terceiros
como autorização ou pedido de retomada.

Passaram 15 verificações direcionadas, 177 testes dos canais e CRM,
três ensaios de importação e duas verificações entre linhas. No ensaio do
banco congelado usei a inspeção de manutenção após uma leitura comum ser
recusada como previsto. Corrigi o preparo de uma conversa na segunda linha.
A atualização entre versões também passou com essa conferência. Próximo
comando `python -m pytest -q tests/test_tribel_dispatch.py -k
'last_authority or window_must'` no laboratório. A revisão ainda apontou
a versão da visita original, o prazo no envio e duas leituras concorrentes
da tela.

## CP40c · Visita original e prazo durante a última leitura

As opções para depois de amanhã podiam continuar iguais depois que a equipe
moveu o horário de amanhã. Reproduzi isso e a troca apenas da versão original.
Também consegui atrasar a leitura até o vencimento da autorização e da janela
do contato. Nos quatro casos anteriores a resposta teria saído. Agora os
quatro ficam retidos. Os identificadores e versões de consulta ficam fora
do texto enviado ao modelo. A [decisão 0062](../decisions/0062-ensaio-e-confirmacao.md)
descreve a comparação e os limites.

Passaram 11 provas iniciais, três com bloqueio e relógio da equipe e
95 testes incluindo a redação livre, agendamento, alternativas e autorização.
Não houve uso pago. Próximo comando `python -m pytest -q
tests/test_tribel_surface.py -k previous_calendar_reader` nas telas localizadas.

## CP40d · Visita anterior da tela não libera a leitura seguinte

Reproduzi no Chromium e no WebKit uma terceira requisição indevida após
sair e voltar à Agenda com a consulta anterior pendente. Cada leitura
agora tem uma sequência própria. Uma resposta antiga não redesenha a
tela nem libera o controle da nova leitura. A gravação invalida a leitura
anterior. Passaram as quatro verificações de concorrência, mudança real
de visita e relógio nos dois navegadores após as duas reproduções com falha.

Continuam em laboratório a regressão das telas e a recuperação. Próximo
comando `python -I checks/livia/package_v7.py` na revisão integrada antes
de repetir as provas de capacidade, Linux e PostgreSQL. Sem promoção.

## CP41a · Recusa composta e ativação com histórico maior

A revisão de `aa5cc25` mostrou uma recusa em três linhas que o código
antigo perdia e uma ativação que parava na centésima recusa. Reproduzi
ambas. Agora o reconhecimento aceita o pedido completo entre saudações e
despedidas, conserva a negação através das quebras e limita a busca à
extensão das expressões previstas. A próxima passagem pelo lote mantém
o canal fechado até conferir todas as recusas e a autorização atual.

Passaram vinte verificações de entrada e histórico, três de migração
fictícia e a ativação com 101 recusas. O primeiro lote deixa uma pendente
e o segundo pode ativar. Nenhum envio. Seguem locais os ajustes de relógio
e o ensaio de confirmação em escala. Próximo comando `python -m pytest -q
tests/test_tribel_dispatch.py -k expiry_after_review` em banco descartável.

## CP41b · Hora do aceite, competência e reagrupamento

O relógio media até a gravação posterior à resposta do provedor. Reproduzi
com espera artificial de 80 ms. A edição 018 registra o instante validado
antes dessa espera. O mês dos envios parte do aceite mesmo com preparação
anterior. Respostas antigas ainda são contadas, sem inventar precisão.
Quando a empresa descarta uma geração para reunir mensagens, considerar
o lote inteiro no tempo total e excluí-lo da decomposição por etapa.

Passaram três verificações do relógio, quatro com reagrupamento, 137
testes de integração na primeira correção e a atualização interrompida de
015 para 018. Outras 61 provas de navegador passaram antes do ajuste de
data da leitura concorrente. A data agora é amanhã, com mais duas provas
em Chromium e WebKit. Seguem locais os limites durante a gravação e a
carga de reservas. Próximo comando `python -m pytest -q
tests/test_tribel_dispatch.py -k expiry_after_review` em banco descartável.

## CP41c · Prazo até o fim do preparo de uma confirmação

A janela do atendimento, a autorização da empresa e a proposta podiam
expirar durante a releitura ou lançamento. Reproduzi quatro falhas com
visita indevida. Revalidar os prazos na transação, inclusive após a última
leitura de contexto. Em caso de vencimento detectado, desfazer visita,
ficha e registro da ação, sem resposta de confirmação.

Passaram os quatro casos, o vencimento após a prova final e mais quatro
verificações de controle. A intenção anteriormente autorizada e já enviada
não volta à fila. Prosseguem a regressão integrada e o ensaio em cem
empresas, sem dados reais. Próximo comando no laboratório isolado
`LIVIA_CAPACITY_TEST=1 TRIBEL_LAB_COUNT=100 python -m pytest -s -q
checks/livia/booking_v7.py` com os requisitos de PostgreSQL local e Worker
da seção de capacidade. O ensaio continua local até a validação.

## CP41d · Comando independente após uma negativa

Uma segunda revisão encontrou a regressão “Já respondi que não” seguida
de “STOP”. A negação anterior agora só delimita uma continuação verbal,
sem cancelar uma ordem independente. Reproduzi o problema e passei por
43 casos focados, incluindo recuperação do histórico, conflitos de
identidade, negações e as 512 distribuições de quebras entre dez palavras
de um pedido. A expressão continua limitada a comandos reconhecidos,
sem prometer interpretação universal de linguagem natural.

A integração anterior passou em 176 testes e os prazos no formato final
em nove. Seguem em trabalho o ensaio de reservas e a medição por operação.
Próximo comando `LIVIA_CAPACITY_TEST=1 TRIBEL_LAB_COUNT=10 python -m pytest
-q -s checks/livia/booking_v7.py` só no banco efêmero com Worker local.

## CP42 · Cem propostas com repetição, disputa e interrupção

Dois ensaios com dez empresas e dois com cem passaram. O segundo de dez
e ambos de cem usam contas restritas de recepção. Em cada lote de cem,
80 reservas automáticas, dez conflitos retidos e dez recusas preservadas.
As duas ondas de cada lote repetiram cada evento. Sem duplicação ou
divergência nos destinatários, preços, visitas, saldos e recibos verificados.
Com oito vagas e entrada a cada segundo, atraso artificial de 1,5 s por
chamada, P95 de 7,06 s e 5,56 s nos dois turnos. Sob rajada, 12,43 s e
8,83 s mesmo sem atraso injetado. Ver ADR 0066. Não projetar para a VPS.

A integração contínua passa a exigir um grupo de dez no trabalho V7.
Sem garantia de desempenho no executor compartilhado. Em curso a
separação dos tipos de resposta. Próximo comando `python -m pytest -q
tests/test_tribel_scheduler.py -k slow_warning` no laboratório.

## CP43 · Medir as respostas usuais sem misturar as operações

A classificação local na edição 019 distingue conversa e informações,
consulta ou proposta e decisão da cliente. O tempo total permanece
visível, inclusive histórico com aceite conhecido e sem categoria.
O painel de cada empresa e o da Tribel mostram quantidades e tempos
por grupo. A operação não adiciona texto à administração nem muda a
fala do modelo. O aviso para vinte ou mais respostas usa a fração
exata abaixo de oito segundos, eliminando o falso aviso reproduzido
em 7.999.999 microssegundos com P95 arredondado.

Após quatro falhas de referência, passaram os quatro casos, a recusa
seguida de preço, as duas jornadas Chromium e WebKit com a terceira
sessão administrativa, o ensaio de dez empresas e a atualização com
duas interrupções de 015 até 019. A conferência dos dois perfis Compose
e a compilação sem publicação do Worker passaram. Continuam regressões,
recuperação, revisão externa do código e revalidação no Linux.

Próximos comandos na branch autorizada, sem segredos ou instalação real,
`gh workflow run agenda-release.yml --ref codex/tribel-fundacao` e
`gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao`.
Não promover ou migrar com base somente nesses ensaios.

## CP44a · Negação após normalizar o pedido inteiro

Revisão de `416cb55`. Reproduzi onze falhas no grupo ampliado, inclusive
“Não” seguido de “Por favor, STOP” e “Peço que não” seguido de “pare de
me enviar mensagens”. A interpretação agora considera a expressão inteira
após remover as cortesias. Confere uma possível continuação verbal mesmo
quando a cortesia está em linhas próprias. A regra determinística cobre
somente comandos conhecidos. Não há inferência de intenção livre.

Passaram 57 provas de comandos, negativos, conflitos e atualização, com
duas séries de 512 partições do pedido. A revisão integrada também passou
em 83 testes, 15 de recuperação e uma transferência a frio. O ensaio de
reservas ainda precisa verificar os campos de cada lançamento, o observador,
a tomada da vaga durante a confirmação e o limiar exato nos testes de carga.
Próximo comando em banco e Worker descartáveis `TRIBEL_LAB_COUNT=20
LIVIA_CAPACITY_TEST=1 python -m pytest -q -s checks/livia/booking_v7.py`.

## CP44b · Disputa durante a confirmação e prova do observador

A verificação ampliada confronta cada visita com a respectiva proposta
ou com o recibo da recepção e os indicadores do controle com cada banco.
O teste induz indisponibilidade durante uma varredura. Exige aviso,
cobertura incompleta, recuperação e nova leitura de todas as contas.
Os limiares em segundos usam a amostra original, antes da formatação.

Passaram duas provas com 20 empresas, cinco verificações focadas e duas
rodadas com 100 empresas, 200 repetições e 470 chamadas simuladas por
rodada. A recepção tomou cinco vagas antes da confirmação e cinco durante
o parecer. Nenhuma disputa gerou segunda visita ou resposta automática.
Com intervalo de 500 ms, o P95 de proposta variou de 14,72 s com oito
execuções a 7,08 s com dez. Não aplicar a configuração na VPS. Ver ADR
0066. Seguem as provas de distribuição e de concentração e o ciclo
completo da visita com `python -m pytest -q tests/test_tribel_visit_cycle.py`
no laboratório descartável com o Worker local.

## CP45 · Uma visita do primeiro pedido ao cancelamento

Dez eventos de uma cliente fictícia em oito turnos. O canal local repetiu
as entradas, os recibos de leitura e depois todos os pedidos de trás para
frente. Uma ficha, uma visita, quatro mudanças no histórico. Horário e
preço do serviço mantido conferidos após a retirada parcial. No final,
nenhum horário ainda ocupado, oito respostas lidas, vinte consultas
simuladas e conciliação entre relatório, painel e autoridade. Teste passou
em PostgreSQL e Worker locais. Ver a relação de casos em docs/evals/V7.
A regressão Linux anterior é de `416cb55`. Pedir revisão da diferença
desde esse ponto, concluir ensaios e repetir `gh workflow run
telnyx-offline.yml --ref codex/tribel-fundacao` na candidata final.
Sem alteração da operação real.

## CP46 · Pedido de interrupção repartido entre mensagens

A revisão independente de `457d03e` não encontrou impedimento estático.
Em teste adicional consegui manter uma conversa automática com “Não
quero mais” seguido de “receber mensagens”. A leitura do evento agora
considera uma continuação explícita em mensagens consecutivas do mesmo
contato. A origem anterior e a manutenção em V7 repetem a conferência
com as evidências disponíveis. A empresa suspensa continua sem gravar
fragmentos. Limites descritos na ADR 0061. Uma simulação histórica usou
inicialmente o ID da mensagem no provedor no lugar do wamid. Corrigi a montagem
para usar o identificador estável e confirmei a alteração das cinco linhas.

Passaram 68 provas focadas, inclusive as 512 divisões da expressão entre
eventos, o bloqueio antes da primeira chamada e a recusa na conferência
final de envio. Três ensaios passaram na migração, incluindo o reconhecimento
após importação sem registro anterior da recusa no diário. Na base anterior
os cenários de carga com supervisão e captura simultâneas passaram em cinco
provas, P95 de 5,53 s em 100 conversas simples. Com 24 contatos na mesma
linha o P95 dessa empresa foi de 74,65 s e das outras 99 foi de 5,57 s.
Dois testes de distribuição passaram. Uma empresa por vez em cada executor
não garante o prazo por número.

Verificar a diferença desta revisão, concluir carga em ritmo de uma chegada
por segundo e repetir a validação Linux e PostgreSQL em dados fictícios.
Próximo comando em laboratório `LIVIA_CAPACITY_TEST=1 TRIBEL_LAB_COUNT=100
TRIBEL_LAB_WORKERS=8 TRIBEL_LAB_MODEL_MS=1500 TRIBEL_LAB_INTERVAL_MS=1000
python -m pytest -q -s checks/livia/booking_v7.py`. Sem ação em campo.

## CP47 · Atualização executável para conversas antigas

A revisão de `8febe4b` mostrou que o esquema 019 não abria uma transição
para a mesma revisão. Também reproduzi uma recusa indevida após a segunda
devolução da mesma conversa. Os dois eventos já estavam do mesmo lado
do último marcador. A edição 020 identifica a migração e conserva o
marcador de cada nova entrada. Uma ordem inteira não depende de marcador.
Limites do histórico anterior documentados na ADR 0068 e no guia da
operação. Substituí o caso anterior ao vínculo do canal por uma prova com
dois registros gravados e horários controlados nos limites dos dois relógios.

Passaram 56 testes focados, 44 de manutenção, armazenamento e recuperação
e os dois caminhos completos de atualização. As origens 015 e 019 vieram
de commits locais exatos. Interrupção após o controle e após uma empresa,
reinício do PostgreSQL, conferência da recusa, repetição e entrada de uma
terceira empresa em cada prova. Custódia marcada como externa somente no
laboratório com repositório local. Nova rodada do fluxo de reserva com
cinco disputas durante a confirmação, uma entrada por segundo e oito
executores, P95 de 7,06 s e 5,53 s. Todas as 180 respostas simuladas abaixo
de oito segundos.

Pedir nova leitura independente e conferir restauração e migração com
o esquema 020. Para repetir o ensaio de versões em laboratório isolado
`PYTHONPATH=src:tests:checks/livia LIVIA_PG_TEST=1 LIVIA_COMPOSE=0
LIVIA_RESTORE_TEST=1 TRIBEL_LAB_UPGRADE=1 python -m pytest -q -s
checks/livia/upgrade_v7.py`. O RJ permanece em sua revisão de operação.

## CP47b · Provas de atualização e recuperação da candidata

A revisão independente de `c755102` encerrou os três apontamentos. Na
montagem da edição 019, fixei ambos os relógios dos dois eventos de
teste para evitar que a suspensão da máquina mudasse a entrada. Nenhuma
mudança de execução da plataforma após o parecer. Passaram novamente as
atualizações das duas edições com duas interrupções e retomada. Na 020
passaram 15 provas de custódia e restauração, a transferência a frio,
12 verificações de distribuição, a leitura dos dois perfis de 15 serviços
e a compilação do Worker sem publicação.

Em 100 empresas e 101 bancos, cópia local de 4.851.924 bytes em 9,522 s
e restauração com conferência de 9.036 linhas. Foram 45,355 s na etapa
de recuperação e 56,359 s ao incluir parada, preparação, reinício e
verificação. Não houve cópia externa, retomada de mensagens ou operação
com dados reais.

Próximos comandos na branch exclusiva para conferir a candidata no Linux
`gh workflow run agenda-release.yml --ref codex/tribel-fundacao` e
`gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao`.
Confrontar os dois SHA e conferir todos os trabalhos. A implantação
continua condicionada aos critérios de campo da especificação V7.

## CP48 · Conferência de expediente na configuração da equipe

Em homologação fictícia, o perfil da empresa e o horário sugerido da
profissional podiam divergir. A ficha de gestão mostra o horário divulgado
como referência, sem converter texto livre em disponibilidade. O validador
da grade da gestão acompanha a revisão das configurações. O perfil somente
Agenda não recebe o campo. No laboratório, 53 testes de workspace, jornada,
avisos, comercial e armazenamento passaram, assim como três de ETag.
Houve um timeout de WebKit ao adiar pendência na rodada anterior. Na repetição
dos módulos de atendimento e configuração passaram os 35 casos.
Próximo comando em cópia descartável preparada com PostgreSQL, Playwright
e Worker locais, incluindo as telas da revisão visual ainda pendente
`python -m pytest -ra tests/test_tribel_surface.py tests/test_tribel_journey.py`.
Sem ações de produção.

## CP49 · Sistema e Agenda para nova avaliação visual

Isaac aprovou o sentido geral da Fundação e manteve a homologação visual
pendente. Esta revisão parte de `b15994d`. Atualiza o login, a navegação por
perfil, o painel de primeiros passos e de operação, a Agenda, Clientes,
Conversas, Pendências, Funil e Relatórios. A arte vetorial e os estilos
são locais e entram no pacote versionado da PWA. O menu recolhe e aceita
busca por teclado, termos cotidianos e nomes sem acento. No celular há
atalhos para a rotina e um menu com as demais páginas autorizadas.

A grade mantém a divisão por profissional, intervalos, hora corrente e
estados das visitas. O painel e o mês usam o dia da empresa. O relatório
conta uma visita com vários serviços uma vez, exclui faltas e cancelamentos
e abre a data escolhida na Agenda. Só a V7 habilita esse atalho. As novas
contagens diárias ficam fora da resposta sem o módulo de agenda. A máscara
brasileira funciona ao digitar ou colar e preserva telefones internacionais
explícitos ao reabrir a ficha. A configuração por conversa continua futura.

Em rodadas locais com dados fictícios, PostgreSQL descartável, Chromium,
WebKit e Worker local, passaram 41 casos de atendimento, configuração e
administração, 50 de interface, jornada, workspace, custos, casos e Agenda
e 16 de regressão do piloto e monitoramento. A primeira asserção do dia
no celular falhou por procurar o número no título mensal. A correção
confere a data selecionada na faixa semanal. Quatro casos de busca,
máscara e navegação pelo mês passaram novamente após os últimos ajustes.
Ruff, sintaxe dos módulos JS e comparação das telas em desktop e celular
conferidos. As capturas sintéticas e a demonstração permanecem locais.

A aprovação visual continua com Isaac. Nenhuma mudança na instalação do RJ,
no canal real ou nas aprovações de campo. Falta validar a candidata no Linux
antes de qualquer liberação. Próximo comando para reproduzir a homologação
em cópia descartável preparada com o PostgreSQL, Playwright e Worker locais
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 LIVIA_WORKER_TEST=1 python -m pytest -ra tests/test_tribel_surface.py tests/test_tribel_journey.py tests/test_tribel_workspace.py tests/test_tribel_care_ui.py tests/test_tribel_setup_ui.py tests/test_tribel_admin_ui.py`.

## CP50 · Início e Agenda após aprovação da proposta

Na branch exclusiva codex/tribel-fundacao, base 55c67b3, o Início de rotina
reúne pedidos de hoje agrupados por pessoa, conversas recentes e próximos
serviços. Atualiza a cada minuto com a janela visível. O primeiro acesso
mantém a preparação. A navegação principal tem até cinco destinos conforme
permissões. Relatórios ficam no Início, Funil em Clientes e ajustes na conta.
A Agenda reutiliza a grade do piloto e a navegação mensal em telas largas.
A recepção permanece sem acesso às novas consultas do Início.

No laboratório local, 33 de 34 casos de superfície, jornadas e workspace
passaram de início. O WebKit encontrou a barra móvel com área nula e a
inspeção mostrou rótulos ocultos. Corrigido o contêiner, passaram as duas
variantes de primeiro acesso. Os 41 casos de configuração, atendimento e
administração passaram. Passaram também os dois novos casos de rotina em
Chromium e WebKit e a regressão de permissões ampliada. Repetição final
de cinco casos de ativos, entrada e rotina passou. Ruff e sintaxe JS passaram
após ajuste de importação e quebra da lista de ativos. Em ensaios sintéticos
locais conferi ainda os atalhos de visita e conversa e a largura da página
em 320 e 764 px. Demonstração local autenticada em empresa fictícia.

Pendente avaliação de Isaac da versão funcional e validação Linux antes de
liberação. A leitura do dia ainda usa o snapshot da agenda antes de reduzir
a resposta. Medir o custo com bases maiores. Sem deploy ou envio real.
Próximo comando na cópia descartável com dependências locais preparadas

`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 LIVIA_WORKER_TEST=1 python -m pytest -ra tests/test_tribel_surface.py tests/test_tribel_journey.py tests/test_tribel_workspace.py tests/test_tribel_care_ui.py tests/test_tribel_setup_ui.py tests/test_tribel_admin_ui.py`.

## CP51 · Entrada verde do piloto

CP50 ainda sobrepunha o acesso do piloto com o tema roxo do CP49. Removi
o fundo decorativo e as sobreposições da entrada, alinhei a escolha da empresa
ao verde e incluí verificações da cor da marca e dos botões em Chromium e
WebKit. Login, código, instalação e criação continuam com o fluxo da Fundação.
O laboratório descartável só entrega códigos locais. A API omite a opção Google
sem cliente configurado. Os oito testes de login passaram, incluindo Google
com chaves fictícias. Três casos de superfície passaram antes e depois das
asserções de cor. Ruff, sintaxe JS e inspeção das telas passaram.

Pendente validar Google com cliente de homologação, origem autorizada e
identidade de teste. Não reutilizar credenciais do RJ. Nenhum deploy.
Próximo comando no laboratório preparado

`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_login.py tests/test_tribel_surface.py -k 'google or first_access_and_pwa'`.

## CP52 · Exceção de recuperação do primeiro piloto

O titular decidiu migrar o piloto sem backup, inclusive para permitir a
solicitação de ativação do canal original sob o teto anterior. A decisão não
se estende a outras empresas ou a atualizações de estrutura. Risco aceito de
perda das escritas posteriores à troca. A origem congelada não as contém.
A implementação não fabrica recibos nem silencia os alertas de recuperação.

A exceção exige um arquivo privado pilot-risk.json na raiz do estado da
aplicação, com assinatura independente da chave de migração. Só a impressão
da chave pública está no código. Vincula instalação, empresa, recibo integral,
linha e prova da origem da prévia. Exige teto importado de até 30 milhões
de milionésimos de real. Para o corte vale por até uma hora, para admitir
um pedido de ativação por até 31 dias. Não altera o vencimento da concessão
do canal. A remoção encerra a exceção para novos pedidos. Mantidas a prévia
pela titular, a decisão de corte, a validação do número, a autorização remota,
a conciliação, o saldo e a proteção contra repetições.

O pacote CP51 passou os dois trabalhos Linux de distribuição. Em PostgreSQL
descartável, um caso inicial e três casos após separar a chave passaram,
incluindo negação de outra chave e vínculos divergentes, retirada do arquivo,
retorno e contatos sem reenvio. Ruff e diff conferidos. Pendente Linux desta
revisão e passagem de campo. Não houve interrupção, envio nem mudança de dados
nessa etapa. Próximo comando na branch exclusiva
`gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.

## CP53 · Piloto sem cobrança

O titular escolheu o piloto gratuito, com o limite de IA preservado. O termo
assinado do CP52 foi substituído por um escopo explícito de piloto gratuito.
Na mesma transação da promoção conferida, somente com esse termo válido, cria
o plano reservado sem mensalidade e ativa a empresa sem emitir fatura. Não
está disponível à venda. Suspender continua possível. A retomada não cria
fatura nem concessão de envio. A migração comum continua em demonstração.
O pedido da empresa e a decisão independente do canal continuam necessários.

Passaram três casos locais em PostgreSQL cobrindo a migração comum, o piloto
gratuito com virada sem faturas e a assinatura paga com recibos e retomada.
Ruff e diff sem erros. Pacote Linux anterior validado, novo destino ainda vazio
e congelado em infraestrutura separada. Sem alteração de tráfego até aqui.
Pendentes distribuição desta revisão, conferência pela titular, corte,
simulação e validação do canal. Próximo comando em branch exclusiva
`gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.

## CP54 · Espera do navegador sintético

Na suíte Linux de fad2354, o WebKit tentou procurar Conversas no modal antes
da montagem da navegação. Foram 384 êxitos e uma falha de tempo. A prova
isolada em PostgreSQL e WebKit passou localmente antes e depois de aguardar
o menu montado. O ensaio ainda exige retenção da conversa e ausência de
envio. Mudança exclusiva do auxiliar de teste, sem alteração do pacote.

Distribuição Linux e transferência sintética da candidata fdc9971 passaram
na execução 53160308686. Revisão independente estática de CP52 e CP53 sem
bloqueio intrínseco. A verificação do número exige coordenação e conferência
dos eventos pois o estado aguardando código não processa conversas comuns.
A suíte longa ainda está em execução. Repetir com o ajuste do auxiliar via
`gh workflow run telnyx-offline.yml --ref codex/tribel-fundacao`.

### CP55 — Histórico pessoal encerrado

O leitor recusou uma origem com arquivos pessoais encerrados. A tentativa
parou antes da importação e a operação anterior foi retomada. O leitor agora
exige o vínculo do canal restaurado, ausência de persona ativa e marcas
válidas do diário autenticado. Apenas as marcas de repetição passam para
os recibos, protegidas por chave e empresa. Nenhuma conversa pessoal é
reaberta. Permanecem os controles de pausa, incerteza, saldo e revogação.

Ruff e quatro casos sintéticos em PostgreSQL passaram, incluindo recusa de
vínculo divergente e repetição com novo evento. Leitura isolada passou.
Ainda falta ensaiar a transferência integral e obter conferência da titular.
Próximo comando: `gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.

### CP56 — Administração em navegador pessoal

CP55 passou no pacote Linux 53161862870. A passagem após a prévia exige a
titular. O vínculo do administrador com o antigo alias operacional deve ser
conferido em importações. Não consolidar endereços de terceiros por padrão.

A chave passa a ser opcional no retorno de um navegador marcado pelo
administrador. Só a apresentação da chave permite cadastrar o navegador.
O prazo fixo de 30 dias não estende as sessões. O cookie não serve como
token da API. A troca da chave invalida os vínculos e o titular pode retirar
a confiança de todos os navegadores no painel. Sem mudança de esquema.

Passaram três casos isolados de autenticação, o fluxo de entrada, saída,
retorno e revogação em Chromium, Ruff, formatação JS e análise sintática.
A regressão ampliada do painel está em execução. Risco residual de dispositivo
compartilhado, com opção desmarcada por padrão. Próximo comando para o pacote
`gh workflow run agenda-release.yml --ref codex/tribel-fundacao`.

### CP57 — Conversa permanente adiada

Ideia 002 registrada em `docs/funcionalidades-futuras/README.md`. A proposta
de primeiro acesso segue em planejamento. Não há alteração de produto,
produção ou cadastro neste checkpoint. A conversa permanente permanece
fora do escopo. Conferidos numeração única e `git diff --cached --check`.
Próximo comando para consultar o registro
`git show HEAD:docs/funcionalidades-futuras/README.md`.

## CP58 · Primeiro acesso conversacional em homologação isolada

Branch exclusiva codex/tribel-fundacao sobre 7cea94f. Implementada a
transição da identidade verificada para o guia de beleza, conferência,
cadastro sandbox, gravação de equipe e catálogo, ensaio e Início.
Ativação só por injeção explícita em create_app. O processo padrão segue
sem o guia. Não houve publicação no RJ, alteração do canal nem envio a clientes.

O laboratório usa PostgreSQL próprio e uma pasta privada separada por
instalação para os rascunhos SQLite. O identificador vem da sessão.
A aprovação remove o rascunho. A aplicação confere titular, empresa,
estado e recibo. O adaptador estruturado recebe um transporte de bytes
autorizado pelo operador. Nenhuma chave vai para a interface. O executor
privado restringe o ensaio a dados fictícios e reserva uma chamada antes
de cada envio, inclusive falhas. O orçamento é separado do atendimento.
O botão de laboratório depende de um executor exclusivo de loopback,
que cria outra identidade sintética e verifica um código na memória.
As rotas públicas usuais não oferecem esse atalho.

Verificação em Chromium e WebKit com o modelo real e dados sintéticos,
incluindo alteração de preço, intervalo, recarga, revisão e Início.
A resposta inválida no primeiro teste de correção preservou a revisão.
O adaptador passou a exigir esquema estrito. Corrigida referência antiga
na animação. O teste de reentrada passou a usar a saída do espaço para
respeitar o intervalo de envio de códigos. Regressões focadas do login,
superfície e ensaio passaram, além do teste do navegador por e-mail local.
A simulação posterior à conversa é o ensaio transacional da V7, sem
reserva persistente ou aprovação automática. Não certifica linguagem ao vivo
no canal. Google real não foi conectado ao laboratório.

Pendências antes de produção incluem retenção e limpeza dos rascunhos
abandonados, recuperação entre a criação da empresa e a vinculação do
rascunho em caso de queda, escala individual, custos e avaliação humana.
Não reutilizar a ponte privada ou o botão de laboratório em produção.
Próximo comando em cluster descartável com caixa sintética
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py`.

## CP59 · Catálogo parcial no primeiro acesso

Sobre 1aff7bd, somente homologação. O modelo recebe valores em reais. O servidor
valida a precisão e converte para centavos. O rascunho conserva serviços incompletos
e o resumo identifica campos ausentes. A Agenda continua exigindo preço, duração
e vínculo válido. Correções de especialidade prevalecem sobre suposições do chat.

Falha reproduzida com catálogo fictício. O modelo descartava itens incompletos,
pedia conversão ou copiava preços para durações. A mudança de duração agora exige
trecho da fala atual com indício de tempo ou resposta numérica a pergunta de duração.
É uma proteção parcial. O modelo ainda interpreta a ordem, o significado do trecho
e os vínculos sugeridos. Conferir o resumo antes da criação. Escalas diferentes,
remoções ambíguas e catálogos grandes precisam de mais avaliação. Mantidas as
pendências do CP58. Nenhuma alteração de canal ou produção.

Seis testes do guia passaram, incluindo precisão, edição, omissão, exclusão e
separação entre preços e tempos. Ruff, sintaxe JS e diff limpos. Ensaio com IA
na instalação isolada em WebKit móvel passou por conta nova, catálogo de três
itens, recarga, correção, durações em ordem, perfil, resumo, simulação e início.
Ensaio separado recuperou preços de histórico sintético sem itens no rascunho.
Sem transcrições ou credenciais no repositório. Próximo passo é revisão humana.
Repetição local sem API em cluster descartável com caixa sintética
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py`.

## CP60 · Perguntas, correções e respostas curtas

Base 24a7fc3, homologação isolada. A consulta identificada pelo modelo preserva
o rascunho. A pergunta de tempos segue a ordem dos serviços pendentes. Uma
lista inequívoca de minutos e o aceite curto da proposta padrão são resolvidos
localmente na etapa correspondente. O lápis do resumo ajuda a redigir uma
correção sem enviar nada. O transporte corta pares antigos apenas quando
precisa caber no limite, preservando a mensagem atual e os fatos estruturados.

Falhas de ensaio incluíram perfil escolhido pelo modelo, resposta que alegava
ter salvo uma preferência sem evidência reconhecida e preço entre parênteses
interpretado como tempo. Adicionados controles de evidência e reconhecimento
local de preço e de pedido explícito para só responder. A classificação de
intenção, omissões e preferências em linguagem livre seguem sujeitas a erro.
Conferir o resumo, especialmente em mudanças de equipe e regras de atendimento.
Mantidas as demais pendências do CP58. Sem alterações de produção.

Nove testes passaram. Ruff, JS e diff limpos. Em WebKit móvel com IA real e
conta fictícia, a sequência de três tempos sobreviveu à correção de um preço
com centavos pelo resumo. Profissionais preservadas, simulação aprovada na
conta de teste e painel aberto. Também houve ensaio separado de hipótese de
preço sem alterar o cadastro. Próxima etapa é revisão humana. Para reproduzir
sem API em cluster descartável com caixa sintética, executar
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py`.

## CP61 · Serviços na própria mensagem do primeiro acesso

Base 07b1d00. A primeira opção com janela, categorias e importação separada foi
descartada. A conversa oferece três sugestões editáveis diretamente abaixo da
pergunta, com preço e tempo em minutos. Linhas sugeridas intocadas ficam fora.
Continuar grava o rascunho por revisão sem chamar o modelo. Colar células com
tabulação aceita nome, preço, minutos e opcionalmente profissionais por vírgula.
O navegador sugere profissional único ou de especialidade compatível.
Conferir o resumo e as atribuições antes de criar a empresa.

O limite do documento compartilhado passou de 150 para 300 serviços e o guia
de 30 para 300. O limite HTTP de 256 KiB continua valendo. Acima de 12 itens,
a conversa recebe a contagem e o estado de conclusão em vez da lista estruturada.
Editar diretamente pelas linhas em Serviços. A gravação ocorre ao continuar
ou enviar uma mensagem. Recarregar antes disso pode perder alterações.
O ensaio de volume não certifica a operação do WhatsApp com catálogos grandes.
Nenhum deploy de produção. Permanecem as pendências do CP58.

Doze testes passaram, incluindo criação com 300 serviços sintéticos, isolamento,
revisão concorrente, recarga, sugestões não selecionadas, colagem e ativos da PWA.
Percursos sintéticos móveis no WebKit e desktop no Chromium chegaram ao painel.
Ruff, sintaxe JS e diff verificados. Próximo passo é revisão humana.
Em cluster descartável com caixa sintética, repetir com
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py tests/test_tribel_surface.py::test_closed_asset_list_cache_and_google_frame`.

## CP62 · Equipe e horários dentro da conversa

Base a46c8c6, homologação local. Campos de nome e especialidade, seleção dos
dias, expediente comum e intervalo opcional aparecem na mensagem da Lívia.
O exemplo começa com salão e cidade para passar por todas as etapas. As etapas
já informadas podem ser revisitadas pelo checklist. Salvar o formulário usa a
revisão do rascunho e dispensa chamada ao modelo. Alterar um nome pelo formulário
preserva os vínculos daquela pessoa. Remover uma pessoa exige rever serviços
que ficaram sem responsável. Sugestões editáveis de 09h a 18h e pausa de 12h
a 13h quando solicitada. Nenhum dia pré-selecionado em novo expediente.
Não contempla escalas individuais. Mantidas as pendências do CP58.

A introdução sobrepõe entrada e saída das frases e dissolve a abertura junto
à assinatura da assistente. Mantidas a opção de pular e a redução de movimento.
Em Chromium a hora nativa usava AM/PM, corrigida para relógio de 24 horas.
Quinze testes passaram, incluindo WebKit móvel e Chromium, edição, vínculos,
intervalo e recarga. Percursos sintéticos com animação até o painel usaram
modelo simulado. Ruff, JS e diff limpos. Ativos verificados no servidor de
homologação. Próximo passo é avaliação humana da apresentação e dos formulários.
Repetição local com dados sintéticos e cluster descartável
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py tests/test_tribel_surface.py::test_closed_asset_list_cache_and_google_frame`.

## CP63 · Limite de IA no primeiro acesso

A prévia confundia o fim da cota com uma falha temporária. Ao receber HTTP 402,
a conversa agora preserva o texto e oferece somente o retorno à edição.
Na homologação privada, o controle por consumo substituiu o limite fixo de
chamadas e foi corrigida a localização do arquivo de verificação do servidor.
Essa configuração permanece fora do repositório.

Passaram 14 testes do guia, incluindo a preservação da mensagem em Chromium
e WebKit móvel, além de Ruff e sintaxe JS. Duas mensagens sintéticas seguidas
com modelo real avançaram de salão para equipe e horários. Pendente nova
avaliação humana. Sem alteração em produção. Repetir em ambiente isolado com
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py`.

## CP64 · Personalidade por conversa e ficha do salão

Atendimento começa com texto livre. Adjetivos opcionais na caixa apenas
completam a frase. Nome e estilo ficam no rascunho enquanto a pessoa escolhe
a permissão. Avançar sem defini-la segue em modo rascunho para revisão humana.
Personalização isolada não reescreve equipe nem catálogo. A ficha separa
profissional, duração, preço, estilo e permissão, com edição por seção.

O primeiro ensaio repetiu a pergunta e confundiu uma instrução com dúvida.
Após a correção, ensaios sintéticos com IA real preservaram nome e estilo,
aceitaram correções e chegaram à simulação em WebKit móvel. Conferidos os
balões também em Chromium. 16 testes passaram, além de Ruff, JS e diff.
Sem mudança de modelo ou publicação em produção. Pendente avaliação humana.
Repetir em laboratório isolado com
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py tests/test_tribel_surface.py::test_closed_asset_list_cache_and_google_frame`.

## CP65 · Conversar sem agendar

A validação descartava escolhas de autonomia expressas como conversa em vez
de resposta a dúvidas. Instruções inequívocas seguem direto à revisão. Para
paráfrases o guia usa a intenção e o trecho da mensagem. Perguntas hipotéticas
sobre a permissão não alteram a escolha. Mantidos nome, estilo e catálogo.
A ficha indica que a equipe assume os agendamentos.

Na prévia fictícia, ambas as frases diretas chegaram à revisão e duas
paráfrases com modelo real preservaram o perfil. A hipótese ficou sem efeito.
Repetir no laboratório isolado com
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py tests/test_tribel_surface.py::test_closed_asset_list_cache_and_google_frame`.
Os 17 casos passaram em dois lotes após timeout ao abrir o WebKit móvel.
Ruff, JS e diff limpos. Pendente avaliação humana. Produção inalterada.

## CP66 · Interpretação e redação separadas no primeiro acesso

A conversa por texto da homologação usa GPT-5.4 mini. O primeiro pedido
interpreta a alteração e o segundo escreve a partir da ficha validada.
O redator não pode fornecer mudanças de estado. A aplicação valida dados,
evidência da escolha de autonomia, vínculos e revisão explícita antes de criar
a empresa. Erro de validação admite uma correção por etapa. Falha do turno
não persiste resultado parcial. Mantidos controles dos formulários e formatos
numéricos. O transporte privado deve autorizar o modelo e reservar o custo
de cada chamada separadamente. Duas chamadas aumentam latência e consumo.

No comparativo sintético inicial, decisões indiretas ficaram pendentes e a
redação antecipou etapas. GPT-5 mini não estava disponível. No primeiro
ensaio em duas etapas houve divergência entre foco e dados já preenchidos.
O esquema de redação agora restringe o foco ao estado validado. Na prévia
final, a decisão de conversar sem agendar foi preservada após uma hipótese
sobre reservas e uma troca de nome. Também foram exercitados casos de
correção, mudança de autonomia e revisão de mensagens durante o desenvolvimento.
Resultados pontuais, sem garantia de acerto geral. Casos em docs/evals/V7.
19 testes passaram, incluindo Chromium e WebKit móvel. Ruff, JS e diff limpos.
Pendente avaliação humana na homologação. Sem implantação em produção.
Repetir em laboratório isolado com
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py tests/test_tribel_surface.py::test_closed_asset_list_cache_and_google_frame`.

## CP67 · Da ficha ao Início

Fluxo de conversa aprovado. A última etapa agora é Revisão. Confirmar a ficha
aplica a configuração e abre o painel. A conclusão exige o recibo de aplicação
da mesma revisão e a configuração completa. A simulação separada continua
disponível e as proteções do WhatsApp não mudaram.

O primeiro teste detectou que o Início ainda exibia a lista de preparação.
Corrigido para empresas de homologação com aplicação registrada. O navegador
verificou entrada direta, recarga e ausência de chamadas de simulação. Conferido
que nenhuma aprovação foi criada. Passaram os 19 testes, Ruff, Prettier, JS
e diff. Ativos locais conferidos. Sem publicação em produção.
Repetir no laboratório isolado com
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 python -m pytest -ra tests/test_tribel_guide.py tests/test_tribel_surface.py::test_closed_asset_list_cache_and_google_frame`.

## CP68 · Primeiro acesso conectado e limites da IA

Cadastro de salão habilitável após identidade verificada pelo Google ou
por e-mail. A ficha confirmada abre o painel e pode ser retomada mesmo
com interrupção entre a criação da empresa e o recibo local. Nenhum novo
plano. O perfil conectado exige limites explícitos por conta e por mês da
instalação. A Administração mostra o custo estimado em dólares e separa
a operação do canal. Ver ADR 0074 e instruções em tribel-linux-v7.md.

No laboratório isolado, duas empresas fictícias cadastradas pelos dois
meios passaram pela aprovação separada, com números próprios e o mesmo
contato e identificadores de evento. Entregas isoladas no simulador YCloud,
com autoridade local e modelo simulado. Nenhuma ativação externa.
O primeiro ensaio detectou uma pausa inválida no provedor simulado.
O teste de inicialização em processo separado exigiu disponibilizar a
credencial descartável do cluster no caminho local previsto. Corrigidas
as condições de teste, passaram 131 casos, mais os dez de primeiro acesso
repetidos com o limite cumulativo por conta. Passaram 12 controles do
pacote, validação da composição, Ruff, Prettier, sintaxe e diff.

Reproduzir em ambiente descartável com
`LIVIA_PG_TEST=1 LIVIA_BROWSER54=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0 python -m pytest -ra tests/test_tribel_{first_access,guide,login,channels,costs,visit_cycle,activation,runtime}.py tests/test_tribel_surface.py::test_closed_asset_list_cache_and_google_frame tests/test_tribel_surface.py::test_first_access_and_pwa tests/test_tribel_surface.py::test_bootstrap_exposes_only_the_current_product tests/test_tribel_admin_ui.py::test_admin_separates_unsettled_from_accounted_usage`.
Próxima etapa autorizada para o piloto, conferir o pacote Linux e a mesma
estrutura antes da troca. Entrega de e-mail a destinatários externos e
segundo canal real não comprovados. Preservar o estado de cada canal.
