# Acer — orçamento e operação Windows/WSL

Status: approved

Escopo autorizado pelo proprietário em 02/12/2026: continuar da preparação
`windows_wsl / restart_required`, manter Windows, migrar o mesmo estado para
x64, limitar IA a R$50/mês, preservar v11/fatos40/consumo e comprovar reinício.
Posse exclusiva desta branch confirmada neste chat. Sem merge ou hospedagem paga.

## Reserva mensal adicional

Uma configuração autenticada, com CAS de controle e autoridade, registra o teto
fixo de R$50 no journal e no ledger existentes. Exige a política persistente
vigente, pausa e ausência de chamada/entrega ambígua. Não ativa nem renova a
política operacional. Configurar de novo não zera nenhum mês ou contador.

Todos os gastos anteriores sem atribuição mensal são debitados conservadoramente
do primeiro mês. O mês civil usa America/Sao_Paulo. Antes de cada inferência,
reserva-se o limite de entrada em bytes UTF-8 + margem e a saída máxima, usando
inteiros: US$5/M entrada (inclui o maior cache-write padrão), US$10/M saída,
conversão de teto R$10/US$ e margem adicional de 20%. Essa conversão é um teto
deliberadamente conservador, não cotação de mercado. Referência consultada em
02/12: [preços oficiais](https://developers.openai.com/api/docs/pricing).

O perfil aceita somente gpt-6.1-sol, serviço padrão já fixado no contrato,
entrada limitada a128k, sem ferramentas pagas. A tabela precisa de revisão após
31 dias da consulta de preços de02/12 (validade fixa, sem prorrogação pelo botão):
expiração, modelo diferente, tempo não autenticado, retrocesso,
reserva incerta ou saldo insuficiente recusam novas chamadas. A data vem de
HEAD HTTPS sem chave/cliente para api.openai.com/v1/models e é interpolada por
relógio monotônico por até5min. Reiniciar exige obter outra amostra. A data local
do Windows não cria um mês novo. Falha na consulta conserva tudo e bloqueia.

Não há reembolso automático: chamadas incertas continuam integralmente reservadas
e bloqueadas, inclusive em outro mês. Reserva, uso observado de tokens e cobrança
efetiva são informações distintas; cobrança segue não reconciliada. O teto cobre
somente as chamadas desta composição, sob esse perfil e conversão; não controla
outros usos da chave nem a fatura do provedor. Não cria créditos ou recargas.

Os limites cumulativos100 chamadas/1M tokens/US$5/100 intentos são preservados
como cercas independentes. A autorização de R$50 não os remove silenciosamente.
Este incremento não declara operação indefinida além deles: evolução do ledger
e de capacidade permanece separada, sem excluir tentativas ou tombstones.

## Portabilidade e verificação

Mac conserva Colima; Linux/WSL usa Docker Engine e `docker compose`, sem socket
do Mac. A composição amd64 mantém WEBJS2026.11.1 e os mesmos patches, com base
fixada por digest de plataforma. A inspeção do registry não inicia serviços.
Build, recursos e compatibilidade da sessão precisam ser validados no Acer.

A base própria pode ser retomada sem upgrade/reinstalação global. Configuração
WSL pessoal e distribuições não pertencentes ao pacote continuam protegidas.
O relatório não presume atendimento ativo no Mac. O pacote original deve ser
reexecutado depois do reinício físico; este desenvolvimento não supera seu TXT.

O verificador de continuidade compara raízes seladas, versão, fatos, personalidade,
histórico, reservas e intentos com uma referência privada. Não publica conversas,
chaves ou identificadores. Um boot diferente precisa ser demonstrado no Windows;
reiniciar um processo Linux não prova reinício do Windows nem operação sem login.
Systemd isoladamente não mantém WSL vivo ([Microsoft](https://learn.microsoft.com/en-us/windows/wsl/systemd/)).
Nenhum agendamento deve afirmar esse resultado antes da prova no equipamento.

`acer_continuity relocate` adapta somente `settings.runtime` de uma cópia
privada já transferida. Exige mapeamento explícito dos dois checkouts, origem
parada confirmada pelo operador, destino sem processo dono do journal e cópias
idênticas de histórico, journal, ledger, publicação e todos os arquivos regulares
de sessão. Usa CAS e recusa raízes externas/symlinks que escapem do destino.
A confirmação da origem não é lock distribuído nem prova de aposentadoria do Mac.
`--strict-sessions` verifica a cópia antes do primeiro boot; depois do boot, a
sessão pode legitimamente mudar e a verificação da conta é feita pelo backend.
Referências privadas não devem ir ao Git ou ao chat.

Corte real exige emissor de origem parado e impedido de voltar, transferência
privada integral, comparação antes de iniciar, conferência da mesma conta e
teste após reinício. Até haver destino comprovado, não restaurar o Mac por
inferência, iniciar outro perfil, apagar bloqueios ou reenviar unknown.
