# YCloud — operação privada da Lívia

YCloud é o provedor oficial principal desta composição. O console existente
continua responsável por Knowledge, personalidade, acompanhamento e intervenção
da equipe. Telnyx permanece alternativa oficial futura e WAHA temporária; selecionar
uma alternativa sem corte verificado não a ativa. Não há merge na main.

## Política contínua e R$50/mês

O incremento aprovado dos itens2/3 veio da branch
`codex/ycloud-continuous-budget-20261205` e já foi incorporado por merge normal.
A branch `codex/ycloud-live-20261205` continua pertencendo exclusivamente ao
Acer. O Mac permanece em revisão e nas operações externas delegadas pelo dono.

`ycloud_operation_mode=continuous` exige política aprovada e orçamento mensal.
As datas antigas do teste permanecem no JSON como identidade do escopo selado;
não editá-las para renovar autorização. O mesmo journal e Durable Object são
reaproveitados, com todos os counters e tombstones. Uma configuração assinada do
operador registra allowlist contínua, R$50/mês e travas adicionais de1000 reservas
de modelo/1000 submissões por mês. Totais históricos continuam monotônicos.

Com backend/witness pausados e uso conhecido, `POST /ops/continuous-policy`
exige token administrativo, escopo, revisão atual, limite50 e autorização/aceite
explícitos. Antes do primeiro upgrade, o operador inclui `prior_reservations`
verificadas na origem. A Cloudflare confere o uso YCloud anterior, migra os
tombstones lógicos e aprova a política. O journal adota essa mesma aprovação e
registra o orçamento, mantendo a pausa. Falha parcial com journal íntegro permite
adotar a mesma aprovação; não recriar ID, trocar raízes ou apagar registros.

O carry inicial inclui a reserva YCloud e as reservas anteriores verificadas de
outro provedor, com hash da evidência. A configuração repetida preserva tudo.
O painel mostra reserva/saldo BRL, chamadas históricas e a trava mensal, sem
confundir o antigo limite de20 chamadas com a nova política. Reserva não é fatura.
O teto financeiro usa o perfil conservador de ADR0025 e um relógio autenticado;
a Cloudflare também calcula a reserva e decide o mês pelo seu próprio relógio.
Não há reembolso automático após falha. A revisão de preços é necessária até
01/01/2027 às21h de São Paulo (02/01 UTC); a política não renova esse prazo.

Configurar não ativa o atendimento. Boot, reinício e upgrade permanecem pausados.
`activate/resume` exige a conta correta, política/orçamento válidos, witness e
ausência de resultado ambíguo. Emergência revoga a política. Novos destinatários
continuam fora do escopo. Hospedagem, transferência privada e reinício real do
Acer permanecem etapas separadas; ver [handoff contínuo](../handoffs/YCLOUD-CONTINUOUS.md).

## Reaproveitamento dos tickets Telnyx

Esta integração utiliza os contratos canônicos, os receipts de ingresso, a
deduplicação persistente, o journal de eventos, as pausas por intervenção humana,
o compare-and-set das operações, a outbox, os claims, os executores, o bloqueio de
resultados ambíguos e a política `evaluate_free_form` implementados no núcleo.
Não usa o parser Ed25519 nem o contrato HTTP Telnyx para interpretar YCloud.
A composição offline Telnyx continua quarantinada e seus gates não foram alterados.

`providers/ycloud.py` contém somente autenticação HMAC, normalização e transporte.
`ycloud_live.py` monta o processamento real com `VersionedContext`, o gerador
OpenAI existente, orçamento conservador e o banco selado. A pequena extração
`OperationalControlsMixin` compartilha a liberação revisada de handoff com o WAHA.

## Segredos e instalação local

O instalador operacional mantém um JSON privado (0600), fora do Git, com os
campos de `YCloudSettings`. `.local/ycloud-runtime-path` aponta para esse arquivo;
ele não contém os valores dos segredos. O diretório do console conserva o
`intelligence.db` original. Antes de iniciar YCloud, o processo WAHA deve estar
parado, sua autoridade/journal pausados e seu controle marcado `provider-retired`.
O backend YCloud exige essa marca e mantém um lock de processo durante sua vida.
O WAHA atualizado rejeita a marca antes de construir workers.

Use o aplicativo **Lívia Operação** criado para este checkout. Ele abre o console
em loopback, com sessão administrativa de uso único, sem iniciar Docker para
YCloud. O teste de conexão pode iniciar o backend; boot sempre permanece pausado.
O usuário precisa rever a conta antes de ativar. Reconectar não renova o prazo.

Para executar a composição sem o aplicativo, a partir do checkout configurado:

```sh
export YCLOUD_RUNTIME_CONFIG="$(cat .local/ycloud-runtime-path)"
.venv/bin/python -m uvicorn rj_studio_ai.ycloud_live:create_ycloud_app \
  --factory --host 127.0.0.1 --port 8002 --no-access-log
```

Nunca copie o JSON, banco, sessões, mensagens ou logs privados para o Git.
As rotas locais de operação exigem o token existente; o console mantém sua
autenticação, CSRF, validação de Host e conteúdo privado.

## HTTPS e janela de teste

O Worker da infraestrutura Cloudflare expõe somente `/webhooks/ycloud` como proxy
de ingresso; preserva os bytes e a assinatura, limita o corpo e não encaminha
Authorization administrativa. A assinatura é verificada novamente no backend.
O endereço público do Worker é fixo. A implantação atual usa VPC Service e
named Tunnel persistente até o Acer, conforme a seção de ingresso persistente.
O corte público e a partida automática pelo boot foram verificados no Acer.
Isso não comprova estabilidade24/7 ou capacidade sob carga.

O mesmo Worker possui um Durable Object separado para consumo único de intenção
e reserva de chamadas. Runtime só consome; a chave de operador controla pausa e
ativação. Não há operação de apagar, resetar uso ou rearmar uma intenção. No modo
privado, o prazo de uma hora e os tetos de20 chamadas/20 submissões não são
renovados por pausa, deploy ou retomada. No modo contínuo atual, aplicam-se a
política e o orçamento mensal descritos acima, preservando a identidade histórica
do escopo e seus contadores. O ledger externo recebe hashes, nunca texto ou telefone.
O journal local limita também tokens e reserva financeira, conservados no boot.

AR-02 está fechado para a composição YCloud estrita descrita abaixo. Em
05/12/2026, o proprietário aceitou o risco residual de AUD-01 e dispensou seu
fechamento técnico como pré-requisito da sua operacionalização YCloud.
AUD-01 continua tecnicamente aberto: a mesma administração Cloudflare pode
restaurar as duas raízes; não há prova de segregação de IAM. Isso não altera os
gates históricos Telnyx nem declara disponibilidade contínua. A política atual
é contínua para a allowlist aprovada, com orçamento mensal configurado;
não apague registros ou altere as datas históricas para renovar autorização.

## Fechamento AR-02 — YCloud

O store genérico recusa autorização YCloud, inclusive na resposta legada. O
store YCloud verifica o claim/lease/tentativa, os bytes lógicos da resposta,
proveniência, processamento completo, ordem, conflitos, revisão de pausa e
handoff antes de marcar a submissão duravelmente. Emite somente uma permissão
em memória, vinculada a essa mensagem/dono; boot a descarta. O runner e o sender
exigem o mesmo store estrito e o provider correspondente.

O cliente público de conta só admite leitura da conta; o método de submissão
exige o store estrito. O transporte consome a permissão, verifica novamente a
política atual, consome o witness externo com o hash SHA-256 dos bytes HTTP
exatos e repete as verificações antes do POST. Pausa/opt-out podem ser registrados
enquanto o witness responde. O lock local cobre a última verificação e a chamada
HTTP de até cinco segundos: uma pausa confirmada precede o próximo envio; ela
não desfaz uma requisição que já começou. Não há transação SQLite aberta durante
I/O externo. Timeout, resposta inválida ou witness incerto não recriam permissão.

Os testes `tests/test_ycloud_live.py` exercitam o transporte HTTP real com
MockTransport, o store selado e os runners de produção, incluindo contornos,
alteração de destinatário/conteúdo/chave, pausa/opt-out/handoff, dono/lease,
expiração/janela, concorrência com o witness, restart e resultado desconhecido.
O fechamento cobre APIs suportadas de runtime/manutenção; código arbitrário com
acesso às credenciais do processo continua sujeito à custódia do operador.
Não é prova de restauração conjunta segura nem de execução 24/7.

## Ingresso persistente no Acer

O modo `INGRESS_MODE=vpc` usa o binding VPC Service `YCLOUD_INGRESS`,
restrito na conta Cloudflare ao named Tunnel do Acer, IPv4 `127.0.0.1`,
HTTP8002. O Worker constrói o destino fixo
`http://127.0.0.1:8002/webhooks/ycloud`. Somente POST para o caminho público
`/webhooks/ycloud` chega a esse binding. Os bytes e a assinatura YCloud
são preservados, com limite262144 bytes e timeout5s. Cabeçalhos de
administração e cookies do cliente ficam fora da requisição encaminhada.
Host e Content-Length são definidos pelo transporte.

Na configuração privada do Worker existente, incluir:

```json
{
  "vars": {
    "INGRESS_MODE": "vpc"
  },
  "vpc_services": [
    {
      "binding": "YCLOUD_INGRESS",
      "service_id": "<servico-http-restrito-ja-criado>"
    }
  ]
}
```

Mesclar esses campos à configuração existente, preservando as demais vars,
secrets, migrações, bindings e identidade do Durable Object. Binding ausente
em modo VPC retorna503. A implantação anterior sem esse modo continua
compreendendo INGRESS_URL HTTPS de Quick Tunnel para compatibilidade de leitura.
YCloudGate conserva o código de política, orçamento e consumo único.
O serviço VPC escolhe host/porta pela configuração registrada na conta.
[Referência Cloudflare](https://developers.cloudflare.com/workers-vpc/configuration/vpc-services/)

O conector roda como `livia` pelo modelo `livia-tunnel.service`, usando
`cloudflared tunnel --no-autoupdate --protocol quic run --token-file`.
A credencial pertence ao arquivo0600 no Linux privado indicado no modelo.
O arquivo de log também deve existir com dono `livia` e modo0600 antes
de iniciar a unidade. `systemd-analyze verify` e `systemctl is-active`
verificam as unidades; a métrica loopback
`cloudflared_tunnel_ha_connections` comprova as conexões atuais.

`Registrar-Inicio-Livia.ps1`, executado na conta Windows original, confere
marcador/caminho/versão WSL2 e registra a tarefa
`RJStudio-Livia-Acer-WSL` após login desse usuário. Ela mantém um cliente
WSL em primeiro plano com flock, sem guardar senha. Systemd inicia
backend/painel/conector no guest; o backend conserva boot pausado.
A configuração inicial usa logon interativo.
`Habilitar-Inicio-No-Boot.ps1`, elevado na mesma conta original, verifica
a tarefa e a distribuição próprias, preserva uma cópia XML da tarefa e
configura S4U limitado, somente com gatilho de boot (atraso30s). A conta
registrada é resolvida para SID antes da comparação, incluindo o formato
de nome normalizado pelo Agendador. S4U dispensa armazenamento de senha;
suas limitações de acesso Windows precisam ser verificadas no equipamento.
[Contexto de segurança Microsoft](https://learn.microsoft.com/en-us/windows/win32/taskschd/principal-logontype)

No Acer, a partida fria do guest por S4U e o primeiro reinício real do Windows
passaram com backend/painel e ingresso público disponíveis e pausados.
A configuração inicial com dois gatilhos não isolava a partida por boot da
partida por login. Uma segunda solicitação com a tarefa já Running reproduziu
0x800710E0 sob IgnoreNew, sem interromper a instância. O helper agora registra
somente startup. No segundo reinício real, o Windows mostrou novo boot,
somente BootTrigger/PT30S, S4U, tarefa Running/0x00041301 e WSL2 já Running
antes de qualquer comando no guest. Os três serviços e o ingresso público
voltaram automaticamente, com política, publicação, histórico e reservas
preservados. Isso comprova partida pelo boot nesta configuração. Recuperação
de rede/relógio prolongada, capacidade sob carga e operação24/7 ainda exigem
prova própria. A Lívia permanece pausada até a decisão operacional do dono.

Em05/12/2026, um teste real no Acer gerou uma resposta com v11 e foi entregue
uma única vez ao contato já autorizado, com recebimento confirmado pelo dono.
A primeira observação foi interrompida cedo pelo auxiliar deste chat, que
confundiu ready.paused durante a chamada de modelo com pausa durável.
Esse campo reflete disponibilidade e pode ser verdadeiro enquanto a reserva
do modelo está em andamento. Um acompanhamento não deve inferir dele que
houve uma ordem de pausa. A resposta pending foi liberada somente após provar
attempt_count=0, zero tentativas e ausência de todos os marcadores de submissão.
Não houve segunda geração nem reenvio de entrega ambígua. O teste terminou
com três entregas delivered no total e pausa local/externa. Ver o handoff
para a evidência sanitizada e os limites da validação.

## Semântica de mensagem

- Entrada: assinatura `YCloud-Signature` sobre `timestamp.rawBody`, tolerância de
  cinco minutos e binding de WABA/número/lista de participantes. `wamid` identifica
  a mensagem lógica, mesmo com envelope novo. O receipt original não é renovado.
- Janela: source/event/receipt autenticados e consentimento do teste alimentam a
  política compartilhada. History/sync, mídia e eventos sem horário de origem
  não são entrada elegível para geração.
- Intervenção: `whatsapp.smb.message.echoes` é atividade humana; aciona a pausa
  persistente da conversa. Ausência de echo não comprova ausência de intervenção;
  a equipe deve pausar antes de responder manualmente.
- Opt-out: comandos reconhecidos revogam o participante e pausam a conversa;
  reiniciar ou retomar globalmente não concede esse consentimento novamente.
- Saída: intenção UUID persistida na outbox, uma tentativa, gate externo antes do
  HTTP e resultado desconhecido sem reenvio. `externalId` é só correlação.
- Recibos: aceitação não significa entrega. `sent/delivered/read/failed` entram
  pelo mesmo mecanismo monotônico e de correlação já usado pelo núcleo.

Fontes oficiais consultadas em 05/12/2026: [autenticação](https://docs.ycloud.com/en/api-reference/guides/api-fundamentals/authentication),
[receiver](https://docs.ycloud.com/en/api-reference/guides/api-fundamentals/implement-a-webhook-receiver),
[envio direto](https://docs.ycloud.com/api-reference/whatsapp-messages/send-a-message-directly),
[echo do Business App](https://docs.ycloud.com/en/api-reference/guides/examples/webhook-examples/whatsapp-business-app-sent-message-sync-webhook-examples).
