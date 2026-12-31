# Acesso à Agenda da equipe

Aplicável à versão com [Google ou código](../decisions/0058-acesso-online.md).
Confira a revisão instalada antes de orientar a equipe. O aceite em dispositivos
reais e a entrega pelo provedor são provas separadas dos ensaios locais.
O Salon Soft continua oficial até a virada conferida.

## Guia curto para a equipe

1. Confira o endereço da Agenda com a administração. Use **Continuar com Google**
   com o Gmail cadastrado. Se tiver dois perfis, escolha Agenda ou Administração.
   Para entrar por e-mail, digite o endereço cadastrado completo, inclusive o
   trecho com + quando houver, e escolha **Receber código**.
2. Digite os oito números do último e-mail e escolha **Entrar**. Se já recebeu
   um convite, abra o link ou escolha **Já tenho um código**. O código vale
   por 15 minutos e uma entrada. Após cinco erros, reinício do serviço ou
   alteração da conta, solicite outro. O envio depende da conta ativa e da
   cota disponível. Confira o spam e fale com a administração se não chegar.
   Nunca compartilhe códigos. A Agenda online não pede senha nem chave pessoal.
3. A tela informa quando o primeiro acesso foi concluído. Se ainda faltarem permissões, avise a administração. A gerência define quem consulta cada coluna, altera horários, bloqueia a agenda ou faz encaixes. **Recepção** dá acesso às fichas de clientes de toda a empresa. Uma profissional que precisa só da própria agenda deve receber a coluna correspondente, sem recepção.
4. Em **Minha conta**, confira sua função e a empresa. Use **Sair da conta** ao encerrar o turno. O acesso expira em oito horas ou antes, se houver reinício, alteração da conta ou suspensão. Uma sessão revogada perde acesso na próxima requisição. Uma tela sem conexão pode continuar mostrando a última visualização. Mantenha o dispositivo protegido.
5. Se perder a conexão depois de salvar, confira o horário e a ficha antes de criar outra visita. Se a confirmação estiver pendente, avise a recepção e registre a solicitação no controle de contingência. Não confirme uma vaga incerta.

**Perda de acesso ou suspeita de invasão.** Peça a suspensão imediata por
outro canal conhecido. Proteja o e-mail com verificação em duas etapas no
provedor. Quem controla a caixa pode entrar na Agenda.

## Administração e continuidade

A conta de administração é individual e distinta da gerência. Sua caixa deve ser confirmada em privado e protegida com segundo fator antes de liberar o serviço. Na instalação limpa, a administração inicia o primeiro acesso solicitando o próprio código. A instalação não envia convites ao iniciar, não gera senha compartilhável e não permite cadastro público.

- **Convidar pessoa** cria a conta após conferência do e-mail. Comece pela leitura. Se a pessoa for assumir a gerência ou operar reservas, escolha **Operação**. O servidor recusa senhas definidas pela administração. Se o envio falhar, a conta pode já existir. Atualize a lista, confira o endereço e o serviço de correio e oriente a pessoa a pedir um novo código.
- **Definir como gerente da agenda** aparece para uma operadora ativa depois do primeiro acesso. Verifique a identidade pessoalmente. Para trocar de gerente, suspenda a conta anterior e confira a substituta. Selecione **Substituir gerência suspensa** e confirme os dois nomes. A mesma transação registra a troca e o histórico. A conta anterior permanece suspensa. Confira concessões antigas antes de qualquer reativação.
- **Editar** e desmarcar **Permitir acesso à conta** encerra as sessões da pessoa. Confirme o efeito com a lista atualizada e em uma aba aberta. Em caso de desligamento, retire as permissões e trate pendências da pessoa. Não reutilize o endereço de outra pessoa.
- Uma conta ativa pode entrar antes do convite. Mantenha inativa até autorizar o acesso.
- **Perda de controle da caixa.** Suspenda o usuário e confirme o titular por
  canal independente. Para a administração, interrompa o acesso externo e
  confira com o proprietário e o suplente. Recupere a caixa e revogue sessões
  no provedor. A operação offline `manage recover-factor` reinicia o serviço,
  invalida códigos e sessões e limpa os fatores antigos da conta indicada.
  Preserva a situação da conta e o vínculo Google. Uma conta ativa ainda pode
  entrar novamente. A troca da caixa administrativa exige um plano separado.

## Configuração privada e vigência

Use [o pacote da Agenda](../../infra/agenda/) com a entrada [online](../../src/rj_studio_ai/livia_pg/online.py). O arquivo JSON apontado por `LIVIA_ONLINE_CONFIG` deve pertencer ao usuário do serviço, com modo 0600, sem link simbólico. Guarde-o apenas no destino protegido e na cópia cifrada. O formato é estrito.

| Campo | Conteúdo necessário |
| --- | --- |
| `origin` | Origem HTTPS canônica, em minúsculas, sem porta, barra final ou caminho. Deve corresponder ao domínio do proxy. |
| `company`, `admin` | Empresa confirmada e e-mail individual da administração. Esses campos e a origem ficam vinculados ao controle da instalação. |
| `smtp_host`, `smtp_port` | Host DNS do provedor. Use 465 com TLS implícito ou 587/2525 com STARTTLS obrigatório. |
| `smtp_user`, `smtp_password`, `smtp_from` | Credenciais SMTP exclusivas e remetente verificado. Confirmar autenticação do domínio e capacidade de entrega antes dos convites. |
| `mfa_key` | Chave exclusiva gerada por fonte aleatória segura, 32 bytes em 64 caracteres hexadecimais minúsculos. Preservar na recuperação. Uma substituição direta impede validar a instalação e acessar os dados cifrados anteriores. |
| `google_client_id` | Identificador público opcional do cliente web do Google. Cadastrar a origem HTTPS exata. Sem ele, somente o código estará disponível. |
| `mail_limit` | Opcional. Inteiro entre 1 e 80. Padrão de 80 tentativas por 24 horas em toda a instalação, até 8 por conta em uma hora. Falhas também consomem o limite. |

O serviço aceita apenas o host e a origem aprovados. O proxy HTTPS sobrescreve `X-Forwarded-Proto`. Mantenha o processo privado do contêiner sem porta publicada, inclusive durante a recuperação. O serviço adota um único processo com trava de instalação. A inicialização privilegiada migra os dois bancos e cria uma única empresa vazia no primeiro uso. A execução normal lê somente as credenciais limitadas. A presença de `FREEZE` impede alterações na agenda, no CRM e na gerência. O servidor reverte a manutenção de tarefas ou de memória feita por consultas durante a pausa. Convites, entrada e suspensão permanecem possíveis. Para impedir todo acesso externo, pare também o proxy e aguarde as operações em curso.

`GET /health` verifica gravação com reversão nos dois bancos e a testemunha da empresa. Não atesta entrega de correio, semântica dos cadastros, atualidade da cópia ou autorização da virada. Verifique `agenda_mail_failed` e `agenda_mail_quota` nos registros protegidos. Cada tentativa de código reserva a cota antes da rede. O sistema não repete envios incertos nem grava códigos em arquivos. Ao restaurar, confira tentativas posteriores e o saldo do provedor antes de voltar a enviar. Uma restauração antiga também pode reintroduzir concessões ou vínculos antigos. Reconciliar a lista de acessos, bloqueios e vínculos Google com a administração antes de abrir o proxy.

O pedido de código tem resposta uniforme. A autenticação do
[cliente SMTP](https://docs.python.org/3/library/smtplib.html) ocorre depois da validação TLS.
Mensagem aceita pelo servidor ainda requer confirmação de chegada à caixa e teste do fluxo completo.

## Repetir em ambiente descartável

Use o cluster exclusivo de testes preparado segundo a [prova anterior](../evidence/53/acesso.md), com as dependências de `requirements/pilot.txt`, Playwright, Chrome e WebKit. Aponte `LIVIA_PG_PORT` para esse cluster e deixe `pg_dump` e `pg_restore` compatíveis no PATH. As provas criam e removem bases próprias.

```sh
export LIVIA_PG_TEST=1 LIVIA_COMPOSE=0 PYTHONPATH=src:tests:checks/livia
.venv/bin/python -m pytest -q tests/test_agenda_online54.py tests/test_google_login.py tests/test_pg_identity.py \
  tests/test_agenda_entry53.py tests/test_agenda_team53.py
LIVIA_BROWSER54=1 .venv/bin/python -m pytest -q checks/livia/browser54.py
```

Antes do aceite, repetir com contas autorizadas no destino, em computador da recepção e celular físico por dados móveis, com o Mac desligado. Validar HTTPS, primeiro acesso, entrega na caixa individual, entrada pelo Google, código incorreto, reenvio, suspensão em aba aberta, permissões por coluna e operação com o canal desligado. Separar a prova de acesso da [conferência da agenda](../evidence/54/turno.md).
