# Comparação, escolha e desistência

Revisão independente das jornadas C e D em 26/12. A revisão começou na
`454f888`. As propostas dos dois papéis foram programadas na fronteira
do provedor. Usei a API de recepção, PostgreSQL descartável, os registros de
CRM, as ferramentas da agenda e o aceite da saída em captura local. Não houve
custo, cliente real ou envio externo.

## Falha impeditiva na desistência

Uma cliente aceitou uma manicure às 14h e faltava apenas informar o nome.
Ela desistiu expressamente e pediu que nada fosse reservado. O CRM registrou
a desistência e a resposta respeitou o pedido. Na mensagem seguinte, em
que ela só se apresentou, o contexto ainda oferecia a opção anterior como
autorizada e à espera de identificação. Programei o primeiro papel para
tentar usar a opção e o segundo para aprovar por engano. O servidor aceitou
e criou uma visita confirmada. Reprovei a integridade dessa operação.

A correção aplica o mesmo escopo de serviço e variante à escolha preservada.
Uma desistência da própria titular, sem condição, retira a opção que inclui
o serviço abandonado. A substituição por outro serviço incompatível também
encerra a oferta anterior. Isso vale mesmo quando o turno intermediário
consulta as visitas e guarda opções anteriores. A execução seguinte recebe
a opção expirada, sem pedido pendente de nome e sem visita. O teste força
o reaproveitamento do próprio identificador antigo, mesmo após ele ter saído
do contexto. Restrições de contato permanecem distintas das ações sobre visitas.

## Resultado observado

| Prova | Resultado |
| --- | --- |
| C, cinco mensagens | Pé e mão por R$ 75 ou corte e mão por R$ 120. A diferença de R$ 45 não criou uma cotação. Retirar a mão só da primeira alterou seu total para R$ 45. A segunda manteve a composição. |
| C, escolha e compromisso | A consulta da segunda opção não criou visita. O aceite posterior produziu um único recibo de reserva para Lia Paiva. Uma visita com corte de 14h a 14h30 com Helena Lima por R$ 90, e manicure de 14h30 a 15h com Oriana Melo por R$ 30. Os dois serviços na ficha apontam para a mesma visita. Pedicure consta como desistência histórica, sem tarefa ou vínculo com a reserva. |
| D, mesma pergunta e mesma profissional | Variou apenas a duração cadastrada da manicure com Vera Luz. Começando às 14h, 30 minutos terminaram no limite das 14h30 e 55 minutos ultrapassaram o limite em 25 minutos. A primeira pergunta tratava só de duração. Na consulta seguinte o servidor encontrou a opção exata no primeiro caso e nenhuma no segundo. Nenhuma reserva. |
| D, encerramento | Agradecimento, desistência e despedida não exibiram nova oferta, não criaram visita, tarefa técnica, retorno ou pendência de comunicação. O bloqueio de contato ficou registrado. |
| D, retirada seguida de identificação | Sem consulta intermediária e com listagem de visitas, o identificador anterior expirou. Nenhuma visita, mesmo com aprovação simulada incorreta. |
| D, contraprovas | Troca de manicure por corte sem nova pesquisa retirou a oferta anterior. Recusar ligação preservou a possibilidade de reservar no diálogo. Desistir do serviço manteve a possibilidade de cancelar a visita existente. A confirmação explícita cancelou a própria visita. |

## Reprodução e limites

Com o [ambiente de teste PostgreSQL](acesso.md), execute os
[sete casos](../../../tests/test_agenda_retire53.py) a partir da raiz do checkout.

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -v tests/test_agenda_retire53.py

Os sete casos passaram em três lotes após a correção. Os três casos centrais
levaram 41,14 s, as duas tentativas de reaproveitamento 24,96 s e os dois
controles restantes 30,58 s. A primeira expectativa da revisão de C exigia
que a pedicure sumisse do histórico da ficha. Corrigi o teste para exigir
a retirada comercial comprovada, preservando o histórico.

Os testes demonstram a intervenção do servidor quando a desistência já foi
identificada. Ainda dependemos da interpretação dos modelos quando o sentido
da desistência não é reconhecido. As falas de atendimento foram programadas.
Não há evidência de espontaneidade, compreensão semântica ou taxa de êxito de
Lunas reais nesta prova.
