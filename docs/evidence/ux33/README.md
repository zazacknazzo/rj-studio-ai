# Lívia · revisão de produto da #33

**Em homologação no Mac, aguardando auditoria e aceite visual.** A aplicação de [4002530](https://github.com/zazacknazzo/rj-studio-ai/tree/40025304d478bce94c3d2620663c48c39428d876/preview/pilot) e a versão desta branch foram abertas com empresas, contatos e serviços fictícios. Os horários e as esperas avançam. As capturas de telas operacionais usam respostas de teste. Não demonstram disponibilidade de um provedor.

[Diagnóstico antes da implementação](CP0.md) · [Como continuar](../../handoffs/TICKET-33.md) · [Ordem e complemento](https://github.com/zazacknazzo/rj-studio-ai/issues/33#issuecomment-7890956086)

## Aceite em cinco minutos

Abra **Lívia - Homologação** na pasta de entrega deste Mac e escolha **Atendimento e gestão**. Use só dados fictícios. O painel e a caixa usam a mesma sessão e o mesmo adaptador de ensaio da #31. Mantenha o atalho na pasta original. A galeria local Comparativo-Livia.html funciona sem servidor e permite ampliar cada captura.

| Tempo | Tarefa | Sinal de que deu certo |
| --- | --- | --- |
| 0–1 min | Confira a empresa no Início e abra quem espera há mais tempo. | Aurora aparece em demonstração, sem envio pelo WhatsApp. Na massa inicial, a primeira pendência termina em 0108. O nome deve coincidir com o da conversa aberta. |
| 1–2 min | Leia a última mensagem, assuma e digite uma resposta. Pressione Enter. Cancele e abra a revisão de novo. | A revisão mostra contato, empresa e texto. A mensagem continua no campo ao cancelar. Só confirme a simulação. |
| 2–3 min | Resolva a pendência. Confira o contador e devolva à Lívia. | Resolver mantém a pausa. Ao devolver, somente mensagens novas voltam para a Lívia. |
| 3–4 min | Em Personalidade, compare respostas e mude o tom. Em Conhecimento, procure “preço consultoria” e edite o preço da consultoria de estilo. | A orientação e as condições continuam no formulário. Aplique ao rascunho. O conteúdo em uso ainda é o anterior. |
| 4–5 min | Abra a revisão da publicação. Confira tom e preço, use Alterar e volte ao campo. Cancele a publicação. | A revisão mostra as duas áreas, os valores anteriores e os novos. A correção preserva o restante do rascunho. |

**Leitura.** Reabra como Somente leitura. Consulte uma conversa e os assuntos da empresa. Não há envio, controle de atendimento ou publicação. **Gestão.** Em Atendimento e gestão, verifique Histórico, Conexões, permissões e orçamento. Pausar a empresa é diferente de assumir um contato. A pausa geral de produção fica fora do ensaio local. Confira a captura controlada abaixo. **Administração.** Em uma janela separada, consulte empresas e acessos. Não altere o acesso das contas de teste usadas pelo atalho. Esses perfis correspondem às permissões existentes. Outra atendente abre uma segunda sessão fictícia.

## Antes e depois

A leitura é da esquerda para a direita. As comparações de desktop partem de 1366 px e as de celular, de 390 px. A galeria no Mac inclui também as telas finais em 820 e 320 px.

### Ensinar o atendimento

O tom agora pode ser avaliado pela mesma pergunta em duas respostas ilustrativas. No celular a comparação fica junto aos ajustes. Expressões a evitar e exemplos ficam disponíveis conforme a necessidade. Nenhuma chamada de modelo é feita para ilustrar o tom.

![Personalidade antes e depois, com comparação de tons](personalidade.jpg)

Serviço, preço e condições ficam próximos quando compartilham assunto. A edição mantém os registros independentes e o formato original. A busca aceita palavras fora de ordem e sem acento. A barra de publicação só ocupa espaço quando há mudanças. Não inferimos relação entre assuntos por semelhança de nome.

![Conhecimento no desktop antes e depois](conhecimento.jpg)

![Conhecimento no celular antes e depois](informacoes.jpg)

A confirmação conjunta torna a abrangência da publicação visível, permite corrigir cada campo e mostra o que muda. O histórico também trata as duas áreas juntas.

![Revisão da alteração simultânea de tom e preço](revisao.jpg)

### Atender

O Início consulta a mesma fila da recepção e abre a maior espera. Uma pausa individual continua possível depois de resolver. Por isso o número de pendências vem da fila e não do total com a equipe. A captura antiga do Início lia outra simulação local. Essa diferença não indica perda de mensagens na instalação ativa.

![Início antes e depois com o acesso à maior espera](inicio.jpg)

A navegação se mantém entre fila, conversa e painel. Motivo desconhecido pede leitura do histórico. As atualizações preservam texto, seleção e posição de leitura. A sugestão desta captura é ilustrativa do ensaio. Na operação, só aparece a sugestão efetivamente autorizada.

![Pendências antes e depois no celular](pendencias.jpg)

![Resposta e sugestão antes e depois no celular](resposta.jpg)

### Entrar e administrar

O aviso de demonstração acompanha o contexto. A recuperação explica quem fornece o código e sua validade de 15 minutos. Minha conta identifica a empresa e o acesso. A administração continua separada da recepção. Os formulários explicam o que corrigir e o efeito de restringir um acesso.

![Entrada de demonstração no celular, antes e depois](acesso.jpg)

### Operar com segurança

Estas duas imagens mostram o painel existente com estado operacional **interceptado**. A empresa, o orçamento e o canal são fictícios. O estado confirmado distingue restrição de contato, pausa, indisponibilidade, limite e confirmação pendente. A reserva em reais pode diferir do gasto final. Não calculamos uma cobrança sem evidência.

![Diálogo de pausa da empresa com escopo e consequência](pausa.jpg)

![Entrega incerta com orientação para conferir a conversa](incerta.jpg)

## Como chegamos à revisão

As decisões de marca e componentes ficaram centralizadas. Houve revisões independentes de produto e texto em pt-BR, mobile e acessibilidade, engenharia de interface e movimento, qualidade, concorrência e segurança. Depois da primeira implementação, as capturas motivaram uma segunda rodada de ajustes.

| Evidência da crítica | Refinamento verificado |
| --- | --- |
| O menu do tablet quebrava a última letra de Pendências. Em 320 px, Adicionar e a busca competiam com o título. | Ajustamos os espaços, preservamos o verbo inteiro e encurtamos o texto da busca. |
| A edição de duas informações do mesmo assunto deixava dúvida sobre qual seria removida. Ao voltar da revisão, o foco escapava para o título. | Identificamos a categoria na confirmação e devolvemos o foco ao campo escolhido. |
| A barra fixa cobria parte do editor em janelas baixas. | A barra entra no fluxo quando falta altura. Testamos escrita e acesso por rolagem com altura de 448 px. |
| A fila podia exibir dados da navegação anterior. O controle de conversa podia crescer após tocar no aviso e deixar 27 px fora da área visível. | Atualizamos a fila na volta. Reposicionamos o fim só quando a pessoa escolhe chegar à última mensagem. A distância final foi zero nas 15 repetições. |
| Um diálogo foi capturado no meio da transição. | A captura definitiva aguarda a animação e conserva o tamanho da janela. O ensaio de corrida com a pausa continua passando. |

## Referências e ferramentas

As referências complementam a [direção de produto](https://github.com/zazacknazzo/rj-studio-ai/issues/33#issuecomment-7890956086). O material local do [OpenAI Product Design Audit](https://github.com/openai/plugins/blob/main/plugins/product-design/skills/audit/SKILL.md) orientou o registro das telas antes do diagnóstico. Usamos o [Playwright](https://github.com/microsoft/playwright) 1.66.1 já previsto no projeto e axe-core 4.14.1 no ambiente de testes. As demais skills priorizadas estavam ausentes do catálogo ativo. Consultamos os guias de origem sem instalar pacotes de skills, registrar hooks ou importar componentes.

| Fonte consultada | Aplicação e opção descartada |
| --- | --- |
| [Impeccable](https://github.com/pbakaus/impeccable) e [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Crítica de hierarquia, densidade e telas extremas. Conservamos a composição e o verde da #31, sem aplicar tema gerado. |
| [UX Writing](https://github.com/content-designer/ux-writing-skill) e [ANA](https://www.gov.br/ana/pt-br/acesso-a-informacao/acoes-e-programas/linguagemsimples/Materiais/ls-interfaces-digitais-01.pdf) | Ações com verbo, erro com saída e texto orientado à tarefa. Os diagnósticos de suporte ficam fora da interface comum. |
| [Emil Design Engineering](https://github.com/emilkowalski/skills/blob/main/skills/emil-design-eng/SKILL.md), [Make Interfaces Feel Better](https://github.com/jakubkrehel/make-interfaces-feel-better/blob/main/skills/make-interfaces-feel-better/SKILL.md) e [Carbon](https://carbondesignsystem.com/building-blocks/foundations/motion/overview/) | Primitivas em design.css, SVGs existentes, foco, números tabulares e movimentos curtos. Pressão 90 ms, sugestão 110 ms, balão 150 ms, diálogo 180 ms, até 4 px. Movimento reduzido em CSS e JS. Sem biblioteca ou repetição do efeito no histórico. |
| [Vercel Web Design Guidelines](https://github.com/vercel-labs/web-interface-guidelines/blob/434b7f91364665f2f733b310ec54809bf8f37937/command.md), [Web Quality Skills](https://github.com/addyosmani/web-quality-skills) e [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance-src) | Teclado, contraste, posições de leitura, custos de atualização e HTML nativo. Mantidos CSS separados por superfície, ativos locais e CSP. Não adotamos um framework, uma pontuação de SEO ou integrações de auditoria remotas. |
| [Linear](https://linear.app/docs/triage), [Front](https://help.front.com/en/articles/2403) e [WhatsApp](https://about.fb.com/news/2024/04/whatsapp-chat-filters/) | Prioridade verificável, atenção à colisão de atendentes, lista filtrável e histórico contínuo. Sem presença inventada ou envio em um clique. |
| [Intercom Fin](https://www.intercom.com/help/en/articles/13177409-customize-fin-ai-agent-tone-of-voice-and-answer-length), [Intercom Knowledge](https://www.intercom.com/help/en/articles/9357912-knowledge-explained) e [Notion](https://www.notion.com/help/views-filters-and-sorts) | Tom ilustrativo e organização por assunto, sem novo catálogo setorial ou mudança da inteligência comercial. |
| [Primer](https://primer.style/product/ui-patterns/saving/), [GOV.UK](https://design-system.service.gov.uk/patterns/check-answers/) e [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Resumo das mudanças, volta ao campo e foco legível. Preservamos revisão explícita antes de publicar e enviar. |

Nenhum código, imagem ou fonte desses produtos foi incorporado. Sem dependência nova em produção ou serviço de avaliação de telas. O custo adicional local está nas capturas e testes. A separação das variáveis visuais evita carregar o CSS inteiro do painel na caixa de entrada.

## O que foi verificado

**Ensaio técnico sem participante da recepção.** Os tempos são de automação local. Para avaliar compreensão e esforço, ainda é preciso observar uma pessoa da operação usando o roteiro sem ajuda.

| Ensaio | Resultado observado |
| --- | --- |
| [Regressões](regressao.json) | 530 testes selecionados passaram em rodadas ao longo da branch. Foram 79 com PostgreSQL, 397 de Python sem integração externa, 20 da ponte com o Worker, 32 do Worker e 2 de modelo simulado. Duas empresas, operador, segundo atendente, leitura e administração. Cobertura de concorrência, destinatário restrito, reconciliação, selos e isolamento. O servidor testado tem o mesmo hash do arquivo em CP3. |
| [Jornada](../../../checks/livia/product.cjs) | Em massa nova, da fila à devolução em 4,975 s, incluindo cancelar a revisão e conferir o texto. Edição de tom e preço, falha de publicação simulada, correção, conflito de edição, expiração e ausência de dados residuais em 1366, 820, 390 e 320 nos dois motores. A falha 503 foi injetada nos dois. O Chromium repetiu a publicação local, o WebKit verificou o conflito 409. A suíte de conta e painel passou em 1366 e 390 com criação, intervenção, restauração e recuperação. |
| [Controles da empresa](controles.json) | [13 cenários](../../../checks/livia/guarded-controls.cjs), 41 requisições de API respondidas pelo ensaio, incluindo três comandos com revisão conferida. Só 18 GET de recursos locais chegaram ao servidor. Uma mudança durante a confirmação impediu aplicar o comando antigo. Conferidos aviso, bloqueio, indisponibilidade, leitor e limites. |
| Resposta humana | API de ensaio na tela com destino e conteúdo nos quatro tamanhos. Enter abriu revisão. A confirmação perdida manteve texto, aviso e bloqueio após recarregar em 320 e 1366. Ao chegar nova mensagem durante a leitura, seleção e rascunho permaneceram. Reconexão preservou o texto. O ensaio não atesta entrega ao provedor. |
| [Matriz de acessibilidade](acessibilidade.json) | Chromium 160 e WebKit 27.2 em 1366 × 836, 820 × 1024, 390 × 844, 320 × 690, 683 × 418 e 410 × 512. 430 estados com axe-core A/AA, 1.228 Tab, 288 com redução de movimento. Sem violações automáticas ou estouro horizontal observado. Também conferidos nomes, papéis, foco e Escape. |
| [Após correção do foco](foco.json) e [teclado](teclado.json) | O primeiro percurso do CP3 marcou três amostras parcialmente visíveis. Repetimos 100 estados em 320 e 683 nos dois motores após o ajuste. Zero amostra parcialmente visível, 280 Tab. Estratégia, barra de revisão e confirmação alcançáveis em 320 e 390 com altura 448. Compositor visível em 390 × 448. Ações frequentes visam 44 × 44 px. A referência a Conhecimento dentro de uma frase é um link de texto. |
| Contraste e revisão visual | Menor contraste dos pares de texto sobre fundos planos amostrados de 5,25 para 1. Há verificações inconclusivas de contraste do axe, inclusive no relatório. Não extrapolar para todos os pixels, antialiasing, ícones ou controles nativos. Inspeção das capturas antes e depois, além de amostras de diálogos, foco e estados de falha. |

### Tempos e sessão aberta

[Leituras em milissegundos e memória](tempos.json). Na mesma empresa, digitamos “consultoria” e abrimos o preço de R$ 120. Três amostras do preenchimento da busca à exibição do campo na base foram 63, 54 e 28 ms e na revisão foram 45, 30 e 27 ms. Seis execuções concluídas. Na base era preciso distinguir linhas pelo nome da categoria. Agora é possível consultar o serviço e o preço no mesmo assunto. O tamanho da amostra e a automação não permitem inferir ganho de produtividade.

- A digitação custou 0,1 ms no percentil 95 de 200 eventos síncronos. A filtragem da caixa levou 286 ms com o atraso de busca incluído. Seis trocas de conversa levaram de 98 a 116 ms.
- Em cinco amostras por motor, as medianas para o aviso de três mensagens e para o balão ao fim foram 19,79 e 16,38 ms no Chromium e 33,23 e 30,59 ms no WebKit. Do fornecimento da resposta interceptada ao segundo quadro após observar o elemento visível. Exclui espera da consulta, servidor e término da animação.
- Em 124 s no Chromium, 22 consultas com o rascunho aberto. Após coleta de memória, 1.224 nós e 56 ouvintes antes e depois. Variação de 4.676 bytes no heap. Nenhuma tarefa longa registrada nesta amostra. Isso não exclui crescimento ao longo de um turno de trabalho.

### Falhas encontradas, limites e reversão

- Uma captura intermediária ocorreu durante carregamento e um ensaio de login excedeu o tempo sob carga. Esperamos o estado correto e repetimos com os motores em sequência. A primeira passagem integrada falhou no retorno de foco. Após a correção a jornada completa passou em massa nova. O teste de confirmação perdida inicialmente repetiu texto idêntico, corretamente bloqueado. Cada cenário passou a usar texto próprio.
- A redução da janela à metade aproxima a geometria do zoom de 200%. Altura reduzida aproxima o espaço deixado pelo teclado. Sem VoiceOver ativo, zoom nativo, aparelho físico, teste com empresária, carga de horas nem certificação de acessibilidade. Não rodamos a suíte histórica completa, Docker ou corte de ambiente.
- PostgreSQL de testes exclusivo, sem gateway, destino real, credenciais de cliente, modelo pago ou mudança da autorização. Nenhum envio de mensagem externo. O npm fez uma consulta GET de versão durante a preparação. Repetições com o notificador desligado. A restrição de rede dos ensaios ocorre por aplicação e processo, sem alegação de isolamento do sistema operacional.
- Para interromper a revisão, feche as janelas de teste e encerre apenas o processo da demonstração e o PostgreSQL exclusivo após verificar processo, porta e diretório. A instalação operacional não foi alterada. Para comparar ou voltar à implementação anterior, use outro worktree descartável na base 4002530 com seu próprio conjunto de testes. Não há migração. Não restaure bancos operacionais, não reaplique respostas e não altere comprovantes, selos, limites ou fila. Sem reescrever a branch. Qualquer integração ou eventual reversão de uma integração exige nova autorização.
- Continuam pendentes a revisão independente do orquestrador e o aceite visual do proprietário. AUD-01 permanece aberto e AR-02 restrito. #29 e #32 continuam adiadas. Nenhuma incorporação da #30.
