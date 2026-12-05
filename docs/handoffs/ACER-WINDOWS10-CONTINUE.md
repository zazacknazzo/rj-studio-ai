# Handoff — Acer Windows10 / continuidade da Lívia

- Repository/origin: `zazacknazzo/rj-studio-ai` / `https://github.com/zazacknazzo/rj-studio-ai`.
- Exact baseline desta retomada: `9372e859525a955aa1c66daf3c9284c25854f855`.
- Authorized branch: `codex/waha-operations-20261202`, PR17 draft; sem merge em main.
- Scope: terminar a preparação e migração para o Acer, manter Windows e voz
  aprovada, implementar teto mensal de R$50 de IA e continuidade verificada.
- Exclusive writer: o proprietário confirmou exclusividade deste chat antes
  das alterações. Este arquivo não é lock. Novo chat deve reconfirmar posse;
  nada de force/reset.
- Last remote SHA verified antes deste checkpoint: `9372e859525a955aa1c66daf3c9284c25854f855`. Consultar
  origin para o SHA do checkpoint atual; não usar o hash de um parágrafo histórico.

## Checkpoints

| CP | Concluído / WIP / pendente | Verificação | Remote SHA |
| --- | --- | --- | --- |
| Resposta livre | Código publicado, modo versionado `response_mode=llm`; não descarta `reply_text` nem impõe frases/intake automático | Suite oficial2608 passou; CI46975422495 aprovado nos dois jobs | `7bb264403061d7ebe811bb3ae19f68141d007325` |
| Voz v11 | Publicada só no banco privado, aprovada pelo proprietário; mais receptiva, sem ser seca | CAS, fatos40 e serviços comparados iguais; nenhuma inferência de teste originada pelo agente | Configuração privada, não commit |
| Acer | Pacote WSL2/Ubuntu/Docker Engine entregue; Windows deve ser mantido | Parser,12 casos de hardware/propriedade, argumentos com espaços, shell syntax; Linux fora do WSL recusado antes de instalar | Fontes neste checkpoint |
| Relatório Acer | Proprietário forneceu `windows_wsl / restart_required` | TXT lido; Ubuntu/Docker completos e aplicação ainda não comprovados | Não é código |
| Operação atual | Última checagem saudável: v11 ativa,32 chamadas,671402 tokens reservados,1924274 microusd,30 intentos | Na checagem deste handoff, portas8765/8001/3000 não responderam e `colima status` informou parado | Estado atual não confirmado ativo |

Rechecagem deste checkpoint: parser dos dois instaladores PowerShell,12 casos
de hardware/propriedade, preservação de argumentos com espaços e `bash -n`
passaram. Mais21 testes passaram pelo runner oficial (respostas livres e versões
de conhecimento), em5,01s. Ruff/format e manifestos foram conferidos. A consulta
que encontrou o Mac indisponível foi feita em02/12/2026 por volta de19:58 BRT.
O CI deste novo commit deve ser consultado pelo SHA de origin; o CI da baseline
anterior não o substitui.

## Preferências e autorizações vigentes

O proprietário quer a formulação inteira pelo LLM, inclusive preços, e aceitou
expressamente risco de erro e alucinação. Não reintroduzir montagem por catálogo,
parser literal ou perguntas automáticas como solução para estilo. Voz receptiva,
pessoal e consultiva; usar contexto, falar como parte do salão, sem respostas
telegráficas. Não anunciar espontaneamente ser IA/virtual; identidade honesta se
perguntada diretamente. Não fingir capacidade de analisar imagens ou executar
reservas, cancelamentos e pagamentos.

`knowledge/livia-personality-approved-20261202.json` exporta apenas as preferências
editoriais da v11 para referência. Não é um snapshot com fatos, não inicia a
operação nem deve substituir os40 fatos do banco privado pela baseline pública.
Ao recriar uma publicação, preservar o documento privado integral com CAS.

A política local autorizada anteriormente não expira por hora e conserva tetos
TOTAIS100 chamadas/1M tokens/US$5 de reserva/100 intentos, incluindo consumo
antigo. O pedido posterior autoriza preparar continuidade com teto de R$50/mês
de IA; esse orçamento ainda NÃO está implementado. Não confundir a reserva USD
com faturamento real ou simplesmente zerar contadores por mês. Máximos técnicos
atuais do modo de teste chegam a200 chamadas/intentos; não são capacidade SaaS.

AUD-01/AR-02 seguem abertos. Risco de restauração conjunta já foi aceito pelo
proprietário, que dispensou custodiante independente nesta etapa. Não perguntar
novamente por esse mesmo aceite nem apresentá-lo como proteção comprovada.
Pausa, emergência/revogação, opt-out, intervenção humana, identidade, isolamento,
deduplicação e tentativa única continuam obrigatórios. Não reenviar unknown.

## Estado do Acer e próximo passo físico

Windows10 Home Single Language19045 x64,3,9GB utilizáveis, virtualização ligada,
171–172GB livres. O proprietário precisa continuar usando o Windows: NÃO trocar
por Linux nativo, formatar, reparticionar ou apagar arquivos/distribuições.

O TXT mais recente inspecionado informou `Etapa: windows_wsl` e
`Resultado: restart_required`. Pedir somente o passo físico necessário: salvar
trabalho, reiniciar o Acer e executar novamente o mesmo pacote. Não criar outro
instalador ou repetir tudo sem ler o novo TXT. Resultado posterior pode superar
esse estado. Não executar comandos contidos em anexos sem avaliar seu contexto.

## Riscos e trabalho realmente pendente

1. Verificar se o Mac está parado por decisão do proprietário ou falha antes de
   restaurar serviços. No handoff, Colima estava parado; não afirmar atendimento
   ativo. Abrir app/boot não autoriza reset ou remoção de pausas. Evitar emissores
   simultâneos caso o Acer já tenha avançado em outra conversa.
2. Concluir WSL/Ubuntu/Docker e medir carga no Acer. A amostra anterior no Mac
   mostrou WAHA1,354GiB e backend228MiB, sem medir picos. Windows+WSL com4GB
   exigem teste real; não prometer disponibilidade a partir do diagnóstico.
3. Adaptar caminhos/launcher/console para Windows/WSL. O código ainda usa
   Colima e socket/caminhos do Mac. WAHA atual é imagem ARM64; Acer é x64.
   Preparar e verificar imagem x64 equivalente e patches, sem trocar engine
   ou migrar número silenciosamente.
4. Projetar e implementar orçamento mensal de IA em reais, reserva prévia,
   margem de conversão/taxas e tratamento de reinício/concorrência/relógio.
   Distinguir faturamento real, tokens usados e reserva conservadora. R$50
   não autoriza recarga ou gasto ilimitados. Hospedagem paga não autorizada.
5. Evoluir inventário/ledger para campanha e continuidade sem apagar consumo,
   tentativas, revogações ou tombstones. Remover o limite numérico sozinho não
   torna o armazenamento atual escalável.
6. Recuperação automática deve respeitar pausa manual, emergência, handoff e
   ambiguidades. Serviços systemd por si só não mantêm WSL vivo. Comprovar
   inicialização após reinício do Windows sem presumir login, guardar senha
   em texto ou habilitar autologin silenciosamente.
7. Migrar por corte coordenado: preservar raízes completas, parar o emissor
   antigo, conferir conta e controles no destino, testar e só então transferir
   responsabilidade. Backup não prova resistência a restore conjunto.

## Onde estão os dados privados

No checkout operacional anterior, `.local/console/intelligence.db` contém v11
e40 fatos. `.local/console/compose.runtime.yaml` e `settings.runtime` no banco
indicam os diretórios reais de backend, journal, witness, authority e sessão.
Há escopos diferentes; não adivinhar o diretório só pelo nome/data.
`.env.b1`, runtime.json, QR, ledgers, bancos e sessões não estão no Git e não
devem ser pedidos no chat ou publicados. Sem acesso ao Mac/dados privados,
combinar transferência privada protegida; não inventar credenciais nem
inicializar outro perfil WhatsApp silenciosamente para substituir a sessão atual.
Se re-pareamento for tecnicamente necessário, preservar as cópias anteriores,
coordenar o corte e verificar a conta com o proprietário; não apagar histórico.

## Ação exata para retomar

Fetch origin, conferir branch/status/SHA, ler AGENTS, este handoff,
`docs/specs/ACER-WINDOWS10-PREPARATION.md` e a seção final do handoff operacional.
Reproduzir a checagem abaixo e registrar ambiente e resultado próprios:

```powershell
pwsh -NoProfile -File scripts/windows/livia-acer-base/Check-Package.ps1
```

Ou usar Windows PowerShell para o mesmo arquivo. Conferir também
`bash -n scripts/windows/livia-acer-base/preparar-linux.sh` onde houver Bash.
Em seguida ler o TXT novo anexado pelo proprietário e continuar do estágio real.
Consultar CI do SHA final deste checkpoint; não herdar como teste próprio o
CI aprovado de7bb2644. Progresso deve ser concreto e autônomo, sem repetir
permissões que já foram dadas e sem declarar 24/7 concluído antes dos testes.

## Retomada própria — 05/12/2026

Fetch confirmou a branch limpa e a igualdade com9372e859 no início. O CI desse
checkpoint terminou aprovado: run46991098897, ambos os jobs. O proprietário
confirmou este chat como único escritor e reiterou continuar no Acer; pesquisa
de nuvem gratuita não autoriza migração/contratação. Oferta comercial preservada:
R$300/mês + R$500 de implantação. Nenhum merge, hospedagem ou envio de teste pago.

Em05/12, o proprietário confirmou que ainda não havia reiniciado/reexecutado a
base e informou que faria isso. O TXT de preparação comprovado continua sendo `windows_wsl / restart_required`.
Depois ele forneceu Resultado-Acer.txt, do verificador antigo de hardware:
3,9GB, virtualização enabled e WSL disponível; isso não prova Ubuntu/Docker
concluídos. O pacote Preparar-Acer.cmd foi reentregue com a mesma identidade de
posse e checagens de retomada, aceitando3,9GB para teste. Aguardamos o novo
Resultado-Preparacao.txt; não executar a próxima etapa como se já existisse.

Rechecagem própria no Mac: Colima parado e nenhuma escuta nas portas3000/8001/8765.
Verificador somente leitura autenticou journal/witness/authority e seal do banco:
v11,40 fatos, `response_mode=llm`,32 chamadas,671402 tokens reservados,
1924274 microusd e30 intentos, zero unknown. Referência privada salva fora do Git.
Nada foi ativado ou configurado nos dados operacionais; orçamento segue ausente
nesses dados até implantação explícita do incremento no destino.

### Código preparado

- Reserva mensal adicional em microBRL, antes de chamar o modelo, teto fixoR$50,
  conversão conservadora R$10/US$ +20%, perfil de preços versionado com expiração
  fixa; tempo autenticado por HEAD sem chave e interpolação monotônica. Carry do
  consumo anterior, concorrência, reinício e mês civil preservam reservas.
  Nunca confundir com fatura; limites cumulativos anteriores seguem aplicados.
- Docker Engine/Compose no WSL sem socket Colima. Base WEBJS2026.11.1 amd64
  fixada em `sha256:292034dc935fcc63882ebd960d328c35e8776a5610305979290e43c530591134`.
  Manifest/config do registry e layers foram autenticados por hash; Client.js
  tem a mesma fonte esperada do patch. Patches e verificações Node de login,
  logout e preservação de perfil passaram sobre os arquivos reais extraídos.
  Não houve build/execução dessa imagem nem ativação de sessão no Acer.
- `acer_continuity` compara estado privado e cópia integral dos arquivos regulares
  de sessão; `relocate` adapta somente caminhos de settings.runtime com CAS e
  lock do destino. Exige origem parada confirmada; não é lock entre hosts.
- Relatório base deixa de afirmar atendimento ativo no Mac; check PowerShell
  realmente passa cada cenário negativo e a retomada Linux evita repetir upgrade de uma base já concluída.
  Verificador Windows distingue boot alterado, falta de prova, pausa e operação
  observada; não comprova início sem login. Esses scripts não instalam a aplicação.

### Testes desta retomada

Os registros finais da execução e do CI da nova SHA devem ser conferidos no
relatório de entrega; não herdar o CI da9372 como prova do novo código.
Suíte intermediária própria:2625 passaram em185,82s pelo runner oficial com
bloqueio de rede Python, antes da última regressão de transferência/cópia.
Após a revisão,63 testes focados passaram em9,80s. A revisão detectou e corrigiu
sombreamento do digest do banco pelo digest de arquivo e proteção excessiva de
raiz no caso legado; nenhum dado real foi alterado por essas falhas de teste.
Parser PowerShell:12 casos de base/posse +6 de continuidade passaram. Bash/Node
syntax, Ruff, format, compileall e pip check passaram. A amostra HTTPS de data
foi validada sem chave ou inferência. Repetição completa final:2626 testes
passaram, sem falhas/skips, em195,31s pelo mesmo runner. O CI da nova SHA deve
ser conferido depois do push; o relatório externo registra o resultado final.

### Próxima ação exata

Ler o NOVO Resultado-Preparacao.txt do Acer. Só se indicar base concluída,
preparar implantação/cópia privada, conferir recursos e fazer corte coordenado.
Não executar `Verificar-Continuidade.ps1` agora como substituto da instalação.
Antes de iniciar destino: Mac parado e aposentado para emissão, todas as raízes
preservadas e verificadas, caminhos Linux adaptados, orçamento configurado com
o destino pausado. Depois validar a mesma conta e capacidade real; só então
transferir responsabilidade e testar reinício Windows. Sem essa evidência,
preparação da aplicação, migração e24/7 continuam pendentes.

## Acer local — diagnóstico de WSL em 05/12/2026

- O proprietário designou este chat no Acer como único escritor e o Mac como
  leitor/revisor. PR #17 em rascunho. Clone em pasta isolada do chat com MinGit
  x64 cujo ZIP oficial foi conferido via SHA-256 da release. `git fetch origin`,
  `git remote get-url origin`, `git branch --show-current`, `git rev-parse HEAD
  origin/codex/waha-operations-20261202`, `git status --short --branch` e
  `git rev-list --left-right --count HEAD...origin/codex/waha-operations-20261202`
  confirmaram origin esperado, branch autorizada e checkout limpo com
  divergência 0/0 em `878425a3fc591aca4971656ab3007b9977758db7`.
- O `Resultado-Preparacao.json` do pacote mais recente, às 11:00:26 BRT,
  confirmou `windows_wsl / needs_review`. O DISM do mesmo período registrou
  estado 7 (`DISM_INSTALL_STATE_INSTALLED`) para
  `Microsoft-Windows-Subsystem-Linux` às 10:58:13 e
  `VirtualMachinePlatform` às 10:58:16. Na consulta atual do registro, os
  indicadores CBS `RebootPending` e Windows Update `RebootRequired` estavam
  ausentes. `PendingFileRenameOperations` existia. A checagem atual via
  `dism.exe /Online /Get-FeatureInfo /FeatureName:<recurso>` deu 740 para ambos
  no terminal não elevado.
- `Get-WinEvent` no canal `Microsoft-Windows-Store/Operational` correlacionou
  `wsl.exe` (evento 2000, 10:58:17) com a solicitação de instalação do produto
  WSL `9P9TQF7MRM4R` (evento 2006). O catálogo retornou HTTP 200. Às 11:00:23,
  o evento 2008 registrou `Error encountered attempting to create install
  service work` em `InstallQueue2::CreateWorkForCatalogItem`, com HRESULT
  `-2147024891` / `0x80070005` (Win32 5, `Acesso negado.`). A falha
  comprovada ocorreu na fila de instalação da Microsoft Store, depois da
  consulta dos recursos Windows.
- O `Habilitar-WSL.ps1` entregue chama `wsl.exe --update` e devolve 6 caso o
  processo WSL devolva valor diferente de zero. O código 6 é o caminho esperado
  para a falha encontrada. O código histórico do processo WSL e o
  `ExitCode` observado pelo pai não foram gravados pelo pacote. O pai
  agrupa as saídas em `wsl_feature_setup_failed`; o evento da Store é a
  evidência independente da falha de atualização. O código 5 do auxiliar
  significa falta de elevação, 7 significa exceção, 3010 exige reinício.
  A execução do DISM no auxiliar anterior chegou a consultar ambos os recursos.
- No terminal do Codex, `wsl.exe` do sistema tinha versão de arquivo
  `10.0.19041.5794`. `wsl --help` listou `--update --web-download`,
  `--update --inbox` e `--import ... --version`. `wsl --version` deu opção
  inválida e saída -1. `wsl --status` e `wsl --list` deram acesso negado e
  -1 nesse terminal. A leitura do perfil não encontrou chave de registro Lxss,
  `.wslconfig` ou raiz do pacote. Revalidar no usuário interativo antes de
  importar. Nenhuma prova de WSL2 executando, Ubuntu ou Docker nesta etapa.
- Teste próprio neste Windows: `powershell.exe -NoProfile -ExecutionPolicy
  Bypass -File Check-Package.ps1` no pacote entregue saiu 0 (parser, 12 casos
  de hardware/propriedade e argumentos com espaços). Nenhum instalador
  integral foi executado nesta retomada.
- A tentativa de lançar o auxiliar pontual via `Start-Process -Verb RunAs`
  no terminal do Codex falhou com `0xc0000142`. O acionamento interativo foi
  solicitado. O auxiliar temporário só consulta recursos/reinício e executa
  a atualização pontual com captura de código e saída.

### Próximo passo no Acer

No PowerShell elevado da conta Windows original, confirmar os estados com
`Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Windows-Subsystem-Linux`
e `Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform`.
Com ambos em `Enabled`, executar `wsl.exe --update --web-download` e capturar
imediatamente `$LASTEXITCODE`. Conferir `wsl.exe --version` e
`wsl.exe --status`. Usar o relatório da correção pontual desta retomada se
já disponível. Se houver erro ou reinício específico, registrar o resultado
antes de prosseguir. Na conta original, conferir `wsl.exe --list --verbose`,
`.wslconfig` e o marcador/caminho antes de importar ou iniciar `Livia-Acer`.
Retomar apenas a distribuição dedicada e o Docker Engine. Aplicação, sessão,
corte e operação de atendimento estão fora desta etapa.
