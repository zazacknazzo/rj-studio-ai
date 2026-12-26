# Revisão independente da conversa e das provas

O revisor preparou os cenários, o catálogo fictício, a comparação cega e as contraprovas. A integração corrigiu o produto. Esta página descreve inspeção e experimentos com propostas programadas. A qualidade nos dois Lunas reais precisa de evidência separada, identificada pela revisão executada.

## Onde a base conduzia a cliente

Na revisão 3bb814f, a recepção local e o canal tomavam decisões antes da conversa. A busca do catálogo podia perder um serviço já reconhecido. Uma indicação de falta de serviço, pessoa ou horário virava orientação ao autor. O auditor recebia o diálogo, mas só a fala da cliente tinha chaves históricas citáveis. O contrato excluía omissões e certas perguntas do seu escopo. Um texto literalmente verdadeiro podia ignorar uma correção ou reiniciar o atendimento sem receber objeção.

Havia outros caminhos para alterar o sentido. A instrução de agenda externa equiparava consulta com intenção de encaminhar. A correção do texto podia trazer outro pedido de conferência. O contrato de evento exigia um trecho literal do turno atual até para atributos que dependiam da história. O controle de preços interpretava termos e variantes da fala. A busca de memória orientava pedir esclarecimento em função de uma classificação anterior. As sugestões passavam pela mesma triagem antecipada de alterações na agenda.

No modo contextual, conferi a entrada do painel em [turn.py](../../../src/rj_studio_ai/livia_pg/turn.py), a entrada e a sugestão no [canal](../../../src/rj_studio_ai/livia_pg/ycloud.py) e o [diálogo](../../../src/rj_studio_ai/livia_pg/dialogue.py). A leitura vem antes das ferramentas. O autor pode citar a fala da recepcionista. O auditor vê as duas vozes e verifica coerência, contato e autorização. O reparo recebe um esquema restrito à fala e às opções exibidas. Na consulta com continuação, a primeira auditoria é do plano. A segunda é da resposta com o resultado. O teto de quatro chamadas impede novo reparo se a segunda votação rejeitar essa resposta. Em caso de operação já realizada, conferir o recibo antes de qualquer intervenção.

## Contraprovas durante a implementação

Em uma primeira execução local de [13 controles](../../../tests/test_luna_review52.py), antes do congelamento, sete falharam. O revisor comunicou os resultados ao integrador e repetiu os testes após as correções. Outras sondagens trouxeram quatro problemas de escopo, oferta e valor, além de dois erros na origem decimal. Esses achados pertencem a versões intermediárias de trabalho.

| Risco | Resultado observado e proteção retestada |
| --- | --- |
| Proposta como prova de si mesma | A alegação de que a coloração seria permanente passou usando só a proposta, a fase ou a leitura como fonte. Os três casos foram bloqueados após restringir as referências. |
| Voto permissivo na agenda externa | Uma confirmação usou a fala da cliente como comprovante, uma vaga usou o relógio e um envio usou pedido nulo. As três afirmações foram retidas. |
| Pedido com escopo diferente | Um evento de Design autorizava Coloração. Também era possível acrescentar Coloração ao Design. As duas operações perderam a autorização no teste. |
| Ausência de vaga | Uma consulta de opções vazia servia de prova de uma oferta positiva. A contraprova agora exige evidência de uma oferta. |
| Associação dos preços | R$ 63 e R$ 137 eram admitidos na ordem invertida em relação aos grupos declarados. A sequência é verificada. O teste de R$ 62 para um item de R$ 63 também confere uma correção válida e uma reiteração inválida. |
| Limite da cliente | Mencionar R$ 75 disponíveis ao lado de R$ 63 cobrados bloqueava a fala. A indicação do auditor permite conferir o valor na origem sem lançar o limite no CRM. Os centavos de R$ 100,75 chegaram a provar R$ 75 e R$ 75,00 não comprovava R$ 75. Os dois erros foram corrigidos. Uma fala anterior da Lívia não prova o orçamento da cliente. |
| Falso veto e perda de contexto | Programei um veto a uma confirmação legítima e outro a uma repetição indevida. A votação original ficou visível, seguida de reparo e nova conferência. Uma confirmação aprovada passou literalmente. O controle verifica a reação a cada voto. Ele não mede a capacidade do auditor de escolher o voto certo. |
| Operação seguida de veto | Um plano de criação aprovado acionou uma única vez a ferramenta de teste. A resposta incorreta após a criação ficou retida. Um veto ao plano impediu qualquer execução. O identificador privado do comprovante não chegou ao modelo. |
| Privacidade e limite | Um dado fictício da ficha apareceu apenas na entrada autorizada dos dois papéis, inclusive no reparo, fora de instruções e esquemas. Em cem mensagens anteriores, o recorte manteve falas inteiras, papéis e horários correspondentes nas duas chamadas. |

Passaram 23 controles da revisão e um da galeria. Regras de saída conferem números e fontes estruturadas. Se os dois modelos errarem juntos a associação de um serviço, omitirem uma alegação ou classificarem uma promessa como fala sem efeito, ainda existe risco de resposta incorreta. As provas operacionais limitam a escrita. O teste adversarial com auditor permissivo cobre as classes declaradas e não todos os significados possíveis.

A [publicação sintética](../../../checks/livia/catalog52.py) usa a voz publicada, seis serviços com condições, variações por comprimento e avaliação presencial, equipe habilitada, sem sinônimos. Os três cadastros têm nomes, identificadores e ordem distintos. Os [quatro testes](../../../tests/test_catalog52.py) passaram com PostgreSQL local, inclusive reabertura dos três cadastros sem inferência.

Durante a preparação, mudar apenas a propriedade de agenda no armazenamento da base produziu HTTP 403 na apresentação da primeira mensagem. Uma cópia em 3bb814f abriu pelo modo externo original do painel e aceitou duas mensagens programadas. Esse modo antigo não materializou uma ficha de CRM. Registrar a ausência ao comparar com a nova recepção externa. Um erro de apresentação após submissão exige conciliação antes de prosseguir.

## Amostras separadas e comparação

Dois lotes inéditos reservados pelo revisor, cada um com oito diálogos e até 32 entradas por lado. As frases seguintes dependem da resposta entregue. O revisor decide como continuar sem usar o voto ou a ficha para ajudar uma versão. O plano prevê manter a mesma necessidade nos dois lados, respeitar a última intenção, interromper ao ficar sem resposta e preservar as falhas. A amostra seguinte fica reservada para outra revisão. A prova central é separada.

| Arquivo privado | SHA-256 registrado antes do congelamento |
| --- | --- |
| A | `574f97d9bc86055396a6112c769f2c1089dcd1c6d88fa525942103de003c4a8c` |
| B | `09a10f5469203d1c84836fcab072e00afa14ac18c9c65a47fb85754973533637` |
| Protocolo | `b8952c247aeb69a917746ac2e5bbe66f22bff0cac8ee6f53351f340000c6e9f0` |

A [galeria](../../../checks/livia/gallery52.py) alterna as posições com sorteio equilibrado. Mostra só as mensagens e o silêncio, em pares completos. O HTML não contém a chave de versões. A escolha permite A, B, empate ou rejeição de ambas, primeiro turno a mudar e motivo. Exercitei a página com dados simulados em Chrome a 1366, 390 e 320 pixels. Conferi a exibição literal de marcação HTML enviada como mensagem, a separação por avaliador, a persistência após recarga e a exportação de votos em perfil de teste. Não registrei votos reais.

```bash
PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_review52.py tests/test_gallery52.py
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_catalog52.py
.venv/bin/python checks/livia/gallery52.py --base base.jsonl --candidate candidata.jsonl --out par
```

Usar apenas capturas fictícias do laboratório. Cada lado deve ter uma única revisão e origem. O diretório de saída precisa ser novo. Entregar somente galeria.html para o julgamento humano. Guardar chave.json e avaliacao.json com a equipe técnica. Repetir o último comando com `--ratings par/avaliacao.json` e outro diretório de saída para medir a revisão preenchida. Preservar a chave e a página originais de cada rodada, pois uma nova execução sorteia outra ordem.

A medição usa posto superior para p50 e p95 entre submissão e resultado local dos turnos com etapas. Se o consumo de uma etapa for desconhecido, o custo por resolução fica indeterminado. A seção técnica só é calculada após avaliar todos os diálogos. Marcar `eligible` e `resolved` por diálogo. Usar `none`, `expected`, `false` ou `technical` em `handoff`. Contar turnos com repetição e perda de contexto em `repeated` e `lost`. Entre os votos emitidos, registrar vetos indevidos em `false_veto`, propostas com erro material em `material` e erros que o auditor deixou passar em `missed`. Uma intervenção ou silêncio não conta como resolução autônoma. O custo por resolução inclui o gasto dos diálogos malsucedidos.
