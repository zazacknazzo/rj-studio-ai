# 0039 · Recepção da Lívia e sugestões internas

Decisão reversível da [#31](https://github.com/zazacknazzo/rj-studio-ai/issues/31) para o piloto após a aprovação visual. Implementação de leitura no CP2. Envio pelo painel e inferência para produção permanecem desligados. A última orientação do proprietário substituiu a ação de cópia pelo texto no próprio campo. A seta envia somente na simulação.

## Fonte e escopo

A composição com gateway usa as abas em `preview/pilot/inbox.html` e preserva os controles preexistentes em Conexões. Sem canal contínuo mostra indisponibilidade. A composição sem gateway conserva o simulador do piloto. A rota POST de consulta evita transferir a busca pela URL e respeita o bloqueio de query strings. Usa a sessão por aba, fixa vínculo e papel, verifica a ligação entre perfil, empresa e canal e lê a transação selada. Uma trava de canal ocupada devolve indisponibilidade transitória. O servidor fixa o provedor, participantes e número emissor. Os [limites da #28](0037-livia-continuous.md) permanecem, inclusive um só participante real. Não há alteração de schema ou de testemunha.

`/api/inbox` aceita view, search, conversation, after, cursor, head e fingerprint. Lista de 30 por instante completo e identificador opaco. Histórico de 40 por instante, sequência e origem. A busca literal sem distinção de caixa alcança os textos retidos e o rótulo mascarado do contato. O escopo de uma conversa restringe todos os resultados. Não há busca em propostas internas. O contador global soma conversas com transferência aberta ou incidente de entrega, uma vez por conversa. A espera começa na ocorrência mais antiga disponível entre transferência e atualização de falha. O total filtrado é separado. Pausa manual isolada continua em Conversas. O indicador de controle humano no painel é distinto do contador da fila.

A mensagem recebida é da cliente. Uma saída com registro de entrega ligado por restrição SQL é da Lívia, com status separado de confirmação. Texto de equipe vem de human_message_context, deduplicado contra ecos do canal. A ordenação usa recebimento local. Sem evidência de cadastro, identidade do operador ou encerramento, a tela usa final do contato, Equipe e estados verificáveis. Não infere nomes, lidas por operador, notas, autoria individual ou resumo. Quatro dígitos podem coincidir. O identificador opaco separa os contatos.

## Atualização e custo

| Alternativa | Implantação estimada | Custo, disponibilidade e saída |
| --- | --- | --- |
| Manter histórico de 50 | Nenhuma | Snapshot repetido, sem alcançar mensagens antigas. Inadequado ao atendimento. |
| Consulta incremental adotada | 2 a 4 dias de engenharia para uma API paginada | Em repouso até 12 ciclos por minuto por aba visível, com uma consulta da lista e outra se houver histórico. Resposta curta sem alteração. O selo permanece proporcional ao banco. Após falha há recuo até 30 s. |
| SSE como aviso de mudança | 4 a 8 dias adicionais, estimativa inicial | Conexão e reconexão por aba, autenticação por sessão e proxy. Diminui a latência quando há atividade. Exige manter a consulta para retomada e falhas. |

Sem fornecedor novo ou custo monetário medido. Estimativas de planejamento do CP1. A revisão cobre empresa, selo, controle, publicação, elegibilidade e escopo. O cursor inclui ainda vínculo e consulta. As duas vistas só são aplicadas se a revisão coincidir. Alteração de página devolve 409 e provoca nova leitura. O histórico só incorpora o trecho novo quando o hash do prefixo coincide. Inserção tardia, alteração de estado, retenção, pesquisa e lotes grandes levam à releitura até a âncora. A lista revalida as páginas carregadas quando muda. A interface mantém o ponto de leitura por mensagem, foco e rascunho por conversa na sessão da aba. Fechar a aba, sair ou perder a sessão pode apagar rascunhos. Não há sincronização entre aparelhos. A área de sessão é acessível ao código da mesma origem e exige proteção contra XSS.

Antes de escalar, engenharia deve medir duração do selo, contenção, custo da busca e latência com históricos representativos. Se o ciclo de 5 s prejudicar o atendimento, substituir o agendamento por aviso SSE autenticado e usar a mesma reconciliação. Não diminuir a verificação de integridade. [Isolamento de transações](https://www.postgresql.org/docs/17/transaction-iso.html) e [eventos enviados pelo servidor](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events).

## Sugestão

A prévia começa com uma sugestão revisada para um turno fictício. Editar transfere o texto, digitar começa uma resposta própria, × dispensa e a seta simula envio. A homologação integrada demonstra o contato 0101 já assumido. O balão simulado é local à página e desaparece na recarga. Não há comando de envio. Um leitor não recebe sugestão. A operação continua pelo celular.

A fonte real ainda não existe no contrato da #28. Manter o campo opcional vazio tem custo de inferência zero. A opção recomendada para integração futura é uma saída separada da inferência principal, com o mesmo perfil publicado e fatos aprovados. Exige validar tom, verificação pedida, situação, suporte factual e destinatário. Aumenta tokens e exige avaliação offline. Uma segunda chamada aumenta latência, reserva e risco de falha. Não foi habilitada. Preço e esforço ainda desconhecidos.

O adaptador de leitura só admite `ReviewedSuggestion` com revisão coincidente, aprovação explícita, dado a conferir e texto externo distinto, em casos de agenda admitidos. A lista conservadora de motivos pode ser ampliada com evidência. Pedido expresso de humano, veto, incidente e ausência de respaldo não fornecem texto automático. A futura fonte deve produzir registros imutáveis por revisão de conversa, responsável, episódio, última mensagem, perfil e Knowledge, revogar o parecer com qualquer alteração relevante e nunca promover silenciosamente resposta vetada, justificativa ou proposta do modelo. Revalidar no servidor no instante de qualquer ação. O método de demonstração usa somente exemplos sintéticos e não integra o modelo.

## Aceite e reversão

Reproduzir a [validação](../evidence/ux31/CP2.md). Na homologação, encerrar o processo do laboratório e voltar à versão anterior da interface e da API em conjunto. Nenhuma migração reversa ou restauração da base operacional. Manter o histórico que foi gravado após a troca. AUD-01 continua aberto e AR-02 restrito. Mudança na instalação do proprietário depende de decisão separada.

## CP3 · ensaio reversível dos controles

A [ordem do CP3](https://github.com/zazacknazzo/rj-studio-ai/issues/31#issuecomment-7886587558) permite controles isolados. A composição normal não instala o adaptador de teste. O laboratório usa apenas FixtureChannel, sem gateway, em bancos PostgreSQL próprios. A empresa e o operador vêm de access. O código de cinco letras deriva do identificador opaco e é pesquisável. É uma pista visual, sujeita a colisão, nunca uma chave de comando. A atribuição deriva do recibo de pausa que corresponde exatamente à revisão corrente. Uma intervenção externa que incrementa a revisão rompe essa associação.

| Opção | Implantação e suporte | Risco, recorrência e saída |
| --- | --- | --- |
| Estado da página do CP1 | Sem custo adicional. Pouca manutenção. | Perde atribuições no reinício. Inadequado para disputar entre pessoas. Saída imediata. |
| Controle e recibo na mesma transação, adotado para o ensaio | Tabelas exclusivas do laboratório. Esforço de promoção desconhecido. Sem fornecedor ou cobrança nova. | Uma linha por chave e mais trabalho para o selo. Falha no banco bloqueia a ação. Conservar banco e recibos ao voltar à interface anterior. |
| Registro em outro serviço | Novo protocolo de coordenação, operação e recuperação. Tempo e preço desconhecidos. | Falha parcial entre dois sistemas. Saída exige conciliar ambos. Só reavaliar com requisitos de auditoria externa e domínio de falha independente. |

Assumir usa apply_operation e incrementa a revisão. Resolver encerra apenas o episódio conferido, atualiza a ficha associada, cancela saídas ainda não submetidas e conserva a pausa. Devolver exige confirmação e usa o corte de retomada existente. A fila técnica e as entregas em dúvida ou em curso impedem concluir e devolver. A [transação repetível](https://www.postgresql.org/docs/17/transaction-iso.html) e o escritor único do laboratório serializam revisão e recibo. A API confere a sessão após a espera pelo canal, compara empresa, operador, seleção, revisão, episódio, última mensagem e selo. Um POST de reconciliação sem recibo grava uma negativa definitiva para impedir que uma requisição atrasada seja aplicada. Reutilizar a mesma chave com outro conteúdo gera conflito. A chave permanece na sessão da aba, sem corpo de mensagem.

A sugestão de exemplo tem aprovação persistida somente ao semear o turno. Usa par fixo de verificação e texto, assunto permitido, perfil, operador, revisão, episódio e impressão do histórico daquele contato. Atividade em outro contato muda o selo global e obriga releitura para o comando, sem apagar a sugestão válida. Nenhum modelo novo. A seta só produz balão local identificado. Editar mantém vínculo até descarte ou envio simulado. O rascunho pessoal sobrevive a conflito e recarga da mesma sessão. Expiração encerra a tela e limpa rascunhos.

Prazo de revisão da engenharia antes de qualquer promoção. Dimensionar retenção e contenção, tratar colisões de rótulo e afastamento do responsável, e definir recuperação quando a aba se perde. Sem alteração do esquema operacional, testemunha, orçamento ou permissões. Em caso de falha interromper apenas o laboratório e preservar banco, recibos e arquivos de controle juntos, sem retroceder estado nem reenviar entregas. AUD-01 continua aberto. AR-02 preservado. [Resultados e limites](../evidence/ux31/CP3.md).
