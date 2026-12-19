# Memória de relacionamento no laboratório da Lívia · #30 CP4

## Instalação e escopo

Usar um banco PostgreSQL sintético dedicado por empresa. No callback do proprietário
passado a `provision_db`, executar `migrate(db)` e `install_memory(db)` de
`rj_studio_ai.livia_pg.memory`, na mesma transação e antes de conceder DML.
A extensão é opcional. Recusa banco ocupado ou com `livia_channel`.
Não alterar a revisão comum, o banco do canal ou a testemunha da 2A. O selo da 2A
cobre DDL e dados. Um ensaio nessa composição exigiria migração própria,
reconciliação e auditoria prévias.

O `PgStore` identifica a instalação no boot. Com o perfil comercial nativo
habilitado e recuperação de tópicos ativa, a memória efetiva entra no pedido
OpenAI como mensagem de usuário, após o ponto de cache. É dado não confiável.
Fica fora do catálogo, dos cálculos, das ações e das autorizações. A seleção limita
os dados a 640 bytes UTF-8, descontados do orçamento de histórico. Se não couberem
após a mensagem atual e os fatos principais, a geração segue sem o resumo.

## Evidências e validade

No banco da empresa, `conversation_id` identifica um único par provedor e contato.
A origem é a entrada canônica, inclusive os membros de um agrupamento em ordem.
O cursor serializa revisões. Uma substituição aponta para a nova origem.
Cada campo tem uma evidência ativa e o resumo datado é calculado na leitura.

- Preferências declaradas de dia, período ou estilo, inclusive restrições, valem
  até 90 dias. Uma correção pontual como «sexta*» vale sete dias. Datas precisam
  de confirmação. Uma alternativa ambígua marca conflito para esclarecimento.
- Uma menção a serviço se refere ao ID do tópico publicado por até 60 dias.
  A remoção do item impede sua recuperação. O registro de interesse ou consulta
  não prova compra. A etapa comercial inferida e a pendência de envio declarada
  duram até 14 dias. Dizer que enviou uma foto não prova recebimento ou análise.
- A extração local cobre um vocabulário limitado. Desconsidera outras preferências,
  mídia e dados pessoais livres. Não armazena rascunho, saída do modelo ou
  transcrição nesta projeção. Não há treinamento ou alteração de conhecimento por
  feedback. Propostas editoriais humanas continuam pelo rascunho e publicação
  versionada existentes.
- `commercial_metrics(inbound)` lê apenas comprovantes liquidados e não estornados
  da mesma conversa nos últimos 365 dias. O papel DML não pode gravá-los. O
  proprietário do banco representa a fronteira de importação confiável **somente
  em testes**. Não há integração financeira. Sem comprovantes retorna `None`.
  Com um único comprovante não há intervalo médio. A contagem e a média em
  centavos não são enviadas à IA.

## Esquecimento e reversão

Com a empresa e a conversa pausadas, sem processamento em curso e após verificar empresa,
contato e origem, o operador técnico chama
`store.relationship_memory.forget(inbound_message_id)` no laboratório. A operação
remove todas as projeções daquele contato e grava um limite para impedir que o
histórico anterior, balões aceitos, intake ou métricas antigos reapareçam nas
novas gerações. Recusa envios em trânsito. A pausa cancela as saídas ainda sem submissão. Mantém o arquivo operacional,
recibos e auditoria. O vencimento remove evidências da projeção na próxima
consulta do contato. A janela do histórico bruto é independente. O descarte
físico de auditoria e backups exige uma política separada.

Para reverter, pausar o executor e desativar o perfil comercial. Conservar o
esquema, os cursores e o filtro de histórico. Não restaurar uma versão anterior
sem reaplicar os limites de esquecimento e reconciliar tentativas. Para testar,
usar a configuração PostgreSQL descartável do laboratório e executar
`LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_relationship_memory.py` somente
após verificar que `cluster.LOCAL` aponta para esse laboratório.
