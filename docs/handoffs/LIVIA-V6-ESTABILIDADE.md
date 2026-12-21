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

## Canal e autoridade financeira

Apenas PG YCloud contínuo aprovado pode corrigir uma rejeição recuperável.
A primeira liquidação é pré-requisito. A segunda reserva usa attempt=2 sob
a mesma identidade, confirmação e recibo distintos e o mesmo teto. Uma única
chave consume. O diário preserva as duas provas financeiras. A métrica PG
é por tentativa de processamento. O rastreio guarda os códigos sem propostas.
Não há repetição de entrega incerta. Pausa, versão, dono e nova entrada são
verificados antes de reservar, após autorização e ao completar.
Passaram 35 testes Worker, cinco cenários PG de correção, concorrência e
conversa no painel. Revisão independente incorporada. Conferir CI e árvore
de main antes do corte. Próximo comando no ambiente isolado já provisionado,
`LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 pytest tests/test_pg_pilot.py -k one_correction`.

Na instalação, pausar pelo painel, confirmar inatividade remota e ausência
de pendências, salvar o conjunto fechado e testar restore sem rede. Atualizar
primeiro o Worker preservando namespace, escopo e bindings, conferir bytes,
depois src, perfil, reinício e reconciliação antes de retomar. Não restaurar
saldo ou histórico sobre eventos novos. Para recuar após uma correção paga,
preservar o leitor do novo diário e o Worker compatível, desligar a chamada
corretiva e restaurar a voz via publicação. Antes da primeira correção é
possível voltar ao código recuperado e módulo anterior com tudo pausado.
Não abrir público nem liberar conversas manuais.
