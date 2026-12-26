# Recepção após a comparação P

[CP17 a50d8bf](https://github.com/zazacknazzo/rj-studio-ai/commit/a50d8bfa5b781a8ca6df76522b3e9c06d48e0293)
foi o controle local destas correções. [R](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8096779388)
e [P](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8096903647)
exerceram os Lunas reais. P virou regressão depois da leitura dos resultados.
A prova de superioridade falhou. Os dois lados resolveram 2 das 6 tentativas
elegíveis para autonomia e nenhum resolveu o objetivo repetido nas duas vezes.
A confirmação incorreta de uma retificação impediu aprovar a ficha automática.

## Origem dos desvios e contraprovas

| Origem | Primeiro desvio | Contraprova programada e estado verificável |
| --- | --- | --- |
| R | O autor omitiu o teto na pergunta interna. O texto original ficava atrás da janela de decisão. | [Navegador](../../../checks/livia/browser53_decision.py) em 1440 e 390 px. Na tarefa com o resumo incompleto, a própria responsável vê o limite por extenso e a condição original ao decidir. A troca de versão fecha a janela. Ao delegar, a gerência deixa de ver o trecho na janela. Após devolução, a decisão de R$ 369,50 persiste sem novo envio. |
| P1r | A identificação veio da entrada correta mas o servidor ainda exigiu nome no aceite. | [Vínculo](../../../tests/test_agenda_binding53.py) com apresentação na primeira mensagem sem evento e aceite na segunda. O autor indica a origem e o auditor a confere. Uma visita, uma titular e a mesma ficha. Nenhuma visita com nome parcial, eco da assistente, veto, ausência de prova específica ou sem consentimento atual. |
| P2 | A candidata esclareceu a escolha ambígua. | [Uma fala em cinco histórias](contexto.md). A expansão de uma referência não concede autorização nem escolhe entre duas opções. |
| P3 | A continuação do autor negou a resposta profissional que ele próprio selecionou. Veto correto. | [Estado da decisão](../../../tests/test_luna_context53.py). Depois da seleção, a continuação e as conferências recebem a decisão como respondida com as condições e o preço da mesma autorização. [Recibo e valor](../../../tests/test_agenda_history53.py) exigem entrega. |
| P4 | A ferramenta recusou 180 sem unidade. O auditor aceitou uma confirmação falsa sem reconhecer a alegação de escrita. O banco ainda continha 80 g. | [Ficha](../../../tests/test_agenda_ficha53.py). O servidor descarta a proposta anterior à recusa. O autor responde a partir do resultado. A fala depende de voto específico sobre alterações recusadas. Sem essa prova, nenhuma confirmação e o histórico ativo permanece em 80 g. Uma retificação nova com 180 g substitui o registro. |
| P5 | Havia duas propostas com parcelas em outra ordem. O verificador aceitou a resposta, mas o servidor exigiu a ordem interna de cálculo. | [Ordem das parcelas](../../../tests/test_luna_context53.py). O auditor relaciona as parcelas citadas ao cálculo por índices. O servidor confere a permutação inteira, os centavos e o total. A ordem comercial original permanece no recibo. Sem vínculo, com repetição, lacuna ou outra associação, a troca não é aceita. |
| P6 | A vaga foi ocupada antes da escrita. O auditor preferiu uma oferta vencida ao resultado da disputa. | [Interrupção](../../../tests/test_agenda_interruption53.py). Após o conflito, a continuação e o voto recebem somente a disponibilidade atual. Oferta anterior arquivada no diário. A cliente pode escolher uma alternativa. Nenhum recibo indevido. |
| Revisão independente | Saldo e preço avulso exigiam repetir o preço anterior para o cálculo passar. | [Proposta já recebida](../../../tests/test_agenda_history53.py). O saldo usa a base exata autorizada mesmo que apenas o preço do corte tenha sido citado. Só o corte aparece na nova cotação. A versão do interesse anterior não muda. |

Os testes da tabela injetam respostas na fronteira dos modelos. Eles isolam
as causas, sem simular um novo julgamento de qualidade por pessoas. O teste
da janela usa tags como texto para verificar o escape. A conversa já estava
autorizada na tela de Pendências. A tela usa apenas mensagens recentes
da mesma cliente e versão. O trecho não é gravado na tarefa nem copiado
para a decisão. Os originais continuam na conversa vinculada.

O servidor exige origem única, literal integral, autoria da entrada e a
janela de 24 horas da identificação provisória. A referência parte do
histórico filtrado e conserva a hora original. A conferência de identidade
não renova consentimento nem substitui o controle de colisões. No retorno
da ferramenta, o horário oferecido antes de uma disputa deixa de ser fonte
de disponibilidade atual. A validade da opção, o titular e a disponibilidade
na execução permanecem sob controle da agenda.

Não há dedução de intenção por palavras. O autor ainda pode omitir uma
restrição e o segundo Luna pode deixar passar uma afirmação implícita.
Um voto explícito reduz ambiguidade, sem eliminar erros compartilhados.
Nos casos de recusa de campo o novo plano usa até quatro chamadas, com
possível aumento de custo e latência. Uma correção de medida sem unidade
comprovada continua sem gravar. O primeiro Luna escolhe como esclarecer.

## Reproduzir

Seguir a [montagem isolada](acesso.md). Não usar credenciais do provedor.

    export LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia
    .venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna*53.py tests/test_eval53.py
    LIVIA_BROWSER53=1 .venv/bin/python -m pytest -ra checks/livia/browser53*.py

A [comparação privada](AVALIACAO.md) preserva o controle 038656e.
O [PR](https://github.com/zazacknazzo/rj-studio-ai/pull/50) registra os
SHAs verificados, testes completos, retidos e custos conciliados.
