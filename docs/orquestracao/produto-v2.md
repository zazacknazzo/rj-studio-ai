# V2 na rotina da recepção

[Início](README.md) · [Especificação vigente na candidata](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/specs/V2.md) · [Agenda](https://github.com/zazacknazzo/rj-studio-ai/blob/d7e12e37edc8819ca77a3f1e018007dbdb96657c/docs/evidence/agenda45/v2/README.md) · [Clientes e Pendências](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/evidence/crm47/README.md)

As jornadas abaixo resumem o aceite desejado. O [estado](estado.md) distingue o que foi testado, em que ambiente e por quem. A ordem de trabalho é **funcional → usual → ideal**. Resolver primeiro perda de trabalho, risco e inconsistência. Usabilidade e acabamento visual fazem parte de cada entrega.

## Começar o dia

Em **Início**, a recepção entende se a Lívia está atendendo e quem precisa dela. Em **Pendências → Atenção necessária hoje**, a contagem precisa bater com Início. Agrupar por pessoa, preservar cada motivo, exibir espera ou prazo, urgência, responsável e próxima ação. Diferenciar atrasadas, hoje e próximas, no fuso da empresa. Uma reclamação ou dúvida sem resposta vem antes de uma oportunidade comercial.

1. Clicar na pessoa abre a conversa certa com o pedido, histórico, autoria, situação e atalhos para ficha e Agenda. Uma tarefa interna, como avaliar uma foto, mostra a providência útil.
2. Quando cabe resposta, a sugestão elegível aparece **no próprio campo antes de assumir**. Digitar inicia resposta própria, Editar reaproveita a sugestão e × a descarta. Abrir não assume o caso nem autoriza envio.
3. A seta verde envia uma vez quando o operador já tiver posse e permissão. Enter vazio não envia. Revalidar pessoa, conversa, última mensagem, preço, memória pertinente, horário, janela, pausa e autorização. Se algo mudar, preservar o texto humano e sinalizar o conflito.
4. Resolver encerra a pendência e conserva a pausa existente. Devolver à Lívia é uma decisão distinta, válida para entradas novas. Uma solicitação de conferência de vaga pode coexistir com a automação até uma intervenção.

**Regressão que motivou a #47.** A interface já existia, mas a configuração excluía modos supervisionados e a seleção exigia zero tentativas anteriores. Na candidata, testar manual, piloto por lista e atendimento geral, inclusive após tentativa e mudança pelo celular. Uma pendência elegível para sugestão não autoriza automaticamente o envio. Um veto que esgotou as quatro chamadas não gera uma quinta. A equipe pode escrever. Ver [prova e limites](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/evidence/crm47/CANAL.md).

## Conhecer a cliente sem interrogatório

| Situação | Comportamento esperado |
| --- | --- |
| Primeiro “oi” elegível | Abrir contato provisório. Evitar criar uma venda ou preencher dados por suposição. Permitir classificar contatos pessoais, fornecedores e spam. |
| Continuidade | Aproveitar o que já foi dito. Pedir nome completo ao reservar se necessário. Aniversário é opcional, com finalidade e configuração. Dia e mês podem bastar. Respeitar recusa. |
| Ficha existente ou telefone compartilhado | Diferenciar remetente, beneficiário, oportunidade e visita. Usar vínculo explícito. Homônimos e números iguais não justificam fundir fichas. |
| Configuração | A gerência define campos, tipo, opções, finalidade, aplicabilidade, validade e visibilidade. Autorizar perguntar, preencher e usar na conversa são escolhas distintas. |
| Negociação | Registrar interesse, orçamento, origem, objeção explícita, etapa e próxima ação. Admitir várias oportunidades na mesma ficha. Silêncio não significa perda. |
| Ação da equipe | Filtrar orçamentos sem agendamento, retornos pedidos e manutenções a avaliar. Criar, atribuir, adiar, resolver e revisar tarefas. Justificar a prioridade com sinais observáveis. |

## Recordar sem inventar

A memória ajuda a encontrar evidência. A fala atual da cliente prevalece sobre uma preferência antiga. A fonte para preço e duração é o catálogo vigente. Disponibilidade exige consulta. A reserva exige gravação e recibo. Conclusão de visita, pagamento e receita exigem registros próprios.

- Guardar declarações relevantes com pessoa, origem, data, validade e estado. Distinguir fato declarado, condição temporária, hipótese e transação. Evitar memorização automática de dados sensíveis. Excluir do contexto do modelo notas internas, hipóteses e informação restrita.
- A equipe pode ver a origem, corrigir, restringir, desativar e apagar. Verificar que resumo, sugestão, índice, reprocessamento e evento atrasado não ressuscitam informação antiga. Uma atualização sem relação com a oferta não deve invalidar a vaga.
- Na candidata, regras locais extraem declarações. O RAG combina busca textual em português com embeddings MiniLM locais e pgvector. Filtrar por empresa, pessoa e permissão antes de ordenar. Combinar posições por RRF. Se o índice falhar, usar busca textual e esclarecer a dúvida quando necessário.
- Para “quero aquele cabelo de antes do casamento”, recuperar o episódio e conferir a visita finalizada da própria pessoa. Se duas visitas fizerem sentido, perguntar. Um orçamento antigo não prova serviço concluído.

A [avaliação](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/evals/V2/README.md) achou 7 de 8 alvos em primeiro lugar na busca híbrida. O caso de hidratação falhou. O texto isolado recuperou 3 de 8 entre os três primeiros. As métricas têm cortes diferentes e a amostra serviu para calibração. Repetir com novos casos e a mesma métrica antes de estimar ganho. [Decisão de memória](https://github.com/zazacknazzo/rj-studio-ai/blob/55ded52fa4aa092180e7ce143e84ad2744092251/docs/decisions/0044-memoria.md).

## Agendar sem conflito

**Prova de uso da equipe · [#53](https://github.com/zazacknazzo/rj-studio-ai/issues/53).** A recepção precisa conseguir abrir e operar a agenda persistente sem canal conectado nem IA. Ao ligar o canal de teste, equipe e Lívia devem encontrar as mesmas visitas, alterações e restrições. Ver [matriz de aceite](missao-recepcao-agenda.md#5-matriz-de-aceite-em-homologação).

**Agenda oficial do RJ · [D30](decisoes.md).** O Salon Soft é provisório. A Agenda da Lívia vai substituí-lo quando estiver em produção e os funcionários puderem trabalhar nela com os acessos de cada função. Validar um dia de atendimento com a equipe, conferir os compromissos futuros e manter uma única agenda aberta para gravação na [virada](implantacao.md#4-transferência-supervisionada-e-volta). A liberação da IA para operar pelo WhatsApp tem avaliação própria.

Gerência cadastra serviços reutilizáveis, profissionais, habilitações, variantes, duração, expediente, pausas, férias, bloqueios e combinações simultâneas. Pode criar o serviço ao cadastrar o profissional e vinculá-lo a outros. Profissional cadastrado e usuário com login são entidades distintas. Permissões no servidor também valem nos atalhos da ficha e da conversa.

- **Recepção.** Grade diária por profissional, dia e semana, Hoje e linha vermelha da hora atual. Clicar na vaga preenche a escolha. Buscar ou cadastrar a cliente sem perder o horário. Oferecer prévia para mover a visita e alternativa acessível ao arraste. Não voltar ao passado depois do expediente.
- **Ocupação.** Separar tempo da cliente, ocupação do profissional e espera liberada por configuração. Permitir somente combinações compatíveis. Visita composta é gravada por inteiro. Encaixe excepcional exige autorização humana identificada.
- **Conversa.** Usar o mesmo motor do painel. Com duas opções e “pode marcar”, esclarecer qual. Com aceite inequívoco e pessoa identificada, revalidar, gravar uma vez e conferir recibo. Terceiros ou dúvida sobre a visita vão à equipe. Se perder a nova vaga, conservar a original. Se a mensagem falhar após a gravação, recuperar a visita sem criá-la novamente.

## Critério visual

Preservar a identidade da [recepção aprovada](../evidence/ux33/README.md) e a qualidade da Agenda. Tipografia legível, verde profundo, densidade que permita ler o dia, ação principal evidente e transições discretas. Sem telas de desenvolvedor na rotina do salão. Em Personalidade, Conhecimento, Serviços e Conexões, uma pessoa sem formação técnica deve conseguir editar, testar, publicar e entender o estado real.

Comparar capturas antes e depois em 1440, 1366, 820, 390 e 320 px, Chromium e WebKit. Testar teclado, toque, zoom, foco, movimento reduzido, contraste, nomes longos, visitas curtas, fila cheia, vazio, falha e recuperação. No celular, conferir a tarefa com teclado aberto. Ao voltar, manter seleção, data, filtro, rolagem, foco e escrita. Distinguir aparelho real de emulação e verificação automática de teste com leitor de tela.
