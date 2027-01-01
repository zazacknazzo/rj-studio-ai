# 0069 · Retorno antes da primeira escrita

## Limite da decisão

Uma mudança de estrutura pode ter sido confirmada no controle e falhar em uma
empresa. Tentar o caminho inverso em cada banco exigiria preservar alterações
destrutivas e interpretar versões intermediárias. A primeira opção continua
sendo terminar a mesma atualização sob a [barreira original](0068-manutencao-da-plataforma.md).
Quando isso é inviável, permitir a substituição por uma instalação reconstruída
da captura final, **somente enquanto a origem segue congelada**.

O retorno é diferente da recuperação de desastre. Se o serviço voltou a
aceitar alterações, perdeu a barreira ou o servidor desapareceu, preservar as
provas e usar a [quarentena](0065-custodia-por-empresa.md). A cópia sozinha
não permite determinar todas as operações que foram confirmadas depois dela.

## Invariantes

- A versão de origem vincula a manutenção ao inventário, à edição de destino,
  à chave independente de decisão já fixada, ao repositório e ao instantâneo.
  O destino recusa cópia mais antiga, parcial ou de outro cofre.
- Restaurar em agrupamento vazio, com outros nomes e credenciais de banco.
  Exigir socket local, [escuta TCP desabilitada](https://www.postgresql.org/docs/17/runtime-config-connection.html)
  e perfis sem permissão de conexão. Apagar sessões, desafios e provas antigas
  de saúde. Conservar limites, histórico e compromissos. Impedir reaproveitar
  as conversas e a validação anterior para disparar respostas.
- A decisão independente identifica a revisão, o pedido e uma única
  instalação receptora. A impressão do destino inclui o identificador de
  [pg_control_system](https://www.postgresql.org/docs/17/functions-info.html),
  a identidade dos bancos, credenciais protegidas, estrutura, sequências e
  registros. A decisão vincula o relatório privado de conferência.
- A origem ainda congelada aceita a decisão em até dez minutos, grava uma
  baixa definitiva e só então permite retirar o recibo. Uma interrupção pode
  repetir a retirada do mesmo recibo. Outra decisão é recusada.
- No destino, conferir novamente autorização, recibo e impressão antes de
  [habilitar os perfis](https://www.postgresql.org/docs/17/sql-alterrole.html)
  em uma transação. Uma interrupção nessa fronteira conserva a barreira
  e permite completar a mesma operação. Abertura da Agenda e autorização de
  envio são decisões separadas.

## Custos e riscos

Manter a imagem anterior, a custódia, o volume de origem, a transferência
privada decifrada e o novo banco até concluir a conferência. Planejar espaço
para índices e tempo de leitura, restauração e inventário. Medir com o volume
da instalação antes de usar. A criação de um segundo ambiente ou leitura
externa pode ter custo e precisa de aprovação.

A exclusividade depende do servidor, da estação e do operador sob custódia.
Uma clonagem física integral pode reproduzir o identificador do agrupamento.
O mecanismo não protege contra cópias arbitrárias do disco completo, retirada
manual de marcas, acesso administrativo malicioso ou transporte inseguro.
Manter a origem fora de rede e desconectada dos provedores durante e depois
da substituição. Uma perda do receptor após a baixa exige recuperação de
desastre e reconciliação.

O [ensaio de retorno](../../checks/livia/restore_company_v7.py) usa bancos
descartáveis distintos e Restic local. O atributo de cofre externo é simulado
apenas naquele teste. A prova não certifica acesso a um cofre real.

## Conferir o receptor até a liberação

Testar os [privilégios efetivos](https://www.postgresql.org/docs/17/functions-info.html)
entre papéis e bancos e dentro dos esquemas de cada empresa. Conferir
permissões de tabela e de coluna, sequências e provas imutáveis. Usar a mesma
política de [privilégios](https://www.postgresql.org/docs/17/ddl-priv.html)
na criação e na revisão da base. Refazer as verificações na admissão, em sua
repetição e na autorização de abertura pelo socket local. A troca da última
marca é exclusiva e ainda sob a trava de manutenção. Se houver interrupção
antes disso, a marca de retorno pendente impede uso do serviço.

A verificação de manutenção inclui papéis de outras instalações no mesmo
agrupamento e rejeita inclusive permissões de tabela antes de habilitar a
conexão. Repetir a confirmação final do retorno só é permitido no receptor
offline, sem outra barreira, depois de conferir o mesmo recibo, privilégios
e conteúdo. Essa repetição não remove arquivos da manutenção seguinte.
Guardar a edição de origem porque a prova de retorno depende do seu esquema.
