# Uma base de código, operações independentes

[Voltar ao guia](README.md)

## Onde colocar cada mudança

| Pergunta | Destino | Exemplo |
| --- | --- | --- |
| Muda só conteúdo, linguagem ou políticas de uma empresa? | Configuração versionada por empresa | Tom, horários, perguntas de qualificação, limites de atendimento |
| É uma capacidade opcional com comportamento próprio? | Módulo ativado explicitamente | Briefing de evento, triagem, checklist de documentos |
| Depende de um serviço externo? | Adaptador com credenciais isoladas | WhatsApp, agenda ou sistema de gestão |
| É uma regra comum a todas as operações? | Núcleo compartilhado com regressões | Memória, agrupamento, deduplicação, pausa e retomada |

Começar pela configuração mais simples que resolva a necessidade. Criar uma interface de extensão quando houver variação real. Evitar cópias do produto, branches permanentes por cliente, condições por nome de empresa no núcleo e um sistema genérico de plugins sem caso concreto.

O núcleo coordena a conversa, o contexto e as políticas de segurança. O provedor traduz eventos e executa operações do canal. Trocar o WhatsApp Provider deve preservar o comportamento da inteligência, respeitando as capacidades verificadas do canal.

## Exemplos para descoberta, sujeitos à validação das empresas

| Empresa | Perguntas iniciais possíveis | Próximo passo e limite |
| --- | --- | --- |
| Advocacia | Área da demanda e urgência | Encaminhar para consulta, sem emitir parecer ou prometer resultado |
| Eventos | Data, local, público e orçamento | Montar briefing, sem confirmar disponibilidade ou preço sem evidência |
| Contabilidade | Tipo de serviço e perfil da empresa | Organizar solicitação, encaminhar interpretação fiscal a profissional responsável |

Se a agência precisar perguntar o número de convidados, alterar apenas seu formulário de qualificação. Se precisar gerar propostas com aprovação humana, avaliar um módulo de propostas. Ativá-lo primeiro para a agência, sem mudar a experiência das outras empresas. Nenhuma integração setorial está prometida por este documento.

## Contrato mínimo de isolamento

- Um **Tenant** é a empresa atendida. Um **Customer** é o cliente final daquela empresa. O mesmo telefone pode conversar com duas empresas sem compartilhar histórico.
- Resolver o Tenant por identidade autenticada e vínculo autorizado com a empresa ou por canal verificado no ingresso. Recusar escopo ausente, ambíguo ou incompatível. Não aceitar o identificador enviado pela interface como prova de acesso.
- Aplicar o escopo em consultas, mensagens, memória, busca de conhecimento, anexos, filas, deduplicação, chaves de cache, ferramentas, credenciais, auditoria, orçamento e envios. Conferir o destino antes de efeitos externos.
- Módulos opcionais começam desabilitados. Validar permissão e ativação no servidor, inclusive em tarefas pendentes. Ocultar a tela é apenas uma decisão de interface.
- Versionar configuração, validar em prévia, publicar por empresa e permitir reversão independente. A reversão não deve repetir mensagens nem apagar evidências de envio.
- Preservar regras globais de segurança, pausa humana e proteção de dados. Configurações de cliente não podem relaxá-las. Não armazenar dados reais ou segredos no Git.

## Prova mínima de uma personalização

Usar empresas sintéticas A, B e C e o mesmo contato nas três. Ativar um módulo apenas em A. Demonstrar que B e C mantêm a experiência anterior e que a chamada direta à função é recusada. Testar consulta cruzada por ID, busca de conhecimento, trabalho em fila, consumo e destino de envio simulado. Reverter A e repetir os testes. Incluir regressão do fluxo original do salão com dados fictícios.

A escolha entre bancos separados, esquemas ou tabelas compartilhadas exige evidência técnica e decisão registrada. O requisito é isolamento demonstrável.
