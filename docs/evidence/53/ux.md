# Um dia na Agenda da Lívia

Em 26/12/2026, três contas distintas usaram a mesma empresa fictícia em PostgreSQL
descartável. A montagem de equipe estava com o adaptador desligado. As duas
jornadas em navegador não usaram WhatsApp, IA ou credenciais externas.

| Perfil | Computador | Toque emulado | O que a pessoa conseguiu fazer |
| --- | --- | --- | --- |
| Gerência | [820 px](ux/gerente-chromium-820.png) | [390 px](ux/gerente-chromium-390.png) | Cadastrar profissional, turno, serviço, duração, preço e intervalo. Navegar pelas vagas com as setas. Localizar uma cliente e agendar. |
| Recepção | [1.366 px](ux/balcao-webkit-1366.png) | [390 px](ux/balcao-chromium-390.png) | Bloquear, liberar, cadastrar durante a reserva, confirmar, mudar o horário e cancelar. A função concedida não incluía gestão da equipe. |
| Profissional | [1.440 px](ux/profissional-chromium-1440.png) | [320 px](ux/profissional-webkit-320.png) | Consultar a coluna concedida. Abrir só o seu trecho da visita compartilhada. A busca omitiu a cliente de outra coluna. Não havia alteração da visita inteira ou acesso ao CRM. |

## O que mudou na tela

A [interface de controle em 820 px](ux/controle-gerente-820.png) quebrava
“Agenda” e “Equipe” no meio das palavras. A barra compacta liberou espaço
para a lista das 15 visitas, as cinco confirmações pendentes e a próxima
cliente. As colunas deslizam dentro da grade. No
[controle em 390 px](ux/controle-balcao-390.png), a equipe precisava percorrer
a grade para localizar confirmações. Agora os totais acompanham a profissional
selecionada e abrem a [lista por visita](ux/gerente-lista-webkit-320.png).
Há também uma [busca em 320 × 480](ux/balcao-busca-webkit-320.png).

Para isolar a interface, as duas capturas de controle usaram os recursos
estáticos de `038656e17de9c8225af2459112f74c9ba81968ed` no mesmo servidor
novo de equipe e no mesmo cenário da candidata. A montagem manual ainda
não existia naquela revisão. A prova de controle carregou `app.ASSETS`
do checkout de controle, abriu Agenda após a entrada e mediu as cinco
larguras antes dos passos específicos do novo índice. Essa comparação
visual não mede o servidor antigo ou a inteligência.

## Tentativas de reprovação

- A recepção criou a cliente durante uma [visita composta](ux/composta-webkit-390.png).
  O corte e as unhas ocuparam 75 minutos, com total de R$ 135 e uma visita
  no índice. A confirmação saiu da lista de pendentes. A
  [ficha da profissional](ux/ficha-parcial-webkit-320.png) mostrava somente as unhas.
- Duas pessoas abriram a mesma vaga. A primeira perdeu a
  [resposta após a gravação](ux/sem-resposta-webkit-1440.png). Ao pedir conferência,
  o navegador repetiu a requisição com a mesma chave. Uma reserva foi gravada.
  A segunda recebeu 409, escolheu uma [alternativa](ux/disputa-webkit-390.png)
  e preservou cliente e observação. O teste intercala dois rascunhos de forma
  controlada. A [prova do servidor](acesso.md) disputa a gravação em paralelo.
- A tentativa de mover os dois serviços para uma vaga ocupada manteve o
  original às 13h. A recepção escolheu outra vaga por toque e confirmou.
  Em nova edição, outra pessoa alterou a situação enquanto havia uma nota
  em rascunho. A [comparação antes de salvar](ux/comparar-webkit-390.png)
  preservou a situação nova e a nota. O cancelamento manteve seis eventos
  no histórico da mesma visita, da criação ao cancelamento.
- A gerência retirou as concessões em sessões abertas. O diálogo da profissional
  fechou e as colunas sumiram. A recepção manteve o CRM concedido e perdeu
  o [atalho de agendamento na ficha](ux/ficha-sem-escrita-chromium-390.png).
- A [contraprova de escopo](../../../tests/test_agenda_scope53.py) detectou
  que a recepção autorizada apenas para unhas ainda recebia pelo CRM o
  interesse de corte vinculado à visita. A consulta passou a exigir a mesma
  cliente, visita e serviço visíveis. Uma memória narrativa vinculada a uma
  visita exige acesso a todos os itens, inclusive na busca e na revisão.
  Com acesso parcial, a anotação do evento ficou oculta, a exclusão direta
  recebeu 403 e a preferência independente continuou visível. Retirar todas
  as colunas removeu os vínculos da fila. A gerência manteve os dois.
- A administração cadastrou o salão e uma conta, designou a gerência e saiu.
  Na primeira [recuperação](ux/recuperar-chromium-390.png) em navegador, a caixa
  de teste recebia `Origin: null` no formulário e devolvia 403. Ajustar a
  política de referência da caixa para `same-origin` permitiu verificar a
  própria origem. O Chrome abriu outra aba sem acesso à original, autenticou
  a caixa, redefiniu a senha pelo código e entrou na Agenda com a senha nova.
  Nenhum código foi salvo em arquivo.

## Reprodução e limites

O [ensaio em Playwright](../../../checks/livia/browser53.py) rodou com Playwright
1.66.1, Google Chrome 159.0.8154.113 e WebKit 27.2 no Mac. No ambiente de
[PostgreSQL descartável](acesso.md), com Chrome instalado e o pacote Playwright
e seu WebKit disponíveis no ambiente de teste, executar da raiz do checkout.

```sh
export LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia
LIVIA_BROWSER53=1 LIVIA_EVIDENCE53=work/ux \
  .venv/bin/python -m pytest -ra checks/livia/browser53.py
LIVIA_BROWSER53=1 .venv/bin/python -m pytest -ra checks/livia/browser53_drag.py
.venv/bin/python -m pytest -ra tests/test_memory_pg.py tests/test_crm.py \
  tests/test_agenda_scope53.py tests/test_agenda_team53.py::test_team_tls_and_private_recovery
```

Passaram cinco testes em navegador em 83,14 s e 15 verificações de memória,
CRM, escopo e recuperação em 128,86 s, sem exclusões nessas seleções. O
ensaio de navegador é separado da CI PostgreSQL. A matriz da candidata
cobriu 30 combinações de motor, perfil e largura (1.440, 1.366, 820, 390
e 320 px), com cinco profissionais, pausas, nomes longos, homônimas e
serviços de 15 minutos. Foram conferidas sobreposições na coluna e largura
da página, das barras e dos diálogos. As imagens são uma seleção.

O [complemento de mouse e teclado](../../../checks/livia/browser53_drag.py)
passou nos dois motores em 13,29 s. Um clique duplo gerou uma única
requisição de criação. O arraste só moveu a visita após confirmação, com
o mesmo identificador. Cancelar a busca de vaga manteve a visita intacta.
A visão semanal retornou ao dia selecionado.

As jornadas e a matriz usam o navegador real com transporte interceptado
para o aplicativo ASGI e banco real. A perda da resposta é injetada depois
do sucesso do servidor. A recuperação usa duas origens HTTPS reais em
loopback. Só esse contexto isolado de Chrome aceita o certificado efêmero
sem validar sua cadeia. A prova de TLS separada verifica o certificado.

Toque e dimensões de celular são emulados. A redução de altura exercita
espaço curto, sem acionar o teclado virtual nativo. Faltam uso em aparelho
físico, leitor de tela, rede remota, turnos reais e avaliação da equipe do
salão. Os resultados permitem experimentar os fluxos em homologação.
A virada comercial e a qualidade da conversa requerem provas próprias.
