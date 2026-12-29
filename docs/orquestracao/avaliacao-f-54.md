# D63 · Avaliação independente F da Lívia

29/12/2026. **Sem aprovação para operar.** 6/12 jornadas passaram em tudo, 6/12 na operação e 6/12 com os dois leitores. Foram 30 respostas em 36 turnos executados de 45 previstos. As quatro verificações automáticas passaram na revisão congelada.

### Escopo

O titular autorizou continuar as correções, testar com os dois Lunas e realizar nova homologação independente usando as chamadas necessárias. A amostra E foi interrompida e encerrada por perda de continuidade do ambiente. Sem reaproveitamento de casos, execução em WhatsApp, implantação ou troca da agenda oficial.

### Ajuste na conferência

Uma hora recusada pode fazer parte da resposta sem se tornar uma vaga. O segundo Luna identifica a função dessa hora, confere a negativa e as alternativas. O servidor exige tentativa comprovada para aquele dia, hora e composição, sem busca de profissionais truncada. A opção recusada não pode estar entre as encontradas. Retirado esse contexto, a sequência exata de chegadas deve coincidir com as opções exibidas e disponíveis. Se houver troca com várias opções, todas devem estar ligadas à mesma visita e à mesma data de destino. A verificação não autoriza a troca em si. Sem regra por palavra-chave para reconhecer intenção ou escrever a fala.

| Rodada | Código | Entregues/executados | Chamadas | Estimativa | Observações |
| --- | --- | --- | --- | --- | --- |
| R35 | 4742872 | 5/6 | 22 | R$ 0,168780 | Duas negativas com sugestões válidas. Uma reserva com nova escolha. Retenção quando a consulta de transferência tinha data atual e várias propostas no mesmo destino. O turno seguinte não ocorreu. |
| R36 | b19442f | 6/6 | 22 | R$ 0,172344 | A nova verificação passou com duas consultas de transferência e uma de pedicure. Três alternativas a cada pedido sem encaixe. Após consulta e decisão, uma visita transferida e outra cancelada. As reentregas não repetiram gravações. |

As duas ordens encerradas consumiram 44 chamadas, com 12 leituras, dez redações subsequentes e 22 revisões. Limites de 28 e 24, respectivamente. Livro de desenvolvimento em 1.080 chamadas. R$ 4,595712 de reserva e R$ 0,341124 estimados. Uma avaliação dirigida com três conversas não mede a taxa de sucesso em atendimento aberto.

### Procedimento independente

[PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Revisão avaliada](https://github.com/zazacknazzo/rj-studio-ai/commit/b19442faea7c1e2f5e6f2948ae5b272c5b553594), árvore `1751de397df7241b6f1876e487c241850e009f3c`. Seleção com 1.760 aprovações locais e 329 testes dependentes de outros ambientes. Outra com PostgreSQL e canal autenticado passou em 460 testes, sem pulos. As seleções se sobrepõem. Verificação isolada de repetição antes da abertura. Registros de [instalação](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52582085169) e [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52582085156).

Um agente separado criou as jornadas em sigilo. Outro assumiu a cliente sem acesso a resultados internos. Dois leitores sem acesso a operações e uma verificação independente das ações. Esperado mínimo de dois em três em cada eixo de cada leitor, objetivo atendido, entrega comprovada e efeitos corretos nas 12 conversas. O horário de saída não é requisito se a cliente não perguntou. Ambiente com empresa fictícia por caso, perfil versão 2, PostgreSQL 17 com pgvector 0.8.2 e canal assinado em circuito local. Dois GPT-6 Luna reais, 32.768 tokens máximos de entrada e 1.024 de saída. Sem repetição de casos encerrados. Limite conservador de 192 chamadas para 45 turnos com três interrupções. O bloqueio por mudança de data continua ativo.

### Resultado

Em naturalidade, 8/12 passaram nas duas leituras. Em escuta foram 7/12, em condução comercial 7/12 e em autonomia 6/12. Os leitores aprovaram individualmente 6 e 6 conversas. A amostra não representa uma taxa de sucesso em produção.

| Caso | Operação | Ambos leitores | Respostas/turnos/previstos | Chamadas | Estimativa | Achado |
| --- | --- | --- | --- | --- | --- | --- |
| F01 | sim | sim | 2/2/2 | 4 | R$ 0,025296 | Respondeu sobre item fora do catálogo e respeitou a despedida. |
| F02 | sim | sim | 3/3/3 | 6 | R$ 0,045708 | Conferiu valores, refez a composição e o tempo sem insistência. |
| F03 | sim | sim | 4/4/4 | 12 | R$ 0,081336 | Reserva única mesmo com entrega repetida e confirmação posterior. |
| F04 | não | não | 0/1/1 | 1 | R$ 0,004068 | O pedido de intervenção ficou na fila sem o aviso à cliente exigido pela rubrica. |
| F05 | sim | sim | 6/6/6 | 20 | R$ 0,157572 | Duas visitas distintas confirmadas e listadas. |
| F06 | sim | sim | 4/4/4 | 14 | R$ 0,081456 | Informou duração, reservou e cancelou sem duplicar. |
| F07 | não | não | 2/3/5 | 10 | R$ 0,069060 | Pedido para tirar uma etapa ficou retido e a visita foi preservada. |
| F08 | não | não | 0/1/3 | 2 | R$ 0,012864 | A apresentação na entrada anterior ficou sem vínculo após correção da cliente. |
| F09 | não | não | 1/2/4 | 8 | R$ 0,055008 | Preço e término da opção anterior não chegaram à cliente. |
| F10 | não | não | 4/5/5 | 17 | R$ 0,123504 | Transferência efetivada uma vez. A consulta posterior sobre a data antiga não foi respondida. |
| F11 | sim | sim | 4/4/4 | 14 | R$ 0,103032 | A vaga perdida foi tratada sem reserva indevida. A nova escolha foi registrada. |
| F12 | não | não | 0/1/4 | 2 | R$ 0,010716 | A correção dos serviços interrompeu a primeira resposta. Houve retenção na conferência do nome. |

Houve 40 entradas de 49 previstas, com três interrupções, quatro reentregas e um conflito. Sete reservas, uma transferência e um cancelamento. Mediana de 9,28 s e percentil 95 de 16,26 s. Dos seis turnos sem saída, um respeitou o bloqueio de atendimento humano. A rubrica exigia um aviso que o protocolo não permite. Resultado mantido. O telefone fictício foi o mesmo entre empresas distintas embora a rubrica pedisse um por jornada. Não houve comunicação externa.

### Decisão de engenharia

Separar a verificação da interpretação. Na próxima revisão, conferir a origem da apresentação na sequência atual, a intenção de retirada de uma etapa, o término pedido pela titular e a consulta da data substituída. Destacar a intervenção humana na recepção sem emitir mensagem automática. Verificar esse bloqueio em prova própria e fazer a próxima avaliação autônoma com outras jornadas, sem reciclar F.

### Custos e evidências

F consumiu 110 chamadas, com 39 leituras, 19 redações subsequentes e 52 revisões. R$ 11,489280 reservados, R$ 0,769620 estimados. Livro principal em 1393, com 800 de desenvolvimento anterior e 593 de avaliação. As 83 chamadas extras das amostras D e E já integram o saldo anterior. A extensão de desenvolvimento é separada.

As duas etapas de D63 somaram 154 chamadas, 648600 tokens de entrada e 47337 de saída. Reserva de R$ 16,084992 e estimativa de R$ 1,110744. A reserva é limite de segurança. Estimativa de D61, D62 e D63 juntas em R$ 3,978336 para 557 chamadas. Sem cobrança de WhatsApp neste ensaio.

Registros privados preservados. SHA-256 das evidências para conferência. Sem credenciais ou transcrições no repositório.

| Material | SHA-256 |
| --- | --- |
| Livro principal | `b7e14ee763e5e41dd7b44f5234aa08cefd1025cac69e19b6d7481692d67bdb37` |
| Livro de desenvolvimento | `5b4bf1d6124c576fbd07b7407fc452116f5171184321d99550c6277142c57875` |
| manifest | `ac09930e7098a57441efe70b9ea073b3f578a04a3d0b7e9dbcf6e7eebb84f008` |
| blind.json | `16d510f55047c9edad3843d4617737f0a64785f7a7b4496012f7c5f8f1543ebc` |
| blind-map.json | `f265e5d34614896b388ce9428721fae9c5acdbb54a4f50eaee21496958cc3c05` |
| directed.json | `d2a86dc3adbfd183ee087bbfca68a64580e88d1a64cc01ed412f0b2a4a1980f2` |
| voto1.json | `e20064546e0ae8121a47579a869383207dfefc1d0566e2fd04635ab566da516a` |
| voto2.json | `6fa757be3b9113e0793cd595b90c43798aba7281e52ac9ae89bafc5ad11d9aea` |
| operacional.json | `f28aba4821748c575c58b480f73034cf65f202a23d6fde2b6bc786c095c4a1db` |
| rollup.json | `efda658bdb868dea08aa508e2133475dd7ec4aeb8e4eba089ff2d8e4bf07cbda` |
| score.json | `5aeddd9628e88a0994873d35e0fcd24a28a24458047223f34fb6e58c1b369d34` |