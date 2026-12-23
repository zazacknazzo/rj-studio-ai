# Resposta assistida · revisão independente da #47

Em 23 de dezembro de 2026, a recepção foi exercitada no Mac em duas instalações
isoladas. O painel do canal usou PostgreSQL 17.12, autorização pelo workerd local,
adaptador com HTTP simulado e transporte capturado. A Agenda usou o banco privado
da empresa fictícia e a simulação da Arquitetura C. Não houve envio ao WhatsApp,
acesso comercial ou inferência paga.

## Regressão e resultado

Na base `d7e12e3`, o teste `test_suggestion_after_factual_veto` recebeu HTTP 409
ao ativar sugestões no piloto por lista. Havia uma intervenção aberta depois de
quatro chamadas simuladas. A configuração excluía o piloto e a seleção exigia
zero tentativas de processamento.

Agora a equipe pode ativar sugestões no piloto com catálogo publicado. Uma
tentativa técnica antes da reserva do modelo permite gerar uma proposta. Após
veto com as quatro chamadas consumidas, o texto reprovado fica indisponível.
A equipe pode responder por conta própria. Uma nova mensagem elegível na mesma
conversa abre outro turno, com autoria do Luna 1 e auditoria factual do Luna 2.
Assumir continua obrigatório para enviar. A ativação é opcional e mantém os
limites e as permissões do canal.

| Prova local | Resultado observado |
| --- | --- |
| [Piloto e atendimento geral](../../../tests/test_luna_assistance.py) | O veto não provocou uma quinta chamada. A mensagem seguinte permitiu ver a sugestão antes de assumir. Repetir a operação produziu um único envio para o destinatário esperado. Resolver manteve a pausa. Devolver não reenviou mensagens. |
| [Publicação, posse e celular](../../../tests/test_luna_assistance.py) | Republicar o catálogo, alterar o texto mantendo a revisão original, trocar de operador, reordenar a fila, mudar de conversa, responder pelo celular e pedir para parar impediram o reaproveitamento indevido. |
| [Modo manual](../../../tests/test_luna_channel.py) | Os quatro casos de sugestão cobrem aprovação, correção, veto e mudança na publicação. Preparar a resposta não autorizou a entrega. |
| [Captura na Agenda](../../../tests/test_agenda_assist.py) | Foto, janela expirada, recusa e pedido humano explícito recebem tratamento próprio. Nova mensagem, outra aba e alteração da memória invalidaram a revisão. A reabertura da mesma sugestão dispensou nova simulação. |
| [Painel do canal](../../../tests/test_pg_pilot.py) e [teste no Chrome](../../../checks/livia/luna.cjs) | No caso `original-single`, Enter vazio não enviou. A seta enviou a sugestão com a revisão correspondente, sem diálogo extra. O texto exibido coincidiu com o capturado. |

## Inspeção no navegador

Na caixa do canal, Chrome e WebKit foram exercitados em 1440, 1366, 820, 390 e
320 px. A revisão incluiu editar, dispensar, escrever do zero, retornar à lista e
reabrir o rascunho. Em WebKit a 320 px, um toque autorizado na seta gerou uma
única captura. A inspeção motivou a redução de avisos repetidos no compositor.

Na Agenda integrada, a revisão percorreu Pendências, conversa e ficha em Chrome
nas cinco larguras. No WebKit a 320 px, digitar sobre a sugestão perdia a
primeira letra. O resumo da ficha também aparecia em colunas de uma letra, e
o botão Editar da oportunidade quebrava em até três linhas. Após os ajustes,
Chrome e WebKit preservaram “Mensagem de teste” integralmente ao sair e voltar.
Com a área disponível reduzida a 320 × 405 px, a última mensagem continuou
visível junto do campo. A nova inspeção em 320 e 390 px mostrou valores
legíveis na ficha e o botão Editar inteiro mesmo com nome longo.

## Reprodução

Usar o PostgreSQL descartável do [handoff](../../handoffs/TICKET-47.md), com
as dependências de teste e o workerd local instalados. Rodar em série. O último
caso usa Playwright para Node, o executável local do navegador e a porta 59679.

```sh
export LIVIA_PG_PORT=56448 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1
.venv/bin/python -m pytest tests/test_luna_assistance.py tests/test_agenda_assist.py
.venv/bin/python -m pytest tests/test_luna_channel.py -k manual_suggestion
CHROMIUM="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  .venv/bin/python -m pytest tests/test_pg_pilot.py -k 'luna_turns and original'
```

Para repetir a revisão visual, abrir a pendência de Bianca Ribeiro, tocar no
campo e pressionar Enter. Digitar “Mensagem de teste”, voltar à fila e reabrir
a conversa. Conferir o rascunho inteiro. Abrir a ficha, alternar entre Resumo,
Visitas, Oportunidades e Memórias. Repetir Oportunidades na ficha de Ana Beatriz.

**Recomendação.** Manter a revisão da última mensagem e a separação entre
assumir, responder, resolver e devolver. Antes de liberar um canal comercial,
validar o teclado e a leitura assistiva em aparelho físico, além da latência,
dos custos e da qualidade das respostas com provedores autorizados. A prova
local usa toque emulado e área útil reduzida. Os textos simulados permitem
verificar o fluxo e seus bloqueios, sem medir a qualidade de um modelo ao vivo.
