# D89 · Nuvits e vários salões na mesma máquina

30/12/2026 · [D88](integracao-infra-d88.md) · [#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66)

## O que o titular autorizou

Isaac escolheu a Nuvits de 8 GB em São Paulo e autorizou contratar e instalar **se for compatível**, até R$ 115 por mês incluindo backup e até R$ 40 por ano se for necessário um domínio. A intenção é compartilhar a máquina entre salões independentes. O primeiro destino é o RJ Studio. O teto é para a máquina e as cópias no conjunto, sem multiplicá-lo pelo número de empresas. Preservar a autorização para a continuação dentro desses limites.

O titular autorizou uma consulta técnica pelo Gmail. Enviada ao [contato oficial de pré-venda](https://nuvits.net/ajuda#atendimento), sem dados do salão, chaves, anexos nem compromisso de compra. Ele prefere chamar o Codex quando a Nuvits responder. **Não agendar acompanhamento**. Ao retomar, verificar a resposta oficial no Gmail e o estado do pedido antes de pagar. Não criar um segundo pedido. Sem autorização para novo gasto de IA, WhatsApp ao vivo, migração ou fusão de código nesta etapa. Salon Soft continua oficial.

**Sem contratação, conta criada, cobrança, alteração de DNS ou instalação no servidor até este registro.** A tela pede entrada ou criação de conta antes do pagamento. A escolha de acesso por chave SSH é posterior ao pagamento. Não copiar senhas, tokens, identificadores fiscais ou dados de cartão para o chat.

## Compatibilidade e custos

- [Configuração mensal da Nuvits](https://nuvits.net/contratar/vps-8-gb-sao-paulo) conferida no navegador com São Paulo, 4 vCPU, 8 GB de RAM, disco de 100 GB, Ubuntu 24.04 LTS, [Docker e Compose](https://nuvits.net/vps-docker) gratuitos, três cópias diárias incluídas. Total mensal e renovação anunciada por R$ 99,90, sem compromisso anual ou adicional marcado. Sobram R$ 15,10 por mês para cópia externa. Confirmar o valor final, as [condições de renovação](https://nuvits.net/termos) e manter acesso por chave.
- O pacote exige **Linux x86-64 nativo**. Pedimos confirmação desse processador para o plano exato, das portas de entrada 80 e 443, de HTTPS de saída e de SMTP autenticado. A [política da VPS](https://nuvits.net/en/acceptable-use) permite restringir e-mail. O [código da equipe](https://github.com/zazacknazzo/rj-studio-ai/blob/0e9488747b16105daf2ed5da549dd472fc49cb36/src/rj_studio_ai/livia_pg/online_access.py#L25-L36) aceita 465, 587 e 2525. Se adotado [Resend](https://resend.com/docs/send-with-smtp), as portas comuns são 465 e 587. Uma alternativa precisa funcionar dos dois lados.
- O [adicional de R$ 12,90](https://nuvits.net/contratar/vps-8-gb-sao-paulo) levaria a R$ 112,80. A página descreve cópia diária. Aguardar retorno sobre acesso S3 próprio, frequência, restauração e taxas. O [produto avulso](https://nuvits.net/servicos/contratar/s3-100gb) anuncia 100 GB por 30 dias, região exibida EUA. Mesma empresa do servidor. Não assumir equivalência ou saída do país para dados de clientes. A [Magalu](https://docs.magalu.cloud/docs/storage/object-storage/additional-explanations/price) tem custo variável estimado de R$ 6 na D88. Para produção, preferir cofre independente e assegurar que a cobrança total caiba no teto. Não substituir o backup da aplicação por um instantâneo de disco.
- Existe domínio do RJ com delegação ativa para a Cloudflare. Os dois nomes propostos não tinham registros na consulta pública. Reconfirmar zona, permissão e ausência de conflitos no painel antes da alteração. A previsão inicial é R$ 0 em domínio. Usar nomes próprios para a interface e a entrada assinada. Preservar o site e o e-mail atuais. IA, WhatsApp e excedentes por negócio continuam separados.

## Preparação local

Baixado do [ensaio Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52798720193) o artefato `agenda-linux-amd64` da revisão `0e9488747b16105daf2ed5da549dd472fc49cb36`. Arquivo ZIP conferido contra o GitHub, pacote conferido contra o log, manifesto interno íntegro, imagem Linux amd64 e rótulo da revisão verificados. SHA-256 de `agenda.tgz` igual a `8a42e32d5743392a9a6124f708731e37ea87beabc80d5dc3869145b3ec8cde52`. Cópia privada na pasta local `work/instalacao89`. Conferir integralmente a [CI da mesma revisão](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52798720250) antes de instalar. Na conferência, passaram o pacote Linux, a etapa geral sem rede e a verificação da Cloudflare. A suíte completa de PostgreSQL seguia em andamento.

Duas composições validadas localmente sem iniciar contêineres. Em servidor novo, começar pela preparação e ensaio privado do pacote, sem abrir portas da aplicação. O [procedimento da D88](https://github.com/zazacknazzo/rj-studio-ai/blob/0e9488747b16105daf2ed5da549dd472fc49cb36/docs/operations/infra87.md) separa ensaio manual e destino vinculado. A ação `init-linked` pressupõe perfil, banco do canal, catálogo, diário, autoridade em pausa, credenciais e configuração previamente preparados. Não inventar esse estado nem usar o piloto pessoal. O ensaio Linux da D88 restaurou três bancos de teste e o diário em isolamento. A aplicação vinculada em execução no Linux ainda precisa ser comprovada.

## Proposta de implantação por salão

Para começar, uma instalação independente por empresa, com um projeto Compose, processo de aplicação, rede, PostgreSQL, contas, WhatsApp, limites e repositório de backup próprios. Um único serviço recebe HTTPS e encaminha pelo nome exato. O servidor, o disco e essa entrada são pontos de falha comuns. O isolamento entre contêineres não protege de falha ou comprometimento da máquina. Sem compromisso de capacidade ou de habilitar clientes adicionais neste momento.

| Alternativa | Infraestrutura mensal | Operação e saída |
| --- | --- | --- |
| Uma instalação por salão no mesmo host | R$ 99,90 de servidor enquanto houver capacidade, mais backups e consumo | Mais cópias para manter. Permite migrar um salão inteiro se crescer. Os demais compartilham a indisponibilidade do host. |
| Uma aplicação comum com separação interna | Custos e prazo ainda sem medida | Exige isolamento de dados e permissões em todos os caminhos. A D88 atual aceita uma única empresa por instalação. |
| Servidor dedicado por salão | Cada servidor desse porte acrescenta R$ 99,90 e cópias próprias | Simplifica separação e reduz falhas comuns. Fora da autorização atual para uma segunda máquina. |

### Evidências do ensaio de dois salões

- Preparação em `work/instalacao89/routing/planejar.py`. [Projetos e redes do Compose](https://docs.docker.com/compose/how-tos/networking/) conferidos com volumes e nomes separados, sem portas publicadas nos projetos privados. Cinco configurações inválidas recusadas, incluindo coincidência com o endereço de eventos de outra empresa. Prévia de configuração do RJ gerada sem chaves e sem aplicação no destino.
- Em `routing/prova.py`, um [Caddy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) 2.11.9 local com certificado descartável e dois destinos simulados distribuiu 80 requisições TLS, até seis simultâneas. As 40 de cada salão chegaram ao destino correto. Dezesseis tentativas com domínio, rota ou método incorretos foram recusadas. Somente loopback. O teste não mede a capacidade da VPS.
- Em `isolamento/resultado.md`, dois salões fictícios, processos Uvicorn e clusters PostgreSQL 17.12 separados no mesmo Mac. Com o mesmo telefone e identificadores de evento fictícios, cada empresa confirmou independentemente as 15h e as 17h. A repetição das 15h na mesma Agenda falhou com 409. A sessão de uma empresa foi recusada na outra em Agenda, CRM, conversas, perfil, administração e cancelamento, nos dois sentidos. O domínio trocado e o evento do outro canal foram recusados. Ao congelar uma das agendas, apenas a outra aceitou as 18h. Provedores simulados e dados descartáveis. Provas de aplicação e de roteamento separadas. Não há validação conjunta em servidor Linux ou dimensionamento comercial.

### O que falta antes de admitir outra empresa

1. Vincular cada empresa ao perfil comercial aprovado, dados e canal corretos em um inventário privado. Conferir exclusividade de chaves, identificadores, números, rede, diretórios e destino de restauração. Hoje cada processo verifica apenas os recursos que conhece.
2. Adaptar e testar a entrada HTTPS comum, pausa, atualização, restauração e serviços do sistema por instalação. O pacote original usa as mesmas portas públicas 80 e 443, pasta `/etc/livia` e serviços globais. Não executar duas publicações simultâneas da D88 sem essa adaptação.
3. Com dados sintéticos no host contratado, medir dois salões sob uso simultâneo, incluindo cópia, restauração isolada, interrupção, reinício, latência, CPU, RAM, disco e tráfego. Definir capacidade com folga medida. Se um salão impactar o outro, mantê-lo isolado até redimensionar ou separar. Antes de qualquer troca, interromper o emissor anterior, preservar comprovantes e reconciliar agendamentos e mensagens. Evitar gravações simultâneas entre origem e destino.
