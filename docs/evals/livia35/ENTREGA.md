# Lívia V5 · laboratório de avaliação

RJ-5.6 candidata · [Resultados](README.md) · [Diálogos didáticos](dialogos.md) · [Retomada](../../handoffs/TICKET-35.md)

## Cinco minutos no Mac

1. Abra o aplicativo Lívia V5. Ele inicia ou reencontra o processo local e abre um cenário limpo. Mantenha V5 e Luna. A V4.2 original fica no aplicativo anterior. Use mensagens fictícias. Só há texto e nenhuma conversa com o salão.
2. Converse por um minuto sobre uma mudança que cause insegurança. Use Shift+Enter para trechos no mesmo turno. Informe uma preferência, mude de ideia e pergunte o preço. Observe se a resposta usa o contexto antes de perguntar.
3. Selecione Boa ou Melhorar e depois Como eu responderia. Registre o motivo, edite e revise em Correções. Aprovar como exemplo é separado e não treina, publica ou altera nada no histórico. Somente o registro de avaliação pode ser excluído por esse botão.
4. Experimente Ramificar daqui. Você volta ao estado anterior à fala e decide se vai reenviar. Selecione V4.2 se quiser repetir com a voz anterior. Reiniciar cria outro cenário. Sol cobra mais e só é usado após escolha expressa. Se houver pausa, PARE ou intervenção, comece outro cenário.
5. Em Comparar A/B, selecione seu papel. O último par da revisão atual já foi gerado e pode ser avaliado sem gasto adicional. Dê seis notas por lado e escolha A, B ou empate. Não consulte o outro papel antes de votar. Criar outro par custa duas chamadas de Luna. Em Resultados, confira custos do chat e votos do papel selecionado. Volte à conversa e crie uma nova para retornar à V5 com Luna.

As conversas de teste guiado ficaram na barra lateral local, inclusive a conversa da revisão final sobre luzes e corte. O comparativo tem cinco pares reais, quatro de revisões anteriores. Cada resposta de conversa registra versão e métricas. As versões do par ficam ocultas até o voto. Papéis são de confiança local e não autenticados. A mesma pessoa pode se passar pelo outro papel. Não há anonimato resistente a acesso ao disco.

## Operação exclusiva de laboratório

Manter a pasta do projeto, o ambiente Python e os recursos do laboratório original no lugar. O app é um atalho, não um instalador portátil. Sem chave e saldo válidos, o envio fica bloqueado. Se faltar o atalho, usar o ambiente da worktree e executar python lab/mac_shortcut.py /caminho/novo.app. Iniciar sem abrir janela com python lab/control.py serve. Para interromper apenas a candidata usar python lab/control.py stop. Para reiniciar e abrir usar python lab/control.py restart. Validade local até 02/01/2027 00h UTC. Revalidar tarifas e autorização antes de qualquer renovação. O aplicativo não renova crédito.

## Promoção e reversão

1. Hoje, manter a candidata apenas no Mac. A interface, o ledger e o armazenamento do laboratório não são componentes de produção. A promoção depende de autorização posterior e avaliação humana das duas pessoas. Verificar naturalidade ≥ 4,5/5, preferência ≥ 70% com empates no total, redundância < 3%, zero críticas, média ≤ R$ 0,005 e mediana ≤ 3 s. Revisar custos por atendimento resolvido e todos os vetos. Amostras pequenas não bastam.
2. Se aprovada, congelar a revisão da voz e uma publicação de fatos revalidada. Exportar a configuração anterior com versão e hash em local privado. Testar restauração e integração em homologação com captura, sem alterar público, permissões ou modo manual. Testar correções, isolamento e retomada em PostgreSQL. A lista operacional continua aceitando apenas Sol. Compatibilidade, testemunha, limites e autorização de Luna no canal precisam de revisão separada. Não copiar o adaptador do laboratório para habilitar Luna em produção.
3. Só em janela autorizada, aplicar o perfil por empresa com versão explícita, incluindo dependências de contexto auditadas. Atualizar a voz sem sobrepor fatos novos. Começar com supervisão e modo manual. Verificar publicação, revisão, histórico, custo e um emissor único. Nunca importar votos, diálogos, exemplos ou notas de clientes automaticamente.
4. No laboratório basta selecionar V4.2, abrir cenário limpo ou encerrar o serviço V5. Na futura operação, perante mistura de clientes, promessa sem lastro, desrespeito à pausa ou perda de orçamento, interromper automação e IA pelo procedimento aprovado da #34, conferir inatividade, restaurar a última configuração compatível em nova revisão e conferir em captura. Conservar histórico, intervenções, saldos, reservas e registros posteriores. Não restaurar banco inteiro, não repetir unknown, não rearmar envios. Retomar somente com autorização.

Sem deploy, merge ou mudança de WhatsApp, Worker, Acer, VPS ou recepção comercial nesta missão.
