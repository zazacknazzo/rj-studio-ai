# Revisão independente da fila de contatos · #51

Quem implementou a agenda revisou o código de retorno comercial em
`crm_turn`, `crm_leads` e `tasks`. O agente responsável pelo CRM recebeu as
contraprovas e corrigiu os módulos. O revisor repetiu os casos após os ajustes.

## Método

Antes das correções, em `bdae53a`, simulei propostas de interpretação com trecho
integral e titular própria, inclusive propostas incompletas ou contraditas pelas
mensagens. Mantive a política entre turnos e intercalei respostas da equipe já
aceitas. A cada passo rodei a resolução de interesses, a projeção pública dos
interesses e a formação da fila. A data local foi fixada em 24/12/2026.

O critério foi a presença, o assunto e o vencimento das tarefas de retorno. Uma
tarefa para conferir a permissão não autoriza contato. Os controles positivos
evitam que uma suspensão geral esconda regressões.

| Diálogo ou omissão simulada | Antes | Depois |
| --- | --- | --- |
| Equipe promete chamar sobre escova, cliente recusa contato sobre escova | Retorno dia 25 | Conferência |
| Mesma promessa, cliente troca escova por corte | Retorno dia 25 | Conferência |
| “Não vou te chamar amanhã, combinado.” | Retorno dia 25 | Sem retorno |
| Pedido genérico de contato seguido de recusa sobre escova | Retorno dia 25 | Conferência |
| “Agora só corte, esquece o restante.” com evento de troca e sem retirada | Retorno sobre escova | Conferência |
| “Me chama na semana que vem.” sem data interpretada | Retorno dia 24 | Sem retorno antecipado |
| “Me chama assim que a vaga abrir.” com condição omitida | Retorno dia 24 | Sem retorno antecipado |
| “Me chama. Amanhã.” | Retorno dia 24 | Retorno dia 25 |
| Retira escova e recusa qualquer retorno com recusa omitida pelo autor | Conferência | Conferência |
| Retira escova e pergunta sobre corte após pedir retorno para os dois | Só o retorno do corte | Só o retorno do corte |

Uma verificação adicional revelou duas tarefas para o pedido e a reafirmação
humana do mesmo compromisso. Após a correção, “Vou te chamar amanhã sobre a
escova” manteve uma tarefa no dia 25. O controle “depois de amanhã” manteve as
duas obrigações nos dias 25 e 26.

## Reprodução e limites

Os [dez casos](../../../tests/test_luna_crm_review51.py) passaram no Mac.
Os controles de agrupamento também constam em
[contato](../../../tests/test_luna_contact51.py).

```sh
PYTHONPATH=src:tests .venv/bin/python -m pytest tests/test_luna_crm_review51.py tests/test_luna_contact51.py
```

Esta revisão isolou a decisão comercial. Substituí a gravação de interesses
por armazenamento em memória. Não exercitei aqui transação SQL, reconciliação
de tarefas já gravadas, interface do painel, transporte ou qualidade da
interpretação paga. As provas de integração estão separadas em
[retorno](retorno.md). Os diálogos desta página não entram na contagem do canal.
