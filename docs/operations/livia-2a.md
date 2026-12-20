# Operação local e mudança de host · #28

## Uso privado

Após login no Mac, Docker Desktop deve iniciar. Manter máquina ligada, acordada
e com rede. O painel abre em http://127.0.0.1:4185/ e o menu local Lívia RJ
Studio fornece o acesso inicial. Troque a senha pela recuperação local.
Conexões distingue o simulador e o WhatsApp. Não confundir módulos selecionados
com autorização. Para intervir em uma conversa, abra Conversas e escolha Assumir.
O painel mostra a publicação efetiva, até 50 mensagens recentes e as pendências
do contato permitido. Assumir pausa a Lívia só nessa conversa.
Na instalação com autoridade de envio manual, o operador que assumiu pode
escrever, usar Enter ou a seta para revisar e confirmar em Enviar agora.
O contato deve ter enviado uma mensagem válida nas últimas 24 horas.
A resposta aparece como Equipe. Verifique o status antes de agir de novo.
Em caso de dúvida, não reenvie. Consulte a seção de resposta manual do
[handoff da recepção](../handoffs/TICKET-31.md).
Revisar o episódio antes de resolver uma pendência ou devolver o atendimento.
A PWA no aparelho ainda precisa de homologação.
A sessão de oito horas não governa a autorização do canal.

## Personalidade e preço

O bloco WhatsApp real mostra os modos efetivos da publicação. O canal
restrito só usa redação integral quando a empresa tem autorização privada
`allow_native_replies` no channel.json e a publicação tem
`response_mode=llm`. O painel sozinho não concede essa autorização.
Conferir também `price_style`. Na ausência de aprovação privada, o simulador
e o canal mantêm a composição por blocos e catálogo. Versões antigas sem
esses campos carregam os valores padrão. Comparar todos os campos com a
fonte aprovada antes de publicar e preservar o rascunho se houver edição.

No modo integral a decisão compacta segue ADR 0028. A busca pode incluir a
tabela associada a um serviço por termos exclusivos do par, dentro do limite
de contexto. Os vetos numéricos e de ações impossíveis continuam valendo.
Eles não certificam que a IA relacionou corretamente cada preço ao serviço.
Acompanhar os testes pelo histórico e pela pendência humana, sem reenviar
mensagens antigas. A liberação humana vale apenas para mensagens futuras.

## Continuidade de pedidos com vários serviços

Na operação restrita com redação integral e busca por histórico habilitada,
cada mensagem do cliente é consultada separadamente na mesma publicação.
A mensagem atual tem prioridade. Em uma pergunta sem correspondência direta,
a busca usa o pedido mais recente que encontrou nos turnos visíveis. O espaço
restante pode trazer outros assuntos recentes, em ordem de recência, sem
duplicar os fatos. O histórico continua sujeito aos limites de idade,
quantidade e tamanho. As falas da equipe e da IA ajudam na leitura do diálogo,
mas não fornecem chaves de busca nem aprovam condições comerciais.

Para diagnosticar uma resposta, conferir a publicação no momento do envio,
os fatos principais em `selected_facts` e as referências de continuidade em
`recent_topic_ids`, quando presentes. Essas referências só dão contexto.
Não ampliam os valores aceitos pelo veto numérico. Um recorte incompleto
não demonstra que a informação anterior estava errada. Em pedidos com vários
serviços, verificar se a Lívia usa a resposta curta para completar o pedido,
respeita uma desistência e evita repetir perguntas ou preços já resolvidos.

## Orçamento conjunto e agenda

Para perguntas sobre vários serviços, a Lívia pode informar o total quando
a busca identifica de dois a quatro registros de preço na publicação atual
e o cliente pediu os itens juntos. As mensagens do cliente ajudam a escolher
a variante. Valores do histórico, sugestões da IA e assuntos de contexto
não entram na soma. O cálculo decimal considera uma unidade por registro.
Se algum valor é inicial, o total também é inicial. Preços por unidade,
tabelas complexas, alternativas sem escolha e combinações dentro de uma
única tabela ficam fora desse cálculo. Nesses casos, a orientação é informar
os preços individuais pertinentes ou perguntar o que falta.

Quando o rascunho contém um erro de valor detectado e existe uma soma
verificável para a pergunta explícita de preço, o sistema descarta o texto
inteiro e confere uma resposta calculada localmente. Não há nova chamada de
modelo nem novo envio. Uma consulta de disponibilidade continua sem garantir
vaga. Uma confirmação de reserva detectada ainda exige revisão.

Nos novos registros, `guard_code` identifica o motivo específico do veto
factual. `quote_rebuilt` indica se o cálculo local substituiu o rascunho.
A decisão final e o motivo da pendência continuam em `decision` e `reason`.
O rascunho descartado não é arquivado. Códigos novos não podem ser inferidos
para casos anteriores. Não liberar automaticamente pendências antigas.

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

## Instalação independente com canal habilitado

O overlay exige o mesmo projeto e o mesmo volume permanente. No diretório
privado da instalação, usar os dois arquivos em toda operação com o canal.

    docker-compose -f compose.yaml -f compose.channel.yaml ps
    docker-compose -f compose.yaml -f compose.channel.yaml up -d

O Docker recupera contêineres com unless-stopped. Parada intencional requer o
segundo comando para voltar. Para interromper também a autorização, primeiro
pausar WhatsApp real em Conexões e verificar a pausa na autoridade. Encerrar
somente os serviços desta instalação, sem apagar volumes.

    docker-compose -f compose.yaml -f compose.channel.yaml stop tunnel panel postgres

Não confundir a pausa da conversa, a pausa da empresa e a pausa do WhatsApp.
A retomada automática depende de opt-in privado, prova fora do backup, política
ativa no Worker, reconciliação dos saldos, identidade, conta e banco selado.
Nenhuma inicialização concede autorização. Uma restauração isolada fica sem
túnel, sem aprovação e sem rede. Comparar a cópia e os contadores antes de
qualquer corte. Mover apenas a instalação vigente, sem recriar o Worker,
o escopo, a política, a franquia nem o banco do canal.

A sonda monitor.py recebe a origem HTTPS dedicada como argumento. No Mac roda
a cada cinco minutos após login. A última amostra fica em availability.json e
a falha mais recente em last-failure.json. Espera painel 200, GET do webhook
405, POST sem assinatura 403 e API privada externa 404. Uma indisponibilidade
durante parada programada aparece na sonda. Não prova entrega, não envia
notificações e não concede acesso. Em Linux usar o mesmo script em um timer
do serviço. Usar o nome do túnel e a configuração explícita para DNS em
hosts com outros túneis. Validar probes externos e métricas após propagação.

## Backup e ensaio

Em janela sem escritas, pausar atendimento e confirmar witness inativo. Se houver
overlay, parar também o túnel pelo mesmo projeto antes da cópia. Executar
na instalação, com destino novo em armazenamento privado protegido

    ./backup.sh "$PWD/backup-$(date +%Y%m%d-%H%M%S)"
    ./rehearse.sh /caminho/absoluto/do/backup

O primeiro comando deixa o painel parado. No ambiente com canal, parar o
túnel antes. O runtime contém as credenciais de canal. Guardar separadamente
a configuração do túnel, suas credenciais, o manifesto da autoridade, a
configuração do monitor e o comprovante da revogação anterior em cofre privado.
A aprovação do destino é específica do host e deve ficar fora da cópia. O segundo usa PostgreSQL isolado sem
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
   fazer e verificar backup final. A origem da transferência é a instalação PostgreSQL vigente. Não importar
   arquivos de teste do Acer.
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
