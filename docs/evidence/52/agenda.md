# Agenda própria · continuidade e autoridade

Revisão independente do caminho da agenda para a [missão 52](https://github.com/zazacknazzo/rj-studio-ai/issues/52).
Dados fictícios, PostgreSQL descartável, respostas programadas e entrega capturada.
A qualidade da conversa exige os pares reais identificados pela respectiva revisão.

## Como a referência se perdia

No código de 3bb814f, a publicação de Manicure e Pedicure sem apelidos dava dois
resultados para os termos publicados e zero para uma forma coloquial. Na
[regressão executada na base](../../../checks/livia/regression52.py) o autor
identificava ambos nos eventos da consulta. A agenda já tinha classificado o
turno sem ler esses eventos. O pedido de horário seguinte salvava dia e serviço
nulo. A correção não salvava estado de agenda. A leitura limitada à última
entrada devolvia uma hora sem data e o aceite terminava em `expired`. Zero
visitas em seis entradas. A prova foi feita antes da mudança, com a API da
recepção e o modo `apply`.

| Fronteira | Removido do modo contextual | Invariante mantida |
| --- | --- | --- |
| Entrada em `turn` e `ycloud` | `prepare`, `consult`, desvio de fluxo por provável mudança de agenda | Controle do canal, prazo da tarefa, publicação, pausa e titularidade |
| Serviço e pessoa | `mentions`, `interests`, `_third_party`, `_identity` e seleção por nome no texto | IDs da publicação, variante, ficha vinculada, beneficiária autorizada e declaração literal conferida |
| Horário e composição | Extração de datas, janelas, períodos, profissionais e partes pela fala | Data local e dia da semana compatíveis, limites de chegada e saída, habilitação, duração, expediente e conflitos da visita inteira |
| Aceite | `_binding_question`, `_matching_choices`, análise da redação exibida e autorização por trecho | Referência entregue e vigente, escopo inteiro, leitura auditada e autorização na mensagem integral atual |
| Continuidade | Obrigação de repetir o serviço ou de falar só da oferta no turno imediatamente seguinte | Somente opções apresentadas passam para a próxima entrada. A referência sobrevive à interrupção com o mesmo vencimento. A permissão de escrever não é renovada |
| Saída | `agenda_guidance`, classificação lexical do texto proposto e roteiro de perguntas | Autor continua após ferramenta, segundo Luna verifica a proposta. Reserva exige recibo, com versão e titular revalidados para entregar |

## Sequência exercitada

Em [test_whole_visit](../../../tests/test_agenda52.py), os IDs f-23 e f-82 vêm
da leitura programada. O catálogo não inclui os termos usados pela cliente.

| Entrada | Registro observado | Efeito |
| --- | --- | --- |
| 1. Cotação conjunta | Eventos dos dois serviços e um grupo de cálculo | R$ 45 + R$ 30 = R$ 75, sem visita |
| 2. Pedido para amanhã | Referências ao pedido e à resposta | Conserva o histórico, sem nova cotação |
| 3. Correção elíptica | Referências ao mesmo conjunto | Nenhuma operação |
| 4. Tarde, às 15h | Consulta única da composição e opção entregue | Pedicure das 15h às 15h45, manicure até 16h15, mesma profissional |
| 5. Preferência | A autora volta à opção entregue, sem comando de escrita | Mesmo vencimento, zero visitas |
| 6. Confirmação e identificação | Plano validado, recibo e nova auditoria da resposta | Uma titular, uma visita v1, duas etapas, um recibo de visita |

O [módulo de agenda](../../../src/rj_studio_ai/livia_pg/agenda52.py) usa a mesma
transação e o motor de horários da recepção. O primeiro voto verifica o plano
antes de qualquer gravação de visita. O serviço confere consentimento literal,
opção, titular, ficha, versões, memória, calendário, lote, controles e saldo.
A promoção do contato, os interesses vinculados, a visita e o recibo são
atômicos. A continuação do autor e a reauditoria recebem o comprovante sem
chave de banco. A seleção de opções exibidas usa os IDs declarados pela autora
e conferidos pelo segundo Luna. O vínculo só é consumível depois de verificar
a entrega. A cópia local conserva o histórico da #51 separadamente.

## Contraprovas

- **Interrupção e reinício.** Nome declarado antes da busca, pergunta de
  duração, reabertura do painel e aprovação da mesma opção. A recuperação
  devolve o mesmo recibo. A tentativa de mover apenas uma etapa preserva a
  visita. Remarcação integral e cancelamento levam a mesma visita a v2 e v3.
  Uma revisão extra identificou que o comando de cancelar guarda a referência
  da visita, sem copiar as suas etapas. Para confirmar os filtros de equipe e
  duração repetidos no aceite, usamos a própria visita identificada e sua
  versão. Um filtro parcial não autoriza cancelar o conjunto.
- **Escopo.** Entre três opções retornadas só a exibida pode ser escolhida.
  A tentativa de usar uma opção oculta, outra beneficiária, condição,
  trecho parcial, horário diferente, serviço isolado ou cancelamento em
  lugar de reserva não grava a visita. Uma operadora ocupa o horário entre
  oferta e aceite. A nova busca requer outra escolha, sem promover a ficha
  da cliente que perdeu a vaga.
- **Vigência.** A revisão independente encontrou uma lacuna quando a
  resposta reapresentava uma vaga antiga sem fazer nova chamada de
  ferramenta. Uma nova ocupação podia tornar a oferta falsa antes da
  entrega, embora o motor impedisse a reserva duplicada. Agora uma mudança
  na agenda exige reconsultar a composição exata antes de voltar a mostrá-la.
  O vencimento de uma oferta é limitado pela hora de início no fuso do salão.
  A entrega de uma oferta reapresentada ou de uma resposta apoiada na
  agenda atual verifica a revisão. O teste
  `test_repeated_availability_expires_and_rechecks_occupation` reproduz
  vencimento e concorrência por uma única etapa. Em `test_whole_visit`,
  o resumo sobre a visita depende da vigência dos fatos consultados.
  O recibo de uma gravação continua vinculado à titular e à versão da visita,
  mesmo se uma oferta vencer ou outra parte da agenda mudar.
- **Coerência entre sistemas.** Antes da guarda, uma leitura simulada
  retirou um serviço da titular e ainda enviou os dois IDs no pedido para a
  equipe. O auditor permissivo aprovou o conjunto. Agora o mesmo conflito
  interrompe o pedido antes da escrita nos dois modos. Comparamos apenas
  IDs da leitura atual, incluindo a relação serviço e variante. A retirada
  de uma variante permite trocar por outra. Cancelar a visita ou desistir
  de outro serviço continua possível. Os [testes de escopo](../../../tests/test_scope52.py)
  verificam o limite com o adaptador de escrita configurado para falhar se chamado.
- **Falhas distintas.** O conflito entre data e dia da semana, a falha
  induzida de ferramenta e um veto de autorização antes da escrita produzem
  estados distintos. Nenhum deles cria uma visita.
- **Identidade.** O aceite sem nome mantém só a opção selecionada pelo prazo
  original, sem gravar a visita. A declaração explícita de nome no turno
  seguinte completa a mesma reserva. Depois disso, uma autodeclaração
  divergente omitida do pedido da ferramenta, mas presente nos eventos,
  impede a segunda visita e preserva o cadastro anterior.
- **Canal.** Em `test_signed_contextual_booking`, o webhook YCloud assinado e
  o Worker local processam duas mensagens distintas. Cada uma chega três
  vezes, antes e depois da entrega. São oito chamadas HTTP simuladas, uma
  única visita às 11h vinculada à mesma ficha e um recibo. A conexão
  externa está bloqueada pela própria fixture.

Para repetir em cluster local descartável com o Worker instalado, usando a
porta específica desse cluster em `LIVIA_PG_PORT`, execute o comando abaixo.

```bash
LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests \
  .venv/bin/python -m pytest -ra tests/test_agenda52.py tests/test_scope52.py
```

**Limites.** Uma consulta não bloqueia temporariamente a vaga. O mecanismo
consulta no máximo 48 combinações de equipe e apresenta até três opções por
pesquisa. O resultado parcial identifica o limite. Uma operação em nome de
terceiro requer a equipe. Se ambos os Lunas errarem na interpretação de
uma fala, a validação da origem literal não estabelece por si só o sentido
dessa fala. O resumo técnico não mede essa probabilidade. A agenda oficial
continua no Salon Soft. O [teste externo](../../../tests/test_luna_channel52.py)
trata a solicitação de conferência separadamente.
