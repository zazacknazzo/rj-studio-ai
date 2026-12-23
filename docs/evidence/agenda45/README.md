# Agenda V2 · Ensaio anterior

**[Abrir o roteiro vigente, a comparação e as capturas da seção 6](v2/README.md).**
O material abaixo documenta a revisão de 59f8d61 e sua antiga instalação.

## Capturas da aplicação

| Etapa | Computador | Celular |
| --- | --- | --- |
| Agenda | [1440](1440.jpg) · [1366](1366.jpg) · [Tablet 820](820.jpg) | [390](390.jpg) · [320](320.jpg) · [Equipe](todos.jpg) |
| Corte | [Nova visita](nova-desktop.jpg) | [Nova visita](nova-mobile.jpg) |
| Serviços simultâneos | [Marcação](dupla-desktop.jpg) · [Ficha](visita-desktop.jpg) | [Marcação](dupla-mobile.jpg) · [Ficha](visita-mobile.jpg) |
| Conflito | [Alternativas](conflito-desktop.jpg) | [Alternativas](conflito-mobile.jpg) |
| Edição e atendimento | [Arraste](arraste.jpg) · [Conversa vinculada](chat-link.jpg) | [Profissional](helena.jpg) · [Leitura](leitura.jpg) |

As capturas foram feitas em momentos diferentes do ensaio. A hora, os estados de
atendimento e a ocupação variam. Os conflitos registrados mostram uma disputa por
corte às 13h entre sessões. O roteiro também permite provocar conflito por arraste.

## Revisões independentes

### Standards

A revisão de concorrência e permissões encontrou quatro pontos. A versão da visita e
a conversa agora são conferidas antes de autorizar o envio da confirmação em captura.
A regressão reproduziu o envio obsoleto antes da correção e impediu-o depois.
Uma transferência entre colunas exige acesso às duas agendas para revelar no histórico
o horário anterior. Data ou hora divergente e negações deixam a operação sem aceite.
As decisões e a reversão estão no [ADR 0043](../../decisions/0043-agenda.md).
Ficou como sugestão separar a projeção dos perfis caso aumente a complexidade de Book.

### Spec

A revisão visual e funcional encontrou seis pontos. Além da intenção ambígua,
foram corrigidos a ficha aberta após perda de acesso, o contexto ao voltar de
Conversas, o filtro semanal e de marcação, a profissional escolhida ao retirar o
primeiro serviço, os ícones redundantes de situação e o total fora da tela.
A segunda inspeção corrigiu ainda a quebra do relógio e de nomes a 320 px.

### O que foi verificado

- PostgreSQL 17.7 em 127.0.0.1, porta 56445. Conjuntos com interseção de 31 testes
  de agenda e produto e 13 de conversa e turnos passaram. A captura de transporte
  usa CompanyCapture. Inclui duas empresas, autorização, disputa, repetição, perda de
  resposta, reinício, publicação, variantes, espera, bloqueio e rollback conjunto.
- Chrome em 1366, 1440, 820, 390 e 320 px, com teclado, rolagem, arraste e toque
  emulado. Duas sessões verificaram a atualização e o conflito. A busca por Gabriela
  Prado distinguiu duas fichas. A consulta pelo nome de Alice recuperou a conversa
  e voltou à ficha. Abertura confirmada em perfis de leitura, profissional, recepção
  e gerência. A navegação e a marca foram comparadas com a [revisão aprovada](../ux33/README.md).
- A integração C usa respostas simuladas para autoria e auditoria. Sem teste de
  qualidade de modelo real, WhatsApp externo, teclado físico de celular, escala
  de produção ou reinício completo do Mac. Na simulação, pedidos para terceiros
  seguem para Pendências. A equipe identifica a pessoa atendida e quem fez o pedido.
  A ficha permite definir ambos em Outras opções. O nome de uma cliente não dá
  acesso a uma conversa. O piloto não importa conversas antigas.
- [Retomada, comandos e limites](../../handoffs/TICKET-45.md). Esta é uma prova
  local com dados fictícios. A aprovação da interface e a virada comercial são
  decisões distintas.
