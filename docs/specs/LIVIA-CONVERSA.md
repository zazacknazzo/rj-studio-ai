# Lívia • V6 Conversa

A [ordem #40](https://github.com/zazacknazzo/rj-studio-ai/issues/40) atualiza o
[contrato Luna](../decisions/0041-luna.md) e mantém a correção financeira da #39.
Produto PostgreSQL, sugestões e conversa privada usam Responses, gpt-6-luna,
low e store=false. Uma geração normal por turno. A resposta vem inteira em
output_text. O perfil ativo da empresa fornece personalidade, exemplos e fatos
com condições. O histórico literal da conversa preserva papéis e correções.
Apenas um cálculo conferido neste turno autoriza um total.

O adaptador lê uma única proposta de texto sem atribuir intenção, certeza ou
referências. Não há pergunta alternativa obrigatória. O texto pode ser um
esclarecimento. Só o núcleo autoriza encaminhamento por pedido humano, risco,
alteração de agendamento ou veto. A sugestão vetada não fica disponível para envio.
A captura de teste não chama o WhatsApp. A saída aceita passa inteira, sem montagem.

Somente no canal PG contínuo autorizado um veto recuperável pode gerar uma
correção, após liquidação e com segunda reserva e recibo próprios. Revalidar
dono, versão, mensagens e intervenção. Uma autorização de entrega, nunca
reenviar resultado incerto. Sem uma soma comprovada, usar valores individuais.
O contexto financeiro é conservador diante de negativas, inclusive sobre fotos.
Não há consulta de agenda, visão ou fluxo de recebimento de fotos neste canal.

## Publicação e reversão após aprovação

1. Validar a CI da ponta e o commit integrado. Pausar pelo painel, confirmar
   inatividade e ausência de pendências, entrega incerta e reservas sem recibo.
   Fazer backup fechado e validar restauração isolada. Preservar público, Worker,
   diário, testemunha, histórico e configurações. Não há migração de esquema.
2. Conferir em Personalidade e Conhecimento da empresa o ativo, a revisão e
   o rascunho. Na API autenticada GET /api/config, localizar em versions a
   versão indicada por active. Comparar draft, seu document e a voz de origem
   no Git da instalação. Se houver divergência, preservar os dois documentos e
   conciliar edições antes de publicar. Não carregar um catálogo de exemplo.
3. Atualizar o código aprovado mantendo a operação pausada. Comparar campo
   a campo a voz com knowledge/rj-studio-conversa-v6.json e aplicar só as
   mudanças editoriais aprovadas. Usar Publicar no painel ou a mesma operação
   POST /api/config com action publish, revision atual e document do ativo
   com apenas personality reconciliada. Um 409 exige reler e comparar de novo.
4. Conferir a nova versão, a igualdade integral de items e a personalidade.
   Reiniciar e conferir novamente o ativo e a versão carregada. Validar em
   cópia isolada antes de retomar. Reconciliar fila, intervenções e saldo.
   Qualquer diferença mantém a pausa. Retomada somente por decisão da operação.
5. Para recuar, preservar o estado atual, pausar e republicar a voz anterior
   sobre os itens atuais. Restaurar versão inteira apenas se os itens forem
   idênticos e não houver rascunho divergente. Se necessário repor o código
   compatível da #39. Não restaurar banco ou saldo antigos sobre eventos novos.

## Prova reproduzível

Com PostgreSQL descartável, ponte do Worker local, NODE_PATH com Playwright e
CHROMIUM configurados, executar

    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 pytest -s tests/test_pg_pilot.py -k 'luna or one_correction'

As saídas HTTP são sintéticas. Os testes comparam proposta, validação, painel
e captura em cada turno. Não pontuam a qualidade de linguagem de inferência real.
