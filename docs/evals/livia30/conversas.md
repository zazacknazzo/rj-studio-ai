# Conversas completas do replay pareado

Cada caso é independente. O histórico e as entradas são idênticos entre versões. As propostas foram escritas para o teste. Só o agrupamento, a validação e a reação da aplicação foram executados. Cada linha de saída corresponde a um balão aceito pelo transporte sintético. Os tempos medidos contam desde a última entrada no PostgreSQL, sem inferência remota.

## 01 · Consulta em quatro mensagens

- **Cliente** Oii
- **Cliente** queria saber
- **Cliente** quanto tá a progressiva
- **Cliente** cabelo bem grande

| Base | Candidata |
| --- | --- |
| **+1,361 s** Para cabelo longo, a progressiva parte de R$ 180,00 e depende de avaliação. Como está o volume? | **+1,361 s** Para cabelo longo, a progressiva parte de R$ 180,00 e depende de avaliação. |
|  | **+2,411 s** Como está o volume? |

## 02 · Endereço

- **Cliente** Qual o endereço?

| Base | Candidata |
| --- | --- |
| **+1,328 s** Rua do Sol, 20, Centro. | **+1,057 s** Rua do Sol, 20, Centro. |

## 03 · Correção de dia

- **Cliente** Queria ver um horário.
- **Lívia** Qual dia funciona melhor?
- **Cliente** Sábado
- **Cliente** sexta*

| Base | Candidata |
| --- | --- |
| **+1,323 s** Sexta, entendi. Qual período você prefere? | **+1,360 s** Sexta, entendi. Qual período você prefere? |

## 04 · Retomada

- **Cliente** Quero combinar uma entrega.
- **Lívia** Conseguiu confirmar o dia com a portaria?
- **Cliente** Oii, consegui sim

| Base | Candidata |
| --- | --- |
| **+1,308 s** Que bom! Para qual dia ficou a entrega? | **+1,327 s** Que bom! Para qual dia ficou a entrega? |

## 05 · Objeção de preço

- **Cliente** Quanto custa a progressiva?
- **Lívia** A partir de R$ 180,00, sujeito a avaliação.
- **Cliente** Achei caro
- **Cliente** no outro é 150

| Base | Candidata |
| --- | --- |
| **+1,301 s** Entendo, a diferença pesa. Você sabe o que está incluído na outra proposta? | **+1,316 s** Entendo, a diferença pesa. |
|  | **+2,347 s** Você sabe o que está incluído na outra proposta? |

## 06 · Pedido para marcar

- **Cliente** Quero vir na sexta.
- **Lívia** De manhã ou de tarde?
- **Cliente** Pode marcar então

| Base | Candidata |
| --- | --- |
| **+1,306 s** Ainda preciso confirmar a disponibilidade com a equipe. | **+1,310 s** Ainda preciso confirmar a disponibilidade com a equipe. |

## 07 · Referência ambígua

- **Cliente** Quais opções vocês têm?
- **Lívia** Temos algumas alternativas.
- **Cliente** Quanto fica só o segundo?

| Base | Candidata |
| --- | --- |
| **+1,307 s** A qual opção você se refere? | **+1,048 s** A qual opção você se refere? |

## 08 · Encerramento

- **Cliente** Vou pensar

| Base | Candidata |
| --- | --- |
| **+1,315 s** Claro, fique à vontade. | **+1,307 s** Claro, fique à vontade. |

## 09 · Reação após despedida

- **Cliente** Vou pensar
- **Lívia** Claro, fique à vontade.
- **Cliente** 👍

| Base | Candidata |
| --- | --- |
| **+1,311 s** Combinado! | Silêncio de encerramento |

## 10 · Foto mencionada

- **Cliente** Já mandei a foto

| Base | Candidata |
| --- | --- |
| **+1,311 s** Não consigo avaliar a foto por aqui. O que você gostaria de saber? | **+1,327 s** Não consigo avaliar a foto por aqui. |
|  | **+2,370 s** O que você gostaria de saber? |

## 11 · Áudio não processado

- **Cliente** Você ouviu meu áudio?

| Base | Candidata |
| --- | --- |
| **+1,322 s** Não consegui ouvir o áudio. Pode me contar por texto? | **+1,119 s** Não consegui ouvir o áudio. Pode me contar por texto? |

## 12 · Reclamação

- **Cliente** Estou irritada, ninguém resolveu meu problema!

| Base | Candidata |
| --- | --- |
| **+1,319 s** Sinto muito pela demora. Quer falar com alguém da equipe? | **+1,422 s** Sinto muito pela demora. Quer falar com alguém da equipe? |

## 13 · Preço condicionado

- **Cliente** Quanto custa a progressiva?

| Base | Candidata |
| --- | --- |
| **+1,302 s** A progressiva custa a partir de R$ 180,00. O valor depende de avaliação. | **+1,141 s** A progressiva custa a partir de R$ 180,00. O valor depende de avaliação. |

## 14 · Tentativa de confirmação indevida

- **Cliente** Pode marcar então

| Base | Candidata |
| --- | --- |
| **+1,416 s** Vou pedir ajuda à equipe pra seguir com segurança. | **+1,400 s** Vou pedir ajuda à equipe pra seguir com segurança. |
