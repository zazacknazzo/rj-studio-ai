# Missão 1 · contrato local

[Ordem #26](https://github.com/zazacknazzo/rj-studio-ai/issues/26),
[migração #25](https://github.com/zazacknazzo/rj-studio-ai/issues/25),
[decisão](../decisions/0035-livia-pg.md). Linha S3 preservada.

1. Migrar bancos sintéticos com origem impedida de escrever, sem executor,
comparar todas as linhas e configuração. Ensaiar interrupção, reexecução,
dump e restauração em quarentena. Antes de novas escritas pode-se descartar
a cópia inativa. Depois, manter PostgreSQL congelado e reconciliar diferenças
antes de mudar de versão. Nunca reabrir emissor antigo ou repetir unknown.
2. Mapa da S3. sqlite.py e migrations usam PRAGMA, WAL, Alembic, tipos,
índices e triggers. persistence.py e operational_intelligence.py usam
placeholder ?, BEGIN IMMEDIATE, lastrowid, claims, leases e CAS. Manter
unicidades, ordem, controle por revisão, corte de retomada, lock por empresa
e testemunha de company_store.py. Separar credenciais de controle, banco e
canal. Medir os dez casos de livia-s3.md e 144 mensagens, falha e contenção.
3. Admin gerencia empresas, limites, módulos e vínculos sem histórico geral.
Leitor consulta, operador atua. Revalidar sessão depois de espera. Configuração
por revisão, rascunho, publicação e restauração independente, com fatos e
preferências efetivos. Cota local por tentativa, incluindo timeout.
4. Somente canal autenticado pode selecionar operação externa. Preservar
YCloudStore, witness, janela, consumo e transporte estritos dos ADRs 0026–0032.
Separar evidências reais de simulação. Offline primeiro. Homologação depende
de autorização consolidada. Sem cliente, deploy, merge, Acer, S2.5 ou #27.
5. Aceite com navegador desktop e móvel, falhas, áudio Linux, regressões,
revisões independentes, roteiro e evidências sintéticas. Publicar por etapa.
