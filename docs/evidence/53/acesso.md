# Agenda interna e acesso da equipe

## Fronteira de instalação

Em 038656e a montagem da mesa exigia a demonstração ou a descoberta de um canal externo. A instalação de equipe nasce em pasta própria com `create_app(root, team=True)`. O arquivo `team-v1` impede reabrir a pasta pelo simulador antigo ou pelo gateway. O caminho inverso recusa uma base de controle anterior. O operador de plataforma cadastra a empresa e contas individuais. A definição da gerência inicial exige conta ativa de operação daquela empresa. A gerência concede separadamente as colunas da agenda e a função de recepção. Cadastrar uma profissional no calendário não cria acesso.

Sem adaptador, não há processo de geração ou entrega, simulador, chave de provedor, chat de teste nem permissão de escrita da IA. A agenda, fichas, memórias e tarefas funcionam nessa montagem. O servidor lê mensagens já existentes para manter a fila. Somente a opção `capture=True` conecta o adaptador sintético. Na mesma pasta, a chave da empresa, o banco, a testemunha, a publicação, os identificadores e os recibos são os mesmos. O nome interno `simulation-<chave>` continua sendo o namespace de números fictícios da captura. Nenhum número real é usado. A desconexão ensaiada é feita por reinício, sem conversão do banco.

## Testes no Mac

Em cluster descartável PostgreSQL 17.12 com pgvector 0.8.2, credencial de proprietário em `.local/pg-owner` privada e utilitários 17 no PATH, use os comandos abaixo a partir da raiz do checkout.

```sh
.venv/bin/python -m pip install -r requirements/pilot.txt
LIVIA_PG_PORT=56653 LIVIA_PG_TEST=1 .venv/bin/python -m pytest -s tests/test_agenda_team53.py
LIVIA_PG_PORT=56653 LIVIA_PG_TEST=1 .venv/bin/python -m pytest tests/test_agenda_pg.py tests/test_pg_identity.py tests/test_agenda_assist.py
```

O conjunto da equipe cria e exclui apenas papéis e bancos aleatórios do próprio teste. Na CI da Agenda, `pg_dump` e `pg_restore` são executados dentro do contêiner descartável `agenda-ci` da mesma versão do servidor. O Compose contínuo anterior segue intacto e não garante pgvector. Não utilizá-lo como prova de restauração da V2.

| Prova | Observação |
| --- | --- |
| Entrada, saída e recuperação | Servidor Uvicorn em loopback com TLS real e certificado efêmero verificado pelo cliente. Origem, Host e protocolo divergentes bloqueados. A caixa SMTP de teste recebeu o código, acessível em outra origem HTTPS apenas com a senha individual da caixa. Outro perfil, código vencido ou substituído falharam. Duas trocas simultâneas com o mesmo código deram 200 e 400. A sessão anterior foi revogada. O logout invalidou a nova. |
| Agenda e função | Inicialização com criação de modelo e de worker configuradas para falhar caso fossem chamadas. Gerência inicial única. Recepção sem administração ou publicação. Profissional com uma só coluna, visita composta parcial, outra cliente invisível e sem acesso à fila, ficha ou pesquisa de memória. Remoção da concessão refletida na sessão em aberto. Desativação da conta invalidou a sessão. |
| Dia e concorrência | Repetir a requisição de uma visita composta produziu um único registro. A troca para a pausa falhou sem alterar o original. Duas sessões disputaram o mesmo horário. Na repetição com a operação da IA houve novamente um sucesso e um conflito. A IA respeitou o bloqueio da equipe. A visita criada pela operação apareceu na grade, foi remarcada pela recepção e permaneceu na versão 2 após o reinício sem captura. A prova invoca a ferramenta da IA diretamente e não avalia linguagem ou intenção. Uma primeira montagem do teste tentou reservar para um contato sem vínculo, recebeu 403 e passou a estabelecer o vínculo antes da disputa. |
| Cópia fria e recuperação | Com todas as aplicações da prova paradas, dois dumps em memória, controle e empresa. Restauração transacional em dois novos bancos com outros papéis. Cópia do marcador e da testemunha em pasta separada. Reaplicação das permissões pelo provisionamento, sem reutilizar o proprietário na aplicação. Sessão antiga recusada, novas entradas com restrições preservadas. Fila, histórico, visita futura e recibos idênticos. Repetir o comando de reserva não duplicou a visita. A busca pelo texto recuperou a preferência da cliente. O operador vetorial real recuperou o mesmo registro com um vetor de controle de 384 dimensões. |

Na primeira medição, os dois dumps levaram 0,342 s e a restauração até a última verificação 6,302 s. Na repetição conjunta foram 0,413 s e 6,237 s. Amostra sintética mínima, duas execuções, sem inferência paga. A prova vetorial controlada verifica armazenamento, extensão e consulta, sem medir a qualidade dos embeddings. As três provas novas e as 13 anteriores de agenda, identidade e assistência passaram localmente sem exclusões nas respectivas seleções.

## Limites e saída

A caixa em `checks/livia/mailbox53.py` é um sumidouro SMTP em loopback. Só recebe para perfis fictícios configurados, não encaminha mensagens e não salva códigos em arquivo. Sua senha é independente da senha da agenda. Preserve as senhas de caixa separadas por perfil. Sem SMTP, a recuperação da equipe fica indisponível. O acesso HTTP de desenvolvimento fica limitado a 127.0.0.1. Em HTTPS, manter TLS direto, URL canônica configurada e `proxy_headers=False`. Nenhum certificado foi instalado no sistema.

As provas não demonstram entrega de e-mail externo, acesso por aparelho físico, serviço remoto ou disponibilidade contínua. A operação futura ainda requer infraestrutura, caixa de correio individual verificada, processo seguro para troca de gerência e recuperação administrativa, monitoramento, cópia cifrada incluídos segredos e testemunhas, e recuperação em escala com reconciliação. Para recuar no ensaio, parar a aplicação nova, preservar o conjunto da instalação e reabrir somente a montagem de equipe compatível. Nunca apontar a revisão anterior para os dados do ensaio.
