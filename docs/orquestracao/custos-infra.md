# Quanto custa manter a Lívia online

[Arquitetura](infraestrutura.md) · [Ensaio e migração](implantacao.md) · [Limites atuais](operacao.md)

Pesquisa de 23/12/2026. Estimativas em reais, com os itens em dólar indicados à parte. Conferir condições, impostos, disponibilidade, tarifas e preço final antes de contratar. Cada classe de despesa exige sua própria autorização. Sem cotação vinculante ou uso de saldo.

## Caixa do primeiro salão

| Componente | Hipótese | Mensal equivalente |
| --- | --- | ---: |
| [Nuvits São Paulo](https://nuvits.net/vps/vps-8-gb-sao-paulo) | 4 vCPU, 8 GB, NVMe 100 GB, 4 TB de tráfego, IPv4, mensal. Sem backup incluído. | R$ 99,90 |
| [Magalu Object Storage](https://docs.magalu.cloud/docs/storage/object-storage/additional-explanations/price) | Média de 50 GiB retidos incluindo versões, a R$ 0,10/GiB por 730 h. | R$ 5,00 |
| Ensaio de restauração | 10 GiB de saída para fora da Magalu a R$ 0,10/GiB. Ajustar ao volume efetivo. | R$ 1,00 |
| [Registro.br](https://registro.br/dominio) | Um domínio .br ordinário de R$ 40/ano, sujeito a disponibilidade. | R$ 3,33 |
| **Subtotal** | Um servidor e cópias, com o domínio diluído. | **R$ 109,23** |

**Fluxo de caixa estimado.** Primeiro ciclo com domínio novo pago por inteiro, R$ 145,90. Se também houver 24 horas de ensaio na VM Magalu abaixo, R$ 153,13 no conjunto. Nos demais meses sem renovação de domínio ou ensaio adicional, R$ 105,90 nas premissas da tabela. Se já houver domínio adequado, usar um subdomínio evita a compra. Sem inferência, mensageria, plantão, hora técnica, impostos adicionais ou excedentes. Um ensaio de 10 GiB só comprova a restauração se couberem ali todos os dados necessários.

**Risco de renovação.** Os [termos da Nuvits](https://nuvits.net/termos) exigem pagamento até 48 horas antes do fim do ciclo. Sem renovação, a remoção pode ocorrer no encerramento. Definir titular e suplente, avisar 14 e 7 dias antes do fim e conferir o pagamento cinco dias antes. Se isso ou o suporte não forem viáveis, preferir a alternativa por consumo. Nenhuma contratação ou renovação automática foi acionada.

## Comparação de hospedagem

Referências para planejar esforço técnico depois de preparar o pacote Linux. Prazos aproximados de trabalho de um executor, sem incluir espera de compra, adaptação geral da aplicação, aceite ou piloto. Confirmar com o ensaio.

| Opção | Caixa e compromisso do servidor | Operação, risco e saída |
| --- | --- | --- |
| Mac atual | Sem nova VPS. Energia, internet, desgaste e suporte não medidos. | Imediato para desenvolvimento. Depende de sessão, Docker e rede local. Preservar apenas como base de teste após o corte. |
| **Nuvits mensal** | R$ 99,90 pelo primeiro mês. Conferir renovação, titular e condições no painel. | Estimar 1–2 dias de instalação e testes. Equipe mantém Linux, banco e renovação. Uma falha de host afeta o grupo. Saída por imagem, estado cifrado e troca exclusiva do túnel. |
| [Hostinger KVM 2 ou 4](https://www.hostinger.com/br/vps/hospedagem-linux) | KVM 2, 2 vCPU e 8 GB, R$ 1.055,76 por 24 meses, equivalente a R$ 43,99/mês, renovação R$ 77,99/mês. KVM 4, 4 vCPU e 16 GB, R$ 1.439,76 por 24 meses, equivalente a R$ 59,99/mês, renovação R$ 149,99/mês. | Estimar 1–2 dias. Mesma administração, backup semanal adicional. Confirmar estoque em [São Paulo](https://www.hostinger.com/changelog/new-data-center-location-in-brazil). Migração técnica similar com risco de prazo pré-pago ocioso. Reavaliar após medir dois ciclos e validar permanência. |
| [Magalu VM em br-se1](https://docs.magalu.cloud/docs/computing/virtual-machine/instance-types-and-pricing/pricing) | BV Linux 4 vCPU, 8 GB, 100 GB, R$ 0,301356/h. R$ 7,23 por 24 h ou R$ 219,99 por 730 h. [Rede](https://docs.magalu.cloud/docs/network/prices) e volumes adicionais sujeitos à tabela vigente. | Estimar 1–2 dias. Boa para homologação descartável. Encerrar recursos e conferir consumo. Para produção, manter outra cópia fora dessa conta e preferencialmente em outro fornecedor. Repetir medições no host escolhido. |
| [Magalu VM e PostgreSQL gerenciado](https://docs.magalu.cloud/docs/dbaas/prices) | Exemplo de 730 h, aplicação 2 vCPU/4 GB/40 GB por R$ 102,99 e PostgreSQL simples 2 vCPU/4 GB/10 GB por R$ 100. Total R$ 202,99 antes de volumes, cópia e expansão. | Reservar ao menos um ciclo de engenharia para adaptar provisionamento, permissões, TLS e recuperação. Há [pgvector](https://docs.magalu.cloud/docs/dbaas/postgres/connect-configure/pgs-extensions). Testar versão, limites e exportação. O plano simples não dá redundância. Reavaliar quando administrar o banco consumir mais que a diferença. |

## Serviços compartilhados

- Site estático no [Cloudflare Pages](https://developers.cloudflare.com/pages/functions/pricing/). [Access](https://www.cloudflare.com/plans/) para a equipe interna do piloto, sujeito ao limite do plano gratuito de 50 usuários. Convites e recuperação podem usar [Resend](https://resend.com/pricing?product=transactional) dentro da franquia de 3.000 e-mails/mês e 100/dia. [Healthchecks](https://healthchecks.io/pricing/) oferece 20 verificações agendadas no plano inicial. Validar termos, retenção e alertas no destino. O orçamento base supõe que os planos gratuitos são adequados.
- [Worker](https://developers.cloudflare.com/workers/platform/pricing/) e [Durable Objects](https://developers.cloudflare.com/durable-objects/platform/pricing/) existentes. Conferir plano e consumo real. O Free com SQLite tem limite de 100 mil linhas gravadas por dia por conta. Esgotar o saldo de operações pode interromper a autorização. Paid parte de US$ 5/mês por conta, mais excedentes. Não usar comandos da autoridade para monitoramento frequente. Conferir [limites de Workers](https://developers.cloudflare.com/workers/platform/limits/) e [classes](https://developers.cloudflare.com/durable-objects/platform/limits/) ao crescer. Uma de cada por empresa consumiria os 100 de cada no Free ao chegar a cem empresas, sem margem para outros projetos.
- **YCloud.** Conferir plano real do RJ. O [Free comum](https://www.ycloud.com/pt/pricing) e o [programa de parceiros](https://docs.ycloud.com/en/partner-center/technical-development-partners/quick-start) são diferentes. O programa exige candidatura própria. Na [tabela Tech Partner](https://docs.ycloud.com/en/partner-center/technical-development-partners/pricing-billing-and-payment-methods-for-technical-development-partners), cada conta comercial WhatsApp conectada de cliente (WABA) ocupa um canal. Até 10 no Free. Ilimitado por US$ 300/mês ou US$ 3.240/ano, mais uso. O parceiro assume a conta de tráfego. Conferir elegibilidade, limites por empresa, saldo e alertas antes da segunda empresa. Rever o contrato e as margens na oitava WABA. O RJ pode continuar em conta própria fora dessa contagem.

## O que muda com o volume

**Cenários de orçamento, sem capacidade comprovada.** Uma VPS por grupo de cinco a dez empresas é uma hipótese a testar. Usar `servidores = arredondar para cima(empresas / capacidade medida por servidor)`. Aplicar `R$ 105,90 × servidores + R$ 40 / 12`. Ajustar armazenamento e restauração com o tamanho do histórico. A linha de cem é uma comparação de custo, não uma proposta de operar vinte máquinas manualmente.

| Empresas ativas | Servidores se couberem 10 a 5 por grupo | Infra mensal | Infra por empresa | Tech Partner mensal por WABA¹ |
| ---: | ---: | ---: | ---: | ---: |
| 1 RJ | 1 | R$ 109,23 | R$ 109,23 | Conta atual a conferir |
| 7 | 1–2 | R$ 109,23–215,13 | R$ 15,60–30,73 | US$ 0 |
| 10 | 1–2 | R$ 109,23–215,13 | R$ 10,92–21,51 | US$ 0 |
| 11 | 2–3 | R$ 215,13–321,03 | R$ 19,56–29,18 | US$ 27,27 |
| 50 | 5–10 | R$ 532,83–1.062,33 | R$ 10,66–21,25 | US$ 6 |
| 100 | 10–20 | R$ 1.062,33–2.121,33 | R$ 10,62–21,21 | US$ 3 |

¹ Coluna separada. Supõe participação aprovada, uma WABA de cliente por empresa na mesma conta e plano mensal. Não inclui mensagens. Com dólar hipotético de R$ 5,50, a 11ª WABA eleva o custo fixo do grupo em R$ 1.650/mês, média de R$ 150 por conta, antes de tributos. Dez empresas podem consumir mais ou menos de dez canais. Checar alternativas contratuais e margem antes de prometer preço.

## Janela de 24 horas e cobrança do WhatsApp

**Conferência de 23/12/2026.** A [página comercial em português](https://business.whatsapp.com/products/platform-pricing?lang=pt_BR) ainda apresenta respostas de serviço e utilidade como gratuitas. Para o orçamento, prevalece a atualização datada de **01/10/2026** no [histórico técnico da Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing), confirmada pela [documentação de cobrança da YCloud](https://docs.ycloud.com/pt/documentation/pricing-and-billing/whatsapp-pricing-and-billing). Revisar na data do piloto e conciliar com a fatura da conta.

| Evento | Regra para a Lívia |
| --- | --- |
| Cliente manda mensagem | A entrada é gratuita. Cada nova mensagem da cliente abre ou renova 24 horas para responder livremente pela API. O saldo mensal é independente dessa janela. |
| Lívia ou recepção responde pela API | Texto livre de atendimento conta como Serviço, inclusive com IA externa. As primeiras 1.000 entregas de Serviço por número no mês têm franquia gratuita. A partir da 1.001ª há cobrança, salvo outra isenção. Modelos de Utilidade têm cobrança própria, inclusive dentro das 24 horas. |
| Equipe usa o [aplicativo WhatsApp Business em coexistência](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users) | Resposta enviada diretamente pelo aplicativo continua gratuita e não renova a janela da API. Distinguir do envio manual pelo painel da Lívia, que usa a API. |
| Entrada por anúncio elegível de Clique para o WhatsApp | Se a pessoa inicia pelo anúncio no Android ou iOS e a empresa responde pela API dentro de 24 horas, a primeira resposta elegível pode abrir até sete dias de isenção. Continua valendo o limite de 24 horas para texto livre. Não presumir esse benefício para links comuns ou tráfego do Google Ads. |

**Conferência por número.** Contar entregas por categoria e mês no fuso da conta. Cruzar o extrato do provedor com os recibos e as marcações de preço disponíveis. Separar entradas, saídas no aplicativo, franquia, entradas gratuitas por anúncio e entregas pagas. Sete números com 900 respostas de Serviço cada podem ter tarifa de Serviço zero. Uma franquia ociosa de outro número não cobre um excesso. Os limites internos da Lívia sobre submissões e chamadas de IA continuam separados da cobrança da Meta.

## Como testar economia sem trocar de emissor

Hipóteses de 23/12/2026. A [YCloud Tech Partner](https://docs.ycloud.com/en/partner-center/technical-development-partners/pricing-billing-and-payment-methods-for-technical-development-partners) cobra o valor de tabela da Meta pelo tráfego. A integração direta pode mudar os custos fixos e a manutenção. A [tabela da Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) reserva descontos de volume para Utilidade e Autenticação. Migrar ou somar salões não dá desconto de volume para Serviço.

1. Conferir por número e mês as mensagens entregues, deduplicando estados de entrega e leitura pelo identificador. Usar a [classificação final da YCloud](https://docs.ycloud.com/en/api-reference/webhook-reference/whatsapp-message-updated) e reconciliar com o extrato. Medir custo por atendimento resolvido e por agendamento efetivamente realizado.
2. Preservar o [agrupamento já existente](../decisions/0028-shared-turns-and-observed-operational-state.md). Comparar conversas equivalentes. Procurar repetições de dados já disponíveis, respostas fracionadas e mensagens sem avanço. O [ensaio da #49](https://github.com/zazacknazzo/rj-studio-ai/blob/355d8d7362548baca4255b5802998cc6ecd6e086/docs/evidence/operacao49/LUNAS.md) encontrou nova solicitação de nome já informado. Retestar a correção. Não cortar acolhimento, avaliação necessária, consentimento ou confirmação inequívoca.
3. Para leads do site, testar [texto inicial editável](https://faq.whatsapp.com/5913398998672934/?locale=pt_BR) com o serviço e preferências escolhidas, sem cadastro obrigatório nem dado sensível na URL. Um chat opcional no site também pode responder dúvidas antes da transferência. Conferir abandono e conversão. Para agenda, estudar [WhatsApp Flows](https://developers.facebook.com/documentation/business-messaging/whatsapp/flows) opcional se a conta e a coexistência permitirem. Verificar o custo e manter confirmação humana enquanto o Salon Soft for oficial.
4. Aproveitar anúncios elegíveis já rentáveis. Cinco entregas pagas evitadas valem cerca de R$ 0,19 na referência abaixo. Comparar com custo incremental de aquisição. Encaminhar à equipe por necessidade de atendimento, sem transformar economia de centavos em trabalho manual recorrente.

Simulação de sete números com franquia disponível e nenhuma outra isenção. Com 2.000 saídas de Serviço por número, 1.000 são cobradas. Com 1.500, são 500. A redução de 25% nas saídas corta 50% da tarifa de Serviço. Com US$ 0,0068 e [PTAX de venda](https://www.bcb.gov.br/estabilidadefinanceira/cotacoesmoedas) de R$ 5,6568 em 23/12/2026, são R$ 19,23 por empresa e R$ 134,63 no grupo por mês, antes de custos adicionais. Nenhuma redução foi medida no salão. Preservar conversão, satisfação e tempo humano. O exemplo não altera os limites do piloto.

## Inteligência e WhatsApp

- **Exemplo operacional.** Dez atendimentos por dia, três respostas por atendimento e 30 dias dão 900 respostas. Duas chamadas por resposta exigem 1.800 chamadas antes das correções e sugestões. A [política documentada da candidata](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/docs/evidence/operacao49/OPERACAO.md) tem teto de 1.000 chamadas e 1.000 submissões por período. São no máximo 500 respostas simples ou 250 com quatro chamadas. Saldo financeiro, franquia já usada e vencimento podem reduzir o limite. Confirmar o perfil instalado antes de **01/01/2027 às 21h de Brasília**. A existência de revisão opcional não prova renovação.
- **Simulação de IA.** [GPT-6 Luna padrão, contexto curto](https://developers.openai.com/api/docs/pricing) a US$ 0,10 de entrada e US$ 0,50 de saída por milhão. Com 2.000 tokens de entrada e 200 de saída por chamada, um turno de duas chamadas dá US$ 0,0006. Novecentos custariam US$ 0,54 e 3.500 custariam US$ 2,10. É uma hipótese sem gravação de cache, novas tentativas ou outras chamadas. Medir uso real do gerador e do auditor incluindo tokens faturáveis, reservas e correções. Não equiparar à reserva conservadora ou à fatura observada.
- **Simulação de canal.** A [Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) e a [YCloud](https://docs.ycloud.com/pt/documentation/pricing-and-billing/whatsapp-pricing-and-billing) indicam franquia mensal de 1.000 mensagens de Serviço entregues por número. A 3.500 saídas de Serviço no Brasil, usando a referência de US$ 0,0068 e sem outras isenções, 2.500 cobradas dariam **US$ 17**. Distinguir entrada, submissão, entrega, categoria, janela gratuita, fuso de faturamento e consumo anterior no número. Conferir a tabela da conta. Esses volumes excedem a política do piloto.
- **Decisão comercial.** Para cada empresa medir servidor e backup alocados + chamadas confirmadas + entregas tarifadas + parcela do parceiro + suporte + taxas. Simular também estouro de cota. Uma venda não cobre automaticamente o salto de preço de um plano. Não prometer franquia de 3.500 saídas antes de validar as unidades de cobrança e os tetos reais.
