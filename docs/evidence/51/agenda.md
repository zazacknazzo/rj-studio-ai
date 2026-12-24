# Agenda própria · prova de autorização da #51

Homologação isolada no Mac. Todos os dados, pedidos, modelos de teste e transportes
desta página são fictícios. O Salon Soft continua oficial. A consulta interna e
a escrita de visitas ficam fora da configuração externa.

## Reproduções

Na cópia de `6399d51`, a função da data em 23/12 deu 25/12 para “amanhã depois
de 15h” e 24/12 para “amanhã depois das 15h”. No PostgreSQL da cópia em 24/12,
com Corte de 30 minutos, o painel mostrou respectivamente 26/12 e 25/12, ambos
às 15h15. “Depois de amanhã às 15h” trouxe 26/12 às 15h. Pedir para sair até
as 15h trouxe início às 15h. Após “Qual funciona pra você?” e “Prefiro às 14h”,
a recepção viu uma visita confirmada às 14h. Isso reproduz em persistência o
risco que o caderno demonstrara apenas na seleção.

Na candidata os dois primeiros pedidos deram o dia seguinte às 15h15, 15h30 e
15h45. Depois de amanhã manteve o outro dia. Para chegar a partir de 14h30 e
sair até 15h, só apareceu 14h30. Com limite **de chegada** às 15h, também
apareceram 14h45 e 15h. A visita de Escova e Corte cabe se começar às 13h30
e terminar às 15h. Com chegada estritamente depois de 13h30 não cabe.

## Onde a decisão ocorre

1. Em `observe` e `apply`, a consulta prepara a opção. A pergunta com a qual
   a cliente interagiu vem da mensagem de saída aceita da mesma conversa.
   Uma preferência isolada restringe as alternativas. Um comando explícito
   ou resposta a uma pergunta de reserva pode prosseguir. A prévia privada
   guarda a escolha, o vínculo e a expiração. O modelo recebe somente os
   termos visíveis, o tipo de operação possível e a necessidade de nome.
2. Luna 1 interpreta e prepara a fala. Para agir, a leitura precisa concordar
   com a oferta inteira e a fala atual integral, sem condição, terceiro ou
   conflito. Em observação a leitura não autoriza nenhuma visita. Quando falta
   identificação, o sistema preserva apenas a escolha até o vencimento original.
3. Em aplicação o servidor confere novamente turno, titular, publicação,
   intervenção, prazo, versões, equipe e disponibilidade. Só ele aplica a
   ação. A prova muda para o recibo real ou a limitação encontrada, antes de
   Luna 2 receber o texto. Uma correção usa o mesmo resultado. A perda da
   mensagem não apaga o recibo. `off` mantém o fluxo anterior de compatibilidade.
4. A verificação do texto permite horários e nomes abreviados. A ordem vincula
   uma escolha por posição ao que a pessoa leu. O verificador anterior podia
   confundir “Helena Costa” com “Helena Lima” por reconhecer “Helena”. As
   contraprovas incluem também uma profissional adicional na frase. A conta
   dos valores monetários informados junto com horários tem validação própria.

## Ensaios controlados

O [teste assinado](../../../tests/test_agenda51.py) percorreu webhook simulado,
Worker local, PostgreSQL, API da recepção e captura. A mesma preferência às
14h, após pergunta de preferência, não criou visita. Após pergunta de reserva
e leitura compatível, criou uma. Cada entrada foi repetida. A consulta SQL
registrou zero recibos durante a autoria e um durante auditoria, correção e
nova auditoria. Uma leitura incerta, um aceite condicionado e a observação
ficaram sem gravação. Na visita composta, pedir a segunda etapa como chegada
e pedir mudança parcial não alteraram a agenda. A remarcação completa ficou
na versão 2 após reinício e repetição. Cancelar produziu a versão 3.

No Mac passaram 19 verificações novas em dois recortes, incluindo os três
testes com banco. Após ampliar as contraprovas de redação, a seleção offline
de Agenda 51, fluência 49 e ensaio 49 passou em 76 verificações. Onze casos
dessa seleção exigiam integração e foram omitidos na rodada offline.
Uma primeira rodada antiga executada durante a mudança de assinatura de
`crm_leads.accepted` carregou versões incompatíveis e foi interrompida.
Na revisão independente, “Quer reservar ou prefere pensar?” permitia reserva
com um simples “Sim”. Passei a preservar a opção e a pedir confirmação de uma
ação inequívoca. A apresentação fraca após escolha, como “Sou Social Media”,
agora exige confirmação do nome antes de gravar. O teste assinado detectou
uma regressão no controle de profissionais adicionais em `bdae53a`. O verificador
confundia “É o horário que você prefere?” com a continuação da lista de
profissionais após remover o acento. Corrigi a distinção. Na repetição passaram
os 14 casos selecionados de assinatura, visita composta e profissionais. Conferir
a CI da ponta para a validação integrada da revisão final.

Para repetir em banco de teste já preparado, com dependências do Worker local
instaladas, na raiz do clone de homologação

```sh
LIVIA_PG_PORT=56551 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests \
  .venv/bin/python -m pytest tests/test_agenda51.py tests/test_agenda_chat.py \
  tests/test_agenda_dialog49.py tests/test_agenda_fluency49.py tests/test_luna_desk49.py
```

**Limites.** O software não cobre todas as formulações possíveis de uma
autorização. Uma data incompleta, mudança parcial de visita, alternativa
ambígua ou remarcação por intervalo pode exigir esclarecimento. A auditoria
semântica continua necessária para sentidos implícitos, nomes e associações.
Os testes programados não medem a qualidade de atendimento dos modelos reais.
