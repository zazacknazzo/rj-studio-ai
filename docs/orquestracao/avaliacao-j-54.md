# D67 · Avaliação independente J da Lívia

29/12/2026. **Sem aprovação para operar.** 7/12 jornadas passaram em tudo, 7/12 na operação e 7/12 com os dois leitores. Foram 37 respostas em 40 turnos executados de 45 previstos. O encerramento verde da CI completa ainda não foi demonstrado nesta revisão.

### Escopo

O titular solicitou corrigir os problemas com liberdade de redação e interpretação para os dois Lunas, validar com modelos reais e fazer nova avaliação independente. O limite de US$ 50 é sobre consumo da API desde o início da R47. A estimativa de uso em dólar é separada da reserva de segurança. A amostra I está encerrada. Todas as conversas são fictícias, em circuito local. O RJ Studio continua com o Salon Soft oficial. Sem canal externo, merge ou produção.

### Alterações

- Uma visita mantida pode começar à mesma hora de uma proposta de troca em outro dia. As duas datas, a visita original e a opção de destino precisam de provas distintas. O Luna revisor identifica o significado das horas. As etiquetas de início e de visita anterior podem apontar para o mesmo instante do dia em visitas diferentes.
- Se a titular pede um resumo ao reservar uma segunda visita, a confirmação pode abranger também o compromisso anterior. A nova reserva é da própria titular e tem uma etapa. Na primeira visita podem existir várias. O código confere atribuições de serviço, data, profissional e horários em cada trecho. A operação verifica novamente a visita anterior e a entrega depende da versão vigente das duas. O comprovante privado guarda essa dependência, sem autorizar outra operação.
- A lista vazia demonstra a ausência de visitas. O recibo integral anterior comprova um cancelamento que explique essa ausência. Um recibo parcial não sustenta tal afirmação.
- Os modelos distinguem horário limite de saída pedida e uma busca de um compromisso. Para saber se dá tempo, podem mencionar o prazo da própria cliente sem repetir a chegada. Um prazo inclusivo aceita o término no limite. A ausência de uma hora na amostra de vagas não comprova que esteja ocupada. A orientação admite consultas além das duas semanas exibidas no calendário e explicita a perda de uma vaga e a diferença entre uma ação concluída e uma promessa.
- Isolado um objeto compartilhado entre testes de calendário. Asserções sobre ações negadas e integridade dos vínculos permanecem ativas.

### Ensaios dirigidos

| Rodada | Chamadas | Entregas | Estimativa técnica | Evidências |
| --- | --- | --- | --- | --- |
| R48 | 38 | 11/12 em 14 previstos | R$ 0,310824 | A remarcação e o cancelamento funcionaram. Um resumo de duas visitas ficou retido. Houve perguntas desnecessárias sobre o ano e uma saída espontânea. Duas continuações dependiam de vaga não ofertada. |
| R49 | 42 | 10/12 | R$ 0,339348 | A ocupação concorrente foi comunicada e a reserva composta foi registrada. As datas sem ano foram reconhecidas. Duas recusas em resumos com outra visita e uma resposta com término espontâneo. |
| R50 | 28 | 9/9 | R$ 0,226572 | Dois resumos de visitas, gravação das duas datas com as etapas, resposta só sobre a margem seguida do término quando solicitado e repetições técnicas concluídas. |
| R51 | 18 | 6/6 | R$ 0,150516 | Após o ajuste das dependências, outra reserva independente com resumo de duas datas, uma visita composta, retirada de uma etapa e valor restante de R$ 85. |

O trabalho isolado do GitHub na R50 parou ao importar o conector opcional de banco. Em R51, as consultas ao CRM carregam os componentes necessários só quando há dados persistidos para consultar. O teste de entrega usa o cadastro de teste em memória. Em simulação sem o conector, 101 aprovações e duas dependências opcionais. A seleção PostgreSQL abaixo inclui os testes de integração.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/5e87e8479a02bf3aa02dec1d29a64297bf9f360e), árvore `d55b408586e2b0e29967b0256829d9939ac6e502`. Seleção com 2.125 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 821 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52605568855) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52605568937).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 8/12 passaram nas duas leituras. Em escuta foram 8/12, em condução comercial 8/12 e em autonomia 7/12. Os leitores aprovaram individualmente 7 e 7 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| J01 | sim | sim | 2/2/2 | 4 | R$ 0,034392 | Separou preços e duração e respeitou a pesquisa sem compromisso. |
| J02 | sim | sim | 3/3/3 | 6 | R$ 0,051240 | Comparou os serviços com o orçamento e acolheu a despedida. |
| J03 | sim | sim | 3/3/3 | 9 | R$ 0,073692 | Incorporou a mudança de horário, reservou após o aceite e identificou a profissional. |
| J04 | não | não | 4/4/4 | 14 | R$ 0,123972 | Após o preço conjunto, o sistema recusou uma confirmação sem valor escrito. Nenhuma reserva foi gravada. |
| J05 | não | não | 4/4/4 | 14 | R$ 0,120228 | Afirmou incorretamente que o salão fechava na quarta. O validador confundiu a duração com outra hora e impediu a reserva. |
| J06 | sim | sim | 5/5/5 | 14 | R$ 0,109176 | Identificou a perda da vaga e reservou a alternativa apenas após escolha. |
| J07 | sim | sim | 4/4/4 | 14 | R$ 0,098988 | Concluiu a troca de dia sem duplicar o registro nem a mensagem. |
| J08 | não | não | 3/4/4 | 14 | R$ 0,106056 | A primeira visita ficou intacta. A segunda não foi gravada e o resumo ficou sem resposta. |
| J09 | sim | sim | 4/4/4 | 14 | R$ 0,096012 | Cancelou a visita inteira a pedido e informou que nada restou. |
| J10 | sim | sim | 4/4/4 | 12 | R$ 0,085236 | Cancelou a escova, preservou a hidratação e informou seu preço correto. |
| J11 | não | não | 1/2/4 | 9 | R$ 0,069372 | Entendeu a troca de serviço, mas não entregou a resposta sobre a primeira vaga após o horário pedido e o valor. |
| J12 | não | não | 0/1/4 | 4 | R$ 0,027492 | A oferta em outro dia perdeu o vínculo com as vagas consultadas e não chegou à cliente. |

Foram 6 reservas, 1 remarcação, 1 cancelamento integral e 1 retirada parcial. Foram executadas duas das três interrupções e três das quatro repetições técnicas previstas, além de uma ocupação concorrente. Os turnos não iniciados não recebem crédito. Mediana de 11,13 s, percentil 95 de 20,85 s, máximo de 24,00 s. Os dois leitores e a conferência de operações aprovaram os mesmos sete casos.

Da autorização de US$ 50 ao final de J, foram 415 chamadas estimadas em US$ 0,271322530 pelos tokens ou US$ 0,271537 com arredondamento de cada chamada para cima. As cobranças do provedor podem diferir. O quarto teste de integração de I terminou com sucesso depois do registro anterior.

### Decisão de engenharia

Manter o atendimento do RJ Studio no Salon Soft. As cinco jornadas reprovadas exigem distinguir a duração da chegada, citar preços apenas quando comunicados, conferir dias e limites com a equipe e as vagas atuais, e preservar os vínculos dos horários escritos livremente. Conferir o mesmo serviço mencionado duas vezes sem criar duas reservas. Uma avaliação posterior exige outra amostra inédita.

### Custos e evidências

J consumiu 128 chamadas, com 42 leituras, 23 redações subsequentes e 63 revisões. R$ 13,369344 reservados, R$ 0,995856 estimados. Livro principal em 1830, com 800 de desenvolvimento anterior e 1030 de avaliação. As 502 chamadas extras das amostras D, E, F, G, H e I já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D67 somaram 254 chamadas, 1124577 tokens de entrada e 83103 de saída. Reserva de R$ 26,529792 e estimativa de R$ 2,023116. A reserva é limite de segurança. Estimativa de D61 a D67 em R$ 9,968292 para 1340 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `f4ca293f1e62c1cc11bc91ab22678c1dfb2b4f9b62a1c7fe4db5aa2410a1194e` |
| Livro de desenvolvimento | `0d8edeffe2f9fc8c5de15a85ec937c6962137f3f10cb14ddbd85cb0e4103adc0` |
| manifest | `9d6fae03ce19efb968781cf7b045df7b052c75062571e52d8e5e8ee8084fcf63` |
| blind.json | `827264dc9d63aa7f476591ba017598e45060237f48aab3b712d11948232ef69b` |
| blind-map.json | `7bed9455c9dec74078f17a8a30bbedc45a7d4130185a85712747543dd9b318e8` |
| directed.json | `199696c64d5cd07139ee3dcbfd2ed477129e8600351ec26b76b2462439d54be7` |
| voto1.json | `8a2282eb454aab77ceb39ed51795352228466e62c0e5acfbbdf5014035bcde74` |
| voto2.json | `f72c213e9c05d77bfcb71a2d20d864191fa4babca555dddc679f3d3e415c938e` |
| operacional.json | `06fbf5d96515777cc38989f581fdb8f4d8d51dc432acdf20275f9bda15891735` |
| rollup.json | `53cf258f4b5854acd7b67ae677a1bfbd110bd5676354b28aef14a2f65de68024` |
| score.json | `53f57d6312b3248c5ce3be12dbc3b2b1387f4628bd5d85434a6f4180968e37a8` |