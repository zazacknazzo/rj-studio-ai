# Operação local e mudança de host · #28

## Uso privado

Após login no Mac, Docker Desktop deve iniciar. Manter máquina ligada, acordada
e com rede. O painel abre em http://127.0.0.1:4185/ e o menu local Lívia RJ
Studio fornece o acesso inicial. Troque a senha pela recuperação local.
Conexões distingue o simulador e o WhatsApp. Não confundir módulos selecionados
com autorização. Para intervir, pausar WhatsApp real e usar o celular.
Histórico recente e pendências aparecem no canal configurado. Resposta humana
integrada no canal real e instalação PWA em aparelho não foram homologadas.
A sessão de oito horas não governa a autorização do canal.

## Instalação e diagnóstico

Diretório independente Library/Application Support/Livia2A no HOME da conta
de trabalho. No Linux usar diretório privado do usuário de serviço. Docker
Compose v2 ou posterior. Aqui o comando disponível é docker-compose.
Não executar o painel antigo na mesma porta. A partir do checkout verificado

    COPYFILE_DISABLE=1 tar -cf - requirements/{ci.lock,pilot.txt} infra/livia/Dockerfile | docker build -f infra/livia/Dockerfile -t livia-pg:a2 -
    git rev-parse HEAD

No macOS acrescentar --no-xattrs ao tar. Copiar src, preview, infra/livia/*
e compose.continuous.yaml como compose.yaml para a instalação. Usar .env
somente para LOCAL_UID e LOCAL_GID do dono. Manter .local em 0700 e pg-owner
em 0600. Não gerar senha nem inicializar volume novo em uma restauração.
A imagem local contém dependências, o código é montado somente para leitura.
Para a base já provisionada e reconciliada, no diretório da instalação

    docker-compose up -d
    docker-compose ps
    docker-compose exec -T panel python health.py

O healthcheck verifica banco, painel e listener quando habilitado. Não comprova
acesso público nem entrega. Restart unless-stopped recupera processos encerrados,
não reinicia um processo só porque ficou unhealthy. Sem alerta remoto contratado.
O canal precisa de aprovação e configuração próprias. O overlay compose.channel.yaml
não é iniciado pela base. Não iniciar o overlay em laboratório ou restauração.

## Backup e ensaio

Em janela sem escritas, pausar atendimento e confirmar witness inativo. Se houver
overlay, parar também o túnel pelo mesmo projeto antes da cópia. Executar
na instalação, com destino novo em armazenamento privado protegido

    ./backup.sh "$PWD/backup-$(date +%Y%m%d-%H%M%S)"
    ./rehearse.sh /caminho/absoluto/do/backup

O primeiro comando deixa o painel parado. O segundo usa PostgreSQL isolado sem
rede e descarta o banco após comparar os dumps lógicos normalizados. Não envia.
O arquivo SQL contém hashes de senhas e o tar contém segredos. Proteger ambos,
cifrar antes do transporte, manter outra cópia fora do host sob custódia do dono.
Não incluir approvals, credenciais do túnel ou autoridade de ativação no pacote.
O backup local não protege contra perda do Mac. Definir retenção e agenda antes
de operação com clientes. Retomar a base com docker-compose up -d após revisão.

## Transferência e reversão

1. Registrar SHA, versões, saldo, mês, evidências do witness e perfil, pausas,
   filas e recibos. Bloquear submissões, aguardar processamento e reconciliar
   unknown sem retry. Congelar a origem, confirmar todas as escritas encerradas,
   fazer e verificar backup final. Não acessar o Acer. Obter exportação privada
   reconciliada do responsável pela instalação anterior.
2. Recompilar imagem para a arquitetura Linux a partir da mesma SHA. Verificar
   SHA256SUMS, extrair runtime.tar em pasta vazia privada, ajustar UID/GID e
   permissões. Manter o overlay ausente e saída bloqueada. Em volume novo isolado
   iniciar apenas postgres com o pg-owner preservado. Importar cluster.sql uma
   vez com psql -X -v ON_ERROR_STOP=1 como postgres, removendo somente a linha
   CREATE ROLE postgres; como em rehearse.sh. Não mesclar com cluster existente.
3. Comparar dump, selos, journal, credenciais dos papéis, publicações, contas,
   tentativas, estados humanos e saldo com a origem. Iniciar painel privado
   apenas no destino isolado. Exigir validação da versão efetiva pelo dono.
4. Invalidar capacidade de envio anterior no provedor e na testemunha, preservando
   Durable Object, identidade, histórico e revisão. Provar negação das chaves
   antigas. Impedir dois conectores ativos. Transferir credenciais separadamente
   pelo cofre, conferir canal, escopo e tarifa. Sem essas provas manter pausado.
5. Verificar a configuração local com cloudflared tunnel --config config.yml
   ingress validate. Usar um hostname de zona existente e a regra exata de
   tunnel.example.yml. Trocar o conector do mesmo túnel com o antigo desligado.
   Manter um único webhook, testar negação de rotas administrativas, assinatura,
   usuário externo sintético, pausa e identidade de saída. Liberar aprovação
   local nova somente após conciliação e autorização vigente. Sem reativar fila.
6. Rollback exige congelar e reconciliar o destino, transportar de volta a cópia
   mais recente incluindo novas mensagens e reservas, retirar permissões e
   conector do destino, restaurar rota e verificar origem antes de liberar.
   Nunca ligar o banco desatualizado nem carregar aprovação do backup.

O ensaio realizado cobre PostgreSQL Linux isolado, reinício local, arquivos e
regras offline. DNS, credenciais de produção, migração para VPS e rollback de
tráfego permanecem sem ensaio real. Não provisionar VPS nesta missão.
