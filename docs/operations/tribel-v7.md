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
