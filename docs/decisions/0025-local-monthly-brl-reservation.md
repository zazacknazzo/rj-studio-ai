# ADR 0025 — Reserva mensal de IA em reais

Status: accepted

## Contexto

O proprietário autorizou R$50/mês de IA e a continuidade no Acer preservando
consumo, controles e a política anterior. Reserva de tokens/USD não equivale à
fatura em reais. A data do Windows pode mudar e a restauração conjunta segue
sob o risco residual já aceito de AUD-01/AR-02.

## Decisão

Registrar configuração e reservas mensais na mesma cadeia autenticada de
journal/witness/authority, com os mesmos locks, fsync e CAS. Não criar um segundo
contador que possa ser restaurado ou perdido isoladamente e liberar gasto.
Usar inteiros em microBRL, mês civil America/Sao_Paulo, entrada/saída máximas,
conversão de teto R$10/US$ e20% adicionais. Debitar todo o consumo antigo sem mês
do primeiro mês; conservar integralmente reservas incertas, sem estorno.

Obter data por HEAD HTTPS fixo sem credenciais para api.openai.com/v1/models;
usar relógio monotônico por até5min. Uma nova instância perde o cache. Sem data
autenticada, diante de retrocesso ou de tabela vencida, bloquear novas chamadas.
A validade do perfil é fixa a partir da consulta de preços, não renovável por
repetir o botão. Mudança de perfil exige revisão versionada; não deve tornar
ilegível o histórico autenticado do perfil anterior.

A configuração deixa pausado e não altera conta, publicação, política ou seus
limites cumulativos. Estes continuam sendo uma cerca mais restritiva. Um teto
mensal não autoriza apagar/zerar consumo, tornar intentos ilimitados ou declarar
que o ledger de teste é capacidade operacional indefinida.

## Consequências e limites

O painel distingue reserva conservadora, tokens observados e cobrança ainda
não reconciliada. A aplicação controla seu caminho de inferência, não outros
usos da chave ou a fatura do provedor. Nenhuma recarga/hospedagem é contratada.
Falhas parciais de gravação mantêm os bloqueios existentes; não são reparadas
automaticamente. Custódia independente e proteção a rollback conjunto não são
criadas por este incremento.
