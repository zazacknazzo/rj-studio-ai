# 0068 · Atualização com o atendimento em pausa

## Decisão

Uma revisão de dados pode afetar o banco central e todos os bancos das
empresas. Um comando aberto em cada inicialização permitiria que duas
imagens discordassem sobre a estrutura em uso. Uma segunda instalação
sempre ativa exigiria sincronização contínua, espaço e uma operação de
troca do escritor da Agenda. Adotar uma janela de manutenção com uma
barreira local, conferência de todas as bases e progresso por transação.

- Os processos usam o mesmo volume local em um servidor Linux. Cada
  serviço mantém a trava compartilhada até a última resposta. A troca
  de revisão exige trava exclusiva. As travas de execução e de efeito
  são independentes e funcionam com os arquivos montados para leitura.
  É um protocolo cooperativo. Não cobre NFS, cópias do volume, programas
  que ignoram a trava ou outro servidor. Ver [flock](https://man7.org/linux/man-pages/man2/flock.2.html).
- A operação de pausa impede novos cadastros e pedidos de ativação. O
  executor permanece disponível para recolher concessões. O recebimento
  autenticado continua sem gerar resposta. Uma chamada já iniciada precisa
  de comprovante. Conferir antes de parar serviços. A barreira recusa canais
  ativos, revogações pendentes, trabalho incompleto, resultados financeiros
  em aberto, instalações parciais, conexões extras ou versões divergentes.
- Para trocar o esquema, congelar pela versão de origem. A nova imagem
  informa a impressão do esquema. Obter uma cópia externa durante a
  exclusividade. Exigir recuperação completa recente no mesmo repositório,
  inventário e assinatura. A autorização vincula a instalação, a barreira,
  os bancos e a revisão de destino. Só iniciar na validade das duas provas.
- Validar a sequência completa de revisões das bases antes de mudar a
  primeira. Admitir apenas a edição original ou a edição de destino em
  cada base. Repetir a mesma atualização em caso de interrupção, mantendo
  a barreira. Conferir identidade, proprietário operacional, vínculos,
  privilégios, gatilhos e trabalhos outra vez antes de abrir o acesso.
  [Transações do PostgreSQL](https://www.postgresql.org/docs/17/tutorial-transactions.html)
  delimitam a unidade de confirmação em cada banco.

## Custo e retorno

A duração inclui inventário, cópia, atualizações e reconciliação. Medir no
ensaio antes de agendar a janela. Para uma troca sem mudança de esquema, a
imagem anterior pode retornar com a mesma barreira e verificação. Se nenhuma
mudança foi confirmada, a edição inicial ainda pode reabrir. Depois do primeiro
banco alterado, terminar a atualização ou reconstruir a revisão anterior em
destino novo com a [cópia verificada](0065-custodia-por-empresa.md).
Não executar SQL inverso nem descartar novas escritas. A retomada da
aplicação mantém canais pausados. O pedido e a concessão são novos.

Os testes em [manutenção](../../tests/test_tribel_maintenance.py) usam
comprovantes de armazenamento fictícios e bancos descartáveis. A
[conferência da migração](../../checks/livia/migration_v7.py) exercita a
mesma barreira entre a prévia e a decisão final. Testar também o ambiente
Linux e a custódia real antes de qualquer uso comercial.

## Provas adicionais de exclusão

O acesso normal a cada transação, a um executor ou a um efeito também
adquire a trava. Uma instância criada fora do comando de serviço não pode
gravar durante a cópia final. Somente a instância e a linha de execução que
detêm a exclusividade podem emprestá-la à captura. O caminho comum de
inicialização recusa mudança de versão em bases existentes.

Preparar os marcadores em arquivo exclusivo no mesmo diretório, sincronizar
e publicar o arquivo completo sem substituir o anterior. Usar
[renameat2 com RENAME_NOREPLACE no Linux](https://man7.org/linux/man-pages/man2/rename.2.html)
e a operação exclusiva correspondente no laboratório macOS. Interromper
em sistema de arquivos incompatível. Temporários abandonados não valem
como permissão. A validade da prova considera o
[relógio corrente do PostgreSQL](https://www.postgresql.org/docs/17/functions-datetime.html)
até a decisão final, inclusive em transação longa.

## Sessão de cliente e manutenção interna

A verificação com o papel comum pode encontrar o [tipo da sessão oculto](https://www.postgresql.org/docs/17/monitoring-stats.html).
No laboratório, tanto uma conexão administrativa em outro papel quanto a
manutenção automática apareceram com tipo nulo. A transferência a frio
consulta o tipo do processo pelo banco administrativo, com leitura apenas,
sem abrir as bases de origem como proprietário. Uma sessão de cliente mantém
a operação bloqueada, inclusive se aparecer depois da leitura inicial.

Em operações sem a credencial administrativa, isentar somente o trabalhador
automático identificado ou um processo sem usuário com evidência de
[progresso de VACUUM ou ANALYZE](https://www.postgresql.org/docs/17/progress-reporting.html)
na mesma base e no mesmo identificador de processo. Recusar o caso
desconhecido. Nunca desconectar sessões alheias para avançar.

## Parada durante revogação

Na perda da resposta do último pedido de pausa, a concessão pode já ter sido
retirada na autoridade. Manter o pedido durável no diretório. Permitir ao
controle terminar as revogações somente com marca de drenagem, sem executor,
sem canal ativo ou solicitado e antes da barreira de manutenção. A operação
`retire-drain` usa a mesma trava do executor, invalida o sinal de vida
anterior e retém as filas. Opera em lotes de até 100 pedidos de baixa.
Ausência de confirmação ou de acesso ao banco mantém o erro. Não inicia
atendimento, não usa chave de IA e não dá baixa em consumo ou entrega
incertos. O congelamento ainda verifica todos esses estados.

A parada de emergência repete até duas vezes a consulta de contêineres se
um identificador sumir entre a listagem e a inspeção. Uma falha persistente
ou sem alteração no conjunto não dá permissão para ignorar um processo.

## Prova entre edições publicadas na branch

O [ensaio de atualização](../../checks/livia/upgrade_v7.py) prepara
dois negócios primeiro na edição 9c5724c (controle 011, empresa 015)
e depois numa instalação independente em 457d03e (controle 012, empresa
019). A candidata lê cada instalação com controle 012 e empresa 020. As
transições são verdadeiras, sem injetar SQL de exemplo nas migrações.

A edição anterior sai de um commit local fixo para uma pasta temporária,
sem troca de branch nem acesso ao GitHub. O teste usa um PostgreSQL 17
novo em socket privado e um cofre Restic local. Só o atributo externo da
custódia é simulado. Faz uma cópia com restauração em outro agrupamento
isolado, confere o recibo e registra um contato depois dela. Exige uma
nova captura durante a manutenção. Na edição seguinte tenta abrir cedo
demais, interrompe o comando depois da atualização de controle, desliga
o banco, reinicia e termina a operação duas vezes sob a mesma barreira.

O ensaio compara os resumos das tabelas e sequências dos dois negócios.
Confere separadamente as mudanças previstas no registro de versões, a
coluna nova das mensagens, o bloqueio do contato, a revisão encerrada e
a projeção da conversa. Cada linha antiga de mensagem precisa preservar
o conteúdo original e ganhar exatamente um valor nulo ao final. Uma
segunda interrupção ocorre entre os dois bancos de empresa. Conferir que
os horários da correção e os registros já gravados não mudam ao retomar.

As provas antigas de custódia precisam ficar desatualizadas, cada gerência
deve encontrar somente o próprio histórico, a visita deve continuar na
grade e deve ser possível criar uma terceira empresa vazia. Ver também a
prova de falha e retomada em
[test_tribel_maintenance](../../tests/test_tribel_maintenance.py).

Reproduzir a partir de uma cópia local confiável com histórico completo,
as dependências de teste, PostgreSQL 17 com pgvector, Restic e Git local.
O teste se recusa a extrair uma árvore sem o identificador esperado.
Não baixar a edição como parte do teste. Executar em diretório descartável.

```sh
PYTHONPATH=src:tests:checks/livia LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 \
  LIVIA_RESTORE_TEST=1 TRIBEL_LAB_UPGRADE=1 \
  python -m pytest -o addopts='' -q -s checks/livia/upgrade_v7.py
```

O exercício cobre o caminho entre versões da V7, separado da transferência
do piloto V2 e da aprovação de uma migração em campo.

Na passagem de 011 a 012, o ensaio semeia também um histórico fictício na
estrutura antiga de controle. A assinatura do plano, as equipes e o pedido
de interrupção passam pela aplicação antiga. A preparação do registro
histórico de migração e da revogação já processada usa o proprietário do
PostgreSQL efêmero, em socket local. O papel que atende requisições não
pode inserir o registro de origem antes nem depois da atualização.

Comparar o conteúdo ordenado de nove tabelas de controle, incluindo
vínculos, canais, mensalidade, recibos, valor usado e estimado da origem,
revogação e dois eventos da transferência. Verificar a sequência desses
eventos. Na edição nova exigir que as duas linhas preservadas continuem
sem atestado da origem desligada. A atualização não pode criar uma prova
retroativa. A interrupção do contato precisa continuar visível para a
gerência da segunda empresa após o primeiro login.

### Edição de empresa 020

A troca de código sem mudar a identificação do esquema não abre uma
transição a frio. A edição 020 inclui a conferência dos pedidos de
interrupção divididos entre envios. Na prova a partir da 019, o cadastro
antigo não tem a recusa. A atualização registra uma só, fecha a revisão,
invalida a intenção pendente, preserva as entradas e mantém a recusa
pendente de sincronização externa. Um recibo prévio não deve sumir.
O próprio contato continua bloqueado mesmo após a sincronização.

Para não juntar mensagens separadas por uma devolução da equipe, cada
nova entrada carrega o marcador de contexto da conversa naquele momento.
O custo é uma coluna inteira por entrada nova. Guardar apenas o último
marcador na conversa perde as transições anteriores. Inferir cortes
retroativos a partir de horários de revisão seria impreciso, inclusive
durante recuperações. A coluna nula distingue os eventos antigos. Para
eles combinar apenas o trecho após o último marcador confiável ou a
transcrição original importada em canal de arquivo, respeitando os autores
e os tempos. Examinar ordens inteiras mesmo sem prova de continuidade.
Como a versão antiga não conhece a nova coluna, usar a cópia conferida
sob a barreira e o procedimento de retorno, sem abrir o banco atualizado
com uma edição anterior.
