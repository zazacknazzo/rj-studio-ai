# Sessão pessoal da Lívia · missão 54

O ponto de partida é **pausa**. O Salon Soft e a Agenda independente não participam deste procedimento. A autorização vale para respostas a texto novo do titular verificado. Manter cobertura humana pelo aplicativo empresarial. A operação depende do Mac ligado e conectado durante a sessão. Programar a prova de independência da Agenda em outro horário.

## Experiência do titular

1. Aguardar confirmação privada de versão, disponibilidade, hora final e tetos da sessão. Do número pessoal verificado, escrever livremente para o WhatsApp Business confirmado em privado. Não há frase de abertura. Usar somente exemplos fictícios.
2. O painel local do teste pessoal usa a conta privada de ensaio. Conferir a conversa em Atendimento, ficha em Clientes e visitas em Agenda. O **Ateliê Aurora** abre de terça a sábado, das 9h às 19h, com pausa das 13h às 14h. Dara faz manicure (R$ 40, 30 min) e pedicure (R$ 50, 45 min). Eva faz corte feminino (R$ 95, 60 min), escova (R$ 70, 45 min), hidratação (R$ 85, 60 min) e luzes (R$ 380, 210 min).
3. Na sessão com respostas da equipe, abra **Conversas** e use **Assumir**. O campo de envio é liberado depois de uma entrada do titular nesta janela. Havendo mensagem elegível sem resposta, a sugestão aparece no campo. É possível dispensar, editar ou escrever. A seta faz um envio real ao número verificado. Acompanhe o recibo e não repita um envio incerto.
4. Para testar a retomada, envie uma pergunta pelo número pessoal durante a pausa da conversa. Escolha **Devolver à Lívia**. Confira a pergunta exibida antes de confirmar. A Lívia prepara a resposta pelo fluxo normal, com auditoria. Se a equipe já respondeu, nenhuma mensagem é gerada na devolução. Uma nova entrada ou mudança de responsável invalida uma confirmação antiga.
5. Para interromper temporariamente, usar **Conexões → Pausar na empresa**. Enviar **PARE** do telefone pessoal revoga o atendimento para o participante no diário. Uma janela nova ou a troca de persona não desfazem a revogação. Uma resposta humana pelo celular empresarial, quando recebida como eco autenticado, também fecha a sessão. Em dúvida, pausar no painel e verificar o Worker. Uma requisição já iniciada pode terminar. Nunca repetir uma saída incerta.

## Conferência antes da manutenção

Um único operador verifica o contato pessoal e o número empresarial distintos, WABA, titularidade, coexistência, webhook, autenticação, assinatura de eventos, versão e responsáveis pela cobertura. Se a pausa impactar terceiros ou a alteração do Worker não tiver autorização para o destino exato, manter tudo parado. Nenhum comando transfere o saldo da #53. Confirmar nova autorização, limites conjuntos, tarifa vigente de cada finalidade e franquia gratuita em cada abertura. Aplicam-se [D34 e limites](https://github.com/zazacknazzo/rj-studio-ai/blob/main/docs/orquestracao/operacao.md), [AUD-01 e AR-02](corte-34.md). A revisão adicional só vale se constar no diário e na autoridade.

Seguir o [ensaio de recuperação](livia-piloto-34.md) da instalação original. Verificar a parada do emissor, do túnel e de qualquer recuperação automática, preservar volume, credenciais, configuração, recibos e código anterior. Conferir restauração em quarentena, sem acesso de saída. Não iniciar outro projeto Compose com o mesmo canal. Não alterar os aplicativos do laboratório. Não usar outra autoridade. O arquivo de aprovação do host fica fora das cópias transferíveis.

## Preparar a revisão

Exportar o SHA completo validado em CI para uma pasta privada nova. O trecho pressupõe variáveis privadas já conferidas, o Python da revisão com dependências instaladas em `PYTHON` e o diretório original em `INSTALL`. Conferir que o usuário do contêiner e o dono dos arquivos coincidem. A instalação deve ter as pastas de canais e aprovações em modo 0700. Em divergência, parar.

```bash
set -euo pipefail
umask 077
test "$(git rev-parse "$SHA^{commit}")" = "$SHA"
mkdir -m 700 "$LIVIA_OWNER_RELEASE"
git archive "$SHA" src preview infra/livia/compose.owner.yaml infra/waha-authority/src/ycloud-witness.mjs |
  tar -x -C "$LIVIA_OWNER_RELEASE"
export LIVIA_OWNER_RELEASE LIVIA_INTERPRETATION=contextual
cd "$INSTALL"
channel_compose() {
  docker-compose -f compose.yaml -f compose.channel.yaml \
    -f "$LIVIA_OWNER_RELEASE/infra/livia/compose.owner.yaml" "$@"
}
channel_offline() {
  channel_compose run --rm --no-deps panel python -m rj_studio_ai.livia_pg.maintenance "$@"
}
owner_control() {
  PYTHONPATH="$LIVIA_OWNER_RELEASE/src" "$PYTHON" -m rj_studio_ai.livia_pg.owner_control \
    "$@" --channels "$INSTALL/.local/channels" --approvals "$INSTALL/approvals"
}
channel_compose config --quiet
channel_compose ps
owner_control status
channel_compose run --rm --no-deps panel python -c \
  'from rj_studio_ai.livia_pg import app, gateway, maintenance, owner_session, owner_workspace'
```

O overlay supõe o layout do piloto em `infra/livia`, código montado somente para leitura em `/srv`, painel publicado apenas em loopback, aprovações somente para leitura, tunnel limitado ao webhook e a mesma imagem compatível com as dependências da revisão. Conferir a configuração efetiva em privado. Não imprimir YAML expandido em evidências. O teste usa as bibliotecas do piloto. `pyotp` é carregada somente no fluxo online da equipe. Se a prova de importação falhar, manter o conjunto anterior parado e reconstruir apenas a imagem do painel a partir de `infra/livia/Dockerfile` e dos requisitos da revisão. Validar a imagem em quarentena antes de adotá-la.

Conservar o PostgreSQL 17 do Mac e o volume em uso. A migração de memória cria tabelas vetoriais somente onde a extensão está disponível. Sem `pgvector` ou o modelo local, funcionam ficha, preferências e busca textual em português com escopo da pessoa e permissões. A recuperação por similaridade vetorial fica indisponível. Não trocar o servidor do piloto apenas para essa opção. A Agenda independente mantém sua própria imagem com pgvector.

Subir apenas o PostgreSQL já existente se necessário. A manutenção requer o painel parado, nunca inicia servidor ou executores e não habilita ativação. `inspect` abre o diário em pausa e pode conciliar comprovantes, portanto requer a janela de manutenção.

## Autoridade e isolamento

1. Confirmar que o painel e o túnel estão parados, a sessão está pausada e `owner_control status` indica inatividade. Se houver continuidade automática anterior, com autorização de manutenção executar `channel_offline disable-continuity` antes de subir o serviço. Esse comando exige posse exclusiva, diário em pausa e autoridade conciliada quanto a escopo, política, revisão tarifária e chamadas. Registra apenas o desligamento da continuidade, sem abrir painel ou banco. Executar `channel_offline inspect` e exigir conciliação completa. Se houver envio em curso, crédito pendente, tentativa incerta ou acesso divergente, parar e reconciliar. `channel_offline owner-prepare` cria uma única raiz nova de painel, banco de identidade e publicação fictícia na mesma empresa lógica do transporte. Não repetir sobre raiz existente.
2. Só após verificar titular, alvo e autorização de configuração, executar `owner_control pin --verified`. O arquivo privado `approvals/OWNER_PARTICIPANT` contém exclusivamente o hash vinculado ao escopo e ao titular já registrado. Não publicá-lo. Publicar o módulo de autoridade do SHA aprovado **no mesmo Worker, objeto e namespace**, com esse valor como binding `OWNER_PARTICIPANT`. Manter `INGRESS_MODE=authority`, instalação, escopo, teto, classe, chaves e roteamento existentes. Não definir `PILOT_ROSTER`, recriar objetos ou trocar o webhook. Conferir no provedor a versão e o binding. Exigir no status as versões `owner_version=1`, `purpose_version=1` e pausa. A presença do binding impede ativação ampla mesmo na revisão anterior.
3. Antes da transição, verificar em privado se restou algum `audience.next` da revisão anterior. Se existir, comprovar que corresponde à revisão já aplicada e arquivá-lo sob custódia fora da montagem. Diante de divergência ou arquivo pendente, reconciliar a instalação antes de continuar. `owner_control plan --verified` prepara em privado a lista com o único titular e próxima época. Revisar a candidata. `channel_offline transition` troca a revisão dos dois lados sob pausa. Perda de resposta exige o [procedimento de conciliação](corte-34.md). Preservar a aprovação anterior fora da montagem e executar `owner_control approve-list --verified` somente após conferir valor e revisão. `channel_offline inspect` deve voltar a indicar conciliação.
4. `channel_offline owner-enter` exige revisão por lista, titular, desligamento da recuperação automática, das sugestões e do modo assistido, canal ocioso e contadores conciliados. Cria outro banco e papel para CRM, agenda, fila e histórico. Um checkpoint no mesmo diário sela o destino e guarda o selo anterior, total de submissões e hashes de deduplicação do titular. O banco original fica preservado. A conta do painel e o catálogo são exclusivos. Os dois profissionais fictícios são incluídos no primeiro boot do novo banco. Executar `channel_offline inspect` novamente.
5. Se a troca for interrompida, não iniciar emissores. Conferir sob custódia privada a cadeia autenticada do diário, o último `owner_transfer`, o selo PostgreSQL, a persona e o arquivo `channel.owner-pending`. Se o checkpoint já mudou, completar somente a substituição local com a candidata exata. Se não mudou, guardar a candidata e o banco isolado para revisão. Não descartar recibos, reaplicar transferência ou restaurar o diário isoladamente.

## Iniciar sem ativar

```bash
channel_compose up -d --no-deps panel
channel_compose exec -T panel python health.py
owner_control status
```

O serviço usa `python -m rj_studio_ai.livia_pg --owner`. A opção exige uma única configuração privada e a publicação fictícia vinculada ao painel. A entrada comum com gateway recusa essa configuração. Conferir o acesso de ensaio pelos arquivos privados em `.local/owner`, preservar a conta administrativa em custódia separada e entregar somente o acesso de operador ao titular por meio privado. Conferir agenda, data, equipe, catálogo, CRM vazio, conexões, versão, pausa e contador. Confirmada a configuração autorizada do túnel, subir somente o túnel do mesmo projeto com `channel_compose up -d --no-deps tunnel`. Conferir externamente a rota exclusiva do webhook, recusa de POST sem assinatura, ausência de painel público e nenhum outro emissor. Não enviar mensagem de prova a terceiros.

## Atendimento pelo painel com autorização por sessão

A D50 permite ao titular testar sugestões, envio manual e devolução com uma pergunta ainda sem resposta. Esse escopo exige autorização explícita para atualizar a instalação do ensaio e o mesmo Worker privado. Confirmar o destino no procedimento acima, manter o objeto, o namespace, os vínculos e a lista unitária. Comparar uso e saldos antes e depois. Conferir `owner_replies_version == 1` na autoridade. A publicação do código sozinha mantém fechada a permissão de enviar.

Com a sessão encerrada e conciliada, painel e túnel parados e apenas PostgreSQL em execução, usar a revisão aprovada e `channel_offline prepare-v2` na base de ensaio existente. A migração confere o selo anterior, mantém o conteúdo das tabelas anteriores, inclui o recibo de devolução e verifica o novo selo antes de concluir. Repetir `channel_offline inspect`. Não recriar a persona. Em caso de divergência, manter a pausa. A revisão anterior pode ler a estrutura adicional sem removê-la. Não reativar a partir de uma versão anterior sem autorização.

## Abertura e acompanhamento

Aguardar o titular e a aprovação explícita dos gastos da sessão. Confirmar os preços e a franquia do número. Informar contato empresarial, versão, prazo, teto, painel e forma de parar no chat privado. O comando abaixo exige variáveis obtidas dessa aprovação. A contagem começa ao criar a janela. O limite técnico máximo é de 120 minutos no mesmo mês de São Paulo, 100 chamadas, 50 submissões e 10.444.800 microreais de reserva bruta. Valem os menores tetos e a validade das políticas. Cada turno usa dois Lunas, com até duas chamadas adicionais para corrigir e auditar. Créditos por consumo não recompõem a reserva bruta da sessão.

```bash
owner_control window --verified --minutes "$MINUTES" --calls "$CALLS" \
  --sends "$SENDS" --microbrl "$MICROBRL"
```

Somente se autorizada a sessão com respostas da equipe, acrescentar `--operator-replies` **ao mesmo comando**. Sem a opção, a sessão continua com o controle anterior. A sugestão usa a mesma verba dos dois Lunas e preserva saldo para ao menos uma resposta auditada. A sugestão é de leitura, sem autorização de executar agendamento ou alterar o CRM. A resposta automática após devolução será gerada de novo com as ferramentas habituais. O contador de envios é compartilhado entre equipe e Lívia.

O arquivo de confirmação é exclusivo. Em até 15 minutos após a conferência, selecionar **Conexões → Retomar na empresa** e conferir atividade e sessão nos dois lados com `owner_control status`. O painel revalida conta e coexistência. Uma ativação com resposta perdida exige pausa e nova conciliação. Não reutilizar o ID. O reinício não libera o canal. O Worker e a aplicação conferem destinatário, vínculo, versão de público, finalidade, saldo e prazo. A aplicação valida o texto aprovado e o turno ainda atual. A barreira de prazo atua no uso, o supervisor local formaliza a pausa no ciclo seguinte. A retomada da empresa mantém a pausa da conversa e descarta entradas de janelas antigas. Só a devolução explícita da conversa pode autorizar uma resposta à última entrada elegível da janela em curso.

Registrar em privado a sequência de entrada, submissão, aceite, entrega, leitura e confirmação no telefone. Comparar texto aprovado, texto recebido, efeitos no CRM fictício e na agenda de ensaio, e ausência de alterações causadas pelo teste na equipe. O relatório público só inclui contagens e resultados agregados. Diante de dúvida, interromper.

## Fechar, trocar persona ou voltar

Pausar no painel. Executar `owner_control stop` para retirar o comprovante local e confirmar a pausa remota, inclusive se o painel estiver indisponível. `owner_control status` deve indicar inatividade. Conferir a pausa local, concluir a recepção dos retornos do provedor, reconciliar reservas, uso real e recibos. Sem resposta do Worker, isolar o emissor e confirmar a autoridade antes de prosseguir. Não repetir um POST incerto. Guardar evidência privada. Após a conferência, parar o túnel e painel com `channel_compose stop tunnel panel`, manter o banco e executar `channel_offline inspect`.

- Para recomeçar sem a memória anterior, `channel_offline owner-reset` sela outra base de persona. Exige nova janela aprovada, preserva gastos, bloqueios, histórico anterior isolado e deduplicação.
- Para retornar à base de origem, `channel_offline owner-return` exige a equivalência do selo e do vínculo originais. Mantém a revisão restrita e todos os saldos. Verificar a conciliação em pausa. Não voltar ao executável legado ou à entrada geral. Não remover o binding ou liberar automação por esta missão. Se faltar equivalência, continuar manualmente pelo celular e investigar.

## Prova local reproduzível

Usar banco descartável, Node com dependências travadas de `infra/waha-authority` e ambiente Python do projeto. Em instalação de ensaio exclusiva, executar a partir da revisão testada.

```bash
LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT="$TEST_PORT" \
  "$PYTHON" -m pytest -q tests/test_luna_owner54.py
```

As provas usam eventos assinados, Worker real em Miniflare, dois papéis de Luna programados e HTTP YCloud capturado. Não demonstram autorização financeira, publicação externa, validade da instalação do Mac ou entrega no aparelho.

O ensaio de manutenção cobre a recusa de um segundo emissor e o desligamento idempotente da continuidade com um único registro adicional. No ensaio de memória, a segunda entrada recebe uma preferência e um episódio autorizado, sem a anotação restrita. A conta individual lê a ficha e a agenda. A inspeção após reinício ocorre com o executor parado. Repetido em PostgreSQL 17.12 isolado sem `vector` em `pg_available_extensions`, com importações de `pyotp`, `onnxruntime` e `tokenizers` bloqueadas. A imagem instalada do Mac ainda exige a prova de importação e o ensaio de restauração.

Uma prova adicional inicia com público geral no Worker local e duas conversas sintéticas concluídas no canal anterior. Após a pausa, desliga a continuidade e aplica o vínculo privado no mesmo objeto. O Worker bloqueia a tentativa de reativação ampla. A transição para a lista unitária preserva política, franquia, chamadas, submissões e orçamento. Na base nova, uma entrada de terceiro e a repetição de um identificador anterior do titular resultam em zero chamadas, envios, mensagens, fichas ou tarefas. O retorno em pausa encontra as duas conversas originais. Essa prova usa exclusivamente dados sintéticos e não altera o canal instalado.
