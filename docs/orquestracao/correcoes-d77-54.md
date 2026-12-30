# D77 · Correções e validação de fala livre · #54 e #60

29/12/2026. [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. Continuação da [D76](auditoria-d76-54.md). Sem integração em main, sem alterar a instalação, o WhatsApp, o piloto ou a produção. Salon Soft continua como agenda oficial.

## Decisão

Isaac pediu corrigir as falhas mantendo a liberdade de redação e autorizou até US$ 1 adicional para verificar as correções com os dois Lunas em dados fictícios. Autorização consumida e encerrada. Não abrange outro lote, envio externo, homologação independente ou produção.

A versão de laboratório `0bd48d56916d768221bacfd05b003f8781e71c28` foi a única usada na rodada paga. A versão posterior `68b49ef3a2022a2c220dd6161d3a0068df83cb82` teve validação local. Não atribuir os números da primeira à segunda.

## Mudanças antes da rodada real

- Visitas independentes e etapas da mesma visita têm alvos explícitos. Cancelamento parcial exige que as duas leituras concordem sobre a etapa. Uma pergunta sobre cancelamento ou presença pode carregar a opção que a revisão identificou, nunca uma autorização futura.
- A Agenda informa restrições de simultaneidade, intervalos e limites de horário. Uma pesquisa com prazo de saída mantém essa condição ao ser apresentada aos dois Lunas.
- O atendimento distingue preferências, cotação, desistência, decisão sobre retorno e visita existente. Uma divergência estritamente comercial pode admitir resposta com preços públicos, sem efeito positivo, desde que o segundo Luna tenha autorizado responder.
- A identificação anterior é conferida na origem. Contradição entre uma ordem de reserva e sua classificação pode receber uma leitura adicional limitada, antes de qualquer execução. Mantidas as verificações de autorização, titularidade, conflito e integridade da entrega.
- O primeiro Luna redige, o segundo revisa. A mensagem que passa é a proposta integral. O programa não acrescenta frases, não escolhe o tom e não corrige o texto pelo conteúdo.

## Evidência da API

Dois papéis reais de GPT-6 Luna, com Agenda e CRM em PostgreSQL descartável por conversa, canal de captura local. Novos exemplos fictícios de 38 famílias. Foi uma seleção dirigida de desenvolvimento. Os grupos não foram pareados com os da D76.

- 104 conversas, 469 mensagens de entrada, 454 turnos, 443 respostas entregues. 92 conversas chegaram ao último passo com resposta em todos os turnos. Onze pararam na primeira ausência de resposta e uma terminou pelo teto do ensaio.
- 100 operações conferidas no banco. Foram 38 reservas, 18 remarcações, 29 cancelamentos completos, 10 parciais e 5 confirmações de presença. Todas tiveram aviso correspondente. Não identificamos alteração indevida, duplicação ou mudança de texto entre aprovação e entrega. Nenhum dos 33 primeiros turnos de consulta ou recuo no grupo G alterou a Agenda.
- Os casos incluíram 10 reentregas do mesmo evento, três interrupções e três disputas de vaga. Sem pedido adicional de confirmação nos cancelamentos avaliados. Uma reserva solicitada ficou sem gravação e sem resposta por divergência na ficha.
- Das 11 interrupções, seis foram bloqueios indevidos. Quatro envolveram uma repetição da própria cliente, uma o orçamento com desconto e uma o registro redundante de uma desistência. Três outras protegeram dados de terceiros, uma veio de erro de revisão sobre uma oferta e uma da interrupção da primeira leitura pelo limite de saída da API.
- Sete respostas entregues com erro ou omissão. Houve confusão sobre quantas visitas existiam, a última visita da lista, a perda da vaga, a gratuidade de um serviço e o resultado vazio após cancelamento. Duas respostas omitiram parte dos preços ou horários pedidos. Também registramos quatro achados de ficha e trinta de experiência, sobretudo repetição do nome. As categorias podem se sobrepor.
- 1.831 chamadas medidas, 917 em atendimento e 914 em revisão. US$ 0,995428190 pelo uso reportado, incluindo a leitura incompleta, sem saldo incerto. US$ 0,004571810 restantes, abaixo do máximo de US$ 0,004608 por nova chamada. Ledger SHA-256 `54e21ca7ddf76b2592dc5c0358de992e78aad701a441918fdf628c75af9b9e9f`. A D76 encerrou separadamente em US$ 4,995886745.
- Comparação descritiva com a fase final da D76. Sem entrega em 11 de 454 contra 99 de 1.843. Erros ou omissões em 7 de 443 entregas contra 54 de 1.744. Não extrapolar para tráfego real.

## Correções posteriores e limites

A ficha pode omitir de uma nova reserva a baixa redundante de um interesse já fechado e bloqueado, preservando o registro original. A operação mantém o consentimento e a revisão. Protegemos também variantes ativas fora dos 24 itens visíveis. Um desacordo estritamente sobre pesquisa não acrescenta uma suspensão geral em ficha ociosa. Nenhuma restrição anterior é levantada. Pendência ou retorno programado preservam o tratamento protetivo.

A lista informa tamanho e ordem das visitas. Ajustamos a orientação aos Lunas sobre continuidade, repetição pedida pela cliente, cortesia e taxa, perda de vaga, informações incompletas, nome e horário de saída. Uma primeira leitura comprovadamente truncada por limite de saída e com uso contabilizado admite só uma nova leitura pelo mesmo controle de custo, antes de qualquer efeito. Não há repetição automática por recusa, tempo esgotado ou falha de custo incerto.

A reprodução de D089 em PostgreSQL usou as leituras registradas, referências locais equivalentes e simulação do desfecho faltante. A aprovação reservou uma única hidratação e vinculou a ficha. O veto deixou a Agenda sem reserva. Ambos preservaram a restrição sobre luzes, sem tarefa de contato. N049 e N052 preservaram o estado de contato na reprodução. D099 não recebeu escrita positiva sem resposta.

Na revisão posterior, a seleção de Agenda, ficha e Lunas teve 2.552 testes aprovados e 369 pulados no modo local. Uma seleção complementar com PostgreSQL habilitado teve 278 aprovações, sem falhas. Os conjuntos se sobrepõem. Verificamos os dois CSVs e o relatório pesquisável, inclusive a fidelidade dos textos e a navegação em larguras de 320, 390, 768 e 1.280 pixels.

Os relatórios locais incluem conversas sintéticas, achados e as duas tabelas da D77. A redação após os últimos ajustes e a decisão autônoma do revisor ainda exigem validação real inédita. A amostra independente não foi aberta. A nova rodada não autoriza publicar o serviço.
