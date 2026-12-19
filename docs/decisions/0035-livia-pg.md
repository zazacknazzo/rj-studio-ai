# 0035 · Persistência e acesso da Lívia local

Decisão reversível para #25 e #26. PostgreSQL escolhido pelo proprietário.
Comparação antes do corte, para três empresas e um operador local de infraestrutura.
Implantação e manutenção relativas. Horas e custo de suporte ainda desconhecidos.
Sem licença adicional, SaaS ou fornecedor contratado nas quatro alternativas.

| Alternativa | Implantação e risco | Operação recorrente e saída |
| --- | --- | --- |
| SQLite S3 | Nula, arquivo e lock por empresa, contenda de escrita e cópia obsoleta | Pouco suporte local, difícil distribuir, manter para referência |
| PostgreSQL compartilhado com RLS | Alta, mudar todas as chaves, FKs e joins, uma política ausente ou papel com bypass pode vazar dados | Um ciclo de migração e pool, backups por empresa exigem extração testada, verificar escopo por transação |
| Esquema por empresa | Média, cuidado com search_path, DDL e privilégios | Migrações por esquema, restauração seletiva exige resolver dependências |
| Banco e login por empresa | Média, preserva IDs e relações, exige provisionamento confiável | Dump individual simples, mais conexões e migrações, sem join do plano de controle com conversas |

Adotar a última opção. Manter provisionamento privilegiado separado das consultas
e workers DML. O processo local, disco, memória, CPU, superusuário e cluster são
domínios comuns. Queda do cluster afeta todos. Rever com pressão de conexões
ou custo de atualização por empresa. Para consolidar, exportar com chave de
empresa, comparar registros e testar RLS antes de retirar logins dedicados.
Não há prova de frescor após restauração conjunta, conforme ADR 0034.

Identidade local com Argon2id, sessão opaca revogável por aba e caixa privada
no Mac. Custo de memória por verificação, risco de XSS e acesso ao usuário do
Mac. Provedor de identidade e e-mail gerenciado reduziria manutenção e permitiria
MFA remoto, com integração, privacidade, dependência e preço desconhecidos.
Revisar antes de rede externa, migrar vínculos com novo login e revogar sessões.
Reusar adaptadores e limites do núcleo evita nova dependência e duplicação
de decisões. Custo de manter o dialeto SQL e testes de contrato a cada mudança.

Referências de estudo
[esquemas](https://www.postgresql.org/docs/17/ddl-schemas.html),
[RLS](https://www.postgresql.org/docs/17/ddl-rowsecurity.html),
[backup](https://www.postgresql.org/docs/17/backup-dump.html),
[Argon2](https://doc.libsodium.org/password_hashing/default_phf).
