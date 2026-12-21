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
