# Agenda V2 · Validação da recepção

**23 de dezembro de 2026 · [PR #46](https://github.com/zazacknazzo/rj-studio-ai/pull/46) · homologação isolada**

O Salon Soft continua sendo a agenda operacional. No Mac, abra **Lívia - Agenda V2**.
O atalho usa a empresa fictícia RJ Studio · Teste. A linha vermelha acompanha a hora
atual em Hoje. Para testar um expediente completo, escolha **24/12/2026** nesta cópia.
Se o dia já passou, use outra data futura com expediente.

## Roteiro de cinco minutos

1. **Localize a vaga.** Filtre a equipe, volte a todas as colunas e clique às 13h com Helena. Procure Marina Duarte, selecione Corte e confira o fim às 13h30 e R$ 95. Salve e abra a ficha. Para buscar por serviço, use Novo agendamento e Buscar vaga.
2. **Combine os serviços.** Às 13h30 com Helena, escolha Beatriz Ribeiro e Progressiva. Adicione Pedicure com Bruna às 14h. Confira R$ 345 e uma visita de 150 minutos, com término às 16h. Abra a visita pela segunda coluna.
3. **Teste a disputa.** Tente mover o corte para as 14h. Confira o aviso e as alternativas. Feche o rascunho e verifique o corte original às 13h. Na visita dupla, edite apenas a pedicure e confira a prévia. Cancele as duas visitas de teste antes de repetir.
4. **Simule o balcão.** Use Equipe para consultar ausências e tentar fechar o dia já ocupado. Confira a recusa. Abra uma ficha, examine o histórico e experimente repetir em outra data. Feche o rascunho se não quiser reservar.
5. **Converse.** Em Conversas, simule “Quero um corte” e depois “amanhã às 14h”. Se houver mais de uma opção, diga “pode marcar”. Escolha uma das vagas apresentadas pelo horário e profissional. Identifique-se com nome fictício se necessário. Consulte “Meus horários”, peça outra hora e confirme a mudança. Para desfazer, peça o cancelamento e confira o alvo antes de aceitar.

## Comparação por jornada

A observação com Computer Use se limitou à conta autorizada em leitura. **Observado** descreve o que estava visível, sem inferir frequência de uso. **Não verificado** significa que a sessão não comprovou o comportamento. Nenhuma etapa de gravação foi ensaiada na origem. Todas as capturas e provas de escrita são da Lívia com dados sintéticos.

| Jornada | Evidência no Salon Soft | Lacuna e impacto na recepção | Resultado na Lívia |
| --- | --- | --- | --- |
| Ler o dia e localizar a equipe | Observados filtro por especialidade, horários a partir de 8h, régua de meia hora e indisponibilidades | Percorrer todas as colunas atrasava a busca por função | Filtros por função e pessoa, limite de colunas e hora inicial locais. Chrome confirmou a seleção e a persistência dos dois números entre janelas de teste. |
| Encontrar a primeira vaga | Observados fins fora do quarto de hora e até meia-noite. Busca automática não verificada | A versão anterior oferecia 08h em domingo fechado. Arredondar perdia minutos úteis | Domingo sem vaga, data passada recusada. Corte às 08h10 liberou 08h40. Teste da grade cobriu finais em 10, 20, 40 e 50 minutos e 00h. |
| Criar, cadastrar e consultar | Observado acesso a nova marcação. Gravação não verificada | Homônimos e anotações exigem cuidado ao escolher uma ficha | Busca por nome ou telefone, cadastro no horário, identificação pelo contato e referência da visita. Chrome distinguiu duas fichas com mesmo nome e preservou a seleção. |
| Receber pelo WhatsApp | Não verificado | A identificação por código e a falta de vínculo com ficha existente interrompiam a conversa | Gerência conferiu uma conversa sem vínculo e a associou a uma ficha preexistente. Histórico mantido. Homônimos indistinguíveis, outro titular e vínculo repetido barrados no servidor. |
| Titular e beneficiário | Não verificado | Agir como se o remetente fosse sempre a pessoa atendida expunha visitas | Pedidos para filho ou para duas pessoas seguem para Pendências sem cadastro ou reserva automática. A recepção pode distinguir as duas pessoas na visita. |
| Serviços simultâneos e pausa | Não verificado | Duas profissionais livres não bastam para ocupar a mesma cliente | Gerência autoriza os pares. Progressiva e pedicure aceitas. Dois cortes incompatíveis recusados. Testes com e sem tempo de ação, incluindo atendimento que extrapola a espera. |
| Trocar profissional ou mudar só uma etapa | Não verificado | Mover a visita inteira podia perder um horário que ainda servia | Arraste parcial no desktop e troca por toque no celular preservaram a progressiva. Alternativas de visita conjunta mantêm os deslocamentos. |
| Encaixe e conflito | Não verificado | Uma sobreposição silenciosa pode comprometer o dia | Encaixe exige permissão humana e registra autoria. A IA não força a vaga. Disputa por vaga exclusiva com uma única gravação. Mudança frustrada mantém a origem. |
| Atraso, falta e conclusão | Não verificado | Recalcular horários e lembrar a situação fora da agenda é propenso a erro | Prévia do atraso em minutos. No Chrome foram verificados os estados a confirmar, confirmado, falta, em atendimento e finalizado. Cancelamento liberou a vaga e preservou histórico. |
| Folga, ausência e feriado | Observados profissional, tipo, motivo, período e área de feriados sem itens na consulta | Fechar coluna por coluna podia deixar uma disponível | Busca, bloqueio por período e fechamento geral. Chrome recusou dia ocupado e liberou dois dias vazios. Teste de banco confirmou liberação individual ou do conjunto e histórico. |
| Repetição e recorrência | Não verificado | Refazer a visita manualmente podia repetir notas e exceções | Repetir abre rascunho uma semana depois, com data editável. Não copia autorização de encaixe nem marca uma série automática. Validar com a recepção se precisa de séries em lote. |
| Conversa e recuperação | Não verificado | Aceite vago, resposta perdida ou edição concorrente podiam induzir uma falsa confirmação | No Chrome, preço entre oferta e aceite, escolha de 14h com Helena, identificação, gravação, consulta, remarcação às 15h e cancelamento. Testes de banco cobrem perda de envio, repetição e recibo superado. |
| Permissões | Não verificado | Histórico ou conversa de outra coluna poderiam aparecer para a pessoa errada | Leitura sem Novo, profissional restrita a uma coluna, recepção com cinco. Testes de contas distintas e permissão revogada. |

## Provas e limites

- O checkpoint 9752585 passou nos [147 testes do job PostgreSQL](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51368354540/job/158706395834) sem pulos. O [histórico do PR](https://github.com/zazacknazzo/rj-studio-ai/pull/46/checks) mostra a ponta atual. O script scripts/ci_agenda.sh falha se o driver ou o servidor faltar ou se algum caso selecionado for ignorado.
- No Mac, PostgreSQL 17.12 local e Chrome com dimensões de 1440, 1366, 820, 390 e 320 px. Teclado, arraste e toque emulado. A primeira série integrada passou nos 19 casos coletados. A busca foi comparada com uma varredura exaustiva em 1.000 verificações. A revisão independente encontrou e motivou correções de autorização, escopo, alvo, nomes, prova desatualizada e horários inventados.
- O painel usa respostas simuladas e captura local. O teste da Arquitetura C exercita o adaptador de provedor com o transporte HTTP substituído, dupla verificação e banco real. Não houve inferência paga, envio real, sincronização ou teste em celular físico. A cobertura de linguagem livre não equivale a uma medição com os modelos reais.
- Antes da troca, a recepção deve validar o dia completo, os encaixes, as permissões, a eventual necessidade de séries e a recuperação. Conferir clientes, equipe, regras, bloqueios e cada agendamento futuro. A escolha da fonte única, o corte e a reversão exigem decisão separada. Caixa, comanda, estoque, comissões, campanhas e agendamento público ficam fora desta avaliação. Ver o [plano de reversão](../../../decisions/0043-agenda.md).

## Galeria sintética

| Fluxo | Computador | Celular |
| --- | --- | --- |
| Grade | [Hoje](hoje-1440.jpg) · [Dia](grade-1440.jpg) · [Recepção](recepcao-1366.jpg) · [Tablet](grade-820.jpg) | [390](grade-390.jpg) · [320](grade-320.jpg) |
| Marcação | [Criação](criar-1440.jpg) | [Criação](criar-390.jpg) · [Vagas](vagas-390.jpg) · [Sem vagas](lotado-320.jpg) |
| Visita conjunta | [Edição](dupla-1440.jpg) · [Ficha](visita-1440.jpg) | [Edição](dupla-390.jpg) · [Ficha](visita-390.jpg) |
| Mudança | [Conflito](conflito-1440.jpg) · [Arraste](arraste-1440.jpg) | [Conflito](conflito-390.jpg) |
| Equipe | [Pares](pares-1440.jpg) · [Ausências](ausencias-1440.jpg) | [Feriado](feriado-320.jpg) · [Filtro](especialidade-320.jpg) |
| Histórico | [Vínculo](vinculo-1440.jpg) · [Recibo](recibo.jpg) · [Cancelamento](historico-chat.jpg) · [Situações](situacoes.jpg) | [Grade individual](grade-390.jpg) |
