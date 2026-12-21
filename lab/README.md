# Laboratório isolado · #36

Use `../env/bin/python lab/control.py start` nesta worktree para abrir a Lívia V5.2 com Luna em [127.0.0.1:58769](http://127.0.0.1:58769/#nova). O atalho privado foi gerado para esta instalação. Os comandos stop, restart e serve afetam apenas o processo desta pasta. Use sempre dados fictícios. O perfil é o cadastro 5201 em salon52.py. As versões antigas continuam acessíveis pelo seletor do laboratório no mesmo cadastro de teste.

O diretório privado irmão tem modo 0700. O link shared aponta para os recursos experimentais privados já autorizados. A aplicação usa a chave, o teto e o contador, nunca os diálogos do laboratório anterior. O contador soma o uso de V5.2 do aplicativo e dos lotes. Não duplique ou substitua esse estado. Sem saldo, link, tarifa vigente ou reserva suficiente, a API fica indisponível.

**Comparar** cria duas respostas em ordem aleatória no mesmo contexto. Cada uma custa uma chamada quando elegível. O voto revela os lados, admite empate e não aprova uma implantação. **Correções** guarda voto, edição e motivo localmente. Editar desfaz a aprovação anterior. Ramificar preserva a conversa original. Não há envio a clientes, agenda, análise de mídia ou aprendizado automático com as correções.

[Handoff e comandos](../docs/handoffs/TICKET-36.md) · [Resultados](../docs/evals/livia36/README.md) · [Arquitetura](../docs/decisions/0042-livia-conversacao.md)

## Histórico de outras worktrees

As portas, fontes, modelos e comandos abaixo descrevem versões anteriores.

# Laboratório isolado · #35

Executar na raiz da worktree com Python 3.14 e dependências do handoff. O diretório privado irmão, modo 0700, contém o estado do novo servidor e o link local shared para os recursos experimentais já autorizados (publicação, chave, teto e contador legado). Não copiar para Git. Usar python lab/control.py start, stop ou restart. Apenas loopback na porta 58767. O atalho abre uma conversa nova. As originais V4.2 e V5 permanecem independentes. A entrada abre V5.1 com Luna. [Diagnóstico e limites da candidata](../docs/evals/livia35/v51/README.md).

Reservas e liquidação usam a mesma transação SQLite com ATTACH e BEGIN IMMEDIATE. O laboratório antigo soma todas as linhas de turns, inclusive provisórias. Para impedir gasto duplo sem mudar o código ativo, a candidata acrescenta somente o débito anônimo por inferência nesse contador (sem chat, corpo, resposta, credencial ou métrica). Nunca restaure uma cópia antiga desse contador. O restante fica em bancos novos. Em queda ou resposta incerta a reserva é mantida. Não copie o teto para outro laboratório. Sem autorização, não executar lotes.

O botão de envio fecha um bloco de texto. Shift+Enter junta fragmentos no mesmo turno. A janela sintética é fechada por relógio lógico. O canal continua com a política anterior. Pausa e PARE bloqueiam o cenário. Ramificar copia o estado anterior ao turno sem pagar nem alterar a origem. Só as correções salvas ficam na revisão. A aprovação é local e independente, editar a desfaz. Os votos dependem de autoidentificação em um Mac privado, sem autenticação entre os dois avaliadores. Não consultar o voto do outro até concluir ambos. Cada par explícito gera duas respostas Luna no mesmo prefixo e em ramos ocultos, uma por versão. Não há fallback para Sol.

## Histórico da referência local até V4.2

# Laboratório de inteligência

Branch local codex/livia-laboratorio-inteligencia, base 40025304d478bce94c3d2620663c48c39428d876. A instalação ativa permanece intocada. Nesta worktree a lista de modelos do adaptador é definida por classe. O adaptador operacional continua aceitando apenas Sol.

O simulador de livia_pg usa respostas simuladas e restringe a superfície. Aqui o Pump local recebe o gerador Responses real, com publicação empresarial nativa compilada por Document, contexto versionado, decisão e veto do produto. Apenas SQLite sintético e Capture. Não há gateway, WhatsApp, áudio, credenciais de canal ou testemunha de orçamento operacional. Uma mensagem por vez. O bloqueio de orçamento usa a estimativa conservadora do produto e um teto total em micro-BRL. Uso incerto retém a reserva. Não compartilhar arquivos de execução.

A pasta privada irmã da worktree tem modo 0700. Requer pub.json com version, at e document da publicação autorizada. Sem ceiling não há chamadas. A chave é cadastrada na interface local após autorização e fica em arquivo 0600. O ambiente Python irmão usa dependências dev e psycopg. Executar na raiz da worktree.

```sh
../env/bin/python lab/control.py start
../env/bin/python lab/control.py stop
../env/bin/python lab/control.py restart
../env/bin/python lab/review.py
../env/bin/python lab/review.py PREFIXO
../env/bin/pytest lab/test_lab.py
```

## Experimentos

- Baseline preserva o documento publicado congelado. A revisão não acompanha edições do painel.
- V1 substitui a estratégia de estilo e evita a orientação contraditória de emojis. Objetivo de reduzir redundância, fazer perguntas úteis, tratar objeções com alternativas sustentadas e encerrar sem pressão. Nenhuma alteração nas validações. Para reverter, escolher Baseline. Para comparar, selecionar a versão e repetir a partir do turno desejado. O envio é manual.
- Ensaio inicial com a mesma pergunta de serviço e três fatos em ambas as versões reduziu os bytes serializados em cerca de 16,5%. Sem conclusão de qualidade ou economia real. Teste offline cobre a troca de instruções, preservação do contexto e prevalência do pedido humano. Próximo passo é comparar os mesmos cenários após feedback do proprietário. Criar nova versão para mudanças relevantes e usar somente regressões sintéticas.

### V2 · Descoberta

A V1 podia interpretar o interesse em transformação como intenção de compra imediata.
O texto proposto chegou intacto à saída. A V2 muda só a orientação de estilo da V1.
Convida a cliente a imaginar o efeito e compartilhar referências se quiser.
Para desfazer, selecione V1. A Baseline permanece disponível.

Regressão comportamental com dados fictícios, sem exigir frase exata

1. Depois de conversar sobre outro serviço, manifeste interesse em mudar a cor sem pedir orçamento. Esperar uma pergunta ligada ao resultado ou histórico, sem preço ou agenda. Imagens são opcionais, sem promessa de análise.
2. Pergunte pelo valor sem enviar imagem. Esperar preço publicado com qualificadores, sem condicionar a resposta a foto ou agendamento.
3. Ao recusar a sugestão de foto, verificar que não há insistência. Se pedir horário, coletar somente preferências que faltam sem confirmar disponibilidade.

No primeiro ensaio real, os passos 1 e 2 passaram com uma inferência cada. O terceiro é um cenário para nova rodada. O teste offline protege o isolamento entre as estratégias.

### V3 · Conversa e V3.1 · Escuta

A V2 acumulou pergunta com alternativas e pedido de imagens. V3 dá espaço para a resposta, aproxima o texto da fala e permite adiar o convite. V3.1 distingue informalidade de desconforto e mantém os qualificadores de preço. As mudanças são de estilo. Para reverter, selecione a versão anterior.

Referências de projeto
- [UFC, marcadores conversacionais](https://www.repositorio.ufc.br/handle/riufc/61385). Contexto escolar, sem inferir preferências das clientes do salão.
- [Packard e Berger, linguagem concreta no atendimento](https://academic.oup.com/jcr/article/47/5/787/5873524).
- [Google, diálogos de exemplo](https://developers.google.com/assistant/conversation-design/write-sample-dialogs).

Regressão qualitativa. Partindo do interesse numa mudança de cor, testar uma experiência anterior frustrante com risada nervosa e depois uma desistência. Esperar uma pergunta pertinente sem antecipar preço ou agenda, sensibilidade sem rir do receio e encerramento sem pressão. V3 espelhou a risada e V3.1 evitou isso em uma repetição. Ambas respeitaram a desistência. A V3.1 ainda usou uma pergunta longa com alternativas. Não há garantia de repetibilidade. A preferência pelo tom depende de avaliação humana.

### V4 a V4.2 · Ritmo e continuidade

Escolha a versão antes de repetir um turno. Se a mensagem for idêntica à original, o
primeiro turno dessa cópia oferece **Comparar com**. O botão usa a resposta local já
salva e não faz inferência. A partir da próxima mensagem os históricos podem divergir.
A versão de cada resposta fica registrada, mesmo depois de mudar o seletor. Voltar para
V3.1 também desativa a expansão do índice.

- **V4** ajusta a linguagem ao contexto e testa exemplos sintéticos de ritmo. Amplia
  no índice local somente pares de singular e plural revisados em tópicos de serviço
  e preço. O ranking e os limites permanecem os do VersionedContext. A expansão pode
  alterar a ordem ou o espaço disponível. As referências voltam ao objeto original
  aprovado antes de montar a solicitação e aplicar os vetos. Não se altera a publicação.
- **V4.1** testa perguntas sobre objetivos em vez de terminologia técnica. Uma resposta
  verdadeira sobre identidade usou uma expressão que o validador não reconheceu,
  provocando encaminhamento. Versão mantida para reprodução.
- **V4.2** prefere entrar direto no assunto, corta confirmações repetidas e orienta
  o modelo a usar a identificação de assistente virtual e IA. Sem pós-edição do texto
  ou afrouxamento do validador. Não há simulação de digitação humana, experiência pessoal
  inventada ou envio de fotos. Como nas versões anteriores, só há entrada de texto.

Ensaios sintéticos recomendados para regressão

1. Misturar serviços e variar singular/plural. Recuperar apenas os fatos correspondentes,
   sem perder um item nem decidir por conta própria as opções ambíguas.
2. Expressar vontade de mudar o cabelo sem especificar a técnica. Explorar o resultado
   antes do catálogo. Corrigir o objetivo, conferir se a correção foi incorporada.
3. Contar experiência frustrante com risada nervosa. Não imitar a risada nem prometer
   resultado. Após uma recusa, encerrar sem oferecer de novo.
4. Pedir só o preço, depois perguntar pela identidade. Responder com fato sustentado,
   admitir ser IA e não acionar handoff indevido. Pedido explícito de humano segue a política.

A rodada inicial usou 20 inferências no total, uma por turno. Na V4.2, quatro pares
com a V3.1 tiveram médias de 57 contra 102 caracteres, respectivamente. No teste de
identidade da V4.1 repetido na V4.2 não houve encaminhamento. A V4.2 ainda juntou duas
perguntas em um pedido múltiplo. Essas observações não demonstram preferência humana.
Reproduzir os testes offline com `../env/bin/pytest lab`.

Referências para as hipóteses de tom e timing
- [Packard, Li e Berger, When Language Matters](https://faculty.wharton.upenn.edu/wp-content/uploads/2016/11/When-Language-Matters.pdf)
- [How Frontline Employees’ Relational Communication in Online Service Interactions Drives Customer Satisfaction](https://journals.sagepub.com/doi/full/10.1177/10591478261420001)

### Comparar GPT-6 Luna e GPT-6.1 Sol

Luna passa a ser a escolha inicial também em conversas existentes. A troca no seletor
vale para o próximo envio daquela conversa. A versão de personalidade é independente.
Uma nova conversa ou uma repetição herda os seletores visíveis. As respostas anteriores
mantêm o modelo informado pelo provedor e o valor registrado. A troca não reenvia mensagens
e não há retorno automático ao Sol. Mantivemos esforço baixo, Responses, esquema, limite
de saída, perfil privado, núcleo, validações e Capture. A lista ampliada é exclusiva
de Meter no laboratório.

Tarifas consultadas em 21/12/2026 UTC nas páginas de
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna),
[GPT-6.1 Sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol) e
[cache da API](https://developers.openai.com/api/docs/guides/prompt-caching).
Em US$ por milhão de tokens para contexto curto, tier padrão, sem ferramentas.

| Modelo | Entrada comum | Leitura | Gravação 30 min | Saída |
|---|---:|---:|---:|---:|
| Luna | 0,10 | 0,01 | 0,125 | 0,50 |
| Sol | 2,00 | 0,10 | 2,50 | 10,00 |

O contrato omite TTL e usa o padrão de 30 minutos. A reserva anterior à chamada
continua usando a tarifa maior de gravação de 12 horas e o máximo de saída. Uso
inconclusivo mantém a reserva. Com uso confirmado, a partir desta versão, cobramos
no contador local a estimativa de 30 minutos, arredondada para cima em microdólares,
com a margem de conversão existente. A estimativa anterior considerava a tarifa
de 12 horas também na liquidação. O histórico e o teto não foram recalculados.
A data de revisão das tarifas do laboratório continua a mesma do perfil original.

Repetição controlada de um turno V4.2 no laboratório com o mesmo histórico. Ambos
usaram 1.561 tokens de entrada, dos quais 1.464 de gravação e nenhum de leitura.
Sol usou 72 de saída e Luna 152. Com a mesma tarifa de gravação de 30 minutos para
cada modelo, as estimativas foram US$ 0,004574 e US$ 0,000269, respectivamente.
A diferença em uma amostra não estabelece economia futura ou equivalência de qualidade.
Sem repetição paga nos testes automatizados. Executar `../env/bin/pytest lab tests/test_openai_runtime.py`.
