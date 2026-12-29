# D65 · Avaliação independente H da Lívia

29/12/2026. **Sem aprovação para operar.** 2/12 jornadas passaram em tudo, 2/12 na operação e 2/12 com os dois leitores. Foram 19 respostas em 29 turnos executados de 45 previstos. Três das quatro verificações automáticas passaram.

### Escopo

O titular autorizou a revisão da verificação, as chamadas necessárias para validar as correções e uma homologação independente inédita. A amostra G permanece encerrada. O Salon Soft segue oficial no RJ Studio. Sem acesso às conversas reais, disparos, alteração de produção ou merge.

### Correções

- A reserva pode usar a apresentação presente nas mensagens consecutivas ligadas à oferta entregue. A autoria, a origem inequívoca, a confirmação atual e a ausência de conflito continuam obrigatórias. O segundo Luna e a Agenda conferem o vínculo.
- O preço da visita consultada só entra no cálculo se o valor de cada etapa gravada coincidir com o preço fixo publicado. Para responder quanto sobra, o cálculo confere o orçamento informado e os serviços. Referências a horas do dia não são dinheiro.
- Uma pergunta pode ser respondida com uma oferta de consultar a equipe. Abrir a tarefa exige pedido ou aceite. No teste de transferência foi simulada uma pessoa da equipe no painel autenticado. Duas entregas do mesmo pedido geraram um alerta prioritário. A pessoa assumiu, respondeu e devolveu. A resposta foi comprovada antes da devolução e não houve duplicação. Isso verifica o sistema. A disponibilidade de pessoas do salão continua dependendo da operação local.
- Os Lunas recebem a margem até o compromisso para cada opção. Um prazo separado de uma sequência de chegadas pode aparecer na conversa sem virar uma vaga. O primeiro Luna interpreta a restrição, seleciona quais horários oferecer e escreve livremente ao redor deles. O segundo continua avaliando a fala final. A busca protege a diferença entre terminar antes do prazo e terminar exatamente no limite, inclusive nas alternativas após conflito.

- A escolha de profissional na conversa usa os identificadores da Agenda, inclusive entre nomes iguais. O revisor distingue a chegada sem encaixe, a chegada disponível e o limite de saída quando todos aparecem na mesma frase. Cada número precisa coincidir com a busca e o papel conferido.

### Desenvolvimento com os dois Lunas

| Rodada | Chamadas | Respostas | Estimativa | Resultado |
| --- | --- | --- | --- | --- |
| R42 | 23 | 7/8 | R$ 0,180576 | Orçamento, visitas, correção seguida de reserva e consulta fora da lista. Uma combinação de prazo e chegadas retida. |
| R43 | 12 | 1/3 | R$ 0,070020 | Retenções por repetição de horas e por opções de manhã num pedido para depois do almoço. Mudamos a ordem da seleção e o tratamento do prazo. |
| R44 | 16 | 2/4 | R$ 0,099696 | Houve uma resposta válida retida com três papéis de horário na frase e uma consulta com nome no lugar da referência da profissional. |
| R45 | 18 | 5/5 | R$ 0,122880 | Respostas entregues nos quatro pedidos inéditos. Houve consulta com prazo inclusivo, recusa por prazo estrito, alternativas após chegada sem encaixe e reserva de dois serviços com repetição técnica. |

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/39294ebdcd551322d38c733c781a26ecaa6dc00d), árvore `82046b969e3dc7fa4b9cbbdbcf95a2e9c1a33cb2`. Seleção com 1.946 aprovações locais e 330 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 647 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52592930928) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52592930893).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 3/12 passaram nas duas leituras. Em escuta foram 2/12, em condução comercial 3/12 e em autonomia 2/12. Os leitores aprovaram individualmente 2 e 2 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| H01 | sim | sim | 3/3/3 | 6 | R$ 0,041424 | Dúvida sobre outro serviço, cotação e encerramento sem insistência. |
| H02 | não | não | 1/2/3 | 6 | R$ 0,054060 | Ao substituir um serviço, a comprovação do orçamento rejeitou a diferença correta. |
| H03 | não | não | 2/3/3 | 6 | R$ 0,045276 | Reserva gravada uma vez. Entrada final após expiração da sessão de laboratório. |
| H04 | não | não | 0/1/4 | 0 | R$ 0,000000 | O teste expirou antes de receber a correção de serviço. |
| H05 | não | não | 0/1/4 | 0 | R$ 0,000000 | O teste expirou antes da busca. O conflito programado não ocorreu. |
| H06 | sim | sim | 4/4/4 | 12 | R$ 0,101316 | A busca respeitou o intervalo. Duração, reserva e conferência concluídas. |
| H07 | não | não | 2/3/5 | 11 | R$ 0,081156 | A data numérica e o dia da semana receberam papéis diferentes na troca. |
| H08 | não | não | 2/3/5 | 10 | R$ 0,068112 | Ao manter a primeira visita e pesquisar outra, a segunda data impediu a inclusão da hora. |
| H09 | não | não | 2/3/4 | 10 | R$ 0,076932 | Retirada da segunda etapa recusada ao conferir a equipe. |
| H10 | não | não | 2/3/4 | 10 | R$ 0,066588 | A primeira leitura esgotou a saída. A revisão reteve uma limitação inventada. |
| H11 | não | não | 1/2/3 | 8 | R$ 0,069300 | A pergunta de preço e término teve a parte do término mal classificada. |
| H12 | não | não | 0/1/3 | 4 | R$ 0,024684 | Ao oferecer uma alternativa em outro dia, a hora não foi incluída. |

Uma interrupção de cerca de 22 minutos ultrapassou o limite de 20 minutos das sessões por empresa. H03 a H05 ficaram sem entrada registrada no retorno, com zero chamadas nos três turnos afetados. Os demais sete silêncios ocorreram com processamento dos modelos. Nenhum caso foi excluído. A tarefa terminou com seis reservas comprovadas, sem duplicação das entradas repetidas. Mediana de 9,74 segundos e p95 de 18,48 segundos nos turnos executados, incluindo os afetados. Não usar como medida de latência em operação.

No [trabalho sem rede](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52592930893/job/162738811893), três testes de ordem contraditória enviaram null no campo booleano novo e pararam na validação de formato. Os outros três trabalhos passaram. A versão permanece reprovada. A correção deve informar o valor adequado na simulação e manter as asserções originais.

### Decisão de engenharia

Ajustar a conferência de duas datas, orçamento, término e remoção de uma etapa. Simplificar o pedido de cancelamento do autor, preservando as duas confirmações independentes e a conferência sob trava. A próxima avaliação usa clientes novas, sem reabrir H.

### Custos e evidências

H consumiu 83 chamadas, com 27 leituras, 15 redações subsequentes e 41 revisões. R$ 8,669184 reservados, R$ 0,628848 estimados. Livro principal em 1579, com 800 de desenvolvimento anterior e 779 de avaliação. As 296 chamadas extras das amostras D, E, F e G já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D65 somaram 152 chamadas, 622247 tokens de entrada e 48855 de saída. Reserva de R$ 15,876096 e estimativa de R$ 1,102020. A reserva é limite de segurança. Estimativa de D61 a D65 em R$ 6,646104 para 918 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `8fae9d1b8090ed5399d06f419e9826fc0a0eafd550600b0e24112cca4e76b433` |
| Livro de desenvolvimento | `4dbe773d9cee54cfe57c9d253eb0114c9fdd6aaaaf0b1a9fc8920f57439665c4` |
| manifest | `38398dda5c098da339a2feeae1543a9bfa073a7786b4d1a289f8ae84aecbb4d6` |
| blind.json | `f05161d4f33107c62dabd2db350dbe29d793645c52733da275312628927f52b7` |
| blind-map.json | `7053be155d087ea888aedf48c6e96df72278a38594d204909251ae3735f7b370` |
| directed.json | `0fdafb175c0d775e645da9aea01e5ae0c3564fecdf19886969ad8a188c731ab2` |
| voto1.json | `db368c72d410901f0cc216991b4c296cd6bb300db6ad6cbdaf363ef7a793d100` |
| voto2.json | `fac69ff61c10b8bf15adb3f2ecde9e4e2bae04aca7a3a90b772da36acb40d9ed` |
| operacional.json | `3d0f5eac63ce053985af8b74c7a3d452138bba6d2553f132d350eeecb5adfd94` |
| rollup.json | `58556bed79fb7af87817afbdbf35762706897277393ca6810ea6a6f1508d542d` |
| score.json | `9e55955e451d1038f1937703813738171b17b8bc6ef8884de3612e04a940de23` |