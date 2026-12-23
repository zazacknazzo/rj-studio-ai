# Matriz de aceite · 23/12/2026

A base do PR #48 é 55ded52. A seleção antiga de conversa e tarefas passou 14/14. A primeira bateria adicional falhou em 16 dos 23 casos. Uma prova externa à implementação também conseguiu reservar com uma descrição no lugar do nome. A [auditoria](https://github.com/zazacknazzo/rj-studio-ai/blob/b03804170132a733b986383c224bb7dd64425af8/docs/orquestracao/estado.md) orientou as jornadas. Onde a causa surgiu somente durante a revisão da candidata, a tabela identifica essa origem.

O diretório [tests](../../../tests) contém as referências abaixo, sempre arquivos Python. “Canal” significa ingresso assinado, adaptador YCloud, PostgreSQL e Worker local, respostas HTTP sob controle do teste. “Painel” usa a API e os mesmos registros do produto. “Simulação” indica a instalação fictícia com captura e os dois modelos substituídos. A amostra não mede a qualidade editorial dos modelos reais.

| Risco e situação anterior | Resultado observado | Prova | Limite |
| --- | --- | --- | --- |
| [Lunas reais](LUNAS.md) pediam novamente a identificação e perdiam a cotação abreviada. | O nome declarado já vale na oferta e R$ 90 chega como 9.000 centavos depois da aceitação. | test_luna_rehearsal49, test_crm | A segunda cotação real chegou à ficha. O reparo da primeira foi retestado com captura controlada. |
| Oferta incompleta aprovada pelo auditor parava a conversa. Consulta não mostrava a profissional. | Uma correção e nova auditoria antes de qualquer entrega. Profissional e horários juntos na prova. Alteração concorrente invalida a resposta. | test_luna_rehearsal49, test_agenda_chat | A criação na sessão paga precisou da recepção. Repetição autônoma só com modelos controlados. |
| Resposta ignorava retorno já gravado. | Uma tarefa para sexta. O pedido registrado e o dia agora chegam a ambos os modelos e a entrega exige prova atual. | test_luna_rehearsal49, test_integracao49 | Revalidar a redação com modelos reais e a cobertura da fila pela equipe. |
| Oferta única confundia ciência de preço com aceite. | Cinco respostas sociais, inclusive emoji e sim após preço, deram zero visitas e zero recibos de escrita. Seleção explícita e repetição deram uma visita e um recibo. “Perfeito” não cancelou. | Painel, test_agenda_dialog49, test_agenda_independente, test_integracao49 | Variações linguísticas fora da amostra. |
| Uma cortesia depois do preço perdia a oferta na primeira execução do Mac. | Validade original de 10 minutos preservada sem aceitar a cortesia. Novo pedido explícito com horário e profissional funcionou, inclusive após reinício para consulta. | [Conversa](reserva.jpg), [Agenda](agenda.jpg), test_agenda_dialog49 | Não manter a oferta após mudança de pessoa ou de publicação. |
| Preço, interrupção humana, disputa e resposta perdida podiam invalidar a escolha. | Publicação nova e oferta vencida bloquearam a escolha. Ocupação revalidada. Uma escrita na disputa, recuperação pelo recibo e supressão da entrega antiga. | PostgreSQL, test_agenda_chat, test_agenda_pg e test_agenda_dialog49 | Concorrência local, sem carga da rede pública. |
| Descrição física, saúde ou troca de titular confundidas com apresentação. | Loira natural, morena iluminada, alergia e “SOU MUITO SENSÍVEL” não preencheram o nome nem confirmaram. Ana da Silva e Lígia de Castro foram preservadas. “oi sou malena sampaio” suspendeu a identificação de Camila, sem mostrar sua visita. | Painel e banco, test_agenda_independente e test_integracao49 | A forma fraca exige grafia de nome. Divergência pede revisão humana. |
| Compromisso desaparecia por agradecimento. | Retorno de 24/12 preservado após reinício. Em Manaus, sexta ficou em 25/12, mesmo recebendo pedido mais antigo depois. Mudança para sábado, cumprimento e dispensa geraram históricos distintos. | Banco e fila, test_integracao49, test_care_tasks e test_crm | Sem disparo de lembrete. A tarefa é humana. |
| Falta, presença ou conclusão antecipada por alteração manual. | Criação, edição e baixa indevidas recusadas. Em visita de 13h a 14h15, presença liberada às 13h. Finalização recusada às 14h14min59s e aceita às 14h15. Sem conversão antecipada. | API, test_integracao49, test_agenda_independente. Controles em agenda-visit.js | Relógio controlado do servidor. |
| Orçamento próprio confundido com terceiro. Serviços e dia perdidos no fragmento seguinte. | Pergunta sobre meu cabelo segue individual. Corte e progressiva às 13h e 13h30, ordem inversa, substituição e duas pessoas cobertas. Nenhuma venda pelo interesse. | Painel e contrato, test_agenda_dialog49, test_integracao49 e test_agenda_chat | Não há reserva autônoma de terceiro. |
| Hipótese comercial e preferência temporária viravam fatos, ou todos os interesses sumiam. | Luzes e corte permanecem, escova incerta fica de fora. Adiamento com retorno conserva intenção. Técnica, retirada e 100 g preservados. Negar fita não declara microlink. Sábado pontual não persiste. | test_crm, test_memory_extract, test_integracao49 e test_agenda_independente | Exige catálogo e campos configurados. |
| Recuperação isolada ocultava desvios no atendimento. | Entrada, busca, visita, texto e entrega ligados em 11 acertos, duas abstenções e saudação sem consulta. Exclusão invalidou a sugestão antiga e a nova tentativa com HTTP 409. | test_memory_dialog49, test_memory_pg e test_luna_draft49 | Embedding real. Texto e auditoria simulados. |
| Agenda e CRM dependiam da demonstração. | Sete entradas repetidas, 14 chamadas controladas, sete respostas, sete recibos entregues mesmo com callbacks duplicados. Uma visita de 13h mudou para 15h e terminou cancelada. Três recibos de ação e a mesma ficha. | Canal, test_luna_desk49 | Não comprova entrega a aparelho físico. |
| Um aceite enviado antes da oferta e ingerido depois gerou reserva na revisão. | Conferência da origem e do instante de cada membro do lote. Duas capturas anteriores, zero visita adicional, evento tardio e revisão humana. O caso positivo continua após delivered. | Canal, test_delayed_authorization e test_operational_booking | Depende do relógio autenticado. Incerteza impede escrita. |
| Com Salon Soft oficial, risco de duas fontes de agenda. | Pedido em Pendências, tentativa de busca de vagas internas recusada com 409 e zero visitas. Resposta manual repetida uma vez gerou só uma captura. Consulta de recibo divergente recusada. Eco no celular tomou a conversa. PARE bloqueou a geração. | Canal, test_external_agenda_and_human_operator | Conferir o horário no sistema oficial é tarefa da equipe. |
| Perda de concessões ou recibos na migração e retorno à caixa antiga. | Alteração em execução recusada. Exceção antes de prepare reverteu DDL. Segunda execução idempotente. Saldos conferidos com o Worker. Dois contatos após reversão. Sem catálogo C a segunda entrada ficou pendente. Painel sem mesa recusou acesso com 503. | test_luna_upgrade49 e test_pg_pilot | Teste de reversão da configuração no binário novo. Restauração de hospedagem pendente. |
| Recepção dependia da senha de gerência. | Login, tarefa atribuída, duas abas, conta revogada, agenda restrita, gerência, profissional, leitura e isolamento da segunda empresa. A transferência conectada permitiu recuperação pela gerência e recusou a aba antiga com 409. | test_agenda_desk49, test_agenda_pg e test_connected_transfer_then_manager_recovery | Sem contas do salão. |
| Sugestão travava a empresa ou podia sobreviver a perda de permissão. | Sete interrupções concorrentes verificadas. Nenhum texto em destinatário errado ou cobrança repetida. Veto esgotado não gerou quinta chamada. | test_luna_parallel, test_luna_assistance, test_luna_channel | Latências locais abaixo. |
| Abertura redirecionava ao painel anterior. | Perfil Recepção abre Pendências. Sem simulação no canal. Sugestão antes de assumir, edição e teclado, rascunho, foto, seta, resolução e devolução separadas. | [Galeria](README.md), test_connected_browser49, [verificação no Mac](../../../checks/livia/crm49.py) | Chrome e WebKit emulados. Falta celular físico com teclado e leitor de tela. |
| Perda de confirmação podia estimular novo envio. | Reconsulta sem nova submissão, bloqueio de entrega incerta, janela encerrada, reconciliação por recibo assinado, retomada apenas para entrada nova e agrupamento. | test_pg_pilot, test_luna_channel, test_agenda_assist, test_agenda_chat | Worker local e HTTP capturado. |

### Memória pela entrada normal

PostgreSQL 17.12, pgvector 0.8.2 e MiniLM quantizado local. Nos 11 casos com resposta houve uma busca, alvo na primeira posição, uma visita correta no contexto, nome do serviço e detalhe na resposta aceita. Em M03 a busca encontrou dois candidatos e apenas Formatura foi passada para a resposta. Nenhuma visita alheia ou anotação restrita foi usada. [Perguntas originais](../../evals/V2/README.md).

| Caso | Referência e decisão | Tempo completo em ms |
| --- | --- | ---: |
| M01 | Noiva, casamento | 2.949 |
| M02 | Noiva, bodas | 1.513 |
| M03 | Formatura, colação | 1.654 |
| M04 | Férias, praia | 1.516 |
| M05 | Manicure, esmalte | 1.790 |
| M06 | Hidratação, fios secos | 1.746 |
| M07 | Formatura, trança | 1.723 |
| M08 | Manicure, mãos | 1.452 |
| M09 | Formatura, colação de grau | 1.566 |
| M10 | Manicure, repetir a unha | 1.556 |
| M11 | Hidratação, cuidado dos fios | 1.531 |
| M12 | Shampoo apenas em dado restrito, pediu detalhe | 1.391 |

Mediana de 1.561 ms e p95 de 2.949 ms nos 12 turnos cronometrados, com inicialização e espera do painel. O caso adicional de duas visitas plausíveis pediu esclarecimento. A saudação não consultou. São 14 respostas capturadas. Custo de API zero e tokens reais desconhecidos.

### Concorrência e medição

Na prova de atraso intencional, a inferência continuava pendente quando cada ação terminou. Medições em ms da revisão isolada, uma por cenário, sem extrapolar como garantia de serviço.

| Outra conversa e empresa | Celular | Revogação | Preço novo | Assumir a mesma | Sair | Correção da cliente |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 286 | 89 | 19 | 6 | 339 | 14 | 55 |

Na simulação das seis conversas de [rehearsal49](../../../checks/livia/rehearsal49.py), 20 turnos, cinco jornadas resolvidas tecnicamente, 19 saídas aceitas iguais à última redação aprovada, uma retenção esperada por terceiro, quatro turnos com recibo incluindo a reconsulta, zero desvio dos critérios automáticos e zero repasse imprevisto. P50 de 1.553 ms e p95 de 1.898 ms de ponta a ponta. Geração simulada, custo externo zero. Esses números não medem naturalidade, erro factual ou custo dos Lunas reais.

Ver [execuções associadas ao PR](https://github.com/zazacknazzo/rj-studio-ai/pull/50/checks) e handoff para contagens por seleção. As baterias se sobrepõem e não devem ser somadas.
