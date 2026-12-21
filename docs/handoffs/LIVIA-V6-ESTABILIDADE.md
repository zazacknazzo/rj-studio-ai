# Estabilização da Lívia V6

Branch exclusiva codex/livia-v6-estabilidade-20261221, base origin/main
65a2674003855eac0383627fa98801504d1fb959. Sem alteração de público ou preços.

## Reconciliação

Reaplicados luna37.patch e conversa-v2.patch. Conferência byte a byte com o
src montado e com o módulo baixado do Worker ativo. Backup privado 17 com
restore PG isolado, conferência lógica e cifragem verificados. Os eventos de
migração precisam continuar legíveis. Preservar o mesmo Durable Object.
Passaram 97 testes locais de cotação, uso e continuidade. Há quatro linhas
longas no código recuperado. Próximo comando após git fetch origin e conferência
de SHA, `ruff check src`. Pendentes validação de ambiguidades, correção única
com teto independente por inferência, publicação editorial e reinício.

## Conversa e validação

Base operacional recuperada em ce7765ee10a8e47350ba207bd3dc6b6bd8a0c066.
Os rastros do canal registravam três vetos distintos, wrong_price_variant,
unavailable_operational_confirmation e unsupported_monetary_amount. Não há
texto rejeitado para atribuir ao modelo. O perfil ativo era anterior ao da
main. A nova voz é editorial e precisa ser publicada pelo painel preservando
items. Não há comprovação de inclusões ou tarifa de retoque da progressiva.
Passaram 45 testes de cotação. Os cinco cenários passaram com o Luna isolado,
incluindo preço com e sem modalidade definida. Um teste adicional de faixa
com ressalva depois da vírgula expôs falso veto, corrigido e revalidado.
Próximo comando, `pytest tests/test_native_quote.py tests/test_native_factual_guard.py`.
