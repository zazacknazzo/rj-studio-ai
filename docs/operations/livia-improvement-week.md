# Semana de aprimoramento da Lívia

Preparação técnica autorizada na revisão final da V1 de 06/12/2026. O console
privado existente mantém o mesmo pipeline e não envia mensagens de teste avulsas.
Esta preparação não publica uma nova personalidade nem amplia a audiência.

## Fluxo de revisão

1. Em **Inteligência**, edite Personalidade e Knowledge. Salvar cria um rascunho
   imutável; a versão publicada continua em uso. Exemplos orientam estilo e nunca
   aprovam preços, serviços ou condições comerciais.
2. Em **Versões**, selecione a versão a revisar e a base de comparação. O diff
   compara também duas versões históricas. Publicação exige revisão de fontes,
   aprovação explícita dos fatos modificados e revisão atual (CAS). Publicar ou
   restaurar uma versão publicada pausa a automação; conferir antes de retomar.
3. Em **Conversas**, confira entrega e abra **Fatos, intenção e versão**. No modo
   LLM, os fatos fornecidos ao modelo são referências candidatas, e a redação
   permanece sem certificação factual semântica. Uma referência declarada pelo
   modelo não prova que ele a utilizou fielmente. Mensagens manuais são da Equipe.
4. Use **Avaliar resposta** para registrar boa/ruim/correção, redação desejada e
   notas opcionais de 1 a 5 nos dez aspectos pedidos. Sem nota significa não
   avaliado/não aplicável, não zero. Avaliações não alteram Knowledge nem treinam
   automaticamente o modelo.
5. A avaliação congela a resposta, a entrada ainda disponível, a entrega, a trace
   com versões e até vinte mensagens anteriores visíveis no console. Esse recorte
   não é o prompt exato do modelo; o export informa o limite. Metadados ausentes
   em avaliações antigas continuam ausentes, sem versões inferidas.
6. **Exportar avaliações privadas** inclui todas as avaliações e notas.
   **Exportar casos de regressão** inclui aquelas com uma resposta desejada.
   Ambos incluem conteúdo privado da conversa. Antes de colocar um caso no
   GitHub ou compartilhá-lo, substitua todos os dados pessoais por dados fictícios,
   confira contexto/fatos/versões e defina uma expectativa observável. Exportar
   não executa avaliação nem transforma a correção em fato aprovado.

Os dez critérios são naturalidade, empatia, diagnóstico consultivo, persuasão
comercial, objeções, personalização, continuidade contextual, precisão factual,
próximo passo para avaliação/agendamento e transferência apropriada à equipe.
Compare casos equivalentes e versões fixadas; médias de conversas diferentes
não demonstram melhoria causal da personalidade.

## Proteção factual e limite do modo LLM

As instruções compartilhadas restringem fatos comerciais à Knowledge aprovada,
exigem preservar valores, negações, variantes e condições, distinguem exemplos
editoriais de fatos e proíbem confirmar vagas sem integração de agenda. O editor
retira a aprovação de fatos alterados e conserva snapshots para rollback.

O finalizador compartilhado acrescenta um veto mecânico limitado sem reescrever
respostas válidas: valores monetários reconhecidos precisam constar de fatos
selecionados e aprovados de preço/política; parcelas, percentuais e alguns meios
e condições de pagamento precisam de suporte equivalente. Confirmações
reconhecíveis de vaga, reserva ou pagamento executado são recusadas, pois a V1
não tem integração para executar essas ações. Garantias técnicas universais
reconhecíveis também são recusadas. O resultado inseguro ativa o handoff durável
existente, em vez de enviar a invenção. Referências declaradas pelo modelo não
autorizam valores; fatos pendentes, exemplos e histórico também não.

Os testes offline injetam preço inventado, vaga confirmada, parcelamento
inventado e garantia universal, e exigem veto no finalizador real. Testam também
redação natural com valores aprovados sem alteração de palavras. Não fazem
chamadas à OpenAI. A checagem é localizada em PT-BR e **não certifica
semanticamente texto livre**. Um valor aprovado atribuído ao serviço errado,
uma condição omitida, um serviço inventado sem número ou uma paráfrase ainda
desconhecida podem escapar. Uma frase negada como "o agendamento não está
confirmado" pode ser encaminhada conservadoramente. Essas limitações têm
fixtures explícitas, sem transformar ausência de veto em prova factual. A trace
e a interface continuam marcando redação LLM como não verificada semanticamente.

## Retenção das avaliações privadas

Pelo ADR 0004, a remoção de Messages é explícita (90 dias por padrão), sem
limpeza automática no boot. As cópias de contexto salvas nas avaliações ficam
no banco privado de inteligência e não são removidas por `purge-messages`.
Para inspecionar uma remoção dessas cópias, use o Python do ambiente instalado:

```sh
python -m rj_studio_ai.intelligence_review_cli purge-review-evidence \
  --database /caminho/privado/intelligence.db --scope ESCOPO_ATUAL \
  --before AAAA-MM-DD
```

O comando só mostra contagens. Acrescentar `--apply` remove logicamente entrada,
resposta e histórico copiados nas avaliações anteriores à data UTC indicada,
somente no escopo selecionado. Conserva notas, resposta ideal, avaliações e
versões para auditoria. Notas e respostas ideais também podem conter dados
pessoais: essa operação não é um purge completo, não modifica backups e não
substitui a revisão e remoção autorizada desses outros registros. Nenhuma
remoção de avaliações existentes foi executada pela revisão final.

Durante o aprimoramento supervisionado, marque precisão factual baixa e registre
a correção de toda violação. Use casos sintéticos correspondentes para comparar
as versões. Riscos técnicos e pedidos humanos continuam sujeitos aos controles
de handoff. Uma futura verificação semântica ou representação protegida de fatos
precisa preservar a liberdade de escrita e ter critérios próprios; esta revisão
não declara que esse problema foi resolvido nem volta a um catálogo de frases.
