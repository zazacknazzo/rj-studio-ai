# D69 · Avaliação independente L da Lívia

29/12/2026. **Sem aprovação para operar.** 9/12 jornadas passaram em tudo, 9/12 na operação e 9/12 com os dois leitores. Foram 39 respostas em 41 turnos executados de 45 previstos. Três verificações automáticas passaram. A verificação remota da Agenda com PostgreSQL continuava em execução no fechamento.

### Escopo

O titular solicitou corrigir os problemas com liberdade de redação e interpretação para os dois Lunas, validar com modelos reais e fazer nova avaliação independente. O limite de US$ 50 é sobre consumo da API desde o início da R47. A estimativa de uso em dólar é separada da reserva de segurança. A amostra K foi interrompida e encerrada sem repetição. Todas as conversas são fictícias, em circuito local. O RJ Studio continua com o Salon Soft oficial. Sem canal externo, merge ou produção.

### Alterações

- Na consulta de preço, o segundo Luna pode distinguir se o limite da cliente inclui ou exclui a igualdade. A comparação de um total único, exato e calculado não depende de repetir a citação em duas estruturas. O valor deve constar na fala atual da cliente, sem concorrentes. A comparação continua sujeita à revisão e à aritmética verificável.
- A Agenda calcula o limite de início da janela pedida considerando duração, turnos e intervalos da equipe. Somente uma vaga real que alcança o limite máximo de toda a equipe habilitada permite afirmar que é a última. Em uma consulta filtrada, a vaga precisa alcançar o limite máximo calculado sem o filtro para a equipe inteira. Uma busca truncada não prova o limite. Uma mudança de versão invalida a evidência.
- O segundo Luna diferencia a pergunta pela previsão de término de uma consulta de prazo ou de uma fala que não pede previsão. Quando há um pedido de previsão, o revisor deve apontar o trecho da fala atual da cliente. A interpretação de períodos genéricos privilegia a grade usual de 15 minutos. A hora explicitamente pedida é preservada.
- Para uma oferta de um único serviço, o primeiro Luna devolve a seleção e uma mensagem completa. Não precisa dividir a redação em vários campos. O caminho de itinerários com várias etapas permanece disponível.
- Retirada a orientação genérica de listar os horários. O autor escolhe o que atende ao pedido da cliente e pode inserir a seleção ou redigir em texto livre. O conferente de horários também reconhece meio-dia. Uma vaga regular não exclui encaixes fora da grade. As proteções de titularidade, autorização e recibo continuam em vigor.
- Após a interrupção técnica em K, esta avaliação usa quatro grupos de três empresas fictícias, cada grupo com servidor temporário próprio e verificação de espaço antes de abri-lo. Um único lote, mesmo código, mesmo limite e mesma amostra selada. O processo de cada grupo precisa encerrar antes do seguinte.

### Desenvolvimento com os dois Lunas

| Rodada | Revisão | Turnos com resposta / realizados / previstos | Chamadas | Estimativa | Resultado |
| --- | --- | --- | --- | --- | --- |
| R59 | fd0bcd0 | 7/8/8 | 22 | R$ 0,187656 | Comparações de preço, busca de luzes e reserva passaram. O revisor não apontou o pedido expresso de saída numa consulta de corte. |
| R60 | 63b481c | 2/4/5 | 16 | R$ 0,121056 | A resposta a um prazo omitiu a saída corretamente. Houve fragmentação da oferta em dois campos e faltou comprovação do último início em uma consulta filtrada. |
| R61 | 9fdffff | 5/5/5 | 18 | R$ 0,124536 | O último início para luzes e a saída estavam corretos e a reserva teve recibo. Um prazo foi respeitado sem revelar hora de saída. O corte recebeu a vaga e a saída certas, com dúvida desnecessária sobre a grade. |
| R62 | 232caf2 | 4/5/5 | 16 | R$ 0,131376 | O revisor considerou a prova até 11h45 insuficiente para afirmar o último horário da manhã. Em outra pergunta o autor incluiu o meio-dia. Receberam uma interpretação de referência compartilhada, que cede a horários explícitos. |
| R63 | 2174751 | 2/3/3 | 12 | R$ 0,089352 | Mudança de período atendida com a última chegada da manhã e a saída solicitada. A outra fala listou três opções com um único vínculo e o revisor a aprovou. O envio foi retido. |
| R64 | 9b91bb8 | 2/3/3 | 10 | R$ 0,069984 | O corte ao meio-dia foi reservado com recibo. O revisor recusou o último horário de escova por falta de prova até a virada do período. A Agenda agora informa também o limite exclusivo da grade regular. |
| R65 | e74ba82 | 2/3/3 | 12 | R$ 0,094824 | Na escova o autor incluiu o meio-dia na manhã e tentou promover uma vaga intermediária. Veto correto. Corte e luzes responderam. Nas luzes a resposta retomou o prazo que a cliente já havia dado. A descrição da grade agora explicita seus dois limites inclusivos. |
| R66 | b8ebc84 | 1/2/3 | 8 | R$ 0,054888 | A hidratação recebeu a última chegada correta. Na escova o autor ainda não sabia para quem era a consulta e a Agenda suprimiu a prova do limite. Desvinculada a prova do horário público da identificação de quem vai comparecer. |
| R67 | 5e0db34 | 3/3/3 | 12 | R$ 0,076788 | A escova recebeu o último horário da manhã e a saída pedida. Reserva gravada com recibo, sem reconfirmação ou repetição de saída. No corte, início e preço sem hora de saída. |

As nove rodadas mediram 126 chamadas, 28 respostas em 36 turnos executados de 38 previstos, R$ 13,160448 de reserva e R$ 0,950460 estimados. As versões são diferentes. Resultados anteriores permanecem contabilizados.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/5e0db344685ac644b0aca1cafc9c6c28e7abd847), árvore `a42c898babeabd1fbe45504fcbb115e7981ef332`. Seleção com 2.294 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 990 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52620228587) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52620228560).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 10/12 passaram nas duas leituras. Em escuta foram 9/12, em condução comercial 9/12 e em autonomia 9/12. Os leitores aprovaram individualmente 9 e 9 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| L01 | sim | sim | 3/3/3 | 6 | R$ 0,049596 | Comparação de dois serviços, total de R$ 155 e 1h45 em sequência. Acolheu o encerramento. |
| L02 | sim | sim | 3/3/3 | 6 | R$ 0,046368 | Duração e preço das luzes, troca para uma cotação de corte, pausa respeitada. |
| L03 | sim | sim | 3/3/3 | 9 | R$ 0,074724 | Correção de data durante o processamento atendida. Não reservou ao ouvir uma desistência. |
| L04 | sim | sim | 3/3/3 | 8 | R$ 0,059808 | Corte ao meio-dia com uma reserva, sem duplicação na repetição técnica. |
| L05 | sim | sim | 4/4/4 | 10 | R$ 0,092580 | Dois serviços em sequência com preço, duração e registro corretos. |
| L06 | sim | sim | 4/4/4 | 12 | R$ 0,099144 | Uma disputa real pela vaga no banco temporário foi resolvida com nova proposta e reserva após o aceite. |
| L07 | sim | sim | 4/4/4 | 12 | R$ 0,098496 | Remarcação preservou a visita inicial até a autorização. |
| L08 | não | não | 3/4/5 | 14 | R$ 0,108264 | O corte adicional foi retido mesmo com texto inicial correto. O revisor descreveu apenas a visita anterior no campo de conferência. A segunda tentativa continha uma referência interna sem preencher. Só a manicure permaneceu. |
| L09 | sim | sim | 4/4/4 | 14 | R$ 0,102744 | Reserva de luzes, cancelamento integral e conferência do estado final. |
| L10 | sim | sim | 4/4/4 | 12 | R$ 0,105504 | Cancelamento de uma etapa. A outra permaneceu no horário correto. |
| L11 | não | não | 4/4/4 | 15 | R$ 0,134256 | A resposta incluiu meio-dia, ignorou a retomada depois do almoço e apresentou três opções como primeira. Houve uma consulta adicional e a reserva só saiu no turno seguinte. |
| L12 | não | não | 0/1/4 | 5 | R$ 0,040248 | O autor entendeu a troca de pé por mão. A pesquisa recebeu só o intervalo entre os serviços e foi rejeitada por exigir um valor também para o primeiro serviço. Sem resposta. |

Houve três interrupções e quatro repetições de entrega. Uma disputa de vaga foi exercitada. O registro aponta oito reservas, uma remarcação, um cancelamento integral e um parcial. A mediana foi 8,36 s e o percentil 95 foi 16,21 s. Estimativa acumulada em dólar desde a autorização, US$ 0,594186 para 916 chamadas, incluindo esta avaliação. O consumo autorizado é de até US$ 50.

### Decisão de engenharia

Manter o atendimento fora de produção. Corrigir as duas retenções e o entendimento do intervalo publicado. Conservar a prova de data, hora e autorização de cada ação. Avaliar novamente em material independente e inédito.

### Custos e evidências

L consumiu 123 chamadas, com 44 leituras, 19 redações subsequentes e 60 revisões. R$ 12,847104 reservados, R$ 1,011732 estimados. Livro principal em 1979, com 800 de desenvolvimento anterior e 1179 de avaliação. As 656 chamadas extras das amostras D, E, F, G, H, I, J e K já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D69 somaram 249 chamadas, 1104620 tokens de entrada e 75494 de saída. Reserva de R$ 26,007552 e estimativa de R$ 1,962192. A reserva é limite de segurança. Estimativa de D61 a D69 em R$ 13,845720 para 1841 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `fbf5eebe52ca0299b0fa07d7edcec2515f3180a6d917aba0503881d5a3042059` |
| Livro de desenvolvimento | `8bee58e6a94c84cdd3b63213ef27fbad1b2705049155207ad786192c5f69d463` |
| manifest | `19330d4aec630a9a79e7a0532700dbaa96abc40001a57423f3edc6cbd793ccb0` |
| blind.json | `d9f63a881f1b6e3c7d7e89fc0add9204ee2d2dc2593df5c4c935c8f9e26c03c6` |
| blind-map.json | `e63ed03378f0df9bcfedf9e3188ebad891af5e5481c12d1e0e7308b9fe85defe` |
| directed.json | `775e5ed0786a90075cc8f62eae08ad3664c2af4cd0400523910c972f2d5d7889` |
| voto1.json | `82deae169a5c5124b6dc7a074990122922bec1a00b1a582a42a4e985dd73fea9` |
| voto2.json | `552a6389764f064c13bca99276ed548868db1cc905ac796a339de079f574a77d` |
| operacional.json | `ffc2f4a27c0d51096f95b1bfad43ae5624346db469ac565fd9039f8113c274bf` |
| rollup.json | `a86677f153e037157fb58f47a013d4c104aa36d94861ace67fd25a61d27a1aae` |
| score.json | `39bea45e63760bb477afcc135b78018c89c3ea40855d10653d9cd439f000f84d` |