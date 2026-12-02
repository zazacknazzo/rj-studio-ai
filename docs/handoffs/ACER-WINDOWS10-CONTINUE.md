# Handoff — Acer Windows10 / continuidade da Lívia

- Repository/origin: `zazacknazzo/rj-studio-ai` / `https://github.com/zazacknazzo/rj-studio-ai`.
- Exact approved code baseline: `7bb264403061d7ebe811bb3ae19f68141d007325`.
- Authorized branch: `codex/waha-operations-20261202`, PR17 draft; sem merge em main.
- Scope: terminar a preparação e migração para o Acer, manter Windows e voz
  aprovada, implementar teto mensal de R$50 de IA e continuidade verificada.
- Exclusive writer: obter posse exclusiva antes de escrever; este arquivo não
  é lock. Encerrar/reconciliar qualquer outro escritor; nada de force/reset.
- Last remote SHA verified antes deste checkpoint: baseline acima. Consultar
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
