# 0065 · Cópia por empresa e quarentena

## Escolha

A V7 conserva uma base por empresa e uma de controle. A restauração do piloto
conectado continua física, com os três bancos e o diário previstos em sua
operação. A recuperação da V7 também precisa separar uma única empresa sem
dar ao operador uma cópia dos registros de todas as demais.

| Abordagem | Benefício | Custo ou risco |
| --- | --- | --- |
| Cópia física de todo o cluster | Recuperação conjunta do PostgreSQL e de seu estado em disco | Para conferir uma empresa seria preciso abrir a cópia do cluster inteiro |
| Arquivo SQL executável por base | Ferramentas padronizadas de exportação | Reaplica definições, proprietários e comandos do arquivo importado |
| Cópia lógica dos dados em texto, com catálogo assinado | Importa linhas no esquema da revisão instalada e permite verificar cada tabela | Exige reconstrução de índices, espaço de estágio, tempo de ordenação, compatibilidade de esquema e reconciliação entre bancos |

Adotar a terceira abordagem na V7. O operador mantém a chave da instalação e
a senha do repositório em custódia independente. Perder qualquer uma pode
impedir a recuperação. As credenciais de banco, a chave da instalação e os
arquivos de configuração ficam fora do arquivo. A cópia contém dados privados,
vínculos, registros de sessão, recibos e credenciais de canal cifradas. Autorizar
o acesso como se fosse acesso a dados reais. Nenhum arquivo ou prova privada
pertence ao Git.

## Limites de consistência

Cada base é lida em uma transação de leitura repetível. A trava do provisionador
protege a lista de empresas durante a coleta. A operação permanece disponível.
Não existe um instante global comum a todas as bases. O manifesto registra
o início e o fim para que o operador possa delimitar o intervalo a conferir.
O envelhecimento começa no primeiro instante. Conferir na restauração as
reservas e mensagens posteriores, tentativas incertas, recusas de contato,
assinaturas, custos, contas e permissões junto às fontes independentes.
Para um corte programado, impedir novas escritas e reconciliar o intervalo
antes de escolher o banco oficial.

Os tipos, a versão do servidor, as extensões e o histórico de migrações
precisam coincidir. O texto usa UTF-8, hora UTC e formato ISO. A exportação
omite as colunas calculadas pelo PostgreSQL, como o vetor de busca. O destino
as recalcula. A carga em um banco novo usa o esquema da própria versão,
sem executar scripts da cópia. Somente nessa transação de restauração,
os gatilhos de aplicação ficam suspensos. O operador revalida chaves
estrangeiras, sequências, contagens e resumos de todas as tabelas antes de
retirar acessos e bloquear pendências. Ver [COPY no PostgreSQL 17](https://www.postgresql.org/docs/17/sql-copy.html)
e [isolamento das transações](https://www.postgresql.org/docs/17/sql-set-transaction.html).

## Critérios para aceitar a cópia

1. Usar Restic com repositório privado previamente criado e referências
   completas de 64 dígitos hexadecimais. A cópia local serve ao laboratório.
   Uma falha ou um arquivo ausente invalida o resultado. O tamanho lógico e
   a quantidade adicionada por captura não medem toda a conta do provedor.
2. Exigir o manifesto autenticado e a chave da instalação esperada. Na extração
   individual trazer o índice e a pasta escolhida. O índice contém identificadores
   opacos e resumos das outras bases. Na recuperação integral validar todas.
   Usar [restauração e filtros do Restic](https://restic.readthedocs.io/en/stable/050_restore.html).
3. Exigir destino novo, cluster vazio com acesso apenas por socket local e
   rede de saída bloqueada pelo ambiente. O programa recusa uma base ocupada,
   reserva o cluster inteiro até conferir o inventário final e emite papéis
   sem login e sem senha desde a criação. Registra os dois bloqueios em disco,
   invalida sessões, ensaios e aprovações e pausa os canais. A chave mestra
   só entra na memória do processo de recuperação. Manter as pastas de
   extração e quarentena fora do cofre. Nenhuma cópia concede permissão de
   envio ou migra tráfego.
4. O observador exige a cópia externa de até 15 minutos e, separadamente, um
   ensaio integral assinado da mesma custódia e esquema. Adotamos validade de
   sete dias para o ensaio e duração máxima de duas horas. Uma extração
   individual não atesta recuperação integral. Um ensaio local não atesta
   disponibilidade de armazenamento externo. O formato 2 inclui as migrações
   do núcleo e da plataforma e valida os gatilhos após importar. A prova
   assinada contém o tipo de custódia e um identificador derivado do local e
   da identidade interna do Restic. Trocar só o caminho, mesmo de uma cópia
   integral do repositório, exige novo ensaio. O painel usa as mesmas regras
   de saúde que os incidentes.
5. Manter a origem intocada. O procedimento de recuperação termina em
   quarentena. A retomada de tráfego exige decisão separada e conferência
   da autoridade com o titular. Uma reversão após novas escritas exige
   reconciliação antes da troca.

Monitorar a duração da captura e o consumo de armazenamento. Se a janela
entre coletas mais a demora da gravação for maior que a meta de perda,
reavaliar o intervalo ou adotar arquivamento contínuo de WAL com outra
estratégia de restauração. Não excluir versões automaticamente nesta etapa.

## Cobertura da empresa

Os dois comprovantes autenticados carregam um resumo por empresa do
inventário realmente copiado e restaurado. A presença e o início de ambas
as capturas precisam cobrir a empresa antes da ativação. Um cadastro
posterior exige nova cópia e novo ensaio para aquela empresa. A troca de
estrutura exige cobertura de todas. Ocultar os resumos e a autenticação no
painel. Os comprovantes de versões anteriores sem inventário perdem a
validade de operação. Para atualizá-los repetir a captura e a restauração.

## Recuperação em escala de laboratório

O [ensaio integral de cem empresas](../../checks/livia/scale_restore_v7.py)
usa PostgreSQL 17 apenas por socket, Restic local, Worker de teste e
transportes de modelo e de mensagem em memória. Cada empresa tem uma
reserva e uma pergunta com resposta e custo. Depois da captura, desligar o
banco de origem, preparar outro vazio, restaurar e reiniciar. Conferir os
101 bancos, titulares de banco sem login, mensagens de cada empresa, três
tentativas conciliadas por empresa e bloqueios de retomada. Só depois
reiniciar a origem e conferir nela o recibo do ensaio.

Em 01/01/2027, 8.535 linhas e 4.700.202 bytes de cópia lógica. Captura
em 13,598 s. Restauração em quarentena em 49,803 s. Do início da parada
da origem até o fim das verificações após reinício, 61,257 s. PostgreSQL
17.12 no Mac, pgvector 0.8.2 e Restic 0.20.0. A prova permanece classificada
como local e a saúde da recuperação como degradada. A medição não inclui
download de região externa, uma base histórica de produção, decisão de
retomada, reconciliação com provedores ou retorno de clientes ao serviço.
Não usar o tempo como garantia de recuperação para contrato.
