# 0073 · Verificar se o cadastro cabe no atendimento

## Problema

O ensaio pode conseguir agendar com as ferramentas locais, mesmo que a
combinação de serviços, conhecimentos e equipe ultrapasse o limite de uma
consulta. Cortar o fim do catálogo perde condições comerciais e escolher
serviços por palavra-chave antes da leitura da mensagem pode ocultar a
variação pretendida. Aumentar o teto eleva a reserva financeira por chamada.

## Decisão

- Usar a mesma montagem de entrada para a interpretação, a resposta e a
  avaliação na operação e no ensaio. No ensaio, usar a fala de prova da
  ferramenta como resposta proposta. Medir ainda a confirmação do exemplo
  e a maior prova entre as condições de cada variação disponível, horários,
  resumo, endereço e informações públicas. Comparar o tamanho codificado
  com caracteres especiais, aspas e quebras de linha. Nenhuma chamada a
  um modelo.
- Preservar a lista completa de dados públicos. Em catálogos extensos,
  representar os valores por linhas com colunas explícitas quando isso
  reduz o tamanho. Uma posição vazia significa campo ausente. Cada referência
  continua associada ao mesmo serviço, preço e conjunto de condições. O
  histórico, a fala da pessoa e a resposta continuam integrais.
- Conservar o cálculo conservador existente de tamanho de entrada. Ele mede
  o JSON codificado em UTF-8 mais a margem do adaptador. **Não é a contagem
  de tokens cobrada pelo provedor.** O ensaio deixa 8.192 de folga para
  histórico, proposta e variação das mensagens sob o limite de 64.000.
  O limite efetivo continua sendo conferido antes de cada reserva de custo.
  A margem não garante que toda conversa futura caiba.
- Se o cadastro exceder o limite, permitir salvar e corrigir. Recusar
  aprovação e ativação. Exigir ensaio novo para configurações aprovadas
  antes dessa verificação. Se um turno futuro crescer demais, a conversa
  fica com a equipe. Nunca encurtar a mensagem nem tentar de novo no escuro.

## Evidência e limites

Em uma empresa fictícia com 150 serviços, três profissionais, cinco exemplos
de voz e 60 orientações de 320 caracteres, a maior entrada com 16 mensagens
anteriores passou de 66.946 para 56.929 unidades. A consulta de preço
manteve sua referência. A resposta e a avaliação usaram 54.743 e 54.558.
Com 100 orientações de 490 caracteres, o ensaio recusou a configuração.
No retorno a um cadastro menor, a aprovação voltou a ser possível. Um
histórico excepcional ficou com a equipe sem nova cobrança ou envio.

Outro cadastro deixou 54.376 unidades na primeira pergunta, mas passou a
66.674 ao redigir o preço de uma variação com seis campos extensos. A
verificação da maior prova recusou essa configuração antes da aprovação.
O teste cobre também serviço sem profissional definido que ainda pode ser
consultado por preço.

Os [testes de linguagem](../../tests/test_tribel_language.py) verificam a
reconstrução dos dados e o [teste de despacho](../../tests/test_tribel_dispatch.py)
cobre o limite real com transportes simulados. A leitura correta das colunas
por modelos reais exige uma amostra autorizada e avaliação de qualidade.
Precisão, custo real e naturalidade continuam sujeitos à homologação de campo.
