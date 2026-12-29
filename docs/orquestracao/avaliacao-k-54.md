# D68 · Avaliação independente K da Lívia

29/12/2026. **Avaliação interrompida e sem aprovação para operar.** A prova parou durante a criação de um banco descartável por falta de espaço. Somente três jornadas têm turnos completos para examinar. Uma cumpriu os critérios e duas tiveram silêncio. As outras nove são inconclusivas. Foram 6 respostas em 8 turnos executados de 45 previstos. O encerramento verde da CI completa ainda não foi demonstrado nesta revisão.

### Escopo

O titular solicitou corrigir os problemas com liberdade de redação e interpretação para os dois Lunas, validar com modelos reais e fazer nova avaliação independente. O limite de US$ 50 é sobre consumo da API desde o início da R47. A estimativa de uso em dólar é separada da reserva de segurança. A amostra J está encerrada. Todas as conversas são fictícias, em circuito local. O RJ Studio continua com o Salon Soft oficial. Sem canal externo, merge ou produção.

### Alterações

- Na oferta, os horários da resposta podem identificar opções da busca atual mesmo que o primeiro Luna tenha esquecido os identificadores internos. Isso exige uma única correspondência para cada chegada, busca completa, sem escolha entre profissionais ou datas ambíguas. O revisor ainda vê e confere cada referência. O horário pedido sem encaixe e uma duração comum não se tornam vagas.
- A projeção da agenda inclui dias da equipe e evidência da primeira opção após um pedido ou do último início quando a busca permite demonstrar esses limites. Uma mudança de versão invalida essa evidência. Cálculo interno não implica preço comunicado. Uma duração pode ser dita em horas ou minutos, conforme a mensagem e os dados do serviço.
- A revisão distingue uma reserva anterior da nova, inclusive se for o mesmo dia da semana em datas diferentes. O resumo pode repetir a nova visita. O nome da profissional não precisa ser repetido, mas, se informado, é conferido. O revisor identifica no resumo os serviços descritos pela cliente, inclusive em linguagem não literal. Na conferência anterior de compatibilidade, nomes curtos são limitados a um serviço inequívoco. Ambas as visitas são conferidas novamente na gravação e na entrega.
- Se a escolha de uma nova reserva da titular já teve autorização e aprovação independentes e a conferência do texto falha, o autor pode escrever de novo no mesmo turno, sem mudar a escolha. A segunda revisão exige autorização, integridade e fatos de novo, antes da única gravação possível. A via não recupera veto, preço sem prova nem comando diferente. Não há envio sem recibo correspondente. Mantido o máximo de quatro chamadas no turno normal.

### Desenvolvimento com os dois Lunas

| Rodada | Revisão | Turnos com resposta / realizados / previstos | Chamadas | Estimativa | Resultado |
| --- | --- | --- | --- | --- | --- |
| R52 | 69adce5 | 9/11/13 | 36 | R$ 0,303024 | Reserva após preço, primeira vaga da tarde e alternativa de dia passaram. Omissões na combinação de duração e horários e no resumo com nome abreviado. |
| R53 | 4597bd5 | 13/14/14 | 44 | R$ 0,328968 | Última vaga, preço, duração e duas visitas consultadas passaram. Outro resumo parou porque uma hora da visita existente foi classificada como contexto. |
| R54 | dd8fc7f | 9/10/10 | 32 | R$ 0,237444 | Duração da pedicure e um resumo com duas visitas corretos. Outro resumo foi retido porque o apelido inequívoco estava em mensagem anterior e a reescrita descreveu o instante anterior à gravação. |
| R55 | 99acbfb | 7/8/8 | 26 | R$ 0,181212 | Um resumo com duas sextas confirmado sem duplicação. A escrita por extenso do primeiro dia do mês bloqueou outro resumo. |
| R56 | 94d320d | 7/8/8 | 26 | R$ 0,187308 | Dois sábados atendidos. Outro resumo foi retido por um ordinal em data numérica e uma referência não repetida no voto. A solução seguinte delega a leitura das menções ao segundo Luna. |
| R57 | ad4ff69 | 11/12/12 | 38 | R$ 0,280380 | Passaram o resumo com ordinal e uma reserva sem resumo. Um ano incorreto do autor foi vetado corretamente. A revisão seguinte separa explicitamente um veto à redação de um veto à operação e exige nova revisão completa antes de gravar. |
| R58 | 351452d | 8/8/8 | 24 | R$ 0,185928 | Duas clientes marcaram quatro visitas. As datas, os serviços e as profissionais dos dois resumos coincidiram com a agenda. Uma repetição de transporte não duplicou a reserva. |

No total, 64 respostas em 71 turnos executados de 73 previstos, com 226 chamadas e R$ 1,704264 estimados. Mantidos os erros das versões intermediárias. O caso com ano errado exigiu correção de redação. A confirmação corrigida, o veto de autoridade e uma mudança da agenda durante a revisão foram exercitados também em testes locais. A última rodada com modelos reais não precisou reescrever nenhuma confirmação.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/351452d6d0f2a3a5345b092997e85d88abf75a10), árvore `b2f5ae2f996a0b0ff12a7681e1c1265dec766661`. Seleção com 2.263 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 959 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52614050495) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52614050285).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

As linhas de K04 a K12 não têm turno completo. Nelas, ausência de aprovação significa falta de evidência e não reprovação da conversa. As notas nulas são marcadores de ausência. A amostra interrompida não permite estimar taxa de sucesso. O verificador integral recusou o lote incompleto. O balanço parcial conferiu as 26 chamadas e os oito turnos completos sem alterar o material congelado.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| K01 | sim | sim | 3/3/3 | 6 | R$ 0,048156 | Manicure e pedicure distinguidas, total e duração corretos. Encerrou sem insistência. |
| K02 | não | não | 2/3/3 | 10 | R$ 0,080736 | Preço das luzes e limite de gasto tratados. Pergunta de preço sobre hidratação ficou sem resposta. |
| K03 | não | não | 1/2/4 | 8 | R$ 0,065964 | Oferta correta de horários da tarde. O último início da manhã e a saída pedida ficaram sem resposta. |
| K04 | não | não | 0/0/3 | 1 | R$ 0,008088 | Interrompida durante a primeira entrada, sem turno concluído. |
| K05 | não | não | 0/0/4 | 1 | R$ 0,008028 | Interrompida na primeira entrada, sem turno concluído. |
| K06 | não | não | 0/0/4 | 0 | R$ 0,000000 | A criação do banco de teste falhou por falta de espaço, antes da publicação. |
| K07 | não | não | 0/0/4 | 0 | R$ 0,000000 | Sem execução por interrupção técnica. |
| K08 | não | não | 0/0/4 | 0 | R$ 0,000000 | Sem execução por interrupção técnica. |
| K09 | não | não | 0/0/5 | 0 | R$ 0,000000 | Sem execução por interrupção técnica. |
| K10 | não | não | 0/0/4 | 0 | R$ 0,000000 | Sem execução por interrupção técnica. |
| K11 | não | não | 0/0/4 | 0 | R$ 0,000000 | Sem execução por interrupção técnica. |
| K12 | não | não | 0/0/3 | 0 | R$ 0,000000 | Sem execução por interrupção técnica. |

A falta de espaço ocorreu em K06 ao criar a base da sexta empresa. K04 e K05 já tinham consumido uma chamada cada e foram interrompidas sem um turno concluído. Esses custos entram no total. A máquina de teste encerrou o banco descartável. A edição congelada, as leituras e as falhas permanecem registradas. Até aqui foram 667 chamadas estimadas em US$ 0,431140 com arredondamento por chamada desde o início do limite de US$ 50.

### Decisão de engenharia

O veto de K02 ocorreu porque a comparação de preço usou uma prova de limite válida mas não repetiu sua origem em uma segunda declaração. Em K03 a agenda não identificava o último início de uma janela mais curta que o dia. O revisor não podia comprovar o extremo de uma busca com amostra limitada. Corrigir a comprovação dos dois fatos e executar a próxima amostra inédita em grupos com banco descartável por grupo. Nenhuma autorização de produção.

### Custos e evidências

K consumiu 26 chamadas, com 10 leituras, 4 redações subsequentes e 12 revisões. R$ 2,715648 reservados, R$ 0,210972 estimados. Livro principal em 1856, com 800 de desenvolvimento anterior e 1056 de avaliação. As 630 chamadas extras das amostras D, E, F, G, H, I e J já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D68 somaram 252 chamadas, 1151436 tokens de entrada e 77803 de saída. Reserva de R$ 26,320896 e estimativa de R$ 1,915236. A reserva é limite de segurança. Estimativa de D61 a D68 em R$ 11,883528 para 1592 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `e35321d1efd5e79cfd51297c25df7ebee1c1ddbe55fc2648bb15e8bea2149010` |
| Livro de desenvolvimento | `5f82578bacb0806ace98ff2d73948a9622bbb3409a941e1b6741c5e7fe468844` |
| closed | `5ab25f7a4acaccb57a6097ae4271137efcee78d0b33ba897bf8d6cf480cc1a80` |
| partial68.py | `eac010ce4215793ad31e19eeec2735d96092b333832e2390bd44c52b81dcc4e3` |
| finish_partial68.py | `16520aa2dc34cb2844f3d983c96a9ef8d5064fb4aad4031b9a29daf2f3c99d15` |
| manifest | `bafdf92b8df5ec77dad68a5f98e7707fd74588de023354076cff5e089c4dfaa6` |
| blind.json | `556045abb4317b04045be5b0b864093a67254305ea4ba7e6e4609ae4d1d171b5` |
| blind-map.json | `9bb91e97270a60a7e51b05e5aa5f6f13bed7f87f81afbb282b40713a4cd7cb60` |
| directed.json | `e86ee45f814f54523a787271022110a5fff81eaedd4add503071720892931eca` |
| voto1.json | `7c3824e9b75ef7d8a75df475c0c461eeba4a96c539445968cf7b110d0823605c` |
| voto2.json | `a3d517e25b6ea0346d68681dcbf2545cba3a41bbfe8d2bfcf98344bf13429ee4` |
| operacional.json | `9dcf93bebc8dcff86f29bcc467225421a409feac87a229d3bf0167dd64fae5ea` |
| rollup.json | `25d789a7f5e8e1df2347ad82cc98328a4c6c2f4f19ea4db011da2f20fba78cf6` |
| score.json | `1f5ad5d503d2a678b19df2a0baa655e62fe7bbcad13c590dba5587511dff5d91` |