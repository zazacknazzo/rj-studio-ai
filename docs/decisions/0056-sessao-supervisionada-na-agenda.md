# 0056 · Sessão do titular na Agenda vinculada

Proposta testada na linha do piloto. A abertura do canal é uma decisão separada.

## Decisão

Para testar a Agenda interna com um único participante, usar
`linked_owner_only=true` no canal e o vínculo de equipe `linked-owner-v1`.
O padrão permanece desligado. Exigir tanto o acesso válido da equipe quanto a
autorização temporária do titular. A prova identifica a instalação e a gerência.
A lista, o diário e o controle externo continuam responsáveis pela admissão,
pelo consumo, pela validade e pela revogação. Respostas manuais do operador,
áudio e atendimento geral ficam fora deste ensaio.

## Alternativas e custo

Uma lista unitária comum não delimita o período de resposta. Reutilizar o
salão pessoal misturaria históricos e permitiria confundir os comprovantes.
Um segundo canal perderia a continuidade do controle mensal. A opção escolhida
exige reconciliar o canal em pausa e manter um vínculo próprio para o ensaio.

Com catálogo extenso, uma etapa da resposta ultrapassou 32.768 bytes.
O caminho de resposta livre usa o limite configurado também na conferência
e na redação. Mantemos a margem, a evidência da operação e o padrão anterior.
Aumentar o limite pode elevar a reserva por chamada e reduzir o número de
turnos possíveis. Conferir preços, saldo e limite da janela antes da ativação.

## Risco e saída

A sessão pode gravar na Agenda escolhida. Usar uma base de ensaio segregada,
com dados fictícios de clientes. Para encerrar, revogar a autorização, pausar,
conferir a autoridade externa, as entregas e os compromissos. Preservar diário,
recibos e consumo. Uma mudança de vínculo exige migração explícita em pausa.
Não substituir a configuração em execução nem recriar a autoridade.

Fontes internas consultadas em 30/12/2026 — [sessão anterior](0050-agenda-e-sessao.md),
[atendimento integrado](0055-atendimento-integrado.md),
[operação](../operations/infra87.md) e
[ensaio com PostgreSQL e Worker local](../../tests/test_luna_owner54.py).
