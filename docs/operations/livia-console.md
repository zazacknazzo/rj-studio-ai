# Operação local da Lívia

Para continuar a preparação no Acer Windows10, usar o
[handoff do Acer](../handoffs/ACER-WINDOWS10-CONTINUE.md) e as fontes em
`scripts/windows/livia-acer-base/`. Essa base não ativa WhatsApp nem conclui24/7.

O console usa o backend, o adapter WAHA e o pipeline de resposta existentes.
Ele escuta somente em `http://127.0.0.1:8765`, no computador da operação. Não
exponha essa porta, o WAHA ou os bancos por túnel ou proxy público.

## Inicialização

Na instalação entregue ao proprietário, abrir **Lívia Operação.app** inicia o
console e abre uma sessão administrativa temporária no Chrome. O acesso diário
não exige terminal nem a senha do dashboard WAHA. Abrir o aplicativo nunca
ativa mensagens nem renova a janela autorizada.

Para instalar em outro checkout, usar Python com as dependências do projeto,
Colima/Docker e a configuração privada anterior (fora do Git):

```sh
scripts/livia-console --runtime-source /caminho/privado/preservado --browser chrome
```

O launcher utiliza `.venv`, `../venv` ou o executável informado por `LIVIA_PYTHON`.
Em um checkout novo, construir as imagens antes de abrir o console:

```sh
docker build -t rj-livia-waha-webjs:20261202 integrations/waha-webjs
docker build -f Dockerfile.b1 -t rj-livia-operations:20261202 .
```

As credenciais ficam no `.env.b1` privado. Não copiar esse arquivo para o Git.
O launcher envia a credencial somente ao endpoint local, obtém um código de uso
único e o navegador o remove da URL ao entrar. A sessão administrativa dura até
oito horas; reabrir o aplicativo fornece outro acesso quando necessário.

## Conexão e controles

1. Confirmar número esperado e modo. Teste privado limita a um contato; comercial
   supervisionado atende apenas conversas individuais iniciadas pelo Customer.
   Mudar de conta preserva registros anteriores em outro escopo, inicialmente
   pausado. Mudar somente o modo preserva o perfil conectado e o histórico.
2. Usar **Conectar WhatsApp** e escanear o QR pelo WhatsApp Business. O painel
   detecta a conexão e verifica a conta. O QR é autenticado, temporário e sem cache.
3. Usar **Testar conexão**. Identidade diferente da esperada impede ativação.
4. Autorizar explicitamente a janela limitada ou **Retomar janela já autorizada**.
   Reiniciar, reconectar ou abrir o aplicativo não renova prazo nem consumo.

**Pausar** mantém o pareamento. **Desconectar** para a sessão do provedor e mantém
o perfil. **Reconectar** fecha os controles antes de reiniciar. **Emergência**
revoga a janela: um envio já em trânsito pode concluir e continua registrado.

A exceção do ADR 0024 exige aceite específico da limitação de restauração
conjunta, além do risco de restrição do WAHA. Limites acumulados: 20 chamadas,
20 intenções, 500 mil tokens reservados e US$ 1 reservado, até uma hora por
autorização explícita. O custo mostrado é reserva conservadora; faturamento real
da OpenAI não foi reconciliado. AUD-01/AR-02 não estão resolvidos.

## Conversas e correções

**Conversas reais** mostra conteúdo, entrega, latência do modelo, intenção,
fatos finalizados e versões. Não mostra raciocínio interno. ACK entregue/lido é
distinto de aceitação pelo WAHA. Registros legados podem não ter metadados novos.

Pausar a conversa antes da resposta manual continua sendo o procedimento seguro,
pois echoes podem faltar. Mensagem manual observada também pausa aquela conversa;
um evento interno de protocolo sem texto não conta como intervenção humana.
**Retomar conversa** admite somente mensagens novas e não desfaz um handoff.
**Encerrar encaminhamento** exige a revisão explícita do episódio atual e
preserva pausas manuais. Mensagens suprimidas não são recuperadas por essas ações.

Se um envio ficar ambíguo, não reenviar. O painel pode **Verificar confirmação**
somente quando existe o recibo causal original autenticado. A confirmação é
conferida no provedor e no backend contra conta, destinatário, corpo e horário.
Sem esse recibo ou sem a mensagem nos últimos 100 registros do chat, o bloqueio
permanece; uma busca por texto semelhante não autoriza nova tentativa.

Avaliar respostas como boa/ruim/correção e registrar a resposta ideal prepara
candidatos de regressão. Exportações contêm dados das conversas: guardar de forma
privada. Feedback nunca altera automaticamente fatos confiáveis.

## Inteligência da Lívia

Em **Formulação das respostas**, a opção **Resposta livre pelo modelo** publica
o texto completo escolhido pelo modelo, usando cadastro e histórico como
referência. Não monta frases ou substitui o texto por perguntas automáticas.
Esse modo pode errar ou alucinar e não recebe validação factual determinística;
o proprietário aceitou esse risco expressamente em 02/12. As preferências para
agendamento ficam na conversa, sem formulário automático nem limite de perguntas;
nenhuma reserva/cancelamento/pagamento é executado. Pausas, opt-out, intervenção,
limites de uso e proteção de envio continuam vigentes. A opção de montagem
validada mantém o comportamento anterior. Salvar ainda exige publicação para
aplicar a preferência à próxima geração.

Editar fatos, disponibilidade, condições, personalidade e exemplos gera um
rascunho. Alterar fato aprovado retira sua aprovação. Salvar uma versão não a
publica. Revisar fontes e diferenças, selecionar fatos aprovados e publicar
explicitamente. A publicação pausa a automação; retomar apenas a janela vigente.

Os 22 fatos iniciais são preservados. Disponibilidade exige um fato da categoria
serviço aprovado, independentemente de um preço existir. Conhecimento técnico
exige validação prevista no schema. Dados contraditórios ou pendentes não entram
no contexto. A publicação utiliza uma revisão esperada para impedir sobrescrever
uma mudança concorrente. Rollback seleciona uma publicação anterior sem apagar
histórico. A versão fica fixada em cada geração; a próxima usa a atual.

A importação Tally recebe o export JSON com `questions` e `submissions` e produz
propostas com origem, campos em branco e conflitos. Não publica sozinha. A
instalação do proprietário já contém a importação revisada e a publicação v4,
com 40 fatos aprovados; esses dados privados não estão no repositório.

O agrupamento espera brevemente mensagens próximas, mantém cada original e
gera uma resposta por grupo. Fatos continuam no renderer validado. Uma tabela
simples de preços pode selecionar a célula exata do comprimento conhecido;
condições ou comprimento ambíguo mantêm o texto completo. Não há paráfrase factual
livre, confirmação de agenda sem integração nem análise de foto inexistente.

## Continuidade de 02/12: política local persistente

O diálogo de ativação também oferece uma política supervisionada local sem
expiração horária. Instalar o código não a autoriza. Antes de confirmar, revisar
conta, limites totais de chamadas/tokens/reserva em USD/intentos e o aceite
específico do risco de restauração conjunta. Os tetos incluem todo consumo
anterior: não são franquias novas. A reserva é uma estimativa conservadora da
tabela do projeto, não o valor faturado pela OpenAI.

O boot continua pausado e requer retomar a autorização vigente após verificar a
conta. Pausar conserva a política; emergência a revoga e exige nova aprovação
explícita. Exaustão bloqueia trabalho novo. Não há reset ou renovação automática.
A implementação local limita o inventário a 200 intentos acumulados; não promete
capacidade ilimitada. A custódia independente foi dispensada pelo proprietário
nesta etapa; AUD-01/AR-02 continuam abertos, com detalhes em
[operação supervisionada contínua](continuous-supervised.md).

O modelo pode propor wording para uma célula simples de preço com comprimento.
O parser aceita somente equivalência de serviço, comprimento e centavos;
condições, tabelas complexas e propostas inválidas preservam o texto aprovado.
Não há paráfrase factual geral. Uma nova mensagem pode cancelar resposta comum
comprovadamente ainda não submetida; originais, consumo e tentativas permanecem
registrados. Trabalho já marcado para submissão e resultados ambíguos não são
reiniciados. Handoff legítimo mantém sua confirmação e seus bloqueios.

Para construir o mesmo aplicativo com alvo explícito macOS 13 ou posterior:

```sh
python3 scripts/build_livia_launcher.py --repo . \
  --runtime-source /caminho/privado/preservado --python ../venv/bin/python \
  --output /pasta/privada/de/entrega
```

A construção conserva o executável do virtualenv e não incorpora credenciais.

## Preços em conversa

Em **O jeito da Lívia**, a preferência **Como informar preços** permite escolher
**Conversar e informar apenas o preço pertinente**. Ela faz parte do snapshot
editorial publicado; o proprietário aprovou e publicou a v5 em02/12.

Nesse modo, se falta comprimento ou variante necessária, a Lívia pergunta antes
de cotar. Com o detalhe conhecido, informa o preço em frase, sem rótulo com
dois-pontos ou tabela inteira. Valores e condições aprovadas continuam protegidos;
edição de personalidade não aprova fatos nem amplia capacidades. Tom carinhoso,
emojis e continuação são adaptáveis, sem tratamento ou pergunta obrigatórios.
