# Inteligência e testes · #54

## O que foi observado no canal

A primeira sessão restrita no [CP7](https://github.com/zazacknazzo/rj-studio-ai/commit/79acc44ab2cb21b56592061e74f4951eb4f69f51)
usou os dois papéis reais no mesmo canal, com ficha e agenda fictícias. O recibo da
única entrega corresponde ao texto aprovado e ao único destinatário permitido.
Não há confirmação independente de leitura no aparelho. Houve mais duas entradas,
sem outra saída. Quatro chamadas conciliadas, nenhum envio a outro número,
nenhuma visita criada. Conferidas pausa local e remota e ausência de acertos
financeiros pendentes. A janela foi encerrada e a prova local de ativação retirada.
Preservar todos os contadores. Não repetir entradas, criar outra janela ou
considerar o atendimento aprovado. Produção e interface suspensas pelo proprietário.

## Contraprovas em cópias descartáveis

Os retornos dos modelos são programados, inclusive aprovações equivocadas.
Os dados a seguir são inventados. Os testes exercitam o que a aplicação aceita,
grava e entrega quando os modelos se enganam. Não medem naturalidade nem a
frequência desses erros com modelos reais.

| Ensaio | Antes | Resultado esperado e observado no teste corrigido |
| --- | --- | --- |
| Segundo turno, leitura concorrente | O diário expunha a pausa provisória ou a política vazia durante a reconstrução. | As duas leituras aguardam a revisão íntegra. Duas trocas válidas e pausa efetiva nos dois lados ao retirar a aprovação. Mecanismo compatível com o incidente, sem prova da sua causa histórica. |
| Mensagem corrigida em voo | Controle de regressão durante autoria e auditoria. | Ao trocar manicure por pedicure, o rascunho antigo não sai. A nova leitura recebe ambas as mensagens na ordem. Apenas uma resposta, sem encaminhamento. |
| Retomada após entrega | O canal perdia a composição da cotação aprovada. | Rascunho de R$ 99 corrigido para R$ 90. Escova acrescentada ao conjunto leva a R$ 160. Duas cotações, nenhuma visita. O rascunho rejeitado não retorna. Nova janela não herda a referência. |
| Correção de data antes de cancelar | O identificador válido prevalecia sobre a data divergente. A confirmação seguinte podia cancelar a visita errada. | A consulta contraditória retira a proposta. A visita permanece confirmada na versão original. Os casos incluem profissional, serviço, horário, sequência e saída. |
| Comprovante de outro efeito | Um registro de retorno ou outro tipo de operação podia passar pela verificação genérica. | Operação de agenda declarada pelo auditor tem de coincidir com o recibo. A matriz cruza reserva, confirmação de presença, remarcação e cancelamento. Uma correção da fala não repete a escrita. |
| Preço, teto e saldo | Um cálculo interno, um número idêntico no histórico ou o preço de outro conjunto podiam justificar a quantia. | Com teto de R$ 200 e design de R$ 63, o saldo é R$ 137. Incluir um cálculo de coloração de R$ 137 nos bastidores não justifica anunciar sobra de R$ 63. Conferir papel, origem e cálculo. |
| Unidade, variante e gratuidade | Centavos, sinal negativo e moedas distintas podiam comprovar um teto em reais. Referência qualificada contornava validação da publicação. | Prova em centavos inteiros com unidade compatível, sem conversão. Conferir publicação ativa inclusive em variantes homônimas. Uma gratuidade exige o serviço publicado como gratuito. |

## Reprodução

Executar no clone de testes. Não fornecer chaves do canal nem dos modelos.
A primeira passagem sem PostgreSQL nem Worker teve 711 aprovações e 103
casos condicionais fora da execução. Em outra passagem, os cinco casos
de concorrência, interrupção e composição de cesta passaram com PostgreSQL
e Worker de loopback. Não somar as execuções. Há sobreposição entre baterias.

```sh
export PYTHONPATH=src:tests:checks/livia
.venv/bin/python -m pytest -q -o addopts='' tests/test_owner_replay54.py tests/test_luna*.py tests/test_quote_proof.py tests/test_quote51.py tests/test_agenda_coordinates54.py
# Em PostgreSQL descartável preparado conforme a suíte do piloto
LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT="$PORTA_DE_TESTE" .venv/bin/python -m pytest -q -o addopts='' tests/test_luna_replay54.py tests/test_luna_owner54.py::test_accepted_quote_followup
```

## Limites

A interpretação continua com o Luna 1. A conferência semântica continua com
o Luna 2. Um erro compartilhado sobre o sentido da conversa ou uma afirmação
omitida no parecer pode escapar. O verificador monetário não é um conversor
universal. O ensaio não reconstitui cotações antigas, não avalia o telefone
do titular e não instala as mudanças na revisão em uso. A próxima prova
real exige autorização própria. A troca da agenda oficial permanece suspensa.

## Regressões identificadas na integração do CP9

O [primeiro job Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51988023751/job/160739519355)
reprovou 4 de 1.080 casos. A cópia local reproduziu exatamente as quatro
falhas em dez testes. O recorte de 254 casos que havia passado não
incluía as jornadas de histórico de estimativa e retirada de proposta.
Preservamos os testes originais.

- A diferença entre R$ 120 e R$ 75 era comprovada e removida da lista
  comercial. A auditoria seguinte confundia a lista vazia com uma cobrança
  sem unidade. Aceitar a comparação verificada, sem criar nova cotação.
- Um orçamento individual entregue de R$ 369,50 permite calcular sobra
  de R$ 30,50 sobre R$ 400 e cotar outro serviço avulso. Uma referência
  histórica única, identificada e de uso apenas histórico, pode servir
  de base para a diferença. O preço antigo não volta a valer como oferta.
  A indicação explícita de cálculo pelo auditor continua prevalecendo.
- Em duas jornadas, a pessoa informou o nome após desistir de uma opção.
  A barreira contra alegações sobre políticas da empresa tinha impedido
  o reconhecimento do nome informado. A própria entrada pode comprovar
  a apresentação atual da titular se o nome selecionado constar nela.
  A escolha anterior continua vencida e não há visita gravada.

As 13 provas complementares de `test_luna_provenance54.py` separam os
casos legítimos de erros de um real, fonte divergente, terceira pessoa,
troca de cálculo e reuso sem autoridade. O teste de diferença não aceita
uma aprovação sem o cálculo exato. A atribuição semântica das declarações
continua a depender dos Lunas.

Na cópia corrigida, 724 testes locais sem serviços passaram, com 103
condicionais fora dessa execução. Repetidos os 25.156 controles numéricos
e de horário e as respostas capturadas nos oito diálogos sintéticos e nos
12 pareceres cegos. [Método e resultados atualizados no PR 57](https://github.com/zazacknazzo/rj-studio-ai/pull/57).
A avaliação não contém mensagens do WhatsApp pessoal. A inspeção de
fechamento do CP7 confirmou conciliação com o túnel e o painel parados.
