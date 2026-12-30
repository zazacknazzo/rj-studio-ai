# D87 · Produção da Lívia no RJ Studio

30/12/2026 · [#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) · [Evidência da D86](jornadas-d86-54.md)

## Decisão do titular

Após a D86, Isaac aprovou a entrada em produção no RJ Studio e pediu o próximo passo. Retomada a implantação para o RJ, anteriormente suspensa pela D37. A aprovação da direção está registrada. Não pedir de novo o aceite do produto. Nesta consulta não houve publicação, alteração de dados, troca de emissor, abertura a clientes nem contratação. O Salon Soft segue como agenda oficial até a virada. A ordem de gasto da D86 está encerrada.

## Primeira entrega de engenharia

A conversa livre dos dois Lunas foi exercitada em ambiente isolado. Na execução D86d, o laboratório selecionou explicitamente o protocolo de resposta livre e a captura local com dados fictícios. Na revisão `940dde2`, o [canal real](https://github.com/zazacknazzo/rj-studio-ai/blob/940dde208c1d53ca88ff3456942a860bb33d07c5/src/rj_studio_ai/livia_pg/ycloud.py#L432-L438) chama [run_turn](https://github.com/zazacknazzo/rj-studio-ai/blob/940dde208c1d53ca88ff3456942a860bb33d07c5/src/rj_studio_ai/livia_pg/luna.py#L582-L601) sem selecionar o protocolo usado no ensaio. [O padrão da conversa](https://github.com/zazacknazzo/rj-studio-ai/blob/940dde208c1d53ca88ff3456942a860bb33d07c5/src/rj_studio_ai/livia_pg/dialogue.py#L3234) continua sem esse protocolo. O [modo de agenda](https://github.com/zazacknazzo/rj-studio-ai/blob/940dde208c1d53ca88ff3456942a860bb33d07c5/src/rj_studio_ai/livia_pg/gateway.py#L46) começa externo. A [ferramenta de agenda do canal](https://github.com/zazacknazzo/rj-studio-ai/blob/940dde208c1d53ca88ff3456942a860bb33d07c5/src/rj_studio_ai/livia_pg/ycloud.py#L365-L377) depende do modo interno, da mensagem sob responsabilidade da Lívia e do vínculo do CRM.

A próxima entrega é ligar a versão validada ao percurso real de atendimento do RJ, com texto livre, auditoria factual, pausa e intervenção humana. Comprovar primeiro com transporte capturado e base fictícia, sem credenciais de produção. Passar da entrada do canal até a recepção, o CRM, a Agenda, o recibo e a entrega. Testar reserva, remarcação, cancelamento parcial, concorrência pela última vaga, evento repetido, assunção e devolução com pergunta pendente. Conferir que somente a mensagem aprovada sairia e que o modo externo não confirma gravação.

## Sequência proposta para a virada

1. Em paralelo, conferir hospedagem e domínio disponíveis, logins individuais, recuperação, cópia externa e restauração. Preparar catálogo, escalas e bloqueios com a recepção. Ver [operação da Agenda](https://github.com/zazacknazzo/rj-studio-ai/blob/940dde208c1d53ca88ff3456942a860bb33d07c5/docs/operations/agenda54.md).
2. Ensaiar fora do Mac com o canal em pausa. Verificar o mesmo código no ambiente candidato, na avaliação independente e nas verificações de integração. Registrar os riscos residuais da D86. Comparar a operação atual da recepção com o resultado do ensaio.
3. Definir data, responsável, suplente, origem e destino da importação. Na janela combinada, reconciliar os agendamentos futuros e as últimas mudanças do Salon Soft. Manter um único sistema gravando. Ensaiar o retorno preservando novas reservas.
4. Depois do aceite operacional, começar pelo atendimento supervisionado, com orçamento, número, escopo, pausa e responsável definidos. Ampliar após conferir as primeiras conversas, reservas e divergências. Não reutilizar a instalação pessoal nem autorizações de gasto de laboratório. Concentrar eventuais decisões sobre contratação, custos e janela em uma proposta única.
