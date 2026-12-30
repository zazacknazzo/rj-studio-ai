# 0054 · Uma visita da conversa ao balcão

Proposta no [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66)
sobre o #65. Preserva D33, D37, D38, D39 e o [recibo da operação](0053-confirmacao-com-recibo.md).

## Decisão

A recepção ligada ao canal interno usa a Agenda do próprio canal. Identidade
da empresa, perfil, repositório de dados e configuração da Agenda precisam
coincidir. A ficha usa a próxima visita visível da titular identificada,
com a projeção de horários permitida ao operador. Perder a autorização
retira o atalho. O canal com Agenda externa não ganha reservas por essa via.

A alternativa de copiar visitas entre bases exigiria reconciliar bloqueios,
versões e cancelamentos em duas origens. Usar uma só transação permite
disputar a última vaga sob o mesmo controle de concorrência. Exige que
a recepção e o canal funcionem ligados à mesma base antes de ativá-los.
A instalação avulsa não comprova esse vínculo.

O autor escreve livremente. O servidor pode inserir os inícios exatos das
opções selecionadas antes da revisão factual. Se a composição cotada for
mais ampla, a oferta parcial precisa discriminar os serviços que cabem.
Conferir os literais de data e hora suportados na proposta e no relato da
operação evita aceitar um identificador válido com outra hora escrita.
Isso não prova o sentido de toda expressão em linguagem natural.
Há risco de bloquear uma resposta correta em grafia ambígua.

Se a visita ou ficha mudar depois do recibo, verificar a prova de novo na
saída. Sem início de envio, o dono atual da tentativa pode encerrar a
entrega obsoleta e pedir revisão humana atomicamente. Preservar a operação
de Agenda e seu histórico. Se o envio já começou ou for incerto, manter a
proteção contra repetição. Não aplicar essa decisão retroativamente.

## Custo e saída

Sem novo serviço, tabela, fila ou terceira IA. O canal continua fechado.
Enquanto o piloto estiver isolado, voltar ao #65 com a fila reconciliada
e as reservas automáticas desligadas. Uma futura migração do salão exige
inventário, cópia verificável, ensaio de restauração e autorização própria.

[Provas e limites da segunda auditoria](../evidence/54/integrada-d54.md).
