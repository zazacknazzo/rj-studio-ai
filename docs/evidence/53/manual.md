# Entrada local da Agenda para a equipe

O [comando da aplicação](../../../src/rj_studio_ai/livia_pg/__main__.py) aceita `--team`. A instalação começa sem empresa, profissional, cliente ou visita de exemplo. A gerência e a recepção operam a mesma agenda. Não são necessárias chaves de IA, credenciais do WhatsApp, gateway, captura nem laboratório.

## Abrir em ambiente privado de homologação

Use uma cópia de trabalho própria, com as dependências de `requirements/pilot.txt`, o pacote instalado em modo editável e um PostgreSQL local de homologação com pgvector. O provisionamento lê a credencial do proprietário do cluster em `.local/pg-owner`, privada do usuário do processo, com permissão 0600. O processo cria credenciais próprias para o controle e para cada empresa. Use somente dados fictícios. O exemplo pressupõe um cluster de homologação já preparado em `127.0.0.1:55432` e a porta 4186 livre. Confira a porta do seu cluster antes de iniciar.

```sh
LIVIA_COMPOSE=0 LIVIA_PG_PORT=55432 .venv/bin/python -m rj_studio_ai.livia_pg --team
```

Abra [a Agenda local](http://127.0.0.1:4186/). Após cada início confira [o contexto](http://127.0.0.1:4186/api/context). O resultado deve informar `mode=team`, `team=true`, `capture=false`, `recovery=disabled` e `inbox=null`. O contexto identifica a entrada. As permissões são verificadas novamente pelo servidor em cada operação.

No primeiro acesso, use em privado a conta de administração inicial de `.local/team/admin.txt`. Mantenha a credencial em local seguro. Esta entrada não oferece recuperação administrativa. Cadastre a empresa e as contas individuais, indique uma operadora ativa como gerente e conceda a cada pessoa o acesso necessário. A conta de recepção inclui o cadastro de clientes. Para quem só consulta a própria coluna, conceda apenas a leitura correspondente.

O processo escuta somente em `127.0.0.1:4186`. O piloto mantém a porta 4185 e seus arquivos em `.local/pilot`. Mesmo com a variável do gateway herdada, `--team` não lê a configuração de canais. Pare com Ctrl+C. Para reabrir, use o mesmo comando, pasta privada e cluster. Cada reinício exige novo login.

## Atualizar e reverter

Pare o processo antes da atualização. Guarde juntos a revisão do código, as dependências, a pasta privada da equipe e cópias consistentes do controle e dos bancos de cada empresa. Preserve a credencial do cluster separadamente. Ensaie a atualização em cópia isolada e confira o contexto, as contas, os direitos, a agenda e os recibos. A [prova de restauração](acesso.md) descreve o ambiente testado.

Em caso de falha, pare a cópia atualizada e preserve os dados posteriores. Retome o conjunto compatível anterior em ambiente isolado. Havendo novas escritas, confira as diferenças antes de retomar a operação. Omitir `--team` inicia o piloto e não reverte a agenda. Não troque de modo renomeando pastas ou apontando código antigo para uma base atualizada.

## Evidência e limites

Na base `558bea76188b9822aa0b8cacaf4ad626f84423ee`, a entrada não aceitava a opção. Com a alteração, os dois casos de [test_agenda_entry53.py](../../../tests/test_agenda_entry53.py) passaram em 8,04 segundos. O teste substituiu a escuta de rede e o servidor por objetos locais, executou o comando e abriu a aplicação real com TestClient e PostgreSQL descartável. A instalação estava vazia, uma operadora criou uma visita e a mesma visita reapareceu após reinício e novo login. Foram conferidos o contexto dos dois inícios, a rejeição da origem do piloto, a ausência de geração e captura e o comportamento padrão sem a opção. A ajuda do módulo também foi executada.

```sh
LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia \
  .venv/bin/python -m pytest -ra -o addopts='' -q tests/test_agenda_entry53.py --tb=short
```

O teste exige um cluster descartável dedicado na porta indicada. Não houve serviço permanente, exposição externa ou alteração de instalações anteriores. Esta entrada não disponibiliza recuperação por e-mail, HTTPS para outros aparelhos, atendimento automático ou migração do Salon Soft. A agenda oficial segue no sistema anterior até a virada autorizada.
