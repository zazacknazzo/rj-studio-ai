# Da V2 em homologação à operação do RJ Studio

[Início](README.md) · [Estado verificado](estado.md) · [Decisões D15–D26](decisoes.md) · [Riscos e controles](operacao.md)

**Homologação privada · [entrega #50](https://github.com/zazacknazzo/rj-studio-ai/pull/50) da [missão #49](https://github.com/zazacknazzo/rj-studio-ai/issues/49).** O [CP6](https://github.com/zazacknazzo/rj-studio-ai/blob/355d8d7362548baca4255b5802998cc6ecd6e086/docs/handoffs/TICKET-49.md) recebeu [revisão independente](estado.md#auditoria-da-candidata-50). A autorização do ensaio pago foi consumida.

A #49 termina com a candidata em PR e as provas de homologação. Registrar separadamente o que ainda depende de testes externos. O site, o acesso online e a entrada no RJ têm etapas próprias abaixo. As autorizações de #45 e #47 seguem limitadas à homologação.

## Reteste da candidata 50

1. Reproduzir os [três casos da revisão](estado.md#auditoria-da-candidata-50) sem inferências pagas. Priorizar consentimento para a visita inteira, depois interesses no CRM e resposta a horário exato. Demonstrar cada falha antes da correção e conferir os efeitos persistidos após o ajuste em banco descartável. Preservar os controles da [revisão anterior](estado.md#auditoria-independente-de-23122026).
2. Fixar o commit e rodar os testes de integração. Conferir que uma alteração de redação nunca repete uma ação. Comparar conversa, ficha, orçamentos, pendências e agenda após reentrega e reinício.
3. Após autorização específica para novo uso pago, testar os dois Lunas em diálogos inéditos com saída capturada e avaliação humana da recepção. Separar resolução completa, naturalidade, fidelidade aos dados e encaminhamento correto. Se o código mudar, separar os resultados por revisão.

### Naturalidade no atendimento

Em 23/12, o proprietário reafirmou a prioridade da [D11 e da D12](decisoes.md). A experiência deve parecer uma conversa com uma boa recepcionista do RJ Studio no WhatsApp do início ao fim. O primeiro Luna escreve livremente, o segundo verifica fatos e o sistema controla as ações. Preservar consentimento, privacidade e exatidão.

**Critérios para o executor e a recepção**

- Ler a conversa inteira. A Lívia responde ao que a cliente acabou de perguntar, acompanha o ritmo dela, aproveita os dados já fornecidos e percebe quando o pedido mudou. Uma pergunta só vale se ajudar a cliente a avançar ou resolver uma dúvida relevante.
- Diante de um horário exato disponível e inequívoco, responder diretamente. Para uma cliente insegura com o cabelo, acolher a preocupação específica antes de vender. Solicitar foto só quando ajudar a avaliação. Se a cliente pedir retorno, conferir o que a equipe assumiu e evitar devolver a tarefa à cliente.
- Procurar a causa de falas artificiais nos dados disponíveis, na escolha de opções, nas instruções e nos validadores. Admitir diferentes redações verdadeiras e seguras para o mesmo caso. Evitar modelos de frase, elogios automáticos, repetição de nomes e perguntas comerciais obrigatórias no fim de cada resposta.
- Entregar diálogos fictícios completos, incluindo falhas, e identificar o primeiro turno em que a conversa perdeu naturalidade e por quê. Variar abreviações, mensagens fragmentadas, objeções, correções e agradecimentos. Comparar a conversa com o que ficou registrado. Distinguir simulação, reprodução de texto anterior, geração inédita e avaliação humana. A recepção precisa conseguir ler os diálogos sem abrir logs técnicos.

## 1. Revisar a interface com a operação completa

**Responsáveis** · proprietário e recepção avaliam, orquestrador registra e prioriza, executor implementa a missão acordada.

- Comparar a entrega da #49 com a [base #48](https://github.com/zazacknazzo/rj-studio-ai/pull/48). Conferir **Pendências → sugestão → conversa → ficha → visita → retorno à fila**. Repetir em celular e computador, inclusive ao receber mensagem durante a edição.
- Comparar com a Agenda já aprovada. Rever também Início, Serviços, Personalidade, Conhecimento, Conexões, equipe, permissões, acesso e configuração inicial. Preservar a grade, a hora atual e o que já funciona.
- Observar uma pessoa da recepção executando as tarefas sem instrução prévia. Confirmar se a função de recepção consegue trabalhar sem credenciais de gerência. Na demonstração de #48, os perfis além da gerência ainda têm as restrições da Agenda.
- Para cada achado, registrar jornada, função, dispositivo, resultado esperado, observado, impacto, evidência e reteste. Corrigir primeiro aquilo que impede a operação, perde trabalho ou induz erro. Comparar antes e depois.

**Saída esperada** · avaliação do proprietário registrada, pendências priorizadas e demonstração das tarefas com permissões adequadas. O visual aprovado da Agenda não equivale ao aceite da V2 inteira.

## 2. Auditar e estabilizar a versão candidata

1. Começar pelas [contraprovas da auditoria](estado.md#auditoria-independente-de-23122026), em especial aceite de reserva, identificação e retornos prometidos. Rever [#45](https://github.com/zazacknazzo/rj-studio-ai/issues/45) e [#47](https://github.com/zazacknazzo/rj-studio-ai/issues/47) contra código, testes e evidências das duas bases. Confirmar integração do painel, da Agenda, da memória e do canal. Verificar dependências e novos commits antes de qualquer merge autorizado.
2. Avaliar diálogos inéditos com os dois Lunas reais quando houver verba e escopo. Medir naturalidade, erros factuais, intervenções desnecessárias, tempo até resposta e custo por atendimento. Exercitar veto, correção, perda de confirmação e falha de provedor.
3. Ampliar a avaliação de memória com amostra independente. Incluir hidratação, ambiguidade, negações, exclusão, histórico atrasado, homônimos e empresas diferentes. Conferir o que efetivamente chegou ao modelo.
4. Exercitar dia cheio, duplicidade, disputa entre conversa e painel, queda após reserva, remarcação parcial e retorno após reinício. Validar teclado em aparelho físico e uso com VoiceOver.
5. Emitir parecer por capacidade. Indicar o que pode entrar, o que precisa de correção e o que pode esperar. Exigir evidência específica para qualquer conclusão sobre canal real, dados reais ou restauração.

**Em paralelo** · conferir o [prazo de tarifas e a capacidade de inferência](operacao.md). Um limite financeiro pode interromper o piloto mesmo com a aplicação saudável.

## 3. Site, aplicativo online e login

**Planejamento preparado em paralelo.** Ver [arquitetura e alterações necessárias](infraestrutura.md), [comparativo de preços e escala](custos-infra.md) e [critérios para entrada e volta](implantacao.md). A próxima entrega técnica proposta é validar o pacote Linux e a recuperação com dados sintéticos. O acesso privado pode ser ensaiado antes da conclusão do site. Sem contratar ou publicar por conta da proposta.

O proprietário quer abrir o site, entrar no aplicativo e testar o acesso de ponta a ponta. Separar a página pública da área autenticada. O Mac fica destinado ao desenvolvimento na arquitetura futura. Homologação isolada e produção devem ter dados, acessos e integrações próprios.

| Jornada de aceite proposta | O que verificar |
| --- | --- |
| Visitante → site → Entrar | Marca e navegação consistentes, endereço seguro, acesso à aplicação sem depender do atalho local. Dados privados ausentes da área pública. |
| Primeiro acesso | Convite ou criação de conta, associação com a empresa certa, função, equipe e configurações iniciais. Testar gerência, recepção, profissional e leitura. |
| Entrar, sair e recuperar acesso | Sucesso e erro, credenciais inválidas, expiração, recuperação, revogação, logout, retorno em nova aba e celular. O login automático de demonstração não cobre esses casos. |
| Troca de contexto | Conferir autorização no servidor por empresa, recurso e ação. Testar links diretos, histórico do navegador e alteração de permissão durante a sessão. |
| Falha e recuperação | Testar indisponibilidade, alertas, reinício, restauração isolada de backup externo e retorno à versão anterior sem perder novos dados. |

**Direção de infraestrutura.** Avaliar servidor compartilhado para as primeiras empresas, com PostgreSQL e isolamento individual. Medir CPU, RAM, conexões, disco, concorrência, custo por empresa e impacto da queda do host. Comparar mensalidade efetiva, renovação, prazo de compromisso, portabilidade e recuperação. Uma VPS individual por empresa não é premissa.

**Questão ainda aberta.** A [#27](https://github.com/zazacknazzo/rj-studio-ai/issues/27) condicionava a VPS à primeira venda. A orientação mais recente antecipa a preparação online para a V2 do RJ. Preparar site, acesso e plano de operação agora. Confirmar o momento do gasto ao escolher o contrato. Domínio, fornecedor, PWA ou aplicativo nativo, login social, e-mail e painel administrativo ainda exigem definição. Nenhum serviço foi contratado por este registro.

## 4. Entrada supervisionada no RJ

- Confrontar a [comparação com o Salon Soft](https://github.com/zazacknazzo/rj-studio-ai/blob/d7e12e37edc8819ca77a3f1e018007dbdb96657c/docs/evidence/agenda45/v2/README.md) com um dia realista da recepção. Conferir cadastros, duplicidades, equipe, serviços, preços, duração, folgas, bloqueios, visitas futuras e diferenças desde a exportação. Planejar reversão com preservação de alterações novas.
- **Manter uma única agenda com autoridade para gravar.** Até conciliação e decisão de virada, vale o Salon Soft. Se o atendimento entrar antes, recolher preferências e solicitar confirmação humana. Não permitir reservas independentes nos dois sistemas.
- Conferir [canal, orçamento e recuperação](operacao.md). Começar pelo teste pessoal no escopo autorizado, observar a equipe e só ampliar para os novos textos elegíveis conforme a decisão de produção. Cobertura humana e pausa disponíveis. A aprovação de #44 não libera os recursos da V2.
- Acompanhar falhas, duplicidades, agenda, consumo e qualidade das respostas. Uma janela de 7 a 14 dias foi sugerida para observar estabilidade antes da expansão. Tratar como referência de planejamento, sem prazo comercial prometido.

## 5. Primeiras empresas e economia do produto

O agente assume trabalho. A empresa configura, supervisiona e resolve exceções. Três provas orientam a expansão. O RJ consegue trabalhar todos os dias, uma empresa externa opera sem ajuda rotineira do fundador e outra pode ser cadastrada sem alterar código.

- **Implantação assistida sugerida.** Configurar negócio, horários, serviços, equipe, permissões, clientes quando autorizado, personalidade, WhatsApp, teste e ativação. Validar elegibilidade e condições do programa de parceiros YCloud, conexão simplificada e coexistência por conta. Evitar comprometer todas as empresas por falha de saldo de uma delas.
- **Negócio.** Há interessados. Só classificar como receita recorrente contratos efetivos. Mensalidade, taxa de implantação, franquia, excedentes, planos, recebimento, marca e formalização continuam em avaliação. Separar implantação de receita recorrente e custo variável de infraestrutura compartilhada. Não prometer uso ilimitado.
- **Medidas sugeridas.** Resoluções autônomas corretas sobre atendimentos elegíveis, intervenções por motivo, conversão de oportunidades em reservas e serviços concluídos, tempo humano poupado, erros e custo por caso resolvido. Apurar contribuição descontando IA, mensageria, pagamento, suporte variável e demais custos incrementais. Para atribuir receita, comparar com uma referência. Uma reserva não é faturamento.

**Antes de trocar o canal**, testar [economia com a API oficial](custos-infra.md#como-testar-economia-sem-trocar-de-emissor). Medir quanto se gasta para fechar um agendamento e quantos atendimentos exigem intervenção.

### Hipótese comercial · trocar o emissor depois da franquia

**23/12/2026 · ideia em avaliação, sem aprovação de mudança.** Foi levantada a hipótese de responder apenas a contatos recebidos e mudar de YCloud para WAHA após 1.000 mensagens de Serviço. O orquestrador recomenda manter um único emissor oficial. O fato de a cliente iniciar a conversa não autoriza uma integração de terceiros. Os [termos do aplicativo](https://www.whatsapp.com/legal/WhatsApp-Terms-for-WhatsApp-Business-App?lang=pt_BR) restringem essa integração e o [WAHA](https://waha.devlike.pro/docs/overview/introduction/) reconhece a possibilidade de bloqueio. Não há probabilidade confiável para esse padrão de uso. A [exceção de teste supervisionado do RJ](../decisions/0024-temporary-supervised-waha.md) não se estende às empresas clientes. A [garantia de envio único no transporte YCloud](../decisions/0026-ycloud-mandatory-submission-authority.md) não cobre outro emissor.

**Economia e alternativa.** Na [referência de preços](custos-infra.md), com franquia intacta, 2.000 respostas de Serviço entregues por número no Brasil e sem outras isenções, o excedente de 1.000 custa US$ 6,80. Esse é o máximo evitável nesse exemplo, antes de hospedagem, operação e suporte adicionais. Separar a franquia do provedor, o teto interno de IA e o volume contratado. A proposta para o plano de R$ 249 ainda em estudo inclui acompanhar as cotas por número, cobrir pela API as respostas incluídas até o teto autorizado e oferecer excedente aprovado ou encaminhamento humano ao atingir o limite comercial. Na [coexistência](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users), o envio manual diretamente pelo aplicativo oficial continua gratuito. Exigir pausa, conferência do histórico e conciliação das entregas incertas antes de transferir o atendimento. Validar margem com faturas reais e revisar antes de vender.

**Quando voltar ao tema · 23/12/2026.** O proprietário vai medir a média mensal e pretende reconsiderar o roteamento se o volume ficar muito acima de 3.500 mensagens. Para comparar custos, o orquestrador sugere medir por número e mês as respostas que a Lívia enviaria pela API, separando mensagens recebidas, envios manuais pelo aplicativo e isenções. Distinguir demanda estimada de entregas faturadas. Comparar a média e o mês de pico apenas com totais agregados. As 3.500 são referência de revisão. A franquia comercial sugerida de 2.000 continua em estudo. Nenhum volume autoriza troca automática de canal.

## Depois da validação

| Tema | Quando reabrir |
| --- | --- |
| V3, retornos automáticos, campanhas, funil configurável, Kanban e pontuação | Após comprovar uso e demanda. Distinguir tarefa sugerida de permissão para contatar alguém. |
| Planilha de cadastros e [conversas antigas](../funcionalidades-futuras/README.md) | Tratar separadamente. Exigir origem, identidade, revisão e regras de importação sem efeitos automáticos. |
| [Lívia no site das empresas](../funcionalidades-futuras/README.md#002--lívia-no-site-das-empresas) | Após validar o atendimento no RJ, comparar o chat com o acesso direto ao WhatsApp. Medir custo, conversão e continuidade da conversa. |
| Terceiro Luna para memória, modo de observação, assistente interno e busca livre | Medir lacunas reais da extração, utilidade, custo e risco antes de adicionar outro modelo ou interface. |
| [#29](https://github.com/zazacknazzo/rj-studio-ai/issues/29), [#30](https://github.com/zazacknazzo/rj-studio-ai/issues/30), [#32](https://github.com/zazacknazzo/rj-studio-ai/issues/32), feedback supervisionado e roteamento de modelos | Reavaliar com diálogos representativos e custo real. Evitar reativar uma branch experimental por inércia. |
| Áudio e imagem em escala, integrações, aquisição, atribuição, módulos setoriais e V7 | Planejar por demanda após a V2. Não transformar o [roadmap original](../ROADMAP.md) em uma ordem automática para o executor. |
