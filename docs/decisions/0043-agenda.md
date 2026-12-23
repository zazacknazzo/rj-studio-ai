# 0043 · Agenda própria no piloto da Lívia

A [V2](../specs/V2.md) antecipa o agendamento. Operação exclusiva em cópia local
com dados fictícios e transporte de captura. A decisão comercial continua separada.
Nenhuma assinatura ou inferência paga nesta etapa. Estimativas de manutenção e
prazo de produção ainda desconhecidas.

## Interface de recepção

O [Salon Soft](https://www.salonsoft.com.br/agendamentos.php) orientou a sequência
de escolher horário, identificar cliente e marcar serviços. As [vistas do Fresha](https://www.fresha.com/help-center/knowledge-base/calendar/102254-how-you-see-your-calendar)
orientaram a troca de agenda individual para lista de equipe. Identidade, navegação
e escala vêm da [revisão #33](../evidence/ux33/README.md) e de design.css. A skill
interface-design disponível no Mac orientou hierarquia, densidade, foco e inspeção.
A skill de revisão orientou duas leituras independentes.

| Opção | Implantação e custo | Manutenção e saída |
| --- | --- | --- |
| [DayPilot Lite](https://javascript.daypilot.org/open-source/) | Média, Apache 2.0 com atribuição, colunas por recurso e arraste | Menos lógica inicial, validar personalização de etapas divididas e interação móvel em cada atualização. Trocar adaptador e estilos. |
| [FullCalendar](https://fullcalendar.io/license) | Média, Standard MIT. Scheduler Premium exige licença comercial para este uso. Preço futuro desconhecido. | Versões e contrato externos, reescrever vista de recursos ao sair. |
| Grade própria, escolhida | Mais trabalho inicial de desenho e teste. Sem dependência de rede ou licença nova. | A equipe mantém teclado, sobreposições e arraste. Renderização separada da API, substituível por biblioteca se o volume ou os recursos justificarem. |

Usamos botões e campos nativos, [dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)
com foco contido, CSS Grid, cabeçalhos fixos, filtros e lista semanal. Os intervalos
de 15 min servem à navegação. O formulário e o motor aceitam minutos individuais.
A indicação de vaga aponta o primeiro intervalo em que cabe pelo menos um serviço
habilitado. A confirmação revalida o serviço, a cliente e todas as ocupações.

## Consistência e limites

- Reutilizar a publicação do estúdio, o banco por empresa do ADR 0035, a sessão
  autenticada e o selo local. Um segundo calendário exigiria sincronização,
  resolução de conflitos, controle de acesso duplicado e reconciliação após queda.
  Manter só pedidos de interesse tem custo inicial zero e não entrega reserva.
- Comandos da equipe e de captura usam a mesma transação e
  [trava de linha](https://www.postgresql.org/docs/17/explicit-locking.html#LOCKING-ROWS)
  por empresa. Entrada idempotente por autor, chave e conteúdo. A visita guarda
  preços, itens e história. O intervalo da cliente cobre a visita inteira. Apenas
  tempo de ação explícito desconta ocupação da profissional. Encaixe é humano.
- A alternativa de intervalos normalizados e restrição de exclusão facilita
  consultas grandes, mas exige representar exceções e esperas de forma explícita.
  A opção inicial com registros JSONB lê o conjunto da empresa e serializa escritas.
  Atualização visível a cada 3,5 s. Custo proporcional ao histórico e às abas.
  Antes de ampliar, medir latência, paginar, indexar ocupações e comparar o resultado
  com as mesmas provas de concorrência. Alternativas limitadas a cinco em 15 dias.
- O perfil de gerência deve ser provisionado por empresa. Só ele vê a conversa
  geral. O acesso de recepção e profissionais respeita as colunas atribuídas.
  O caminho local mantém a autenticação da aba por oito horas. Qualquer pessoa
  com acesso à sessão desbloqueada do Mac pode abrir a gerência fictícia.
- Na captura C, uma escolha tem prazo de dez minutos e depende do contexto, da
  publicação e da conversa. A opção é identificada internamente. O software revalida
  a disponibilidade e guarda recibo antes da resposta. A prova volta a ser
  conferida antes da captura. O caminho do provedor foi exercitado com resposta HTTP simulada. Pedido
  para terceiros vai à equipe. Sem autorização para o provedor real.

## Continuação de 23/12 · PR #46

- O agendamento pela conversa reaproveita a captura e o adaptador da Arquitetura C.
  Pedir um código à cliente reduzia a ambiguidade, mas criava uma etapa de transcrição.
  Agora o servidor guarda as opções exibidas, titular, publicação, revisões e prazo.
  A autorização está restrita à conversa e a uma opção. Luna 1 formula a resposta,
  Luna 2 confere as fontes e o software rejeita alterações na lista e recibos superados.
  Na dúvida a equipe confirma a identidade.
  O custo é manter o analisador conservador e rever casos de linguagem livre.
- O vínculo explícito é exclusivo e não transfere uma conversa entre fichas.
  Uma união automática por telefone economizaria um passo, mas poderia revelar
  o histórico de quem compartilha o contato. A gerência valida as duas pontas.
  Correção de vínculos equivocados exige revisão administrativa antes da virada.
- A gerência publica pares compatíveis por empresa. Ausência de regra impede
  sobreposição da cliente. A janela de ação libera apenas o tempo da profissional.
  Fechar o salão cria um bloqueio por data que também vale para profissionais
  cadastradas depois. Um conflito preserva todo o período. A alternativa de copiar
  a exceção para cada coluna exigiria sincronizar cada contratação e liberação.
- A instalação de teste do Mac usa [PostgreSQL local para Apple Silicon](https://github.com/leinelissen/embedded-postgres)
  17.12, pacote fixado no instalador. A queda do Docker interrompeu a primeira prova.
  A alternativa nativa evita reiniciar serviços do Mac. Não há assinatura nova.
  O integrador mantém o binário, restrito à homologação, e revê a versão antes de
  reutilizar a cópia. O job usa PostgreSQL 17.7 em contêiner descartável. Tempos
  e custos de implantação comercial continuam desconhecidos.
- Reversão do piloto por isolamento. Parar apenas o painel 4246 e o banco 56447.
  Manter a pasta privada e não restaurar tabelas avulsas sobre sessões ativas.
  A cópia de teste anterior segue separada. Uma base com vínculos duplicados precisa
  de conciliação humana antes de criar o índice único. Não apagar fichas para migrar.

## Saída e futura virada

Fechar a janela e parar somente a instância da cópia. O código base permanece
operacional sem agenda_demo. Preservar pasta privada, testemunha e volume juntos.
AUD-01 segue aberto. Para estudar uma integração futura, projetar ocupações a
partir das visitas e conciliar por identificador. Nenhum conector adicional nesta versão.

Antes de qualquer virada, gerência e recepção conferem equipe, habilitações,
durações, intervalos, bloqueios, clientes homônimas, responsáveis e cada compromisso
futuro. Congelar alterações na fonte, conferir deltas e aprovar uma única agenda
de escrita. Exigir restauração ensaiada, conciliação de recibos e autorização separada.
Para recuar, pausar a escrita, preservar o histórico desde o corte e lançar diferenças
na origem uma vez, conferir totais e amostra com a equipe, reabrir somente a origem.
Não restaurar contadores ou reenviar confirmações automaticamente.
