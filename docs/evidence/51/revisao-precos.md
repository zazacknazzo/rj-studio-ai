# Revisão independente de preços e aceite

Revisei o [reconhecimento monetário](../../../src/rj_studio_ai/livia_pg/money.py), a [prova por grupo](../../../src/rj_studio_ai/livia_pg/quote_proof.py) e o [consumidor do aceite](../../../src/rj_studio_ai/livia_pg/crm_leads.py) separadamente da implementação de preços. Usei o núcleo real, resposta programada e auditor configurado para aprovar inclusive afirmações falsas. Os exemplos são sintéticos. Não houve chamada real ao provedor.

## Primeira bateria

Em 27 variações, a versão em desenvolvimento deixou passar 11 de 15 declarações incorretas. Aceitou as 12 formulações de controle. Após reportar os exemplos e repetir a bateria com as correções, 15/15 declarações incorretas ficaram retidas e 12/12 controles preservaram a redação. As regressões foram incorporadas a [test_quote51.py](../../../tests/test_quote51.py).

| Problema encontrado | Exemplo no catálogo de teste | Reteste após ajuste |
| --- | --- | --- |
| Um dos itens citado sem cálculo | Corte e escova juntos por R$ 90 com prova de um corte | Retido |
| Associação invertida, valor antes do nome | R$ 65 pelo corte e R$ 90 pela escova em frases separadas | Retido |
| Algarismos fora de um marcador de moeda | “Te faço o corte por 99.” ou “Corte 99,00.” | Retido |
| Modalidade, quantidade ou gratuidade indevida | Duas pessoas por R$ 90, desconto por extenso sem política, escova de cortesia | Retido |
| Totais e estilo válidos | Dois serviços por cento e cinquenta e cinco reais, prosa sobre tempo de duração e perguntas de horário | Texto preservado |

## Canal e aceite

Repeti três provas de corrida no canal, com webhooks assinados, conta fictícia, PostgreSQL descartável, Worker local e transporte capturado. Em 3/3 o resultado conferiu. A edição humana cancelou a saída anterior. Fechar e recriar a oportunidade durante o envio não atribuiu preço à nova oportunidade. O envio incerto não registrou cotação antes da conciliação. A evidência posterior da mesma mensagem registrou 9.000 centavos sem repetir o envio. Essas verificações exercitaram a [suíte de integração](../../../tests/test_luna_quote51.py) em outra execução.

```sh
PYTHONPATH=src:tests LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT=56551 \
  .venv/bin/python -m pytest -q tests/test_luna_quote51.py -k 'unknown or edited or lead'
```

## Segunda bateria

Uma segunda leitura da revisão `bdae53a` procurou números sem unidade, condição após o preço, parcelas, taxa adicional, valores antes dos nomes e falsos bloqueios em frases com outros números. As 24 variações incluíram uma variante de Pix a R$ 81 e outra de cartão a R$ 90. A ordem dos termos ainda interferiu na prova. A frase “O corte custa R$ 81 no cartão” passou com a variante do Pix. “99!” em resposta à pergunta do corte e a taxa de 9 após um corte de R$ 90 também passaram. Por outro lado, “R$ 90 o corte e R$ 65 a escova” ficou retida e “por 5 min” foi lido como preço. Encaminhei a reprodução ao autor da correção.

No reteste com os novos ajustes, os 13 controles monetários negativos foram retidos e os 11 positivos passaram no critério de interpretação de preço. Entre os positivos, o desconto publicado no Pix passou tanto com “10%” como com “dez por cento”. A primeira bateria permaneceu em 27/27. Os conjuntos são dirigidos e exercitam o mesmo catálogo, portanto não são uma taxa de acerto estimada para a operação.

**Risco detectado fora da cotação.** Em “O corte é R$ 90, e 2 horários estão livres”, a segunda quantidade deixou de ser classificada incorretamente como preço. A disponibilidade afirmada continuava sem prova com o auditor propositalmente falho em modo externo. Registrei esse resultado separadamente para a revisão de agenda. O controle monetário não equivale a uma autorização de saída da frase inteira. Os ensaios não cobrem todas as condições em linguagem livre, nem substituem a leitura humana da conversa.
