# Confirmação de uma escolha já entregue · #54

26/12/2026 · [experimento #59](https://github.com/zazacknazzo/rj-studio-ai/pull/59) · [1989240](https://github.com/zazacknazzo/rj-studio-ai/commit/1989240f6299fdbb1675fb3bf5c34eae824fbe40) · [base CP22](revisao-cp22.md) · [decisão proposta](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/docs/decisions/0053-confirmacao-com-recibo.md)

## O que mudou

No CP22, a autorização podia ser válida, a visita estar gravada e ainda faltar a resposta. O primeiro Luna precisava voltar para narrar o resultado e o segundo, para revisar de novo. Cada chamada representava uma oportunidade de interrupção. Esse mecanismo explica um risco observado na bateria anterior. A causa dos incidentes individuais continua sujeita aos respectivos registros.

O primeiro Luna pode redigir a confirmação junto com a operação escolhida. O segundo verifica o pedido inteiro, a autorização e o texto de sucesso contra a opção entregue. O código confere a operação, a titular, a visita e a versão, o dia e as etapas, os profissionais e o término. Somente o recibo da execução correspondente libera a fala aprovada. A entrega continua sujeita à verificação de atualidade. A cliente não precisa usar palavras específicas. A naturalidade e a decisão comercial cabem ao primeiro Luna.

## Prova reproduzida sem rede

Comparei a função de um turno no CP22 e no experimento. Autor, auditor e ferramenta de agenda programados, adaptados ao contrato de cada revisão. Para cada uma das quatro ações (reservar, remarcar, confirmar presença e cancelar) rodei cinco condições por revisão. O erro injetado foi um estouro de prazo na etapa indicada. Uma resposta aprovada no simulador não atesta entrega física.

| Condição | CP22 | Rota com confirmação antecipada |
| --- | --- | --- |
| Sem falha | 4 chamadas, uma escrita, resposta aprovada nas 4 ações | 2 chamadas, uma escrita, resposta aprovada nas 4 ações |
| Falha na primeira ou segunda chamada | 0 escritas em 8 casos | 0 escritas em 8 casos |
| Falha configurada para a terceira ou quarta chamada | 8 escritas sem resposta aprovada | Essas chamadas não ocorreram. 8 escritas com resposta aprovada |

Para reproduzir o comparativo, usar as duas revisões em cópias separadas com os mesmos testes da proposta. A ferramenta programada devolve o recibo vinculado à ação. O auditor do CP22 aprova primeiro o plano e depois a fala sobre o resultado. Na proposta aprova a fala sobre a opção e só o recibo a libera. Injetar TimeoutError separadamente em generation, audit, correction e reaudit, além da execução sem erro. Conferir chamadas, escritas e resposta. Nenhum diálogo reservado é necessário.

<details>
<summary>Comando executável para repetir o ensaio isolado de 40 turnos</summary>

Usar o diretório do #59 com dependências de teste instaladas e CP22 apontando para uma cópia da base. O contador de escritas aqui é o número de chamadas à ferramenta programada. A integração com banco está abaixo.

```sh
for root in "${CP22:?Indique o diretório do CP22}/src" src; do
echo "$root"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="${root}:tests:checks/livia" LIVIA_INTERPRETATION=contextual python - <<'ENDAB'
import json
from test_luna_conditional54 import Desk, PROOF, action, reading, vote, answer
from test_luna_review52 import HISTORY, FACTS
from rj_studio_ai.livia_pg import luna
for op,text in (("book","Te espero na sexta!"),("cancel","Já cancelei pra você."),("confirm","Presença confirmada!"),("reschedule","Passei pra sexta.")):
  for fail in ("none","generation","audit","correction","reaudit"):
    seen=[]
    class Calendar(Desk):
      def run(self,method,*args):
        context=super().run(method,*args)
        if isinstance(context,dict):
          context["offers"][0].update(action=op)
        return context
    board=Calendar(dict(PROOF,completed=op))
    def call(stage,wire):
      seen.append(stage)
      if stage==fail:raise TimeoutError()
      if stage=="generation":
        out=reading(text,agenda=dict(action(),op=op))
      elif stage=="correction":
        out=answer(text)
      else:
        phase=json.loads(wire['input'][0]['content'])["phase"]
        if phase=="plan":out=vote("customer","agenda")
        else:
          key="conditional" if phase=="conditional" else "result"
          out=vote("customer",key,claims=[("operation",key)],booking_claim=op)
      return json.dumps(out),None
    row=luna.run_turn(company="ficticia",version="5",message="Isso, pode seguir com a primeira",history=HISTORY,timestamps=["2026-12-09 17:05","2026-12-09 17:06"],facts=FACTS,voice={},call=call,tools=board)
    print(op,fail,row['status'],len(seen),len(board.calls),int(row.get('final')==text))
ENDAB
done
```

</details>

- [Testes de contrato e casos negativos](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/tests/test_luna_conditional54.py)
- [PostgreSQL, CRM, três serviços e concorrência](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/tests/test_agenda_conditional54.py)
- [Canal assinado, interrupção e repetição](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/tests/test_luna_booking54.py)

## Integração da proposta

Os quatro trabalhos passaram no mesmo código. A [CI de integração](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52029584295) registrou 1.275 testes em PostgreSQL sem exclusões, 3.810 offline com 93 condicionais pulados e 20 de protocolo. As baterias têm sobreposição. O [ensaio Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52029584266) comprovou restauração, reinício e acesso HTTPS no ambiente isolado.

No teste de três serviços, o contato provisório virou o titular da visita. Reserva, remarcação, confirmação de presença e cancelamento usaram duas chamadas programadas por escrita. A confirmação de presença já registrada manteve a versão. O veto e a disputa de horário impediram a nova reserva.

No canal assinado com transporte local, a consulta precisou de quatro chamadas e a conclusão, duas. A repetição da mesma entrada manteve uma só visita. Quando a cliente pediu para esperar durante a auditoria, a gravação e a confirmação foram interrompidas. O próximo processamento respondeu à nova entrada. Esses testes não usaram o aparelho nem o WhatsApp real.

## Limites e próxima decisão

As duas chamadas valem para a conclusão de uma escolha quando o autor já redigiu o texto e o auditor o aprovou. A busca de horários, uma leitura sem fala preparada e a recuperação de conflitos ainda podem exigir quatro. A margem de saldo e de prazo continua reservada para recuperação. Nenhuma redução de custo médio, taxa de resolução ou preferência humana pode ser inferida da contagem de chamadas desse trecho. Uma falha de rede na entrega ou queda de processo ainda requer conciliação.

A próxima prova com os dois Lunas, se autorizada, deve medir a frequência do caminho direto entre **todas** as escolhas elegíveis, inclusive as que o modelo deixar sem fala. Registrar resultados por revisão, perdas de contexto, desistências, divergências no CRM, confirmações falsas, interrupções, mensagens adicionais exigidas da cliente e avaliação cega da conversa. Rejeitar regressões de integridade. O resultado de 2/12 é do CP20. O CP22 e o experimento não receberam essa nota.

Manter os limites da [revisão anterior](revisao-cp22.md). A extensão de desenvolvimento permanece pendente. Amostra B e 237 chamadas finais preservadas. Sem ativação pessoal ou produção, sem mudança de interface. Salon Soft oficial. Para descartar a proposta basta manter o #58. Não há migração nem mudança na instalação.
