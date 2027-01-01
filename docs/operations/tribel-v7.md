# Operação da plataforma V7

A instalação conectada do piloto tem comandos e configuração próprios.
Este documento cobre apenas uma instalação V7 isolada. O procedimento não
autoriza contratação, uso de dados reais, ativação, publicação ou migração.

## Contrato dos serviços

A entrada é `python -m rj_studio_ai.tribel`. Consultar `--help` antes de cada
operação. A opção geral `--root` vem antes do comando. A pasta de estado
é absoluta e local. Usar diretórios privados 0700 e arquivos 0600 do
usuário do serviço, sem links, argumentos com segredos, credenciais no
Git ou senhas em variáveis do ambiente. Mensagens de falha informam o
nome da operação e a categoria do erro. Saída de arquivos privada exige
caminho novo e diretório existente do operador.

| Comando | Papel | Acesso adicional |
| --- | --- | --- |
| `schema` | Identifica a estrutura do pacote sem abrir estado | Nenhum |
| `init` | Cria a instalação em pasta vazia | Proprietário PostgreSQL e escrita local |
| `identity --out ARQUIVO` | Grava o identificador da instalação para configurar a autoridade | Controle |
| `prepare` | Atende novos cadastros verificados. `--once` processa no máximo um | Proprietário PostgreSQL e escrita local |
| `web` | Interface, login, cadastro, equipe e operação | `web.json` |
| `hooks` | Eventos assinados do WhatsApp | `hooks.json` |
| `probe web` ou `probe hooks` | Confirma acesso ao serviço e ao banco | Diretório do respectivo socket |
| `worker` | Um executor por instalação com oito posições por padrão | `authority.json` e arquivo `model` |
| `drain` | Fecha ativações e lê as baixas de canais | Escrita local |
| `freeze` | Barreira após a saída dos processos | Escrita local |
| `upgrade` | Atualização autorizada com todos os serviços fechados | Proprietário PostgreSQL e escrita local |
| `thaw` | Confere a edição antes de remover a barreira | Escrita local |

A tela e os webhooks usam sockets diferentes, em pastas privadas.
O proxy termina TLS e substitui `X-Tribel-Client` pelo IP real da conexão.
Não o aceite do cliente. As aplicações ignoram os cabeçalhos alternativos
de encaminhamento. O endereço visível é HTTPS, com Host preservado.
Não publicar o socket ou a rota interna de verificação. Não reutilizar
o mesmo endereço público para painel e webhooks.

- Em `web.json`, `origin` é a origem HTTPS da tela, `admin` é uma conta
  verificada e `admin_key` é um valor aleatório de 32 bytes em base64url sem
  preenchimento. Exigir Google em `google_client_id`, SMTP em `smtp` ou os
  dois. O SMTP contém `host`, `port`, `username`, `password` e `sender`.
  Começar com `registrations` e `verify_accounts` desligados. Abertura sob
  decisão própria. Revisar `mail_per_day` e `max_companies` conforme capacidade.
- O único campo de `hooks.json` é `hook_origin`. Configurar a mesma origem
  no campo opcional de `web.json` antes de permitir a verificação de números.
  A URL privada entregue à empresa para cadastrar no provedor é sensível.
- `authority.json` contém `endpoint` HTTPS terminado em `/v7`, `public` da
  autoridade, segredo de execução `runtime` e teto `global_microbrl`. O
  arquivo `model` contém a credencial do provedor. A chave privada de
  aprovação permanece fora do servidor. Ver [autoridade](../decisions/0061-autoridade-v7.md).
- Não iniciar o executor em uma instalação ativa para fazer uma sondagem.
  Uma nova partida revoga a concessão anterior. O comando de verificação de
  socket não executa o atendimento.

## Janela de manutenção

1. Avisar os responsáveis e definir o limite da janela e do retorno.
   Rodar `drain` mantendo o executor ativo. Repetir até zerar revogações,
   pendências financeiras e cadastros. Conciliar efeitos incertos com
   comprovantes externos. Interromper o recebimento por último. Conferir
   a política de novas tentativas do provedor antes da janela.
2. Parar entrada, executor, provisionador, observação e cópias. Obter
   `schema` de cada pacote separadamente e guardar a revisão do código.
3. Com o pacote de origem, usar `freeze` para a mesma estrutura. Para
   outra, usar `freeze --target IMPRESSAO` somente após autorizar a cópia
   externa final. É necessária recuperação completa recente. A barreira
   recusa sessões abertas ou operações sem conciliação.
4. Se mudou a estrutura, rodar `upgrade` pelo pacote de destino. Se
   interrompido, manter a barreira e repetir pelo mesmo pacote. Conferir
   a [decisão de retorno](../decisions/0068-manutencao-da-plataforma.md)
   antes de qualquer troca. Nunca apagar marcadores manualmente.
5. Usar `thaw` na revisão compatível, subir apenas os processos previstos
   e conferir as duas sondagens, painel, funções, cadastros e Agenda.
   Revalidar cópia e recuperação após alteração de esquema. Conciliar
   novas entradas, saldo, revogações, consentimentos e destinatários.
   Abertura de uma empresa requer seu pedido e uma decisão independente.

## Cópias e restauração separadas

Antes de cadastrar o primeiro cliente, criar repositório exclusivo e
transferir a chave da instalação e a senha do Restic para custódia
independente. Conferir a recuperação antes de depender dessa custódia.
A [decisão 0065](../decisions/0065-custodia-por-empresa.md) define o
alcance da extração, os limites e os dados sensíveis.

1. Configurar `vault.json` com `repository`, `password_file` absoluto e,
   para R2, `access` e `secret` exclusivos. O diretório `--spool` precisa
   estar fora da instalação e do repositório. O serviço não cria bucket,
   reinicializa cofre ou remove versões.
2. Executar `backup --out ESCOLHA` para uma captura com referência de
   recuperação. A escolha é privada e contém `installation`, o identificador
   completo `snapshot` e `tenant` nulo. Para extrair uma empresa, usar uma
   escolha privada separada contendo o identificador dessa empresa. A opção
   periódica `backup --interval 300` exige cofre externo e autorização de
   custo. Medir duração, espaço, operações do provedor e idade da última
   cópia concluída. Ajustar a frequência ao consumo real.
3. Em um ambiente de recuperação com Restic, sem banco nem aplicação,
   usar `fetch --choice ESCOLHA --escrow CHAVE --exchange SAIDA`.
   A saída nova é **privada e decifrada**. Usar armazenamento temporário
   protegido e cifrado. Se a operação falhar, descartar a área incompleta
   de acordo com o procedimento de custódia e usar outro destino. Apenas
   um índice conferido recebe a autorização de transferência.
4. Montar a saída para leitura no ambiente de recuperação sem rede e
   sem acesso ao cofre. Disponibilizar a escolha e a chave por custódia
   independente. Usar PostgreSQL 17 compatível, vazio, sem escuta TCP e
   com socket privado. Executar `restore --choice ESCOLHA --escrow CHAVE
   --exchange ENTRADA --socket DIRETORIO --target PASTA_NOVA`. Conferir
   que o resultado está em quarentena e que nenhum papel restaurado pode
   fazer login. A duração considera a retirada, a transferência e a carga.
5. Devolver apenas `proof.json` da restauração completa à instalação para
   `record-drill --proof ARQUIVO`. Verificar no painel a saúde e a idade
   das duas provas. A extração parcial não vale como teste de recuperação
   geral. Reconciliar as diferenças privadas e documentar a decisão de
   recuperação antes de permitir qualquer uso dos dados restaurados.
   Retirar os arquivos de trabalho com o procedimento de custódia autorizado.
