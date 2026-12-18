# ADR 0033 · um arquivo por empresa sintética

Aceita para #24. Um processo, três SQLite WAL com FULL, um executor por
empresa, o mesmo código de processamento. Identidades de canal fixas, arquivos
privados e locks separados. Nenhum caminho vem do navegador. O processo e o
usuário do Mac continuam sendo domínios de confiança comuns.

Em linhas compartilhadas seria preciso migrar chaves únicas de recibos,
consultas de contexto, joins de entrega, limpezas, leases e toda a autorização.
Uma omissão poderia misturar históricos, e a escrita SQLite seria comum.
Esquemas separados em PostgreSQL exigiriam operação de serviço, migrações
por esquema e controle de conexões e search_path. Arquivos separados preservam
o núcleo e o contrato histórico, simplificam restauração individual e admitem
IDs repetidos. Custos crescem com bancos, polling, threads, backups e migrações.
Não há transação global, isolamento de recursos do SO ou proteção de memória
contra código hostil no processo.

Reavaliar PostgreSQL quando houver múltiplos hosts/escritores, demanda de
recuperação pontual ou contenção medida. Comparar banco por empresa com tabelas
com tenant_id, FKs e unicidade compostas, políticas RLS obrigatórias e papel
sem bypass, escopo por transação e testes de reuso do pool. Ensaiar migração,
reconciliação de unknown, paridade e reversão antes de qualquer troca.
Nenhuma dessas alternativas garante frescor de backup restaurado em conjunto.
