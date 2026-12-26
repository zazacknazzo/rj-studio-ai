# Laboratório da Lívia em navegador

A prova independente de 26/12/2026 exerceu a instalação em pasta temporária
e banco descartável. Entrou com a conta individual de gerência gerada pelo
[instalador](../../../checks/livia/mac53.py). Usou Chrome, o servidor Uvicorn
em HTTPS local e o certificado efêmero da instalação com a chave pública
especificada ao abrir o navegador. A conta e os dados são fictícios.

**Todos os turnos desta prova são simulações.** O teste substitui o adaptador
dos dois modelos por respostas programadas, bloqueia o transporte HTTP externo
e usa uma credencial fictícia. O contador da aplicação foi exercitado com teto
sintético de R$ 2. Os valores nas imagens são reservas de teste. Nenhuma chamada
aos Lunas reais, cobrança, conversa privada ou entrega por WhatsApp ocorreu.

## O que o ensaio reprovou

1. Com o relógio da Agenda às 14h12, a primeira visita fictícia, às 9h, falhou
   com 409 por estar no passado. Esperar pelo botão de visitas na entrada também
   falhava em um dia vazio. O instalador passou a usar o dia seguinte a partir
   das 8h do salão e a esperar pela grade. Os testes fixam o relógio da Agenda
   às 2h12 e às 14h12, reabrem a empresa na montagem manual, conferem as oito
   visitas e o bloqueio no dia correto e verificam a recusa de reinicialização.
2. Os números fictícios da carga coincidiam com os gerados pelas conversas.
   A primeira nova cliente não conseguia reservar. A ferramenta retornou
   `identity_review`, corretamente, por já existir outra pessoa com aquele
   telefone. O primeiro duplo afirmou que a reserva estava feita e o segundo
   aprovou sem declarar alegações. A interface exibiu uma confirmação sem
   visita, reproduzida duas vezes. A comparação com o estado gravado reprovou
   a jornada.
3. O instalador adotou outra faixa de telefones. A verificação cobre todos os
   contatos iniciais. A [contraprova do servidor](../../../tests/test_agenda_interruption53.py)
   reproduz uma colisão deliberada em
   `test_existing_unlinked_identity_stops_before_the_second_draft`. A gravação
   que exige verificação de identidade passa diretamente à revisão humana,
   sem nova proposta de texto. A recepção precisa conferir o vínculo.

## Nova execução

| Passo | Verificação |
| --- | --- |
| Somente consulta | Abrir o laboratório e recusar a ativação não chamou o duplo. Tentar enviar pediu confirmação. |
| [Complemento durante a espera](ux/lab-espera.png) | O primeiro modelo ficou parado após receber “Quero marcar manicure e pedicure para amanhã.” O botão de enviar permaneceu disponível e a troca de conversa ficou bloqueada. |
| [Correção em 390 px](ux/lab-celular.png) | “Pera, só pedicure. Não marca agora.” entrou por Enter antes da liberação do primeiro turno. A nova leitura recebeu ambas as mensagens em ordem. Uma única resposta apareceu, o turno anterior foi superado e não havia visita. |
| Histórico | Abrir outra conversa, selecionar a agenda externa e voltar preservou a agenda própria da conversa original. |
| [Efeito da autorização](ux/lab-efeitos.png) | A mesma cliente pediu uma vaga para depois de amanhã às 17h. A prova recuperou o identificador da opção efetivamente apresentada. Após a escolha e a identificação de Viviane Ramos, o inspetor exibiu pedicure às 17h. |
| Conferência na mesa | A prova exigiu recibo de criação e comparou o identificador exato com a única visita daquele dia, a linha do índice e o link da próxima visita na ficha do CRM. Serviço e horário também foram conferidos na ficha. |

## Reprodução

No ambiente de [teste da Agenda](ux.md), apontando para PostgreSQL de testes
e com os motores Playwright instalados, execute a partir do checkout.

```sh
export LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia
LIVIA_BROWSER53=1 LIVIA_EVIDENCE53=work/ux \
  .venv/bin/python -m pytest -ra checks/livia/browser53_lab.py
.venv/bin/python -m pytest -ra \
  tests/test_agenda_interruption53.py::test_existing_unlinked_identity_stops_before_the_second_draft
```

Passaram as três provas de inicialização e conversa em 32,49 s. A contraprova
de identidade passou separadamente em 7,21 s. Nenhum caso dessas duas seleções
foi ignorado.

O [teste de navegador](../../../checks/livia/browser53_lab.py) aceita apenas
o PostgreSQL local descartável e recusa a porta do laboratório pessoal.
Não executa o atalho do proprietário, não abre seu banco e não mede
naturalidade. O celular é emulado. A reabertura por atalho e a comparação
com os dois Lunas reais exigem evidências próprias.
