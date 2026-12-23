# Lívia · Guia da agenda em cinco minutos

Abra **Lívia - Agenda** na pasta de entrega do Mac. O atalho verifica a instância,
inicia o banco dedicado se necessário e abre uma janela do Chrome com a gerência de
**RJ Studio · Teste**. A sessão por aba dura até oito horas. Para abrir outra
sessão, use o atalho novamente. Os dados ficam salvos entre aberturas.
Use só pessoas fictícias. O dia preparado é **23 de dezembro de 2026**.

## Experimente na recepção

1. **Encontre uma vaga.** Use Hoje ou selecione 23 de dezembro de 2026 no calendário.
   A régua acompanha a rolagem. Cada coluna destaca o primeiro espaço onde cabe
   um dos serviços habilitados. As faixas listradas mostram intervalos e bloqueios.
2. **Marque um corte.** Na coluna de Helena Lima, clique às 13h, procure Marina Duarte,
   selecione Corte e salve. Confira 13h–13h30 e R$ 95. Abra a visita e toque no nome
   para ver a ficha. O cadastro pode ter visitas canceladas dos ensaios.
3. **Combine dois serviços.** Às 13h30, escolha Beatriz Ribeiro e Progressiva com
   Helena. Toque em Adicionar serviço, troque para Bruna Rocha e escolha Pedicure
   às 14h. O total é R$ 345 em 150 minutos. Ao salvar, as duas colunas mostram o
   símbolo de vínculo. Uma única ficha reúne os dois serviços.
4. **Teste um conflito.** Arraste o corte para as 14h na coluna de Helena ou use
   Editar / remarcar e revise a mudança. Confirme. Se a progressiva já estiver
   salva, a agenda protege o corte das 13h e oferece opções. Volte ou escolha uma
   alternativa. Para repetir o roteiro, cancele as duas visitas criadas.
5. **Experimente a conversa.** Busque Alice Prado e abra a conversa vinculada ao
   corte das 16h45 com Caio. Em Conversas, uma nova cliente de teste pode escrever
   “Tem corte amanhã às 13h com Helena?”. Use o código da opção na resposta
   “Confirmo 123456, meu nome é Rita Campos”, substituindo os dígitos pelos recebidos.
   Confira a visita na data proposta. Para mudar, use “Quero remarcar para amanhã
   às 16h” ou “Quero cancelar meu horário” e confirme a opção. Códigos expiram
   em dez minutos. A opção só é reservada após a gravação.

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
