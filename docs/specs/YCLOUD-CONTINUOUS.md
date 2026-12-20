# YCloud contínua e reserva mensal — escopo aprovado em 05/12/2026

O proprietário pediu executar os itens 2 e 3: substituir a janela de teste por
política contínua e configurar teto adicional de R$50/mês de IA. Este chat mantém
a escrita exclusiva desta implementação, confirmada após detectar o avanço do
Acer. Branch autorizada `codex/ycloud-continuous-budget-20261205`, baseada em
`e3a26a2fa115c6b5bdb9769fb6db4c2e95ecef4f`. O Acer conserva a posse exclusiva
de `codex/ycloud-live-20261205`. O checkpoint local foi preservado e incorporou
o avanço Acer sem reescrita ou perda de WIP.
Preservar a lista privada atual de destinatários. Não liberar novos contatos,
contratar hospedagem ou fazer merge na main. Configurar e deixar pausado para
corte coordenado ao Acer; configuração não significa disponibilidade 24/7.

## Política e migração

Manter a identidade do journal e do Durable Object existentes, todos os counters,
registros de tentativa e tombstones. Política contínua autenticada de allowlist,
sem prazo horário, com reserva BRL mensal obrigatória e travas adicionais de
1000 reservas de modelo e 1000 submissões por mês civil America/Sao_Paulo.
São limites de segurança, não franquia prometida. Totais históricos só crescem.
Substituir as cercas do teste de uma hora/20 chamadas somente após o upgrade
explícito da política; conservar a configuração de teste para históricos.

O operador configura por CAS com ambos os lados pausados e uso conhecido. O
witness confere uso anterior, registra a política sem apagar dados e carrega o
consumo anterior no primeiro mês. Configuração repetida não renova prazo de
preços, não zera meses e não rearma intenção. Falha entre aprovação remota e
gravação local fica pausada e admite apenas adoção da mesma aprovação remota.
Reservas anteriores de outro provedor, verificadas no journal/witness e seal
original, são carregadas separadamente no mesmo primeiro mês, com totais e
hash da evidência na política. Não alteram os counters históricos YCloud.
Reconfiguração não pode substituir uma política por outra silenciosamente.

## Reserva financeira

Reaproveitar o perfil versionado de ADR0025: inteiros microBRL, R$50/mês,
conversão conservadora R$10/US$ +20%, entrada limitada a128k, saída até8192,
modelo gpt-6.1-sol e preços padrão já conservadores. A validade fixa de preços
até01/01/2027 às21h de São Paulo (02/01 UTC) não é renovada por este pedido. Política não expira por hora;
preços/tempo desconhecidos ou vencidos bloqueiam novas inferências até revisão.
Não alterar personalidade, fatos ou modelo para resolver consumo.

Reservar localmente e no witness antes de OpenAI. O witness calcula o valor dos
limites de tokens recebidos e decide o mês pelo seu relógio; o host não cria
um mês novo. Localmente manter o relógio autenticado e interpolação monotônica
existentes. Falhas/ambiguidades não estornam reservas. Distinguir claramente
reserva conservadora, tokens observados e fatura ainda não reconciliada.
O teto cobre este runtime, não outros usos da chave nem tarifas WhatsApp.

## Envio e controles

Manter AR-02: autorização de uma tentativa, owner/lease, mensagem exata, permissão
efêmera, hash dos bytes HTTP, política rechecável, janela WhatsApp, opt-out,
handoff e nenhum retry ambíguo. Para política contínua, a intenção externa usa
o ID canônico do inbound e exige reserva de modelo correspondente. Migrar os
tombstones das submissões prévias sem apagar as chaves originais.
Boot/configuração permanecem pausados; emergência revoga a política. AUD-01
continua tecnicamente aberto com aceite do proprietário.

## Aceite

Testes na composição real e no Durable Object: upgrade após vencimento do teste,
allowlist, autenticação/CAS/pausa, reservas e entregas anteriores preservadas,
R$50 antes do HTTP OpenAI, virada de mês e retrocesso, concorrência, replay,
boot, falha parcial, emergência e indisponibilidade. Console deve mostrar modo,
política, reserva/saldo mensal e bloqueios reais. Publicar branch, conferir CI
integral da SHA final e aplicar a configuração privada sem enviar mensagens.
