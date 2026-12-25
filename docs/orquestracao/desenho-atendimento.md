# Uma recepcionista que acompanha o pedido até o fim

[Estado](estado.md) · [D12, D16, D28 e D29](decisoes.md) · [Missão #52](https://github.com/zazacknazzo/rj-studio-ai/issues/52) · [PR #50](https://github.com/zazacknazzo/rj-studio-ai/pull/50)

**25/12/2026 · Parecer do orquestrador sobre [038656e](https://github.com/zazacknazzo/rj-studio-ai/commit/038656e17de9c8225af2459112f74c9ba81968ed).** Proposta para avaliação. As decisões vigentes continuam valendo. Esta análise não abre missão, gasto, contato ou mudança de agenda oficial.

## O produto que eu colocaria à prova

A cliente pode mudar de ideia sem recomeçar a conversa. A recepção consegue abrir um atendimento e entender o que já se resolveu, o que a cliente autorizou e de quem depende o próximo passo. Se ninguém deve fazer mais nada, a conversa termina sem gerar trabalho.

Minha recomendação é preservar os dois Lunas, a agenda, o CRM, o painel e a entrega existentes. Experimentar uma mudança pequena na forma de representar o pedido e comprovar seus efeitos. A primeira comparação deve ser com a ponta da #52. Ela já traz correções que as rodadas anteriores não mediram.

**O maior limite de autonomia no RJ é operacional.** Enquanto o Salon Soft for a agenda oficial e a Lívia não tiver acesso verificado de consulta e gravação, ela pode resolver dúvidas, levantar restrições e registrar a solicitação. Para concluir uma reserva, alguém precisa conferir e efetivar na agenda oficial. Uma segunda agenda desatualizada criaria risco de conflito. Para automatizar a confirmação, escolher depois entre integração comprovada e virada reconciliada para a agenda própria, conforme D16.

### Como a experiência deveria funcionar

Exemplo fictício em mensagens separadas, com valores de tempo ilustrativos.

> Queria fazer pé e mão sexta
>
> Depois das 3
>
> Aliás, só a mão. Tenho que sair às 4. Dá tempo?

Se manicure leva 45 minutos segundo o cadastro e a agenda é externa, uma resposta possível seria “Dá tempo se começar até 15h15. Quer que eu peça pra recepção conferir um horário entre 15h e 15h15 na sexta?”. Se a duração for estimada, qualificar a estimativa. A pergunta é sobre viabilidade. Ainda não há razão para reservar ou criar tarefa. A linguagem é livre.

Depois do aceite, o pedido deve aparecer uma vez para a recepção, já com a restrição de saída. Se a cliente corrigir o dia, atualizar a mesma solicitação enquanto estiver aberta. A recepção precisa conseguir informar uma alternativa ou registrar o que realmente fez. A Lívia retoma do ponto certo se a equipe devolver a conversa e o canal permitir. Uma vaga vista pela equipe, uma opção aceita pela cliente e uma reserva efetivada são acontecimentos diferentes.

**A pergunta de produto para a tela de Pendências** é quanto trabalho sobra para a equipe. Para uma avaliação técnica ou uma conferência pontual, testar se basta obter uma decisão da profissional. Preservar o atendimento integral pela equipe quando solicitado, quando alguém já assumiu ou quando a política exigir. Medir até a resposta chegar à cliente ou haver encerramento legítimo. O simples aparecimento de uma tarefa na tela não mede resolução.

## Evidência disponível

| Prova | Observação | Limite da conclusão |
| --- | --- | --- |
| [A](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/docs/evidence/52/amostra-a.md) e [B](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/docs/evidence/52/amostra-b.md) | Respectivamente 2/8 contra 1/8 e 3/8 contra 0/8 na base. Em [B](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/docs/evidence/52/parecer-b.md) houve fala correta e ficha errada. | Revisões, casos e falhas técnicas diferentes. Não somar as taxas. |
| [Jornadas conhecidas](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8042468826) em bc44a09 | Seis respostas no modo próprio, uma visita apenas no fim. Quatro no externo, um pedido corrigido, zero visitas. | Dois roteiros sintéticos com modelos reais. Sem concluir a comunicação entre equipe, Salon Soft e cliente. |
| [Amostra C](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/docs/evidence/52/amostra-c.md) no mesmo bc44a09 | 1/6 resolvido em cada versão. Candidata entregou 14/18, com três falsos vetos e duas omissões. | É uma amostra pequena. O avaliador também contribuiu no CRM. Não estima desempenho em produção. |
| [CP13](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/docs/handoffs/TICKET-52.md#L284-L305) e [ADR](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/docs/decisions/0048-continuidade.md#L100-L124) | 038656e reforça origem histórica, releitura dos efeitos do CRM, retomada de ofertas e recálculo. [CI aprovada](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51644836699). | Na documentação conferida, D segue reservada. Os resultados de C são anteriores às mudanças. |

### Por que as conversas falharam

- **O autor também erra.** Em C1 ele deixou passar uma autorização e o reparo inventou uma reserva. O auditor conteve a confirmação falsa. Retirar a conferência teria deixado a cliente com uma promessa sem visita.
- **A ordem da prova importa.** Em C2 o autor entendeu o retorno. O auditor exigiu um comprovante antes da gravação. Havia uma tarefa válida, a comunicação divergiu e o caso terminou em silêncio. O CP13 já tenta corrigir isso.
- **Os acertos também localizam o problema.** Em C3 e C4 a dúvida sobre começar às 17h30 e sair às 18h recebeu respostas opostas e corretas, conforme a duração. O encerramento de C3 foi confundido com nova oferta. Em C4 falhou a validação das fontes. É impossível inferir qual seria o voto. Ambos geraram encaminhamento técnico.
- **A fala e a ficha podem se separar.** Em C5 a correção do peso foi entendida, mas o valor estava numa mensagem anterior. A correção para histórico no CP13 ainda deixa a assimetria demonstrada abaixo.

## O que mudaria na engenharia

O [autor](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/src/rj_studio_ai/livia_pg/dialogue.py#L120-L150) já pode pedir cálculo, consulta e ações. Na mesma saída ele também identifica fontes, assuntos em aberto, grupos de cálculo, eventos de ficha, serviços do pedido e às vezes redige a resposta. O [caminho da agenda](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/src/rj_studio_ai/livia_pg/dialogue.py#L887-L958) permite consultar antes do parecer e [executar uma escrita autorizada antes da fala final](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/src/rj_studio_ai/livia_pg/dialogue.py#L1000-L1038). Para parte do [CRM](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/src/rj_studio_ai/livia_pg/crm52.py#L679-L718), a fala é examinada com efeitos propostos que ainda dependem da transação. Trocar o formato da chamada da ferramenta, por si só, deixaria essas responsabilidades no mesmo lugar.

**Hipótese a testar.** Reduzir quantas vezes a mesma decisão comercial tem de ser representada de forma independente. O Luna 1 entende livremente quem quer o quê, quais alternativas está comparando, o que mudou e se ainda falta perguntar algo. O software liga cada escolha à oferta ou ao pedido vigente. Preço, agenda e CRM reaproveitam esse vínculo. A pessoa pode comparar duas opções e reservar apenas uma. Uma cotação hipotética não altera a escolha efetiva.

| Situação | Responsabilidade do produto | Prova necessária |
| --- | --- | --- |
| Dúvida, comparação ou despedida | Luna 1 decide como conduzir. O servidor fornece fatos e contas. Luna 2 verifica o que a fala realmente afirma. | Cálculo de término usa duração. Alegar vaga exige consulta válida. Encerrar pode ser correto. |
| Consulta de agenda própria | Consultar sem gravar. Devolver opções identificáveis com itens, profissional, horário e validade. | A opção escolhida ainda corresponde ao pedido da cliente. Servidor reaproveita os identificadores que já conhece. |
| Reserva, troca ou cancelamento | Verificar titular, escopo, aceite e versão antes do efeito. Revalidar disponibilidade na gravação. Repetição da mesma ação não duplica. | Resultado efetivo fica disponível para redigir e conferir a confirmação. Conflito exige nova opção. |
| Retorno, solicitação externa ou ficha | Distinguir intenção, proposta autorizada e registro efetivo. Conferir no banco o que for comunicado como feito. | Pedido registrado não garante envio. Registro de preferência não autoriza contato. Solicitação externa não ocupa horário. |
| Informação acessória | Permitir que uma anotação incerta fique pendente sem derrubar uma resposta independente e segura. | Identidade, privacidade, revogação, atendimento humano, autorização e fatos usados na fala continuam obrigatórios antes de prosseguir. |

O Luna 2 deve apontar a contradição material e a fonte que a demonstra. Manter a conferência de autorização antes de uma alteração e impedir uma promessa sem comprovação antes da entrega. Quando um veto atingir só uma operação, aproveitar a separação já existente para responder à dúvida sem executar nada, se permitido. Respeitar o teto de chamadas e o bloqueio de segurança. Nenhum juiz de estilo, terceiro modelo ou lista de frases.

### Mensagens seguidas e interrupções

1. Preservar a ordem e a autoria. Agrupar complementos do mesmo atendimento antes de responder. Medir correções durante o processamento. A D29 permite priorizar entendimento sem impor atraso fixo.
2. Se chegar uma correção antes da gravação, invalidar a proposta vencida, conferir a versão na transação e reconsiderar o conjunto. Não manter uma transação aberta enquanto o modelo pensa.
3. Se a ação já ocorreu, partir do recibo persistido. Uma correção pode exigir remarcação. Evitar repetir a reserva ou entregar uma confirmação que ficou desatualizada. Se a entrega for incerta, reconciliar antes de reenviar.
4. Se a gravação for correta e a fala final falhar, mostrar à recepção o efeito e a comunicação pendente. Reaproveitar diário e fila existentes. Demonstrar com falha simulada e reinício. Não presumir que a ausência de resposta desfez o compromisso.

## Contraprova independente no CP13

Em 25/12, no código de 038656e, executei localmente as suítes test_luna_review52, test_scope52, test_catalog52 e test_focus52. Foram 73 aprovações e 5 testes ignorados. Fiz em separado uma injeção de erro com o [simulador de respostas](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/tests/test_luna_review52.py#L54-L82) do projeto. Dados fictícios, sem PostgreSQL, sem canal e sem inferência real. O teste avalia a defesa do servidor se os dois modelos errarem juntos.

| Origem | Valor proposto | Observado na proposta para auditoria e no candidato de ficha |
| --- | --- | --- |
| Atual, 80 gramas | 80 | Aceito |
| Atual, 180 gramas | 180 | Aceito |
| Atual, 180 gramas | 80 | **Aceito indevidamente** |
| Anterior, 180 gramas | 80 | Ausente nos dois pontos |
| Atual, 80 gramas | 180 | Ausente nos dois pontos |

Na terceira linha, “80” aparece dentro de “180”. [field_changes](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/src/rj_studio_ai/livia_pg/dialogue.py#L633-L654) só faz a checagem numérica completa ao buscar uma fonte anterior. [A preparação da ficha](https://github.com/zazacknazzo/rj-studio-ai/blob/038656e17de9c8225af2459112f74c9ba81968ed/src/rj_studio_ai/livia_pg/crm52.py#L442-L478) também admite a substring atual. Com o voto favorável simulado, o turno ficou aprovado. Nos controles negativos o voto programado apontou uma fonte ausente e a execução terminou em falha técnica. Nenhuma linha foi persistida.

**Teste de correção.** Para números, conferir a grandeza completa na fonte autorizada com a mesma regra para a fala atual e o histórico. Conferir unidade, campo, titular e contexto quando aplicáveis. Manter a interpretação da referência com o Luna. Variar magnitude, decimais, duas pessoas e correção posterior. Repetir no PostgreSQL isolado, observar ficha, resposta e pendência. Evitar tanto a gravação incorreta quanto uma confirmação falsa de registro.

<details>
<summary>Reproduzir na raiz de 038656e com ambiente de desenvolvimento já instalado</summary>

```sh
env -i HOME="$HOME" PATH="/usr/bin:/bin" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH=src:tests LIVIA_INTERPRETATION=contextual .venv/bin/python -B - <<'PY'
from test_luna_review52 import run, reading, vote, FACTS, data
from rj_studio_ai.livia_pg import crm52

f = dict(id='f1', type='number', name='Peso em gramas', fill=True,
         purpose='Ajustar a quantidade de cabelo', visibility='care',
         services=[], use=True, days=180, version=1)
for current, previous, value in [
    ('Pra mim são 80 gramas.', 'Oi', '80'),
    ('Pra mim são 180 gramas.', 'Oi', '180'),
    ('Pra mim são 180 gramas.', 'Oi', '80'),
    ('Anota o peso que falei.', 'Pra mim são 180 gramas.', '80'),
    ('Pra mim são 80 gramas.', 'Oi', '180')
]:
    event = dict(kind='field', subject='self', field='f1', value=value,
                 when=None, service=None, condition=None,
                 value_source=None if previous == 'Oi' else 'h0')
    row, wires = run(
        reading(f'Anotei {value} g.', refs=['customer', 'h0'], events=[event]),
        vote('customer', 'h0', claims=[('operation', 'field_updates')]),
        repair=dict(message='Vou conferir.', shown=[]), again=vote('customer'),
        history=[dict(role='user', content=previous)], message=current,
        facts=dict(FACTS, care_context={'fields': [f]}))
    parsed = crm52.Event.model_validate(row['events'][0])
    fact = crm52._fact(None, None, parsed, {'f1': f}, set(),
                       sourced=0 in row.get('sourced_values', []))
    print(data(wires['audit']).get('field_updates'), row['status'],
          fact[1]['value'] if fact else None)
PY
```

</details>

## Experimento que decide o próximo investimento

1. **Comparar com uma base congelada.** Primeiro reproduzir o problema na ponta. Comparar o fluxo atual com uma única mudança por vez, começando por reutilizar a mesma escolha entre cotação, ficha e pedido. Usar os mesmos modelos, catálogo, voz, limites, dados iniciais e objetivos. Reiniciar a base entre ensaios. Observar qual foi a primeira divergência em cada atendimento. Preservar casos inéditos para avaliação independente.
2. **Isolar a causa.** Em diagnóstico offline, fornecer ao fluxo uma interpretação correta preparada pelo avaliador. Se ainda falhar, localizar a primeira divergência entre ferramenta, auditoria, banco e entrega. Fazer também o inverso, com fatos e resultados corretos fornecidos ao autor. Se ele continuar perdendo o pedido, investigar o contexto e a tarefa que lhe foi dada. Nenhum desses controles artificiais pontua como produto resolvendo sozinho.
3. **Testar atendimento completo.** Variar duração, catálogo e pessoa, informação fragmentada, decisão condicional, recusa, revogação, concorrência e falha após gravar. Repetir os objetivos com redações inéditas e interlocutor adaptativo. Usar a mesma revisão na CI, na prova com os dois Lunas e no teste privado. Ensaios pagos dependem do escopo autorizado. Para a agenda externa, incluir uma pessoa na tela da recepção em ambiente fictício até a devolução efetiva à cliente.
4. **Medir valor e risco separadamente.** Informar casos resolvidos autonomamente sobre elegíveis, casos concluídos com equipe sobre os que precisaram dela, pendências sem dono, tempo humano ativo por caso, custo por resolução, latência, falhas de entrega, falsos vetos e erros de gravação. Avaliar a voz às cegas com o proprietário e a recepção, aceitando empate e rejeição de ambas. Silêncio técnico, encerramento desejado e encaminhamento obrigatório recebem classificações distintas.
5. **Decidir.** Reprovar a variante se introduzir compromisso falso, efeito não autorizado, contato após revogação ou duplicação. Preferir a solução mais simples que preserve segurança, demonstre continuidade em casos inéditos e economize trabalho real. Se a ponta resolver tão bem quanto a variante, manter a ponta. Se ambas falharem com interpretação correta, corrigir especificamente a passagem que perdeu o pedido antes de investir no modelo. Uma amostra pequena sem erro não libera produção.

**Custo e reversão.** Ajustar só instruções custa pouco, mas não elimina a divergência demonstrada no validador. Um experimento limitado exige rastrear a escolha e ler os efeitos nas duas modalidades. Reescrever tudo agora também exigiria revalidar isolamento, entrega, permissões, agenda e UI, sem ter isolado o ganho. Fazer a comparação em cópia isolada, sem escrita dupla. Para recuar, voltar à revisão de controle com dados de teste limpos. Preservar o sistema oficial e a instalação anterior.

## Referências de projeto consultadas em 25/12

- [Fresha AI Concierge](https://www.fresha.com/help-center/knowledge-base/ai-concierge/102360-ai-concierge-overview) vincula agendamento ao calendário, clientes e disponibilidade em tempo real. A [Square](https://developer.squareup.com/reference/square/bookings/create-booking) documenta a operação de reserva e a chave contra duplicação. São exemplos de contratos de agenda. A [página do Salon Soft](https://www.salonsoft.com.br/agendamentos.php) não estabelece acesso de integração para esta instalação.
- [Intercom](https://www.intercom.com/help/en/articles/16198358-ask-a-teammate-for-help-with-fin-s-replies-human-in-the-loop) descreve pedir uma decisão à equipe e retomar a conversa em chat e e-mail. A viabilidade no canal da Lívia deve ser demonstrada localmente.
- [OpenAI](https://developers.openai.com/api/docs/guides/function-calling) recomenda resolver em código os argumentos já conhecidos. [Anthropic](https://www.anthropic.com/research/writing-tools-for-agents) discute combinar operações que sempre andam juntas. A utilidade depende de teste no produto.
- [τ-bench](https://arxiv.org/abs/2406.12045) e [avaliação de agentes da Anthropic](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) orientam a comparação entre o resultado esperado e o ambiente final. Nenhuma taxa externa foi usada para prever a qualidade da Lívia.
