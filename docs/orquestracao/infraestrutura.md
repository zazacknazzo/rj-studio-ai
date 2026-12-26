# Infraestrutura da Lívia para o primeiro salão

[Início](README.md) · [Orçamento e escala](custos-infra.md) · [Ensaio e migração](implantacao.md) · [Estado do produto](estado.md)

**Proposta do orquestrador em 23/12/2026.** Começar pelo RJ em uma VPS Linux mensal de São Paulo, com cópia externa em outro fornecedor. Meta de referência de **R$ 109,23/mês** para servidor, domínio e cópias no cenário descrito no [orçamento](custos-infra.md). IA, canal, suporte e excedentes entram à parte. Primeiro demonstrar que uma pessoa da recepção consegue usar o produto com o Mac desligado e recuperar o atendimento se o servidor cair.

A direção do proprietário é planejar o acesso online agora. A [#27](https://github.com/zazacknazzo/rj-studio-ai/issues/27) vinculou a contratação à primeira venda externa. Antecipar o gasto para o RJ ainda depende de decisão explícita. Esta análise não escolhe contrato, não aprova migração e não altera o canal. A [#49](https://github.com/zazacknazzo/rj-studio-ai/issues/49) termina na candidata para homologação. A base analisada é o [PR #50 em bcac182](https://github.com/zazacknazzo/rj-studio-ai/commit/bcac182646cc3ba49e4867f46143509ab4eaf5d7), com #48 e #46. Revalidar a revisão de entrega.

**Atualização de 26/12 · [#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54).** Priorizar a Agenda manual online do RJ e testar a inteligência em paralelo pelo WhatsApp restrito. Avaliar a infraestrutura mínima para a Agenda sem migrar o canal inteiro. [Escopo e critérios de entrada](producao-agenda-whatsapp.md). Confirmar destino e eventual gasto antecipado da #27 antes de contratar.

## Arquitetura proposta

```mermaid
flowchart TD
    Web["Site público estático"] -->|Entrar| A["Painel privado com MFA"]
    A --> T["Túnel e rotas separadas"]
    Y["YCloud"] -->|Webhook assinado| T
    T -->|Painel| P["Aplicação da recepção"]
    T -->|Eventos| G["Entrada do WhatsApp"]
    P --> S["CRM, fila e Agenda"]
    G --> S
    S --> D["PostgreSQL e pgvector"]
    S --> L["Luna e auditor factual"]
    S -->|Autorizar saída| W["Worker e Durable Object"]
    W -->|Autorização única| E["Emissor da Lívia"]
    E --> Y
    D --> B["Cópia cifrada externa"]
    J["Diários e configuração"] --> B
```

As caixas da aplicação representam funções do mesmo serviço. O Worker controla autorizações. O processo da Lívia envia a mensagem e concilia o recibo. O painel e a entrada de WhatsApp têm políticas diferentes. Nomes de domínio abaixo são ilustrativos.

| Parte | Escolha para o piloto | Prova antes de abrir |
| --- | --- | --- |
| Site público | Domínio próprio sob controle da empresa, DNS e [Cloudflare Pages](https://developers.cloudflare.com/pages/functions/pricing/) para conteúdo estático. Botão Entrar leva à aplicação. | Nenhum dado de cliente, chave, cookie de sessão ou endpoint administrativo no site. O painel funciona se o site estiver em manutenção. |
| `app.<domínio>` | [Cloudflare Access com segundo fator](https://developers.cloudflare.com/cloudflare-one/access-controls/access-settings/independent-mfa/) para a pequena equipe do RJ e login individual da Lívia. Sem cache de conteúdo autenticado. | Entrada por convite, permissões por função e agenda, desligamento, recuperação e troca de turno em dois aparelhos. Acesso direto à origem fechado. |
| `hooks.<domínio>` | [Tunnel persistente](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/) com host próprio, somente `POST /webhooks/ycloud`. Validar assinatura, preservar corpo e deduplicar antes do processamento. | Não exigir login humano no webhook. O host de eventos nunca serve o painel. Bloquear rotas não previstas. Não usar um [túnel temporário](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) em produção. |
| Computação | Ubuntu 24.04 LTS x86-64, 4 vCPU, 8 GB, 100 GB NVMe, Docker Compose. Um processo de aplicação ativo por instalação, com painel e entrada separados na rede privada. | Ligar após reinício do host sem sessão de usuário. Canal volta pausado até reconciliação. Administração por conexão privada e chave. Sem portas públicas de banco ou Uvicorn. |
| Dados | PostgreSQL 17 com pgvector, banco de controle e bases distintas por empresa e canal. Disco persistente para banco, diário e publicação. Cópia externa em outro fornecedor. | Separar credenciais de migração e operação. Exercitar isolamento, restauração e integridade. Configurar cifragem de disco e chaves de recuperação fora do host, verificar suporte antes de contratar. |
| Inteligência | Manter Arquitetura C. Os Lunas rodam por API. MiniLM quantizado roda em CPU para a memória. Sem GPU dedicada. | Validar versão, arquivos, busca semântica, consulta do catálogo vigente, auditoria e custo por atendimento. Sinalizar degradação da busca. |
| Operação | Manter YCloud em coexistência, a autoridade externa da instalação e um emissor por canal. Até a virada, a recepção confirma no Salon Soft. Depois, a Agenda da Lívia é a única agenda oficial do RJ ([D30](decisoes.md)). | Uma mensagem no celular interrompe a automação quando detectada. Em falha de sincronização, pausar e conferir manualmente. Nenhuma confirmação autônoma na agenda externa. |

O Mac fica para desenvolvimento e testes. O ambiente de homologação usa dados sintéticos, credenciais próprias e saídas capturadas. Produção, homologação e prévias do site não compartilham banco, cópias comerciais nem autorização de saída. Uma VPS única é ponto de falha. A continuidade inicial é pelo celular, com restauração ensaiada. Evitar prometer alta disponibilidade.

## O que precisa mudar no código antes da hospedagem

| Evidência na revisão examinada | Resultado que o executor precisa provar |
| --- | --- |
| [Painel](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/app.py#L180-L210) valida Host e Origin contra HTTP local. [Serviço do canal](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/operation.py#L16-L41) sobe separadamente. | Origem HTTPS exata e configurável. Respeitar a fronteira do proxy, manter validação de origem e não confiar em cabeçalhos arbitrários. Testar app, webhook e saúde local sem enfraquecer a proteção. |
| [Identidade](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/identity.py#L215-L278) usa limite global por processo, sessão de oito horas e recuperação em arquivo local. | Convite e recuperação por e-mail verificado, código de uso único, expiração, revogação de sessões, limites por conta e origem. Evitar código em URL ou log. Seguir [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). Não distribuir a conta administrativa. |
| [Compose](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/compose.continuous.yaml), [Dockerfile](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/infra/livia/Dockerfile) e [restauração](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/infra/livia/rehearse.sh) não reproduzem o [ambiente de memória da CI](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/.github/workflows/telnyx-offline.yml#L129-L140). | Mesma imagem PostgreSQL 17 com pgvector compatível na execução e na restauração. A CI usa 0.8.2. Incluir dependências e [modelo ONNX verificado](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/embeddings.py). Provar `semantic=true` e recuperação correta de episódio inédito após reinstalação. |
| [Banco](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/cluster.py#L10-L94) pressupõe rede local, cria papéis e bancos como postgres. [Saúde](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/infra/livia/health.py) também usa acesso administrativo. | Separar provisionamento privilegiado da execução e da sonda. Remover credencial administrativa permanente do serviço público. Se o banco sair do host, usar rede privada, TLS verificado e testar permissões e migrações. |
| [Trava de instalação](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/app.py#L63-L66), [credenciais por canal](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/gateway.py#L291-L315) e [verificação de entradas](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/gateway.py#L376-L446). | Um escritor. Nada de levantar a nova versão em paralelo com autorização de envio. Demonstrar duas empresas com chaves, assinaturas, números, escopos, orçamentos e recibos independentes. Colisões bloqueiam os dois lados. |
| [Selo de integridade](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/ycloud.py#L49-L68) percorre tabelas e [é recalculado nas transações](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/ycloud.py#L187-L225). O gateway verifica os validadores configurados. | Medir com histórico crescente, fila no mesmo salão e concorrência entre salões. Se necessário, propor otimização com prova de integridade equivalente. Não remover a proteção para bater uma meta. |
| [Cópia fria](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/infra/livia/backup.sh) para o painel, exporta SQL e arquivos e deixa o serviço parado. | Implementar recuperação consistente, cifrada e monitorada. Medir atraso e restaurar em ambiente sem saída. O script isolado não serve como rotina contínua. |

## Como crescer

1. **RJ.** Fazer a prova funcional, a de carga e a de recuperação. Uma imagem versionada, um conjunto de configurações privadas e uma instalação. Sem serviços de fila adicionais até aparecer necessidade medida.
2. **Segunda empresa até dez.** Cadastro assistido, mesma versão do produto, rotas e segredos por empresa. Antes da segunda empresa, provar as permissões do fornecedor para operar contas de terceiros, a coexistência e o isolamento de credenciais. Validar se há chaves independentes ou se é necessário um adaptador de parceiro auditado. Impedir que consumo ou pausa de uma empresa derrube outra. Manter uma empresa em um único grupo de servidores.
3. **Cinquenta e cem.** Repetir grupos com uma aplicação e um cluster por grupo, automação de instalação, migração por lote, catálogo de versões e responsável por incidentes. Distribuir por carga e risco. Testar falha de um grupo sem perder os demais. Antes da expansão, comparar banco gerenciado e reserva de capacidade para recuperação. Identidade de clientes precisa de um fluxo próprio, com autenticação forte, sem depender do limite gratuito de usuários internos.

Com uma instalação e uma conexão de WhatsApp por empresa, o desenho atual implica cerca de **1 + 2N bancos de aplicação** e **2N sessões persistentes** com todos os canais prontos, além das temporárias. Dez empresas dão 21 bancos e cerca de 20 sessões. Concentrar cem daria 201 bancos e cerca de 200 sessões. Medir em `pg_stat_activity`, incluindo reinício e migração. Não colocar um pool por transação no caminho de sessões com travas antes de provar compatibilidade. Ver [ADR 0035](../decisions/0035-livia-pg.md) e [0036](../decisions/0036-livia-channels.md).

## O que falta decidir

- **Proprietário** · data do gasto, domínio, titular responsável, teto por fornecedor e responsáveis de plantão. Comparar custos no fechamento. Confirmar suporte a Docker, CPU, volume, renovação e recuperação do acesso administrativo.
- **Operação e responsável pelos dados** · documentar finalidade, necessidade, acesso, retenção, correção e exclusão por campo. Limitar o envio ao modelo ao mínimo útil. Evitar dados de saúde no cadastro automático. Mapear fornecedores e subprocessadores, inclusive trânsito fora do Brasil. Hospedagem local por si só não resolve essa análise. Ver [ANPD sobre transferências internacionais](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024).
- **Orquestração** · revisar a ponta da #49, confrontar as provas independentes, conferir preços e autorização. Registrar escolha estrutural em ADR quando decidida. Não tratar esta proposta como ordem ao executor.
- **Executor, em futura missão** · entregar imagem reproduzível, roteiro de recuperação, medições e acesso de homologação. O site institucional pode avançar em paralelo e não precisa atrasar a prova privada da recepção.
