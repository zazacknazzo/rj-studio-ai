# Lívia V2 · Da fila à visita

[PR #48](https://github.com/zazacknazzo/rj-studio-ai/pull/48) · [Ordem #47](../../specs/V2.md) · [Handoff](../../handoffs/TICKET-47.md) · [Prova do canal](CANAL.md) · [Avaliação da memória](../../evals/V2/README.md)

Homologação no Mac em 23/12/2026. Cada imagem é uma captura do produto com
nomes e dados sintéticos. A base de desenvolvimento também recebeu exercícios
de escrita. Por isso, há pequenas diferenças nas contagens e horários das
capturas. A instalação de avaliação começa com 45 fichas, 55 visitas, 7
conversas, 7 memórias, 7 oportunidades, dez pessoas para hoje e seis sugestões.

## Cinco minutos no balcão

1. **Bianca Ribeiro** · Em Pendências, leia o pedido de manutenção. Use Editar, digite, troque de cliente e volte. Assuma para habilitar a seta. Um clique registra a resposta na cópia local. Resolver mantém a pausa. Devolver à Lívia exige outra ação.
2. **Carolina Martins** · Abra Foto para avaliação e registre uma orientação na ficha. A foto é representada por uma mensagem de teste. Confira também o histórico de Aline Carvalho e crie ou adie uma tarefa.
3. **Luciana Pires** · Em Clientes → Memórias, busque “Quero aquele cabelo de antes do casamento”. Abra o resultado e a visita de 25/07. Em Bianca, compare a preferência confirmada com a hipótese restrita à equipe.
4. **Rafaela Mendes** · Filtre Clientes por Orçamento sem agendamento. Confira a objeção e cadastre uma próxima ação para hoje. Veja o novo motivo em Pendências. Em Campos, confira as permissões da Técnica.
5. **Uma nova conversa** · Em Conversas → Simular mensagem, use “Oi”. Veja a ficha incompleta. Na mesma conversa, simule “Meu nome é Eliane Silva”, depois “Uso fita, já retirei, tenho 100 g”. Confira a ficha e a memória. Para agendar, peça um corte em um dia útil futuro e escolha uma opção que a Agenda realmente ofereça.

## Comparação da fila

A referência da Agenda é o CP9 de #46, na mesma largura, com fila inicialmente vazia. Na avaliação, o cenário contém casos de recepção e tarefas futuras.

| Antes | Depois |
| --- | --- |
| ![Referência em 1440](antes-1440.jpg) | ![Pendências em 1440](fila-1440.jpg) |
| ![Referência em 390](antes-390.jpg) | ![Fila em 390](fila-390.jpg) |

## Outras jornadas

- [O turno começa com dez pessoas](inicio.jpg) · A mesma fila alimenta o contador da navegação e a lista de Início.
- [Fernanda pediu um orçamento](autorizada.jpg) · Depois de assumir, a seta verde captura a resposta com um clique. A pergunta sobre o serviço evita afirmar um preço.
- [A cliente mudou de ideia](concorrencia.jpg) · A segunda sessão trouxe outra mensagem. A primeira preservou o texto digitado e bloqueou a seta até a revisão.
- [Resolver mantém a pausa](resolvida.jpg) · A resposta aparece no histórico. Devolver à Lívia é uma decisão separada, válida para mensagens futuras.
- [Outra tarefa para a mesma cliente](tarefa.jpg) · O novo motivo fica no detalhe de Bianca e a fila conta a cliente uma única vez.
- [O que ficou resolvido](historico.jpg) · O histórico da tarefa de Aline registra criação e conclusão.
- [A ficha de Bianca](ficha.jpg) · A técnica, a quantidade, as preferências e a próxima visita ficam no mesmo cadastro.
- [O que a Lívia pode perguntar](campos.jpg) · A gerência configura formato, finalidade, serviços, visibilidade e prazo. Perguntar, preencher e usar são escolhas separadas.
- [Três orçamentos sem agendamento](oportunidades.jpg) · A objeção de Rafaela veio do relato sobre o trabalho. O filtro permite conferir os demais interesses.
- [O cabelo de antes do casamento](casamento.jpg) · A busca localiza o penteado de Luciana e confere se a visita foi finalizada.
- [Revisão de memória](origem.jpg) · A equipe consulta a origem, a validade e a confiança. Pode corrigir, restringir, desativar ou excluir.
- [Da lembrança à visita](visita.jpg) · O registro da Agenda confirma o serviço de 25 de julho, com duração e profissional.
- [A grade da Agenda](agenda.jpg) · A linha vermelha indica a hora local. As visitas permanecem distribuídas pelas cinco colunas da equipe.
- [A fila no tablet](tablet.jpg) · A navegação se recolhe para manter a lista e a conversa lado a lado.
- [Sugestão antes de assumir](resposta-390.jpg) · O campo contém a pergunta sobre as fitas. Digitar substitui a sugestão. Editar mantém o texto.
- [Carolina pediu uma avaliação](foto-390.jpg) · A foto é simulada. A equipe abre a tarefa para registrar a orientação na ficha, sem gerar diagnóstico ou preço.
- [Preferência ou hipótese](memoria-390.jpg) · A cor ainda não confirmada fica restrita à equipe. As outras duas preferências podem orientar a conversa.
- [A ficha em 320 px](ficha-320.jpg) · Resumo em coluna única no WebKit. O atalho superior volta ao atendimento de origem.

## O que foi verificado

| Situação | Prova e resultado |
| --- | --- |
| Cumprimento, reserva e reinício | [Cadastro](../../../tests/test_crm.py) mantém uma ficha, uma conversa, um interesse posterior ao cumprimento e uma visita. A edição interna não muda a titular. Mudar a identidade invalida a conferência. |
| Fita, retirada, 100 g, recusa, fala fragmentada e terceiros | [Extração](../../../tests/test_memory_extract.py) e [persistência](../../../tests/test_memory_pg.py) distinguem condição temporária e quantidade. Pedido para outra pessoa não vira dado próprio. [Agenda](../../../tests/test_agenda_chat.py) encaminha em caso de ambiguidade. |
| Visita real na base de ensaio, duas candidatas ou nenhuma | PostgreSQL 17.12, pgvector 0.8.2 e MiniLM local. 7/8 alvos na primeira posição, 3/8 só por texto entre os três primeiros. Houve uma falha em hidratação. Duas visitas plausíveis exigiram esclarecimento. [Medições e limites](../../evals/V2/README.md). |
| Revogação e isolamento | Os testes de memória cobrem correção, exclusão, preferência antiga, dado vencido, reconstrução concorrente e mensagem atrasada. Os testes de cadastro e fila separam empresas, profissionais e leitura. Uma troca de classificação corrigida restaura apenas um sinal que continua pendente. |
| Fila e visitas concorrentes | [Tarefas](../../../tests/test_care_tasks.py) e [CRM](../../../tests/test_crm.py) cobrem dois motivos, foto, adiar, disputa, cancelamento de lembrete, reprocessamento e retorno novo depois de uma visita anterior. A Agenda continua a decidir sobre a vaga. |
| Resposta assistida | [Canal supervisionado](CANAL.md) e [captura na Agenda](../../../tests/test_agenda_assist.py). Abertura, aceite, edição, dispensa, digitação, duplo clique, recusa, janela, veto e posse foram exercitados. Na interrupção da resposta HTTP após o commit, a consulta pelo recibo reconheceu uma captura. Ao interromper antes do commit com texto idêntico ao anterior, o rascunho foi preservado. |

## Navegadores e acesso privado

Chrome e WebKit no Mac, em 1440, 1366, 820, 390 e 320 px. Foram inspecionados
Início, Pendências, Conversas, ficha, memória, oportunidade, visitas e grade.
A revisão independente cobriu 67 estados com axe-core 4.11.1 no Chrome,
sem violações reportadas. Incluiu 683 × 384, reflow, ampliação visual de
200%, redução de movimento, toque emulado e área reduzida de 320 × 405.
A navegação por teclado foi conferida nos 11 controles da ficha em ambos
os motores. O rodapé deixou de cobrir campos. Foram conferidos a árvore
de acessibilidade e os nomes dos controles. Acesso com VoiceOver e uso
em aparelho físico continuam sem prova. Em paisagem há formulários que
exigem rolagem.

- Abrir **Lívia V2.app** no Finder com a conta que preparou a cópia.
  A janela temporária do Chrome entra como gerência no endereço local
  http://127.0.0.1:4247/#pendencias. Para outra sessão, preferir abrir o
  atalho outra vez. A URL avulsa pode pedir autenticação. O lançador lê
  o par de acesso privado na pasta local da aplicação, sem usar área de
  transferência ou URL. Nunca compartilhar a pasta, as chaves ou os logs.
- A gerência opera CRM, conversas e fila na homologação. Os perfis de
  recepção, profissional e leitura continuam restritos pela Agenda #45.
  Os três atalhos por argumento foram verificados. A massa acompanha o
  relógio local. Após 24 horas, as respostas iniciais podem sair da janela.
  Em Conversas, simular uma nova mensagem na conversa pausada para testar
  outro turno. O rascunho é da janela atual e não persiste ao fechá-la.
- Para reconstruir em **outro perfil limpo** de macOS arm64, usar Chrome,
  ferramentas de compilação, Node e o ambiente Python do [handoff](../../handoffs/TICKET-47.md).
  Rodar `scripts/build_crm_mac.sh` a partir da raiz. Há uma variante
  com árvore PostgreSQL 17.12 e pgvector 0.8.2 pré-compilada, informada
  em `LIVIA_PG_NATIVE`. Foi essa a executada. O instalador recusa sobrescrita.
  O atalho depende da pasta Application Support/Livia-CRM-47 no mesmo Mac.
- Com a instalação nova em execução e antes de alterar o cenário, executar
  `.venv/bin/python checks/livia/crm47.py` e repetir com `--browser webkit`.
  Para uma instalação local do motor, usar `--webkit-path` com o caminho
  de pw_run.sh. Cada execução abre cinco sessões de teste. Executar em série
  respeitando a limitação de logins do piloto. A prova só digita rascunhos.
  A preparação e o reinício da cópia foram conferidos com a mesma soma de
  fichas, fila, visitas, memórias e mensagens antes e depois.

## Limites, alternativas e reversão

Embeddings reais na CPU. Extração local conservadora. Geração e auditoria
da conversa simuladas na cópia, sem aferir qualidade, latência ou custo
do Luna ao vivo. O Luna 1 conserva a autoria. O Luna 2 audita os fatos.
Houve zero tarifa externa de modelo e zero envio ao canal. Não há disparos,
campanhas ou retorno automático. A simulação de foto não testa recebimento
de arquivo ou avaliação da imagem. Não há conexão do CRM com instalação
comercial. AUD-01 e AR-02 mantidos.

A [decisão de memória](../../decisions/0044-memoria.md) compara busca textual,
vetores locais e provedor remoto, com retenção, expurgo e reconstrução.
A alternativa textual continua disponível na falha do índice. A cópia
independente preserva a Agenda existente. Para voltar, fechar a janela de
avaliação e voltar ao atalho anterior. Preservar o banco de teste separado.
Não executar uma versão antiga em cima de um banco atualizado. Antes de
qualquer promoção, ampliar o conjunto de avaliação sem reutilizar a amostra
de calibração, verificar aparelhos e obter autorização específica para canais,
provedores e operação. Não há implantação ou merge nesta entrega.
