# Lívia S3 · multiempresa e estabilidade

18/12/2026 · [Ordem #24](https://github.com/zazacknazzo/rj-studio-ai/issues/24) ·
[Contrato](../specs/LIVIA-S3.md) · [Teste de cinco minutos](livia-s3-teste.md) ·
[Continuidade](../handoffs/TICKET-24.md)

Base aprovada `codex/livia-piloto-s2-integracao` em
`2651a2e0d6fd56b27fa8aa7a140cfb512ce93b1d`. Branch exclusiva
`codex/livia-piloto-s3-isolamento`. Código, interface e testes finais em
`ef14a0eb8e5cb84adfaf1bec7d1e8e32af2599a4`. Consultar a ponta com os
comandos do handoff. Os commits posteriores só acrescentam documentação e evidências.

## Parecer

**Isolamento local aprovado nos cenários executados.** Uma aplicação serviu
as três empresas simultaneamente. As sessões de operação e leitura ficaram
limitadas à empresa associada. O teste usou o mesmo telefone, o mesmo ID de
entrada e marcadores diferentes. Cada empresa recuperou seu contexto e
capturou apenas as próprias respostas.

**Estabilidade local aprovada com ressalvas.** Reinício sobre disco coerente,
replay, controle humano e falhas injetadas passaram. Restauração isolada
obsoleta bloqueou somente a operação afetada. A indisponibilidade de uma raiz
comum, a perda conjunta das evidências e o comprometimento do processo
continuam fora da garantia.

**S4.** Recomendo submeter a S3 à auditoria e, se aceita, discutir o escopo
de homologação. Não há prontidão demonstrada para expor a aplicação à rede,
tratar dados reais ou enviar mensagens. A aprovação deste relatório não
autoriza esses passos. S2.5 e S4 não foram executadas. Sem Acer, clientes,
API comercial, entrega externa, deploy ou merge.

## Funcionamento

O processo de entrega escuta somente em `127.0.0.1:4184`. S2 mantém o
lançador anterior, porta 4183 e banco separado. Em clone limpo no Mac, use
Python 3.14 com as dependências fixadas. Os comandos de instalação consultam
registros públicos. Nunca reutilize um diretório operacional.

```sh
python3 -m venv .venv
p=.venv/bin/python
"$p" -m pip install --no-deps -r requirements/ci.lock
"$p" -m pip install --no-deps --no-build-isolation -e .
"$p" -m pip check
./scripts/livia-s3.command iniciar
open .local/s3/A-operator.html .local/s3/B-operator.html .local/s3/C-operator.html
# Ao terminar
./scripts/livia-s3.command parar
```

O Mac de entrega ficou ligado à aplicação com históricos vazios. Iniciar duas
vezes preservou o processo. Parar e iniciar trocou as seis credenciais. As
antigas retornaram 401. Chrome abriu os seis arquivos privados e exibiu as três
identidades e os respectivos papéis. Arquivos de entrada em modo 0600 e pasta
0700. Há também um arquivo por empresa com sufixo `-reader.html`. Um clone novo
emite credenciais próprias. O acesso é local por oito horas a partir do início
do processo. Em caso de expiração, pare, inicie e reabra os arquivos.

## Arquitetura e autorização

- **Entrada.** [Composição S3](../../src/rj_studio_ai/livia_local/companies.py)
  resolve uma credencial aleatória para conta, papel, empresa e canal sintético.
  Rejeita query, cabeçalhos de escopo previstos, campos extras, sessão inválida
  ou sem vínculo e canal incoerente. Campos do navegador nunca escolhem banco,
  destino ou URL. Revalida o vínculo depois de esperas no lock. Valida Host,
  Origin de escrita, tamanho, IDs, revisão e permissão. O leitor recebe só o
  estado da própria operação. Não há administração global nas seis telas.
- **Núcleo.** Uma instância de aplicação com três executores. O código de
  agrupamento, contexto, política de intervenção, geração, persistência e
  outbox é compartilhado. SQLite por empresa separa IDs e dados. Cada executor
  mantém seu lock, perfil, contexto institucional, fila e dublê de Responses
  com transporte HTTPX em memória. A captura verifica autorização, canal,
  telefone e conteúdo. Insumos do teste ficam no próprio banco ou na memória
  daquele executor. Sem anexos, upload, cache remoto ou credenciais comerciais.
- **Configuração.** [Arquivo versionado](../../src/rj_studio_ai/livia_local/companies.json)
  contém tom, fim do expediente, limite e opção de resumo. O documento de
  conhecimento passa por validação e recebe versão derivada do conteúdo.
  Para ensaiar uma alteração, passe uma cópia da configuração ao fixture
  descartável, rode os testes e confira a leitura e o pedido recebido pelo
  dublê. Uma alteração assistida é aplicada no boot. Reverter só a entrada
  desejada em novo commit e reiniciar preserva recibos e saldo. O reinício
  do processo renova todas as sessões. Não há publicação ou edição pela UI.
- **Consumo.** Cem tentativas acumuladas de modelo por empresa na configuração
  de entrega. Uma reserva por tentativa antes da resposta, inclusive timeout.
  Limite atingido suprime novas entradas automáticas e trabalho ainda não
  iniciado. O último turno já reservado pode finalizar. Retomar atendimento
  não recarrega orçamento. Unidades sintéticas não indicam preço nem tokens
  faturados. O resumo opcional em Conexões é síncrono, só para operação A.
- **Persistência.** [ADR 0033](../decisions/0033-livia-local-isolation.md)
  compara arquivos separados, linhas compartilhadas e PostgreSQL. Neste piloto,
  separar bancos preservou as restrições históricas sem introduzir um serviço.
  A carga mostrou espaço para três empresas no cenário medido. Não estabelece
  um limite de capacidade nem justifica migrar ou dispensar PostgreSQL em escala.
- **Sessão.** Credencial por aba, removida da barra. Sair limpa tela, rascunhos,
  diálogo, aviso e dados em memória da interface. A geração de requisição
  descarta retornos obsoletos. Alteração do bearer fora do fluxo leva ao login.
  Sair não revoga o arquivo do processo. Um usuário do Mac com acesso à pasta
  privada pode entrar em todas as contas. Isso é uma bancada de teste.

## Matriz de aceite

Provas reproduzíveis em [testes de empresas](../../tests/test_livia_companies.py),
[regressões S2](../../tests/test_livia_local.py) e [Chrome](../../checks/livia/companies.js).

| Caso | Evidência observada |
| --- | --- |
| 1 · Personalidade | Só A mudou de acolhedor para direto. O pedido do modelo incluiu o tom configurado. Reversão independente conservou histórico e saldo. [B](../evidence/livia-s3/390-personalidade.png) |
| 2 · Knowledge | Apenas B mudou de 18h para 17h. A pergunta idêntica retornou os fatos de cada empresa. [C](../evidence/livia-s3/320-conhecimento.png) |
| 3 · Mesmo telefone | Cliente 1 com prefixo sintético impossível e ID de operação repetido nas três. O segundo turno viu apenas o marcador da sua empresa. Outro cliente não herdou o contexto. [A](../evidence/livia-s3/1366-historico.png) · [B](../evidence/livia-s3/390-historico.png) · [C](../evidence/livia-s3/320-historico.png) |
| 4 · Pausa | A pausada durante a geração. B e C responderam antes de liberar a geração de A. Entrada atrasada recusada com 409. Retomar não reprocessou o histórico. |
| 5 · Orçamento | Teste com uma unidade em A. Última captura concluída, segundo contato suprimido, B e C ativos. Aumentar o teto para duas unidades não reviveu a mensagem antiga. |
| 6 · Acesso | ID de outra empresa recusado na API e sem histórico na UI. Sessão vencida, vínculo revogado, canal divergente, leitor mutante e escopo extra recusados. |
| 7 · Capacidade opcional | Resumo de A contou duas entradas e duas capturas. Chamada direta de B, C e leitores retornou 403. Desativação em A também retornou 403. |
| 8 · Reinício | Persistiram conversas, pausa e consumo. Fila válida completou uma vez. Credenciais anteriores perderam validade. [A após reinício](../evidence/livia-s3/1366-reinicio.png) |
| 9 · Repetição | Cinco POST concorrentes de mesma operação produziram um 200 e quatro 409. Confirmação perdida no transporte permaneceu unknown com uma tentativa após restart. S2 confirmou resposta manual única mesmo perdendo o retorno HTTP. |
| 10 · Troca | Chrome reteve retorno de POST de A durante a saída. B abriu sem dados ou rascunho de A. A mesma aba entrou em C como leitura. Troca direta de credencial invalidou a sessão. |

Em B, a [pendência](../evidence/livia-s3/390-pendencia.png) ficou ausente de C.
Assumir, responder, resolver e devolver com confirmação foram exercitados em B.
A interface preservou a leitura de Personalidade e Conhecimento. O refinamento
dessas telas continua adiado.

## Falhas, recuperação e limites de autorização

[ADR 0034](../decisions/0034-livia-local-recovery.md) documenta a janela
entre escrita da testemunha e commit. A cópia descartável de A foi feita com
uma entrada pendente. Após a captura e uma pausa, recolocar apenas a cópia
antiga impediu a criação do executor e retornou 503 para leitura e escrita de A.
B e C continuaram. Remover a testemunha de B bloqueou B e preservou C.

- **AUD-01 aberto.** Uma restauração conjunta de todas as raízes pode parecer
  íntegra. A testemunha local detecta divergências de arquivos, sem provar
  frescor global. O laboratório offline de recuperação testa autoridade e
  testemunha simuladas. Falta comprovar independência administrativa, retenção
  e recuperação fora do domínio de falha do host.
- **AR-02 restrito.** A linha histórica YCloud mantém a autorização estrita do
  [ADR 0026](../decisions/0026-ycloud-mandatory-submission-authority.md).
  Os testes offline cobriram bypass, alteração dos campos, reinício e ambiguidade.
  S3 usou permissão efêmera de uso único. Outra empresa, segunda tentativa e
  perda da testemunha na captura foram recusadas. Essa prova vale só para o
  simulador. Não existe autorização comercial genérica.
- **Recuperação conservadora.** Timeout do modelo produziu uma confirmação
  de encaminhamento com reserva contabilizada. Falha de escrita no comando
  resultou em 503 e nenhuma entrada parcial. A falha injetada no executor
  deixou-o indisponível, mantendo outro ativo. Reiniciar com o par coerente
  recuperou a fila. Uma interrupção entre recursos pode exigir análise manual.
  Se houver divergência, preserve banco, WAL e testemunha, pare esta cópia,
  examine a causa e não copie ou regenere testemunhas para contornar o bloqueio.
  Não existe reconciliação comercial nesta entrega. Nunca repetir unknown.

## Recursos e desempenho medidos

Mac arm64, macOS 27.0.1, Apple A18 Pro, seis CPUs lógicas e 8 GiB informados
por sysctl. Python 3.14.7. O [ensaio](../../scripts/livia_s3_load.py) sobe
um processo Uvicorn descartável, abre três clientes HTTP simultâneos em
loopback e aguarda todas as respostas antes da onda seguinte em cada cliente.
Cada empresa recebe uma mensagem por contato por onda. O script verifica o
fato esperado, canal, número de capturas e uma tentativa por saída.

| Ensaio | Aceites / POST | Tempo | Aceites/s | RSS pico | CPU média | p95 POST | p50 / p95 / máx. até captura |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Inicial](../evidence/livia-s3/carga-inicial.json) · 6 × 3 | 54/54 | 15,24 s | 3,54 | 108,36 MiB | 141,73% | 330 ms | 2,60 / 3,63 / 3,88 s |
| [Revisado](../evidence/livia-s3/carga-revisada.json) · 6 × 3 | 54/54 | 11,23 s | 4,81 | 112,45 MiB | 88,70% | 136 ms | 2,12 / 3,33 / 3,54 s |
| [Após Linux inicial](../evidence/livia-s3/carga-final.json) · 6 × 3 | 54/54 | 11,40 s | 4,74 | 112,16 MiB | 87,86% | 79 ms | 2,39 / 3,55 / 3,58 s |
| [Maior volume](../evidence/livia-s3/carga-12.json) · 12 × 4 | 144/144 | 26,55 s | 5,42 | 111,36 MiB | 105,68% | 119 ms | 3,59 / 5,46 / 6,14 s |

Os fatores são contatos por empresa × ondas. Nenhum erro HTTP ou duplicação
detectado. Os dois últimos ensaios tiveram 113 e 240 consultas de estado,
p95 de 62 e 84 ms. No maior volume, p95 até captura foi 5,68 s em A, 5,31 s
em B e 5,25 s em C. Houve mais vazão e maior espera na fila.

CPU é tempo de processo dividido pelo tempo decorrido, com 100% para um núcleo.
RSS é o máximo acumulado do processo servidor desde o boot, inclusive
migrações, medido por getrusage. Não inclui Chrome, Docker nem os clientes.
Nos cinco segundos ociosos antes das duas últimas cargas houve 12,81% e
5,76% de CPU média. Percentis de ordem observada, sem interpolação. Latência
de resposta usa criação persistida da entrada até aceite da captura. Inclui
espera por agrupamento e fila. O POST mede o retorno da API local. A UI
consulta a cada 1,2 s, acrescentando tempo à percepção do usuário.

A primeira medição precede o reaproveitamento de conexões na leitura e a
checagem rápida de fila ociosa. A suíte Linux concorreu com as primeiras
medições e com o maior volume. No terceiro ensaio uma tentativa de iniciar
Chrome na mesma porta foi rejeitada antes de atender tráfego. São amostras
curtas sob condições distintas. Não atribuir toda diferença à otimização.
O histórico integral, locks por empresa, polling, um executor por empresa,
CPU, disco, thread pool e processo compartilhados limitam a escala. O ensaio
não simulou inferência local de um modelo de linguagem ou rede comercial.

**Servidor candidato de 12 GB DDR4 e i5 de nona geração.** Os números acima
justificam repetir a carga nesse hardware antes de dimensionar. Não medimos
esse processador, disco, SO, concorrência real, custo das integrações ou carga
sustentada. Não há base para prometer capacidade de produção nem para extrapolar
empresas por GB. Repetir os dois volumes, medir a fila, p95, pressão de
memória, latência de disco, recuperação e crescimento do histórico por horas.

## Validação e reprodução

Linux local em Docker Desktop com rede desativada, usuário 1000, tmpfs,
apenas loopback ativa, sem rotas e com guarda adicional de sockets em Python.
Imagem livia-22-git:local f11338ceeaa0, FFmpeg e prlimit presentes. A seleção
integral fora da ponte usou os quatro grupos do [procedimento S2](livia-s2.md).
A ponte de Node foi verificada separadamente. O ambiente mantém interfaces
de túnel inativas. A CI remota mais estrita não foi executada.

| Revisão | Resultado |
| --- | --- |
| 2499c21 | Linux 2.897 aprovações. Mac 137 na seleção incluindo recuperação e autorização. |
| ef14a0e | Linux **2.901 aprovações**. Grupos de 671 em 77,62 s, 676 em 97,79 s, 749 em 129,66 s e 805 em 96,85 s. Inclui decoder protegido real. |
| Mac final | 139 passaram em 63,10 s e dois negativos adicionais em 2,36 s. Caso positivo de prlimit reservado ao Linux. Ponte 20, Worker 29 e modelo da prévia 2 passaram. |
| Chrome 158.0.8127.108 | Prévia S1 e S2 em 1366, 390 e 320 px. S2 com sete POST por percurso. S3 repetida em abas no mesmo contexto e com emulação móvel. Sem violações axe nos critérios selecionados ou erro JavaScript nos percursos finais. |

Seleções sobrepostas, sem somar plataformas. Sem aparelho físico, leitor de
tela ou certificação de acessibilidade. Ruff, formatação, sintaxe JS e zsh,
compileall, pip check e diff passaram. npm audit sem alertas e pip-audit sem
vulnerabilidade conhecida nas dependências consultáveis. Pacote local fora
do índice público. Gitleaks 8.30.1 com relatório de árvore validado pelo script
do projeto e faixa S3 separada.

```sh
p=.venv/bin/python
"$p" -m pip check
"$p" -m compileall -q src tests scripts
.venv/bin/ruff check .
.venv/bin/ruff format --check .
git diff --check 2651a2e..HEAD
"$p" scripts/check_telnyx_offline.py --python "$p" -- \
  tests/test_livia_companies.py tests/test_livia_local.py tests/test_offline_recovery.py \
  tests/test_ycloud_live.py tests/test_ycloud_audio.py -k 'not actual_decoder_bounds'
npm ci --prefix infra/waha-authority --no-audit --no-fund
npm test --prefix infra/waha-authority
"$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_waha_cloudflare_integration.py
npm ci --prefix checks/livia --no-audit --no-fund
npm test --prefix checks/livia
./scripts/livia-s3.command parar
# Liberar também a porta da S2 antes do teste integrado.
node checks/livia/integrated.js work/screens2
node checks/livia/companies.js work/screens3
node checks/livia/companies.js work/screens3-mobile --mobile
"$p" scripts/livia_s3_load.py
mkdir -p work
sed -e 's/^CONTACTS = 6/CONTACTS = 12/' -e 's/^WAVES = 3/WAVES = 4/' \
  scripts/livia_s3_load.py >work/volume.py
"$p" work/volume.py
./scripts/livia-s3.command iniciar
```

Para S1, servir preview/livia em 127.0.0.1:4182 e executar
`node checks/livia/browser.js work/screens1`. Para repetir as auditorias de
dependências e de segredos, seguir os comandos da S2 usando a base 2651a2e.
Executar os testes de porta em sequência. No Linux os arquivos são distribuídos
por ordem C, excluindo apenas test_waha_cloudflare_integration.py. Usar clone
Git local sem origin nem arquivos ignorados e a receita Docker do relatório S2.

## Revisões independentes e riscos restantes

Três revisores independentes examinaram seis áreas por inspeção de código.
A implementação e as provas de execução ficaram com o escritor da branch.

- **Arquitetura.** Vínculo explícito de canal, revisão de admissão por escopo,
  reserva por tentativa e autorização efêmera no adaptador de captura.
- **Isolamento e segurança.** Revalidação após espera, rejeição de vínculo
  incoerente, falhas de migração isoladas e credencial fixa por documento.
- **Estabilidade e performance.** Suprimidos turnos sem saldo antes de aumento
  de quota. Executor interrompido de forma conservadora quando a escrita falha.
  Leitura agora reaproveita a conexão e evita varrer o núcleo inteiro sem fila.
- **UX.** Proteção de clique duplo, limpeza de sessão e estado atrasado,
  indicação de pausa, identificação da aba e foco. No primeiro percurso S2
  o segundo clique retirou o foco do campo manual. A correção bloqueia a mudança
  de foco do segundo pressionamento na mesma posição. As três larguras passaram
  na repetição. Em 320 px é preciso rolar para ver a resposta completa.

Além de AUD-01 e do escopo limitado de AR-02, permanecem a equivalência
desconhecida de f409755, políticas históricas presentes no núcleo, avaliação
de linguagem livre, retenção e expurgo, autenticação de rede, observabilidade
contínua e reconciliação externa. Um JSON global sintaticamente inválido pode
impedir a inicialização. Configuração de empresa inválida em documento legível
é isolada. Histórico completo e limite de doze contatos são escolhas do
simulador. Áudio foi verificado no caminho protegido existente, sem envio ou
transcrição real. Aguardar auditoria do orquestrador.
