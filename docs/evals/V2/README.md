# V2 · Memória e recuperação híbrida

Em 23/12/2026, no Mac Apple Silicon, a bateria de 34 testes passou sem pulos
em 190,72 s com PostgreSQL 17.12, pgvector 0.8.2, Python 3.14.7 e os
[pacotes locais](../../../requirements/memory.txt). Os dados são fictícios.
O [MiniLM](../../decisions/0044-memoria.md) quantizado executou inferência real
na CPU. O gerador e o auditor da conversa usaram respostas simuladas. O envio
usou captura. Custo de provedor R$ 0. Energia, tráfego e tempo de manutenção
não foram medidos. Esta bateria não autoriza ativação comercial.

## Reprodução

Usar uma cópia isolada de testes conforme o job agenda-postgres, com a chave
privada local de provisionamento e o estoque de extensões do cluster descartável.
O script de instalação baixa os dois arquivos públicos e verifica cada SHA-256.
A aplicação funciona sem acesso ao repositório de modelos depois da instalação.

```bash
.venv/bin/python -m pip install -r requirements/memory.txt
.venv/bin/python scripts/livia_memory_model.py
LIVIA_PG_PORT=56448 LIVIA_PG_TEST=1 LIVIA_SEMANTIC_TEST=1 \
  .venv/bin/python -m pytest -s -ra tests/test_memory*.py
```

Na segunda execução, incluir também
`tests/test_crm.py::test_memory_correction_concurrent_edit_and_identity`.
Os 35 testes passaram em 79,49 s. O painel de cadastro refletiu a correção
de 100 g para 120 g. Uma gravação concorrente posterior à exclusão recebeu
HTTP 409 e uma divergência de nome bloqueou o vínculo até a conferência.

## Como ler os resultados

A [amostra de busca](../../../tests/test_memory_pg.py) contém cinco episódios
positivos, oito perguntas com uma referência rotulada e distrações de outras
pessoas ou com uso proibido. Acerto nos três primeiros exige a presença do
identificador alvo. A CI exige no mínimo seis de oito, ganho sobre busca textual,
associação exclusiva do penteado à visita e esclarecimento diante de duas visitas
plausíveis. Troca de pessoa, vazamento de memória, ressurreição ou resposta
assertiva ao caso ambíguo falham o teste. Foi usado o mesmo conjunto durante
a calibração. Não representa desempenho em uma amostra independente.

| Caso | Pergunta sintética | Alvo | Posição na busca híbrida |
| --- | --- | --- | --- |
| M01 | Quero aquele cabelo de antes do casamento | Penteado de noiva | 1 |
| M02 | Lembra como fiquei para as bodas? | Penteado de noiva | 1 |
| M03 | Que penteado fiz na minha colação? | Formatura | 1, também recuperou o penteado de noiva |
| M04 | Fiz algo antes de ir à praia? | Férias | 1 |
| M05 | Pintei as unhas de qual cor? | Manicure | 1 |
| M06 | Meu cabelo estava muito seco, como tratamos? | Hidratação | Não encontrado |
| M07 | Fiz uma trança na formatura? | Formatura | 1 |
| M08 | Qual era o tom do esmalte na manicure? | Manicure | 1 |

- **Recuperação.** Sete acertos de oito na primeira posição e entre os três
  primeiros. A busca somente textual encontrou três de oito entre os três
  primeiros. A consulta do casamento não teve resultado lexical. A pergunta
  sobre hidratação ficou abaixo do limiar e sem termos correspondentes.
  Deve-se pedir mais contexto. Um acerto de busca não implica que se possa
  afirmar que o episódio é o correto.
- **Latência.** Com o modelo já carregado e outras suítes concorrentes no Mac,
  os oito tempos de codificação e consulta PG foram 53,0, 67,2, 45,5, 64,8,
  60,7, 32,0, 18,3 e 108,0 ms. Mediana de 56,85 ms. Não inclui a primeira
  carga, o reprocessamento dos documentos, o navegador ou geração da resposta.
  Na segunda execução, a mediana foi de 9,15 ms e o máximo de 13,3 ms.
  As posições dos resultados se mantiveram. Esses tempos ilustram a variação
  de carga da máquina e não constituem metas de serviço.
- **Gravação.** A [amostra de extração](../../../tests/test_memory_extract.py)
  verificou 29 declarações, negações, dúvidas e entradas inaplicáveis.
  Houve zero divergências dos valores esperados e zero atribuições indevidas
  nos seis exemplos de terceiros ou grupos. A parte de banco verificou o
  complemento em fragmentos, a preferência mais recente, a correção humana,
  a recusa em fornecer dados e um evento recebido fora de ordem.
- **Isolamento e revogação.** A consulta por outra empresa, por profissional
  restrita ou por perfil de leitura não devolveu o conteúdo. A cópia bloqueou
  a regravação de um vetor cuja memória foi apagada entre leitura e escrita.
  A reindexação e a repetição da mensagem original após reinício não
  recuperaram o fato apagado, o valor restrito ou a preferência anterior.
  Uma viagem vencida e uma visita cancelada ficaram fora do resultado.
  Uma prova posterior reproduziu a volta indevida de 100 g com um novo
  identificador de mensagem e horário entre a origem e a exclusão. A gravação
  agora confere o instante da revisão ou expiração. A repetição bloqueou os
  100 g antigos e aceitou 120 g informados depois. Esse teste e o cenário
  da visita verificada, com relato separado do serviço realizado, passaram
  em 34,83 s.
- **Ordem dos eventos.** A primeira prova retrocedia juntos os horários de
  envio e recebimento. Ao entregar tudo no presente, um aviso antigo de
  microlink substituiu a declaração mais recente de queratina. A correção
  usa a hora original comprovada pelo recibo, descarta eventos fora de ordem
  e corta o histórico de mensagens até a chegada da informação obsoleta.
  Sem origem temporal verificável, a extração automática fica suspensa para
  a mensagem. O cenário passou em 21,66 s, incluindo o descarte dos 100 g
  enviados antes da exclusão e recebidos depois dela.
- **Decisão.** O teste acompanhou a conversa desde a entrada, com consulta
  PG e captura da resposta. Uma visita válida produziu uma pergunta de
  confirmação. Adicionar uma segunda visita plausível produziu um pedido
  de esclarecimento, zero afirmações indevidas em um caso ambíguo.
  A verificação de ausência de visita depois de um cancelamento também pediu
  esclarecimento no contexto. A simulação não mede a qualidade do Luna real.
- **Migração e recuperação.** Dois ciclos de atualização e uma leitura com o
  migrador base da Agenda preservaram cadastro e visita. A prova não é uma
  restauração comercial nem um teste de recuperação conjunta de testemunhas.
  Em uma cópia de teste parada com três memórias, a execução adicional do
  [script de reconstrução](../../../scripts/livia_memory_rebuild.py) gerou
  exatamente um vetor. A memória vencida e a restrita ficaram de fora.

Durante a revisão, um limiar de 0,28 admitiu uma manicure como alternativa
ao penteado. A Lívia pediu esclarecimento desnecessário. Em 0,35, o resultado
de formatura caiu para a segunda posição em uma execução. A calibração atual
de 0,34 prioriza interpretação conservadora. Antes de qualquer liberação, medir
uma nova amostra independente, incluindo referências regionais, variação de
hardware, serviços parecidos e pedidos misturando pessoas.
