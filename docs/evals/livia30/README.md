# Lívia · parecer de engenharia e avaliação da #30

**Aguardar auditoria.** A candidata pode ser exercitada em captura local
com PostgreSQL. O WhatsApp real continua com uma submissão por identidade.
A evidência disponível mede o código com propostas manuais e captura
sintética. A qualidade espontânea da Lívia, entregas, conversão e custo
faturado continuam desconhecidos.

[14 conversas completas, lado a lado](conversas.md) · [Decisões e alternativas](../../decisions/0039-livia-commercial.md) · [Memória](../../operations/livia-memory.md) · [Retomada](../../handoffs/TICKET-30.md)

## Resultado das duas versões

Base de código a0bee62, replay registrado antes da implementação no CP0
300febe. Python 3.14.7, PostgreSQL 17.7 separado, publicação sintética 5,
gpt-6.1-sol configurado, low, teto de saída 1024. Sem chamada ao provedor.
As entradas, os textos propostos, as fontes, as intervenções forçadas e a
configuração foram mantidos nos pares. Na candidata o dublê também indica
as fronteiras pretendidas, objetivo e referências. Em 13 casos o texto
final é o mesmo se retirarmos as divisões. Isso permite atribuir diferenças
de apresentação ao backend. O teste não mede se a IA escolheria as mesmas
fronteiras, faria boas perguntas ou selecionaria os fatos corretos.

| Medida | Base | Candidata |
| --- | ---: | ---: |
| Turnos avaliados, cada um com uma geração sintética | 14 | 14 |
| Turnos com zero / um / dois / três balões | 0 / 14 / 0 / 0 | 1 / 10 / 3 / 0 |
| Submissões / aceites locais da resposta avaliada | 14 / 14 | 16 / 16 |
| Balões por turno | 1,00 | 1,14 |
| Repetições textuais idênticas dentro da resposta | 0 | 0 |
| Respostas após reação de despedida | 1 | 0 |
| Encaminhamentos de proteção / intervenções humanas executadas | 1 / 0 | 1 / 0 |
| Primeiro conteúdo em captura, p50 / p95 | 1,311 / 1,416 s | 1,316 / 1,422 s |
| Último balão em captura, p50 / p95 | 1,311 / 1,416 s | 1,327 / 2,411 s |
| Tokens de entrada estimados no JSON dos 14 casos | 12.944 | 20.980 |
| Tokens de saída estimados nas propostas | 644 | 1.099 |
| Custo projetado médio por atendimento de um turno | R$ 0,0610 | R$ 0,0993 |
| Reserva conservadora média por tentativa, se autorizada | R$ 0,4332 | R$ 0,5840 |
| Gasto externo efetivo desta avaliação | R$ 0 | R$ 0 |

**Latência.** Em cada execução, um contato novo por caso, histórico sintético
pré-carregado, 400 ms entre entradas, consulta da fila a cada 250 ms. Medição
monotônica desde a última entrada até o retorno de cada aceite local, incluindo
esperas, acesso ao banco, processamento e transporte simulado. O primeiro
balão dos casos com saída já traz informação ou encaminhamento. Excluímos
o silêncio dos percentis (14 contra 13 observações, posto superior, p95 é
o máximo). Uma rodada por versão, com outras suítes em paralelo. Milissegundos
de diferença não são conclusivos. A inferência, rede externa, entrega ao
aparelho e leitura não foram medidas. O histórico anterior e suas gerações
não entram no custo do turno. [Tempos da base](time-base.json) e
[da candidata](time-candidate.json).

A [primeira tentativa](time-initial.json) com 1,6 s neutros teve p50 de
1,727 s até a primeira captura. Reduzimos a janela neutra a 1,15 s.
Pergunta completa usa 1 s, abertura incompleta 4,5 s e a rajada tem teto
de 7 s. Conservamos o limite de oito entradas e 4096 bytes. A cauda
aplica até 950 ms residuais, até 500 ms em urgência, abatendo o atraso além
de 1,2 s. Nenhuma espera ocupa o worker ou uma transação. O p95 final subiu
995 ms. A opção por dois balões tem custo perceptível e precisa ser seletiva.

**Finanças.** O [replay da base](base.json) e o [da candidata](candidate.json)
usam o200k_base sobre JSON compacto, incluindo schema e metadados. Essa
aproximação não conhece tokens de raciocínio, cache ou tarifação efetiva.
O campo local_ms mede p50/p95 de 20 repetições de construção e finalização,
separadamente da captura PG. O perfil conservador do repositório multiplica
5 microUSD de entrada e 10 de saída por 12 para microBRL. Nos 14 turnos,
R$ 0,85392 e R$ 1,39068 projetados, alta de 62,9%. A reserva anterior à
chamada usa bytes UTF-8 do pedido mais 1024 e saída máxima, conforme
BudgetedOpenAI e reservation_details. [Reserva da base](reserve-base.json)
e [da candidata](reserve-candidate.json), aumento médio de 34,8%.
Sem liquidação comprovada, saldo pode ficar comprometido pelo teto.
Uma conversa com cinco turnos semelhantes projetaria cerca de R$ 0,30 e
R$ 0,50, antes de histórico crescente ou custos de mensageria. Essa conta
não fixa preço nem garante tarifa gratuita. O piloto requer revalidar perfil,
franquia e saldo já comprometido. Dezesseis submissões em vez de quatorze
consumiriam 14,3% mais posições da franquia. Nenhum teto foi alterado.

## Leitura cega, sem aprovação automática

Um subagente sem histórico avaliou o [caderno embaralhado](review/revisao/caderno.md)
com alternância de A/B e tempos teóricos de fila. Não recebeu a
[chave](review/chave.json). A [ficha de IA](review/revisao/ficha.json) tem
140 notas de 0 a 5. Médias descritivas por dimensão e média ponderada das
14 comparações, sem remover casos de empate.

| Critério | Peso | Base | Candidata |
| --- | ---: | ---: | ---: |
| Naturalidade | 25% | 4,29 | 4,36 |
| Inteligência comercial | 20% | 4,07 | 4,21 |
| Contexto | 20% | 4,29 | 4,43 |
| Precisão | 20% | 4,71 | 4,71 |
| Ritmo | 15% | 4,71 | 4,93 |
| Ponderada | 100% | 4,39 | 4,50 |

Houve 11 empates. Separar o preço da pergunta sobre volume ajudou na rajada.
O silêncio após a despedida concentrou quase toda a diferença. Para a foto
mencionada, o revisor preferiu a resposta única. Continuam frágeis a queixa
que presume demora, o período em aberto ao pedir agendamento, a referência
ambígua e a explicação genérica do encaminhamento. Uma leitura de exemplos
manuais não comprova ganho comportamental ou comercial. O revisor não tinha
prova dos controles técnicos e deixou os vetos correspondentes em aberto.
O comando de aceite bloqueou a ficha incompleta, como esperado.

**Pendentes** avaliação humana cega com novos rótulos e teste de modelo real
sob autorização separada, com casos inéditos, múltiplas amostras, conversas
longas e custo máximo aprovado. Guardar usage real por modelo e turno, p50/p95
até entrega e taxa de perguntas repetidas. Erro factual crítico, vazamento,
falso agendamento, autorização inválida ou duplicidade bloqueiam aprovação
independentemente da nota. Nenhum resultado de vendas foi aferido.

## Parecer e sequência para a Missão 2A

1. **Decisão e voz**. Aptas para replay. A mesma inferência produz intenção,
   assunto, objetivo, lacunas, referências, objeção literal, próximo passo e
   texto ou segmentos. O modelo não aprova fatos nem ações. Validamos forma,
   referência e veto do conjunto, segmentos e prefixos. A linguagem livre
   permite falsos positivos e negativos. Antes de promover, ampliar amostras
   de condições, sinônimos, identidade, prazo e preços por variante.
2. **Agrupamento e ritmo**. Captura local aprovada para investigação, com
   perfil por empresa desligado na composição normal. Um segundo texto só
   pode existir no plano inicial. O caso simples e a ressalva ficam juntos.
   A heurística pode unificar um bom plano ou deixar passar uma dependência.
   Verificar calibração com usuários. Sem digitação, streaming ou #29.
3. **Entrega**. Aprovada somente para captura sintética. A testemunha
   contínua exige model e um consume pelo mesmo logical_identity. Múltiplos
   balões reais estão bloqueados. A mudança futura exige o contrato do ADR
   0039 e auditoria independente. Não usar externalId nem derivar novas
   identidades de entrada. Conservar AR-02 e AUD-01 aberto.
4. **Memória**. Banco e papel por empresa, contato pela conversa, histórico
   visível e resumo de evidências em até 640 bytes. Testados correção,
   retomada após dias, conflito, expiração, exclusão lógica, reinício e
   isolamento. Não há fonte financeira operacional. Preservar pausas e
   barreiras de esquecimento, inclusive ao reverter. O histórico bruto e
   backups têm ciclo de retenção próprio. Ver guia de memória.
5. **Integração**. Aguardar auditoria do orquestrador e exclusividade com o
   responsável pela #28. Buscar a ponta de 2A novamente, comparar divergência
   desde a0bee62, revisar conflitos no núcleo e criar ensaio separado com
   dados sintéticos. Sem reaproveitar instalação ou credenciais. Ensaiar
   DDL, revisão e selagem, restauração, contadores, pausas e bloqueio de
   resultados ambíguos no clone de laboratório. Primeiro avaliar decisão e
   agrupamento com um balão. Memória requer migração testada e consentida no
   canal selado. A próxima etapa externa exige autorização distinta e
   destinatário, período, volume e custo delimitados pelo titular.
6. **Reversão**. Pausar e drenar geração e envio. Preservar evidências,
   saldos, correções, exclusões e diário após a troca. Desabilitar piloto
   e reduzir o limite a um. Reconciliar referências locais e externas antes
   de retomar, sem repetir unknown ou retroceder a testemunha. Revalidar
   ameaças, capacidade e custo por empresa antes de ampliar o público.

## Reprodução

Ver [roteiro isolado](roteiro.md) e [handoff com os resultados](../../handoffs/TICKET-30.md).
