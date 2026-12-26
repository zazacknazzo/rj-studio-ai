# Lívia 53 · Evidência de homologação

A [missão](https://github.com/zazacknazzo/rj-studio-ai/issues/53) continua
o [PR 50](https://github.com/zazacknazzo/rj-studio-ai/pull/50). Os SHAs de
ensaio, resultados de CI e pareceres posteriores ao congelamento ficam no
PR para preservar a revisão avaliada. Use as galerias privadas antes de ler
os diagnósticos. Não houve aceite humano de naturalidade.

## Revisão D33

[Prova de contexto e efeitos](contexto.md) · [Entrada e entrega](fronteiras.md)
· [CRM e tarefas](consumidores.md) · [Inicialização manual](manual.md).
Para o resultado com os modelos reais e a CI da revisão instalada, consultar
o PR após os votos. A [extensão](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085258509)
interrompida durante a revisão não conta como avaliação inédita concluída.

## Como distinguir as provas

- As provas abaixo exercitam o produto em banco descartável. Nas provas
  controladas, os dois papéis de modelo foram programados. A captura
  registra a resposta aceita, inclusive a ausência de entrega. O material
  de inspeção considera efeitos em PostgreSQL além da fala.
- A [avaliação pareada](AVALIACAO.md) exerce os dois GPT-6 Luna
  reais, com conta de teste e dados inventados. A ficha do teste livre
  tem outra empresa, outro saldo e autorização por sessão.
- Em 26/12/2026, o controle [038656e](https://github.com/zazacknazzo/rj-studio-ai/commit/038656e17de9c8225af2459112f74c9ba81968ed)
  ainda admitia 80 g como parte de 180 g quando os modelos se enganavam
  juntos. O [primeiro checkpoint](../../handoffs/TICKET-53.md) localizou
  a divergência antes da escrita. A [amostra A](../52/amostra-a.md) em
  dbf612f teve 2/8, a [B](../52/amostra-b.md) em 17a8276 teve 3/8 e
  a [C](../52/amostra-c.md) em bc44a09 teve 1/6. As revisões tiveram
  perdas de contexto, bloqueios de cálculo e transferências sem resolução.
  São populações e códigos distintos. D permanece reservada. Não somar
  essas notas nem atribuí-las ao controle.
- A [amostra E](amostra-e.md) reprovou 2640e2e. A amostra F exerceu
  454f888. Ao abrir os resultados para correção, cada uma tornou-se
  regressão. O revisor separou uma amostra adicional antes de abrir F.

A [revisão após R e P](revisao-final.md) reúne as contraprovas de
identificação, recusa de campo, resumo de decisão, saldo, composição
e oferta ocupada. Leia os detalhes de cada comparação após votar.

## Matriz A–K

| Jornada | Prova realizada e limite |
| --- | --- |
| A | [Contas e recuperação](acesso.md), [grade e operação por perfil](ux.md), [mesma empresa em três inícios](compartilhada.md). Computador e toque emulado. Sem aparelho físico ou rede pública. |
| B | [Fragmentos e correções durante a geração, voto e saída](interrupcoes.md), [espera no navegador](laboratorio.md). Uma resposta vigente. |
| C | [Alternativas, troca parcial, preço e reserva](escolha.md). Duas profissionais, uma única visita. O valor da diferença não é uma cotação. |
| D | [Duração e limite de saída](escolha.md). Desistência com autorização aguardando nome foi uma reprovação material. A nova prova tenta efetivar a reserva depois da retirada. |
| E | [Veto e retorno](retornos.md) e [controle do segundo Luna](../../../tests/test_luna_review52.py). Pedido incompatível não grava. Uma resposta pode ser refeita sem autoridade de escrita. |
| F | [Valor, histórico e duas pessoas](../../../tests/test_agenda_ficha53.py), [contraprovas da origem](../../../tests/test_luna_evidence53.py), [revogação](../../../tests/test_agenda_individual53.py). Verifica valor na ficha e memória ativa ou inativada. |
| G | [Veto, interrupção real de processo, falha SQL e entrega incerta](interrupcoes.md). O [teste de recusa local](../../../tests/test_agenda_interruption53.py) preserva a operação e permite uma nova pergunta mesmo sem a confirmação anterior. |
| H | [Duas sessões, resposta perdida e transferência](ux.md), [bloqueio durante o voto](interrupcoes.md), [edição humana e nova leitura](compartilhada.md). |
| I | [Delegação e mudança de concessão](delegacao.md), [correção enquanto espera e preço condicionado](../../../tests/test_agenda_individual53.py). Sem contatar a cliente por iniciativa da IA. Fotos estão desativadas. |
| J | [Retorno corrigido, recusa, pedido externo e autorização interna](retornos.md). [Conferência e volta fictícias](virada.md). O salão continua usando o Salon Soft. |
| K | [Modelo indisponível, orçamento e pausa](interrupcoes.md). O trabalho da equipe segue disponível. Aceite da saída não equivale a ciência pela cliente. |

## O que o segundo ensaio obrigou a mudar

A comparação real em 454f888 expôs uma resposta que prometeu retirar um peso
da ficha sem alterar a memória. O autor tinha proposto um campo nulo e o
auditor aprovou a fala sem declarar a operação. Agora o servidor sinaliza
explicitamente a proposta de retirada, exige voto sobre autorização e
confere na mesma transação que não restou valor ativo. Um nulo sozinho
não autoriza excluir um dado. A inativação não apaga a mensagem de origem.
A prova usa 181,5 g, duas representações de retirada e uma pergunta sem
autorização. Se a equipe editou o valor, a falta de uma baixa comprovada
impede a confirmação automática.

Em outra conversa o verificador desconsiderou o valor estruturado liberado
pela responsável por ter havido uma condição de avaliação presencial.
A decisão passou a apresentar separadamente a estimativa individual e as
condições. A contraprova programada mostrou ainda que um preço realmente
dito de R$ 298,50 não chegava ao CRM. O serviço sob avaliação não fazia
parte da tabela de serviços agendáveis. Agora o recibo vincula o orçamento
individual ao serviço, pessoa e versão da oportunidade. A ficha muda para
cotado só após o aceite. O serviço continua sob avaliação na consulta
seguinte. Uma decisão de outra versão ou concessão não pode ser reutilizada.

Outros desvios aconteceram quando a busca correta continha alternativas e
uma conclusão sobre o horário exato, quando a fala incluía um total sem
uma segunda lista de itens ou quando o autor copiava só a frase de aceite
e omitia o nome da mesma entrada. A ferramenta agora usa a composição da
consulta também para cálculo. A disponibilidade e a busca negativa têm
provas independentes. A referência de autorização aponta para a entrada
inteira, ainda sujeita ao voto, titularidade, oferta e versão. O autor
indica a titularidade da cotação uma vez. A projeção da ficha depende dos
itens comprovados, sem dar a uma comparação poder de reserva.

## Reprodução

Em PostgreSQL descartável com os requisitos do [ensaio de acesso](acesso.md),
a partir da raiz do checkout, use os comandos abaixo. O acesso a Chrome e
WebKit é exclusivo dos testes adicionais de navegador. A CI exerce os testes
da agenda com o adaptador local workerd. Não usar o banco do proprietário.

```sh
export LIVIA_PG_PORT=56653 LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia
.venv/bin/python -m pytest -ra tests/test_agenda*53.py tests/test_luna_evidence53.py tests/test_eval53.py
LIVIA_BROWSER53=1 LIVIA_EVIDENCE53=work/ux .venv/bin/python -m pytest -ra checks/livia/browser53*.py
```

A [especificação](../../specs/V2.md) e a [decisão](../../decisions/0049-recepcao.md)
distinguem o aceite de equipe, a qualidade da conversa e a entrada comercial.
Nem a simulação nem a amostra pequena asseguram comportamento futuro.

## Terceira comparação e contraprovas

O [ensaio F](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8084502462)
antecedeu G. Em G a candidata [e0b2aba](https://github.com/zazacknazzo/rj-studio-ai/commit/e0b2aba04fa0a58344ec3a41c690006aeadd5cb5)
resolveu 3 de 5 tentativas elegíveis sozinha. Duas outras resoluções
exigiram a mesa. O controle não completou um objetivo. As duas repetições
de consulta após alteração humana localizaram a nova hora. A pendência
anterior de comunicação permaneceu visível. Uma decisão liberada com
condições foi citada pelo auditor em vez da chave do cálculo. O servidor
reteve indevidamente a proposta apesar dos dois votos favoráveis.

Reproduzimos os dois bloqueios de uma decisão com e sem cálculo explícito,
mais dois de busca por horário e uma divergência na ficha projetada.
As [provas do contrato](../../../tests/test_luna_evidence53.py) também
recusam autorização ausente, centavos incorretos e oferta divergente.
O [ensaio transacional](../../../tests/test_agenda_individual53.py)
exercita as duas fontes de uma decisão, conferindo o valor no CRM.

Uma [contraprova independente](../../../tests/test_agenda_revocation53.py)
encontrou ainda um campo omitido pelo limite de contexto que o CRM aceitava
inativar por identificador sem a confirmação separada. A reprodução mudou
o registro de ativo para inativo. A revalidação do escopo passa a confrontar
o conjunto autorizado, os tópicos visíveis e os efeitos na transação.
Ver [decisão](../../decisions/0049-recepcao.md). G passa a regressão.
Os relatórios de avaliação posteriores ficam no PR. Eles discriminam
qualidade observada com os modelos e comportamento controlado do servidor.

## Quarta comparação e regressões

H exerceu [6712624](https://github.com/zazacknazzo/rj-studio-ai/commit/6712624f9fe58a57cb54cc3a8fa0ba451b1975ca)
em seis pares e 48 entradas. A candidata resolveu 3/5 tarefas elegíveis
sem destravamento e o controle 1/5. Mesmo com preservação dos horários,
as duas perguntas sobre possível remarcação criaram oportunidades
indevidas no CRM. A retirada de consulta manteve uma indicação obsoleta
para responder à pergunta, mas a tentativa foi barrada com 409.
Um valor escrito por extenso não virou um número gravado. A falta de
retorno útil até o esclarecimento da cliente reprovou a experiência.

Os [testes de revogação e remarcação](../../../tests/test_agenda_revocation53.py)
reproduziram a duplicação comercial e a confusão entre revogar um dado
e abandonar um serviço. A [prova integral de retirada](../../../tests/test_agenda_individual53.py)
falhou antes do vínculo e verificou depois a mesma tarefa cancelada,
o contador de versão, a resposta entregue, nenhuma visita e a recusa
da decisão obsoleta. A [prova de esclarecimento](../../../tests/test_luna_evidence53.py)
injeta um valor sem representação verificável, um veto e uma nova proposta
segura. Ela só demonstra a informação disponível para o reparo. A liberdade
dos modelos de aproveitar essa informação exige ensaio próprio.

## Esclarecimento de medidas na ficha

A [regressão J](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8084871932)
repetiu dois objetivos da amostra aberta e uma variação. Funcionou
a retirada da decisão técnica, inclusive a recusa da versão anterior.
O esclarecimento induziu a retirar a vírgula de uma quantidade. Nenhum
valor errado foi salvo. A [regressão K](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8084925963)
usou o novo contrato decimal. Não houve a mesma orientação. Em uma
das duas tentativas faltou pedir a confirmação adequada. Na outra,
o modelo incluiu a descrição do material no valor. A gravação falhou
apesar da informação suficiente e a resposta admitiu não ter confirmação.

As [contraprovas](../../../tests/test_luna_evidence53.py) posteriores
reproduziram a falha com outra medida em gramas e uma em centímetros.
O valor acompanhado de descrição precisa ser um trecho literal da
mensagem atual, começar pela medida com sua unidade e não trazer outro
numeral. O servidor confere o valor inteiro na fonte completa. Rejeita
recorte, aproximação, dimensão trocada, medida composta e duas quantidades.
Para um dado por extenso, o resultado da ferramenta distingue a falta de
uma representação numérica na origem da falta de autorização para editar.
A [prova em PG](../../../tests/test_agenda_ficha53.py) conferiu a pergunta de
esclarecimento, a ausência de campo no primeiro turno, a confirmação com
unidade e descrição e o único valor decimal no segundo turno. Modelos
programados. A comparação inédita é separada e não repete essa regressão.

## Origem de um orçamento e plano de reserva

A [comparação I](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085031283)
em 7b7777c terminou com uma das duas jornadas da candidata concluída e
nenhuma no controle. O aceite da reserva precisou ser repetido.
A decisão da profissional não pôde ser exercitada porque a pergunta
ficou retida antes da gravação.

- [Prova monetária](../../../tests/test_luna_evidence53.py). A leitura
  programada e o voto correto isolaram a primeira divergência no servidor
  tanto no turno atual como no histórico. Eram oito falhas em 22 casos,
  incluindo a aceitação de uma medida e do sufixo de uma quantia inválida.
  Repetir com o mesmo valor em outra mensagem e com fala da assistente
  verifica que nenhuma delas corrige uma referência errada. Somente o
  preço comprovado pode virar cotação.
- [Prova de agenda](../../../tests/test_agenda_binding53.py). O comando
  recebido identifica uma opção entregue e omite as coordenadas já
  publicadas. Verificar a projeção enviada ao segundo modelo, a inexistência
  de visita nesse instante e, depois, o recibo e a visita gravada.
  Uma contradição expressa não pode ser apagada pela expansão do ID.
  Um novo ensaio com os modelos reais é necessário para avaliar a repetição
  da autorização e a resolução da consulta.

### Contraprovas após a atualização da orquestração

Conferida a [revisão de 26/12](https://github.com/zazacknazzo/rj-studio-ai/blob/04de439756515f6472a013735ee9f3723f38539e/docs/orquestracao/proximos-passos.md#depois-da-amostra-i).
A [jornada controlada](../../../tests/test_agenda_individual53.py) abriu
uma pergunta com limite de quatrocentos reais por extenso. A simulação da
decisão humana de R$ 395,50 não gerou contato. Quando a própria cliente
retificou o teto para R$ 410, o segundo voto indicou a nova origem.
A resposta capturada informou R$ 14,50 de saldo e a ficha guardou
uma cotação de R$ 395,50. Dois turnos entregues, fila encerrada e nenhuma
visita. A prova isolada passou em 12,31 s. Outras três contraprovas
separam pessoa, serviço e esclarecimento sem fonte. A interpretação
semântica de uma retificação continua a cargo dos modelos.

Na Agenda, testar duas opções sem seleção, data contraditória, identificação
expirada e [bloqueio do horário durante a auditoria](../../../tests/test_agenda_interruption53.py).
A expansão de referências não substitui o julgamento de uma frase ambígua
pelos modelos. Uma informação ausente em uma oferta antiga continua ausente.
