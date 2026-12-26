# Lívia V2 · candidata operacional da missão 49

**Decisão em 23/12/2026 — homologar com a equipe. Manter o Salon Soft como agenda oficial.** A candidata permite revisar conversas e operar uma agenda interna com dados fictícios. A entrada comercial continua bloqueada. A aprovação do texto livre com os dois modelos reais, a sessão online do salão, as permissões da instalação e a conciliação externa dependem de um ensaio supervisionado.

**[Continuação da auditoria](AUDITORIA.md)** · [28 registros de conversa, incluindo interrupções](CONVERSAS.md) · [Decisões técnicas](../../decisions/0046-conversa-e-prova.md). Consultar os resultados por revisão antes de usar a referência anterior.

**[Ensaio anterior dos dois Lunas](LUNAS.md)** · 20 entradas, 17 respostas capturadas, 2 de 5 jornadas elegíveis resolvidas com autonomia completa. As correções foram retestadas com respostas controladas. A revisão humana da versão corrigida está pendente.

[PR 50](https://github.com/zazacknazzo/rj-studio-ai/pull/50) · [Matriz de aceite](MATRIZ.md) · [Entrada e reversão](OPERACAO.md) · [Decisão técnica](../../decisions/0045-operacao.md) · [Histórico e comandos](../../handoffs/TICKET-49.md)

## Avaliação de cinco minutos

Abra **Lívia V2 · Operação** no Mac. A janela entra como Recepção na fila local. As contas são individuais. O atalho não contém senhas. Nunca insira informações de clientes reais nesta cópia.

1. **Primeiro minuto.** Confira o contador da fila, o atraso de Gabriela e a aba Minhas. Abra Bianca Ribeiro. Leia a sugestão antes de assumir. A seta fica indisponível até a conversa ser sua.
2. **Segundo minuto.** Toque em Editar, escreva uma frase, entre na ficha e volte. Confira o rascunho. Use × na sugestão para dispensá-la. Digite sua própria resposta e assuma antes de usar a seta.
3. **Terceiro minuto.** Resolva o atendimento e confira que a automação segue pausada. Devolva à Lívia. Abra Carolina Martins e acesse Avaliar foto. A providência é pedir avaliação profissional.
4. **Quarto minuto.** Em Conversas, abra Celina Soares. Confira a pergunta de preço, o agradecimento e o aceite de 15h. Compare com a ficha e com a Agenda de 24/12/2026. Uma repetição recuperou a confirmação.
5. **Quinto minuto.** Use Simular mensagem em Conversas. Experimente “Meu nome é Clara Prado”, “Tem corte amanhã às 13h com a Helena?”, “E o preço?” e “Certo, obrigada!”. Confira a ausência de visita. Escolha uma opção disponível com uma frase explícita. A verificação de vaga usa o horário atual.

## Galeria comparativa

O ponto de partida é o painel aprovado do #48. A comparação mostra a mudança de perfil e de permissões. Os horários e as pessoas são fictícios. Os registros de tela foram obtidos diretamente do navegador.

| Fluxo | Antes · #48 | Candidata · #49 |
| --- | --- | --- |
| Pendências no computador | [Gerência](../crm47/fila-1440.jpg) | [Recepção em 1440 px](fila-1440.jpg) |
| Pendências no celular | [Fila anterior](../crm47/fila-390.jpg) | [390 px](fila-390.jpg) e [320 px](fila-320.jpg) |
| Providência para foto | [Foto anterior](../crm47/foto-390.jpg) | [390 px](foto-390.jpg) e [820 px](foto-820.jpg) |
| Agenda | [Padrão visual](../crm47/agenda.jpg) | [Visita após reinício](agenda.jpg) |

![Fila de trabalho da recepcionista com sugestão de Bianca](fila-1440.jpg)

### Webhook até resposta humana

Nesta sequência, Chromium acessou o painel ASGI com PostgreSQL e Worker locais. O teste interceptou todas as requisições externas. O banco registrou uma única resposta da operadora e nenhuma reserva. A [versão desktop](recepcao-assumida-1440.png) mostra a conversa assumida.

| Antes de assumir | Resposta capturada | Resolvida, ainda pausada | Devolvida |
| --- | --- | --- | --- |
| ![Sugestão auditada](recepcao-sugestao-390.png) | ![Resposta capturada](recepcao-respondida-390.png) | ![Resolução](recepcao-resolvida-390.png) | ![Retorno](recepcao-devolvida-390.png) |

### Persistência verificada no Mac

A entrada normal da simulação recebeu seis mensagens. “E quanto sai o corte?” retornou R$ 95,00. Após “Certo, obrigada!” havia **zero visitas e zero recibos de reserva**. “Pode reservar às 15h com a Helena” criou uma. “Deu certo?” recuperou o resultado. A leitura SQL anterior e a posterior ao reinício mostraram o mesmo identificador, versão 1, estado confirmado, início no minuto 900, uma escrita de visita e doze mensagens. O processo novo do PostgreSQL iniciou às 18h10min41s de São Paulo. O campo de origem WhatsApp faz parte da simulação de entrada. Nenhuma mensagem saiu do Mac.

[Conversa](reserva.jpg) · [Ficha da mesma cliente](cliente.jpg) · [Agenda da mesma visita](agenda.jpg)

![Aceite e recuperação da reserva de Celina](reserva.jpg)

## Simulação de um dia cheio

| Momento | Operação de recepção | Resultado a conferir |
| --- | --- | --- |
| Abertura | Gerência revisa a equipe. Recepção consulta atrasos e distribui retornos entre os dois logins. | Cada conta vê Minhas e as agendas concedidas. Leitura não pode editar. |
| Manhã | Alternar Bianca, Carolina e Fernanda. Abrir uma sugestão, digitar, trocar de ficha, voltar e receber outra mensagem. | A sugestão antiga some. O rascunho humano permanece. A foto exige avaliação. |
| Antes do almoço | Combinar dois serviços, conferir duração, incluir bloqueio e disputar a última vaga em duas sessões. | Uma única visita, ou alternativas atualizadas. Conferir a ocupação de cada profissional. |
| Troca de turno | Transferir uma conversa para a segunda operadora. Revogar acesso à primeira em uma massa descartável. A gerência recupera uma conversa sem responsável. | A sessão anterior perde a capacidade de responder. A tarefa tem atribuição própria. |
| Tarde | Orçar e desistir, consultar uma visita passada, corrigir uma preferência, remarcar e cancelar um horário. | Conferir ficha, histórico, calendário e recibos. Interesse não vira venda por causa de preço. |
| Fechamento | Resolver sem devolver, conferir janela encerrada e retornos futuros. Simular reinício, entrega desconhecida e pausa somente no laboratório. | Sem replay. Próximas mantém os compromissos e Hoje conta pessoas, agrupando motivos. |

Este roteiro é repetível. As provas automatizadas exercitam as etapas em massas separadas. Não foi observado um expediente comercial contínuo.
