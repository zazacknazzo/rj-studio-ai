# PostgreSQL · laboratório da Missão 1

No Mac com Docker Desktop ativo e venv S3, em clone novo e sem serviço na
55432. Se necessário, aponte DOCKER_HOST ao socket local do Docker Desktop.
Nunca jogue fora o volume ou regenere a senha de uma instalação existente.

    umask 077
    mkdir -p .local
    test -e .local/pg-owner || openssl rand -hex 32 > .local/pg-owner
    docker-compose -f compose.pilot.yaml up -d --wait
    .venv/bin/pip install -r requirements/pilot.txt
    LIVIA_PG_TEST=1 .venv/bin/pytest -s tests/test_pg_store.py tests/test_pg_cutover.py
    .venv/bin/python scripts/livia_pg_load.py

O provisionador usa a credencial privada de migração. Papéis de aplicação
sem DDL, posse ou acesso cruzado. Nunca conectar com privilégio de migração
em uma requisição de conversa. Dialeto SQL restrito às consultas do núcleo
testadas. Preservar revisão e digest, acrescentar migrações em vez de editar.
Cargas criam bancos descartáveis e usam 4184 livre. Evitar acúmulo em disco.

## Corte sem ativação

Usar apenas a origem sintética S3 desligada. Preservar banco, WAL, testemunha
e configuração originais. Usar --settings para a configuração exata se
diferente do exemplo S3. Por padrão só valida origens, sem escrita no destino.

    .venv/bin/python -m rj_studio_ai.livia_pg.cutover .local/s3 .local/archive
    .venv/bin/python -m rj_studio_ai.livia_pg.cutover .local/s3 .local/archive --apply

O lease exclui a aplicação S3. BEGIN IMMEDIATE em A/B/C até o fim.
Uma transação por empresa com constraints verificadas e reposição dos
efeitos históricos sem executar novamente os gatilhos de inserção.
Verificação de colunas, contagens e valores de cada linha, inclusive nonce.
Se houver interrupção, repetir com a mesma origem congelada. Divergência
bloqueia substituição. Os arquivos db-* são privados. A cópia não recebe
testemunha nem vínculo operacional. Não copiar uma testemunha para ativá-la.

## Restauração e reversão

Ensaio executável em tests/test_pg_cutover.py. Parar gravadores, guardar
pg_dump -Fc --no-acl da base com acesso exclusivo do operador. Restaurar com
pg_restore --exit-on-error --single-transaction em banco vazio e isolado.
Verificar digest contra o corte, tentativas, pausas, unknown, novas escritas e
revisão antes de considerar reversão. Se não há novas escritas, abandonar
o candidato sem ativar a cópia antiga. Depois de novas escritas a reversão
automática é recusada. Preservar origem e destino em quarentena, tirar dump
novo e reconciliar deltas manualmente antes de mudar a aplicação. Não há
exportador inverso. Nunca repetir efeitos ambíguos. Recuperação comercial
e validação de frescor continuam pendentes, AUD-01 aberto e AR-02 restrito.

Último ensaio sintético em A com uma entrega unknown, B e C aceitas, C
pausada. Interrupção em B, duas execuções completas, dump 0,444 s, banco
limpo restaurado e verificado em 0,537 s. Nenhuma linha perdida no corte
congelado. Após incremento de uso, reversão bloqueada e uso preservado.
Sem WAL externo a perda potencial vai até o último backup consistente.
O tempo medido exclui decisão, reconciliação, reativação e dados em escala.

## Paridade offline

Doze testes PG de contratos S3 incluindo falhas, IDs repetidos, 13 contatos,
88 gatilhos, rollback e isolamento. Teste de importação separado.
[Carga](../evidence/livia-m1/pg-144.json) contra [referência](livia-s3.md).
144 aceites, sem duplicação observada ou erro HTTP. 25,996 s contra 26,55 s,
5,54 contra 5,42/s. p95 de POST 217 contra 119 ms e captura 6,48 contra
5,46 s. Processo 109,61 MiB RSS e 23,38% de um núcleo, ante 111,36 e
105,68% na S3. Contêiner PostgreSQL incluindo cache 379,48 MiB e 57,67%
de um núcleo, zero espera de lock nas 59 amostras. Cargas concorrentes
diferentes, amostragem não exclui contenção breve. Não extrapolar.
