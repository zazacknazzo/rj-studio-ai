# Conferência de preços e cotações na ficha

Dados fictícios e modelos programados, inclusive um auditor que aprova
deliberadamente alegações falsas. A base foi extraída por `git archive 6399d51`.
Os resultados abaixo são de ensaios locais no Mac. A comparação de atendimento
com modelos reais é independente desta prova.

## Texto aprovado

Publicação de teste com Corte a R$ 90 e Escova a R$ 65. A autora repetiu a
primeira redação quando houve pedido de correção. O teste percorre
[`run_turn`](../../../src/rj_studio_ai/livia_pg/luna.py) com pedido externo.
“Retida” significa que a proposta não foi liberada mesmo após a segunda aprovação.

| Fala sobre o corte | Cálculo | Referências do parecer | 6399d51 | Candidata |
|---|---|---|---|---|
| R$ 90 | Corte | Corte e cálculo | Aprovada | Aprovada |
| R$ 99 | Corte | Corte e cálculo | Retida | Retida |
| R$ 99 | Vazio | Corte | Aprovada | Retida |
| R$ 99 | Vazio | Nenhuma | Aprovada | Retida |
| R$ 99 | Vazio | Escova | Aprovada | Retida |
| R$ 65 | Escova | Escova | Aprovada | Retida |
| R$ 90 | Corte | Escova | Aprovada | Retida |

A prova aritmética de um grupo e a conferência do texto final têm objetivos
diferentes. A [primeira](../../../src/rj_studio_ai/livia_pg/quote_proof.py)
soma unidades da publicação em centavos. Após o parecer, a segunda procura
os [valores monetários](../../../src/rj_studio_ai/livia_pg/money.py) na
**fala inteira**, mesmo com lista de cálculo vazia ou na agenda interna.
Usa os trechos efetivamente auditados, nomes e opções da publicação e, para
uma consulta local, os itens consultados. Quando necessário o servidor
reconstitui a conta. Uma coincidência numérica sozinha não basta. A emissão
mantém o texto da autora.

Uma revisão independente enviou 27 variações. Por exemplo, a primeira solução
ainda aceitava o total do corte para dois serviços, preços trocados quando o
valor vinha antes do nome e uma gratuidade sem respaldo. Após a revisão,
15 casos negativos foram retidos e 12 controles positivos passaram. As
regressões em [test_quote51](../../../tests/test_quote51.py) cobrem também
valor por extenso, centavos, faixa, inicial, avaliação, quantidade, teto da
cliente, concorrente, variante com mesmo valor e desconto autorizado. O
desconto do ensaio é uma opção publicada com preço próprio de R$ 81 e
condição de 10% no Pix. A Lívia não recebe poder de conceder abatimentos.
O teste anterior de cálculo agora fornece alegações para todas as frases
com valores e cita a conta validada. Antes a dupla de teste atribuía até
o preço isolado da Escova à fonte Corte.

A [segunda rodada independente](revisao-precos.md) revelou que ainda era
possível prometer R$ 81 no cartão ou omitir o Pix, cobrar uma taxa extra
sem escrever “R$” e indicar parcelas sem respaldo. Após ajustes, o reteste
reteve as 13 afirmações incorretas e preservou os 11 controles positivos.
Incluí ainda a comparação de variantes na mesma frase com valores antes e
depois do nome, condições numéricas de política publicada e o caso
“Não consigo garantir 100% do resultado”. Uma taxa isolada não lança preço
na ficha.

## Aceite do transporte

As três primeiras provas percorrem ingresso assinado do YCloud simulado,
Worker local, dois pedidos simulados, fila de saída, PostgreSQL e painel.
A mesma resposta de R$ 90 teve um aceite de transporte em cada caso.

| Caminho | Ficha em 6399d51 | Ficha na candidata |
|---|---|---|
| Agenda externa com cálculo | Interesse sem valor | Cotado, 9.000 centavos |
| Agenda própria com consulta de preço | Cotado, 9.000 centavos | Cotado, 9.000 centavos |
| Agenda própria com preço espontâneo | Interesse sem valor | Cotado, 9.000 centavos |

A [mesa](../../../src/rj_studio_ai/livia_pg/desk.py) preserva apenas a prova
necessária ao [consumidor](../../../src/rj_studio_ai/livia_pg/crm_leads.py)
junto das evidências operacionais existentes. A prova vincula entrada,
tentativa aprovada, publicação, resumo do texto, ficha e versões das
oportunidades, itens, modalidade, quantidades e centavos. O banco pertence
a uma só empresa. A mensagem de resposta liga a prova à entrega única.
A transação confere o corpo, o aceite, a ficha atual e as versões. A chave
do recibo de cotação é a entrega. Repetir o webhook ou o consumidor não
duplica a cotação. Uma faixa ou um mínimo não vira preço fechado na ficha.

Os [testes de canal](../../../tests/test_luna_quote51.py) também confirmaram
que a fila pendente não avança a ficha. Uma resposta errada ficou sem envio.
A recepção assumiu antes da saída e enviou texto editado no lugar do
automático, que ficou cancelado. Trocar a publicação ou fechar e recriar a
oportunidade durante o envio preservou o fato histórico do aceite sem
aplicar o preço à nova situação. Um resultado incerto ficou sem cotação
até a conferência em pausa, com evidência da mesma mensagem e sem reenvio.
Aceite não comprova leitura nem entrega ao aparelho. Uma atualização de
estado que chegue antes da finalização não deve perder o aceite original.

## Como repetir

Na raiz do clone com PostgreSQL descartável e dependências locais preparadas,
a seleção exercita 86 verificações novas do núcleo e oito do canal. Foram
executadas em recortes durante a implementação, com reteste dos casos corrigidos.

```sh
PYTHONPATH=src:tests LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT=56551 \
  .venv/bin/python -m pytest tests/test_quote51.py tests/test_luna_quote51.py
```

**Limites.** Valores sem unidade em prosa ambígua, condições comerciais em
texto livre e relações implícitas ainda dependem da auditoria semântica. A
prova de desconto pressupõe valor e condição publicados. A resposta editada
pela equipe não herda a prova automática, mesmo que a edição seja legítima.
Uma cotação sem oportunidade automática elegível não cria outra oportunidade.
Os resultados são de controles dirigidos e não medem taxa de erro em produção.
