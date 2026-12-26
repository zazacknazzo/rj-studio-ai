# Agenda online · instalação, plantão e recuperação

O [acesso da equipe](acesso54.md), a [virada](../evidence/54/turno.md) e
a [sessão no Mac](canal54.md) têm autorizações independentes. Não use
o piloto como servidor de Agenda. A instalação de validação e a definitiva
devem ter estados, chaves, caixas e nomes próprios. Somente registros
fictícios na primeira. A segunda nasce vazia e congelada.

## Preparar o destino confirmado

1. Conferir fornecedor, renovação, escopo de DNS, titular, responsável de
   plantão e suplente. Usar Linux amd64 dedicado atualizado, Docker Engine
   e Compose v2, Bash, Python 3, Restic compatível com a CI, OpenSSL, curl,
   util-linux, systemd, hora sincronizada e armazenamento protegido. Acesso
   administrativo por chave e rede de gestão, firewall no provedor, apenas
   80/443 para o proxy. Não abrir a aplicação nem o banco. Conservar log
   local com acesso restrito. Não habilitar proxy que armazene respostas.
2. Selecionar no [PR](https://github.com/zazacknazzo/rj-studio-ai/pull/55)
   revisão com todos os jobs verdes. Baixar o artefato agenda-linux-amd64 da
   execução dessa revisão em terminal privado. Comparar o SHA-256 de agenda.tgz
   com o log de construção da mesma execução. Extrair em pasta nova, de root,
   em /opt/livia/releases com o SHA completo. Conferir REVISION e SHA256SUMS.
   Guardar o pacote e o hash em custódia separada antes da expiração da CI.
   A imagem usa fontes rastreadas, digest de bases e versões controladas.
   Para reconstruir, executar `bash infra/agenda/release "$SHA" "$DESTINO_NOVO"`
   na raiz do clone Linux. Cada reconstrução precisa de sua própria prova.
3. Criar em sessão privada a [configuração JSON](acesso54.md#configuração-privada-e-vigência)
   com modo 0600. Usar domínio exclusivo autorizado como DOMAIN, sem esquema,
   e origem https correspondente. Validar envio do subdomínio de e-mail,
   DKIM, SPF e caixa sob controle da administração. Não alterar o MX do site.
   Proteger credenciais SMTP e a chave MFA. Usar STATE absoluto, exclusivo,
   sem pontos nem espaços, inicialmente inexistente. SITE identifica o projeto
   Compose, em minúsculas. Não trocar essas três variáveis entre reinícios.
4. Providenciar bucket S3 privado separado, retenção contra exclusão, alerta
   de custo e credencial com escopo só do repositório. Segregar privilégios
   de remoção e testar a política de locks do Restic. Guardar uma segunda
   cópia da senha do cofre fora do host e da conta do bucket. Em /etc/livia
   manter arquivos de root 0600 compatíveis com EnvironmentFile, sem export.
   Em backup.env definir SITE, STATE, DOMAIN, RESTIC_REPOSITORY no formato
   `s3:https://endpoint/bucket/prefixo`, RESTIC_PASSWORD_FILE, AWS_ACCESS_KEY_ID,
   AWS_SECRET_ACCESS_KEY e região da conta. Em monitor.env fornecer apenas
   SITE, STATE, DOMAIN e PING, URL exclusiva do Healthchecks. Sem dados
   pessoais ou segredos em argumentos, tickets ou logs de suporte.
5. Em shell administrativo carregar as variáveis verificadas do backup
   e o caminho CONFIG para o arquivo privado. Executar `restic init` apenas
   uma vez em prefixo novo e vazio. Em reabertura conferir `restic snapshots`
   no repositório original. Comandos a seguir na pasta do pacote conferido.

```bash
set -euo pipefail
umask 077
test "$(cat REVISION)" = "$SHA"
sha256sum -c SHA256SUMS
./manage init "$CONFIG"
./manage backup
restic check --read-data
```

A inicialização migra controle e empresa, retira o acesso de provisionamento,
verifica o modo, testa escrita com rollback e mantém o proxy fora do ar.
Em falha, preservar o estado parcial e investigar. Não excluir a raiz nem
refazer init sobre a instalação. Verificar saúde, restauração em alvo
limpo e acesso do titular da conta administrativa antes de convidar a equipe.

## Abertura, supervisão e reversão

- Para testar HTTPS, criar somente os registros DNS aprovados e usar
  `./manage publish`. O proxy solicita certificado por ACME e redireciona
  HTTP. Verificar a cadeia pública, ausência de portas extras, login, TLS
  do correio e entrega em caixa autorizada. Manter o bloqueio da agenda
  enquanto confere as contas. A abertura externa permite pedidos de código.
- Apontar /opt/livia/current para a revisão conferida. Instalar os dois pares
  de unidades com `install -m 644 agenda-*.service agenda-*.timer /etc/systemd/system/`,
  executar `systemctl daemon-reload` e
  `systemctl enable --now agenda-backup.timer agenda-monitor.timer`.
  Conferir com `systemctl list-timers` e `journalctl -u agenda-monitor -u agenda-backup`.
  Simular uma falha e confirmar recebimento no titular e no suplente.
- A cada minuto a sonda verifica revisão, saúde do contêiner e gravação,
  erros recentes de aplicação ou correio, disco abaixo de 80%, última cópia
  com menos de 15 minutos, HTTPS válido e certificado com mais de 14 dias.
  Uma falha interrompe o sinal. Programar alerta externo após três minutos
  sem sinal e verificar de outra rede. O serviço tenta reiniciar uma vez
  se ficar doente. O marcador de falha só é removido após a próxima prova
  completa. Não limpar quarentena sem apurar causa e recibos.
- Cópia a cada cinco minutos com repetição limitada se houve alteração.
  Manter snapshot e instante de captura em inventário privado fora do host.
  Proposta de retenção após aprovação do titular dos dados, 24 horas de
  pontos frequentes, 14 diários e 4 semanais. Simular a política com
  `restic forget --dry-run --group-by host,tags --keep-within 24h --keep-daily 14 --keep-weekly 4`.
  Nunca podar sem recuperação verificada e regra aprovada. Medir ocupação
  e rever mensalmente. Alertas de cobrança antes do limite acordado.
- `./manage unfreeze "$SHA" "$DOMAIN"` exige cópia recente, revisão e
  testemunha. Usar apenas no destino de ensaio ou durante a janela
  autorizada, com origem anterior bloqueada. Para fechar, `./manage freeze`
  recusa novas edições e para o proxy. Aguardar requisições em curso,
  conferir último recibo e realizar uma cópia. Não usar o congelamento
  como substituto de bloquear as gravações no Salon Soft.
- Na atualização, testar a migração em restauração isolada antes de tocar
  no serviço. Parar temporizadores sob acompanhamento, congelar usando a
  revisão atual, executar `./manage update` na pasta nova com o mesmo SITE,
  STATE e DOMAIN e as variáveis do cofre. A rotina para a aplicação, copia
  a revisão antiga, migra sem abrir o proxy e exige nova cópia. Atualizar
  current, as unidades e o hash aprovado. Conferir contas e reservas antes
  de republicar e liberar. Retomar temporizadores e validar o primeiro ciclo.

## Incidente e restauração

Metas propostas, a validar com a equipe, até 15 minutos de perda de
alterações e duas horas para recuperação. Sem alta disponibilidade
automática. Em falha, a recepção registra pedidos em controle privado
único e evita confirmar vagas. O responsável técnico fecha a entrada,
preserva host e diferenças posteriores e aciona o suplente se não houver
resposta em cinco minutos. Usar o telefone empresarial manualmente.
Não iniciar restauração se o incidente puder envolver o cofre sem antes
validar sua integridade com outra pessoa.

1. No host limpo, impedir acessos e envio de e-mail, liberar apenas
   repositório e imagens necessárias. Usar SITE e STATE novos, DOMAIN
   original sem mudar o DNS. Obter o mesmo pacote e a chave segregada.
   Conferir o snapshot pela hora, identificador completo e revisão.
2. Executar `restic check --read-data` e `time ./manage restore "$SNAPSHOT"`.
   Rejeitar erros, base existente ou divergência de revisão. A rotina
   restaura papéis, bancos e arquivos privados, confere a testemunha e
   inicia o serviço congelado, sem publicar. Nunca ligar a saída do canal.
3. Verificar fichas e totais por profissional e dia, registros de ações e
   recibos, permissões e revogações desde a cópia, chave MFA, tentativas de
   correio e credenciais. Reconciliar mudanças posteriores com o registro
   da recepção. Não reabrir se faltar equivalência. Em incidente de
   credenciais, rotacionar as credenciais afetadas antes da abertura.
4. Escolher um escritor, confirmar isolamento do anterior, refazer cópia,
   reemitir certificado se necessário e conferir os dois dispositivos. Medir
   da interrupção ao aceite de uso, incluindo DNS e reconciliação. Repetir
   mensalmente e a cada mudança material. Para voltar ao Salon Soft seguir
   o [procedimento por visita](../evidence/54/turno.md#procedimento-de-corte-e-retorno-da-agenda-oficial).
