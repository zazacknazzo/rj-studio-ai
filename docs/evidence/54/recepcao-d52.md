# D52 · Turno da recepção

27/12/2026 · #54 · Base de revisão #64, `d8ef666`. A autorização desta etapa cobre a
interface. O teste pessoal D51 terminou. Salon Soft continua como agenda oficial.
O piloto não foi ativado. Nenhum novo acesso a cliente, canal ou modelo é necessário.

## O que repetir na revisão

A numeração corresponde aos 21 achados do turno simulado. Cada linha descreve o
resultado esperado em uma conta de ensaio com dados fictícios.

| Itens | Operação e resultado |
| --- | --- |
| 01, 02 | Filtrar a lista por outra pessoa e por uma busca inexistente. Ações e detalhes da seleção anterior somem imediatamente, inclusive em Pendências. Selecionar outra pessoa é uma escolha explícita. |
| 03 | Reencontrar a visita atual após um conflito. Manter o horário preserva a versão, o histórico e a revisão da agenda. Repetir a gravação manual idêntica no servidor também preserva o registro. Uma nota nova continua sendo alteração. |
| 04, 08 | Mover a visita inteira e depois uma etapa. Conferir intervalos e sobreposição antes de revisar. A confirmação destaca só as diferenças e mantém a visita completa disponível. A decisão final sobre vagas cabe ao servidor. |
| 05 | Acrescentar um caractere à sugestão, substituir um trecho e testar Escrever do zero. Conferir o destinatário. Mudar de conversa, voltar e atualizar a aba. Se a conversa mudou, conferir o histórico antes do envio. |
| 06 | Repetir o telefone com outra formatação. Permitir a escolha explícita da ficha ou o compartilhamento. O aviso usa as fichas visíveis à operadora e não mescla registros. |
| 07, 09 | Escolher o serviço antes da profissional, conferir quem pode atender e ampliar a busca para a equipe. Preservar cliente e data. |
| 10, 11, 17, 21 | Marcar um retorno futuro urgente, conferir o aviso em Próximas, antecipar para hoje e resolver com confirmação. O início e a fila usam a prioridade do dia. O contador do menu identifica hoje e atrasos. A tarefa resolvida segue para o histórico. |
| 12, 13 | Distinguir ativação de convite, recuperação e segundo fator. Na primeira agenda vazia, entrar pelo cadastro da primeira profissional com o perfil de gerência. |
| 14 | Entrar em um dia futuro e conferir a primeira visita, depois retomar data, filtro, modo e rolagem ao voltar ou atualizar a aba. |
| 15 | Fechar uma nota alterada por Escape, botão e navegação. Continuar preserva o conteúdo. Descartar não grava. Repetir na busca aberta a partir do editor de visita. |
| 16 | Comparar o canal desligado com a fila sem mensagens. A indicação de canal desligado mantém o histórico disponível. |
| 18 | Em bloqueio de um dia para uma profissional, conferir o conflito e a sugestão de horário posterior quando há espaço no turno. |
| 19 | Comparar telefone na ficha e no agendamento e duração em horas e minutos na revisão. |
| 20 | Comparar o efeito de um serviço no formulário e na revisão da publicação. Conferir filtros do catálogo ao voltar. |

## Decisões de interface

- O painel distingue carregamento, conta vazia, busca vazia, falha e conexão
  interrompida. Mostra andamento em solicitações demoradas, sem inventar
  percentuais. Voltar à rede atualiza leituras. Uma gravação ou mensagem sem
  confirmação não é repetida automaticamente.
- Rascunhos de resposta, buscas, abas e posições pertencem à sessão na aba.
  A equipe pode continuar uma resposta depois de consultar a agenda. O texto
  não vai para a URL ou o armazenamento permanente. A revogação de acesso tem
  precedência sobre a proteção de edição. Observações e formulários têm aviso
  de saída e não são salvos como registro até a confirmação.
- A navegação usa os links do painel para registros. A busca adia o trabalho
  pesado e recolhe imediatamente as ações de quem saiu do resultado.
  Listas aparecem em lotes para preservar foco, leitura e rolagem. Adiar
  virtualização completa até medir lentidão com volume representativo.
- A interface reage de imediato à mudança de seleção, filtros e preferências.
  Para mensagens, gravações de fichas, visitas, permissões e resolução de
  tarefas, o sucesso depende de confirmação. Pré-carregar apenas o código da
  Agenda. Reaproveitar o catálogo por revisão e consultar em segundo plano.
- A camada comum usa a família de ícones do painel, escala de texto, cores de
  estado, bordas, elevação, números tabulares, foco, ações pressionadas e
  transições com redução de movimento. O guia em Minha conta é opcional,
  adaptado ao perfil, com marcação manual na sessão e exemplo fictício
  separado dos registros da empresa.
- Conferir a interface em Chrome e WebKit. Larguras de 320 a 2560 px e
  janelas de 1093 × 614, 911 × 512 e 683 × 384 cobrem o espaço disponível
  aproximado em um notebook a 125%, 150% e 200%. Continuam necessários o
  zoom nativo e o teclado real em aparelhos com recorte e área segura.

## Como reproduzir

Usar ambiente descartável com a preparação de PostgreSQL e browsers do
ticket. Os ensaios usam transporte local ou capturado. Não apontar para a
instalação pessoal, WhatsApp ou agenda oficial.

```sh
export PYTHONPATH=src:tests:checks/livia:.
export LIVIA_PG_TEST=1 LIVIA_BROWSER53=1 LIVIA_BROWSER54=1
python -m pytest checks/livia/browser53.py checks/livia/browser53_drag.py \
  checks/livia/browser54.py checks/livia/browser54_poll.py \
  checks/livia/browser_agenda52.py checks/livia/browser_care52.py \
  checks/livia/browser_experience52.py
python -m pytest tests/test_agenda_manual52.py tests/test_care_ux52.py \
  tests/test_care_tasks.py tests/test_agenda_online54.py
python -m ruff check .
```

A demonstração local usa casos roteirizados em memória. Ela permite ensaiar a
interface. Validação de concorrência, autorização, mensagens e integridade do
agendamento exige os testes integrados. A D38 continua em vigor.
