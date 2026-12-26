# Quem pode liberar uma decisão técnica

Revisão independente da #53 em PostgreSQL descartável, com duas sessões da mesma
empresa, dados fictícios e captura local. O teste de autorização usa a API e a
fila reais, com leitura da cliente programada. Sem modelo pago ou envio externo.

## Motivo da correção

Reproduzi duas permissões indevidas antes da mudança. Uma pessoa da recepção
conseguia se atribuir uma decisão que estava com a gerência. Também conseguia
responder com uma versão antiga depois de perder e recuperar o acesso quando
ninguém consultava a fila entre essas ações. A API respondeu 200 nos dois casos.

Agora cada pergunta começa sob responsabilidade da gerência. A gerência e a
pessoa designada podem reatribuir, adiar ou concluir a tarefa. Só a pessoa
designada pode liberar a orientação e o orçamento. A escolha usa uma conta
individual ativa da empresa com acesso à recepção ou a conta da gerência.
A delegação registra a versão da concessão. Uma mudança de versão encerra a
delegação em aberto, inclusive se a concessão seguinte usar o mesmo e-mail.
Na atualização da fila, pendências sem responsável válido voltam à gerência.
Também se exige a versão da tarefa no momento da gravação.

A transferência de uma conversa mantém o atendimento humano e não altera a
atribuição da decisão. Uma nova pergunta sobre a mesma ficha reutiliza a
pendência e exige nova autorização. A decisão substituída fica no histórico
da equipe, sem exposição como decisão vigente no contexto da Lívia.

## Reprodução

Com as [dependências locais e o PostgreSQL de teste](acesso.md) já preparados,
execute a partir da raiz da revisão.

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -q tests/test_agenda_delegation53.py tests/test_agenda_desk49.py tests/test_agenda_choice53.py::test_human_answer_scoped_to_first_new_turn_and_current_request

Os três [casos de delegação](../../../tests/test_agenda_delegation53.py) passaram
em 35,27 s. A primeira execução de regressão passou os dois casos iniciais, o
escopo da decisão humana e a troca de turno em 50,13 s. As contagens se sobrepõem.

No Chrome local, com requisições encaminhadas à aplicação isolada por Playwright,
abri a mesma tarefa em duas sessões. Em 390 px a recepção via a pergunta sem
controles de edição. Em 1.440 px a gerência escolheu a pessoa em uma lista com
as duas contas. Após salvar e reabrir, a gerência manteve a atribuição disponível
e perdeu o botão de liberar. Em 390 px a pessoa designada liberou a orientação e
R$ 198,50. O registro retornou 19.850 centavos. Essa prova levou 17,67 s e não
envolveu um celular físico.

## Limites

A validação cobre as atribuições em aberto, a autorização no ato de responder
e a consulta à decisão ativa. Não mede o julgamento técnico de uma profissional
nem o uso conversacional de uma avaliação pelo modelo. A revogação de acesso não
apaga orientações históricas já liberadas. Os testes usam a concessão de recepção
do piloto e não medem um ciclo de desligamento e readmissão de conta na empresa.
