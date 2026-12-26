# #52 · Continuidade da conversa

[Missão](https://github.com/zazacknazzo/rj-studio-ai/issues/52) · [PR 50](https://github.com/zazacknazzo/rj-studio-ai/pull/50)
· https://github.com/zazacknazzo/rj-studio-ai.git · codex/livia-v2-integracao-operacional
sobre codex/livia-v2-crm-memoria em 55ded52. Um executor exclusivo publica,
com revisão independente. Confirmar exclusividade na troca. Somente cópias
isoladas, dados fictícios e captura. Sem produção, merge, implantação, alteração
do Worker remoto ou reutilização de verba. Salon Soft oficial.

## CP1 · reprodução

Base 3bb814f8fed00824225fdb374b3e53d74d390e97 confirmada na origem,
divergência 0/0. Main e320e59, D28. Clone separado, Python 3.14, PostgreSQL 17.
[Resultados](../evidence/52/README.md) e [decisão](../decisions/0048-continuidade.md).
A reprodução falha com zero visitas, como esperado. Núcleo C, cotação
e interpretação passaram. Sem inferência paga. Pendente integração contextual,
caminhos alternativos, contraprovas, ensaio real autorizado e Mac. Próxima
conferência em banco descartável, com a porta do laboratório no ambiente

    git fetch origin && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra checks/livia/regression52.py
    PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_interpret51.py tests/test_quote51.py tests/test_luna_c.py

## CP2 · integração contextual

CP1 de17276c1bcf64139c96081eb7d8058172f6eff6 conferido em origin, árvore idêntica
e divergência 0/0. Nova via no núcleo C, captura privada, canal, sugestão, memória,
CRM e ferramentas de agenda. [Visita](../evidence/52/agenda.md) e
[ficha](../evidence/52/crm.md). As respostas de fronteira foram programadas.
No primeiro recorte integrado passaram 31 controles em 153,50 s. Revalidados
separadamente os dois fluxos do canal com Worker local, a sugestão e a reabertura
em agenda externa no painel. Os controles negativos adicionais de troca de
serviço, inversão de preços, autorização, fontes e continuidade passaram no
núcleo. A revisão sem driver PostgreSQL detectou uma importação antecipada
em turn, movida para a execução. Núcleo, preços e revisão passaram sem o driver.
Mantemos separados os ensaios da base e da candidata. Pendente CI ampla,
atalho, comparação paga autorizada e julgamento humano. Não habilitar o canal.

    export PYTHONPATH=src:tests LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_SEMANTIC_TEST=1
    .venv/bin/python -m pytest -ra tests/test_agenda52.py tests/test_crm52.py tests/test_luna_*52.py tests/test_catalog52.py
    bash scripts/ci_agenda.sh .venv/bin/python

## CP3 · ensaio e correção do recibo

Ponta 4f95cb1651f4b4c5151c6fffbcc9335c4a53f9d1 confirmada, 0/0. CI do
CP1 passou. [Diagnóstico com os Lunas reais](../evidence/52/README.md)
reprovou CP2. As 34 chamadas reservaram R$ 3,551232 e o uso medido foi
R$ 0,186516. O proprietário autorizou até R$ 70 no total e separou R$ 10
para teste pessoal com confirmação, sem transferência. O controle privado
de campanha conta tetos inteiros até conciliar cada partição encerrada.
Não repetir filas ou reutilizar autorizações.

Contrato de recibo restrito à fala, foco limitado ao histórico elegível,
guarda de escopo e interpretação de pedido humano. Passaram 32 verificações
de núcleo, escopo e galeria e três de foco em PostgreSQL e Worker local.
Um conflito de entrega persistente impediu o turno como previsto. O teste
isola esse conflito em transação revertida para observar apenas a recuperação
de fontes. CRM e memória passaram 61 controles na rodada anterior. A interface
passou uma jornada com adaptador simulado antes de mover a confirmação para
a abertura. [Protocolo](../evidence/52/revisao.md) e [teste pessoal](../evidence/52/mac.md).
Próximo passo é verificar o SHA, congelar, ensaiar com controle de saldo,
conciliar o estado por turno e anexar o resultado ao PR sem mudar a revisão
avaliada. A e B permanecem independentes. Sem aceite, merge ou ativação.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    .venv/bin/python checks/livia/trial52.py --help
    .venv/bin/python checks/livia/gallery52.py --help

## CP4 · correções estruturais após amostra A

Ponta dbf612f3e2036955ee648bd266eca7cf2db6bb32 confirmada 0/0. [Amostra A](../evidence/52/amostra-a.md)
reprovada. R$ 10,758144 reservados e R$ 0,541068 estimados acumulados em
103 chamadas, incluindo os diagnósticos. Sem uso pessoal. Rodada de 37
controles de núcleo, escopo e galeria passou. Revalidadas a visita inteira,
a opção entregue, a concorrência e a vigência no PostgreSQL. A página com
confirmação na abertura passou jornada desktop e móvel com 14 chamadas
programadas, reserva única, pedido externo separado, veto e reabertura.
A suíte longa local de agenda foi interrompida para evitar competição com
os ensaios. Usar também o resultado da CI remota da ponta.

Próximo passo é repetir a jornada central e usar a amostra B somente em
SHA congelado. Nova reserva independente C para eventual mudança posterior,
6 casos e até 18 entradas por lado, SHA-256
c44131c4c146b7eace26c1f4eabd8a639ad80f21c85cbdb5eeca8221f0604fc7.
Sem aceite enquanto houver falhas materiais. Não repetir entradas retidas.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    .venv/bin/python -m pytest -ra tests/test_luna_review52.py tests/test_scope52.py tests/test_gallery52.py

## CP5 · cálculo não comunicado e autoridade explícita

Revisão 42658a6e3b7cdb6f68f2ef579bcf87461a79a2f8 confirmada 0/0.
Reprovada na jornada real antes de abrir B. Nas duas agendas a cotação
foi entregue por R$ 90. Na própria, a composição correta foi consultada
para sábado, mas o servidor exigiu repetir um preço que não aparecia na
fala. Na externa, o auditor questionou a falta de acesso apesar de o modo
ser externo. A correção prometeu encaminhar e avisar sem autorização
materializada. Ficou retida pelo controle de preço. Não houve gravações.
Ver [registro dos cinco turnos](../evidence/52/central-cp4.md).

Agora as capacidades são explícitas para ambos os papéis. Um cálculo sem
valor comunicado não cria cotação no CRM nem impõe preço à fala. As 39
verificações dirigidas passaram. Até aqui 117 chamadas reservaram R$ 12,220416
e o custo medido foi R$ 0,617028. O painel pessoal abriu em verificação
automatizada sem envio. Sem ativação comercial. Repetir o ensaio na ponta
e, se a jornada passar, liberar B ao avaliador. Avaliar a naturalidade com
os responsáveis. Preservar também os resultados negativos.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    .venv/bin/python -m pytest -ra tests/test_luna_review52.py tests/test_scope52.py tests/test_gallery52.py

## CP6 · distinguir suspensão de reparo

Ponta 68e48bc8e069e33a7b7eb9eebfdf9391dac5f8f7 conferida, 0/0. Na
[jornada real](../evidence/52/central-cp5.md) a agenda própria chegou às
15h respeitando os dois serviços e a saída até 16h30. A tentativa seguinte
foi retida por invalid_structured_decision antes da auditoria. O adaptador
não recebeu uma decisão única utilizável. Sem prova da causa no provedor,
preservamos a recusa segura e não repetimos o ingresso. Na externa, o
auditor tratou uma oferta de ajuda como compromisso. O veto de autorização
impediu o reparo mesmo sem pedido a registrar.

Se há risco ou transferência o auditor pode suspender o atendimento.
Em uma consulta sem mutação, erro na fala permite correção e reauditoria.
Não se recupera permissão negada para um efeito, nem se cria um pedido na
correção. Quarenta verificações locais passaram. Foram 136 chamadas nos
ensaios encerrados, R$ 14,204928 reservados, R$ 0,734712 estimados. A
comparação B permanece fechada. Nenhum consumo pessoal. Confirmar SHA,
jornada, estado e validade da autorização antes da próxima avaliação.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    .venv/bin/python -m pytest -ra tests/test_luna_review52.py tests/test_scope52.py tests/test_gallery52.py

## CP7 · opções disponíveis e saída única

Ponta 39a71734e961bfc978971d96292c4517f76e1aa3 conferida 0/0. Nova
[retenção real](../evidence/52/central-cp6.md). Na externa, o segundo Luna
aprovou a cotação e o servidor barrou uma lista de ofertas sem agenda.
Na própria, a segunda mensagem não veio com decisão única utilizável.
Saídas de progresso não têm autoridade. Só aceitar mensagem final única,
sem escolha por posição ou concatenação, rejeitar ambiguidade. A hipótese
de múltiplas mensagens não está provada para as duas tentativas antigas.
Não há registro de conteúdo privado do provedor. A nova via só pede
identificadores de vagas quando existem escolhas concretas no turno.

CI de dbf612f reprovou um teste de sugestão que ainda esperava a triagem
de transferência por texto. Agora o dublê decide a transferência e o teste
exige silêncio, ausência de efeitos e revogação. Os três testes do canal passaram localmente
em 68,45 s. Nos outros ensaios de
fronteira passaram 78 controles. A corrida offline ampla no Mac em
desenvolvimento terminou com 3451 aprovados e 286 omitidos e uma falha
no decodificador isolado de áudio. O Mac não tem prlimit. Não relaxar o
isolamento. O job offline Linux de dbf612f passou.

143 chamadas encerradas, R$ 14,936064 reservados e R$ 0,764184 estimados.
As instâncias da base para B estão separadas e não receberam falas. Repetir
o ensaio em revisão congelada, conservar todas as falhas e conferir CI.
Sem ativação comercial, instalação pessoal nunca usada pelo ensaio.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_channel52.py

## CP8 · autoridade da assistente e da equipe

Ponta b60d10a31d3713707ad9924f855b55671b554d25 conferida 0/0.
[Resultados](../evidence/52/central-cp7.md). Na própria os seis turnos
foram aceitos. Cotação de R$ 90, três consultas sem gravação, escolha e
pergunta condicional sem gravação, uma confirmação autorizada com recibo.
Uma visita de dois serviços no CRM e na agenda. Na externa o auditor
confundiu a equipe com a assistente. Isolamos as capacidades e a verificação
da autorização. O pedido só segue se o escopo receber confirmação própria
e a fala passar na auditoria. Sem permissão extra para o autor.

Até aqui 171 chamadas, R$ 17,860608 em reservas e R$ 0,942432 estimados.
Aplicativo do proprietário verificado em b60d10a sem envio. Atualizar a
cópia pessoal pelo SHA definitivo sem reinicializar o banco nem os contadores.
Ainda sem aceite. Conferir o PR para provas adicionais da revisão congelada.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_channel52.py tests/test_luna_lab52.py

## CP9 · separar dados privados e fala pública

Ponta 047431791d5e01f9013744af445fb51aae751c8e confirmada com divergência
0/0. Passaram 49 controles do ciclo anterior. A [rodada real](../evidence/52/central-cp8.md)
reprovou. Um campo interno removido do esquema permanecia na orientação à
continuação de recibo. O autor expôs metadados e o auditor deixou passar.
Agora só uma ferramenta com opções disponíveis descreve o campo ao autor.
Na externa, uma indicação de escolha comercial impediu a correção de fala
que o auditor confundiu com compromisso. Essa preferência é revisável
como interesse comercial. Contato, identidade, memória, operação de agenda
e pedido à equipe permanecem protegidos. O veto de um efeito ou a suspensão
da conversa não podem ser revertidos pelo reparo de texto.

Passaram 85 controles de fronteira, provedor, escopo e galeria. Até aqui
195 chamadas, R$ 20,367360 em reservas e R$ 1,077048 estimados.
B permanece reservada. As filas de candidata abertas para 0474317 foram
encerradas vazias. Conferir teto privado, testes, CI e avaliações subsequentes
no PR. Nenhum saldo da instalação pessoal foi usado.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    .venv/bin/python -m pytest -ra tests/test_luna_review52.py tests/test_scope52.py tests/test_gallery52.py tests/test_openai*.py

## CP10 · uma operação negada não exige silêncio

Ponta f0b15753dcb5c6de29f92bc858cc2623038ee91b conferida, 0/0.
[Retenções nos dois modos](../evidence/52/central-cp9.md). A própria
barrou uma escrita ambígua antes da ferramenta, porém encerrou o diálogo
sem responder à pergunta da cliente. Na externa houve nova retenção após
reparo que perdeu a composição. Reduzimos a orientação ao auditor e
separamos o veto da operação da possibilidade de corrigir apenas a fala.
[ADR](../decisions/0048-continuidade.md). As filas B da candidata anterior
foram encerradas sem mensagens. A base ainda não recebeu essas conversas.

217 chamadas nos laboratórios encerrados, R$ 22,665216 em reservas e
R$ 1,211172 estimados. Sem uso pessoal. Localizar a revisão avaliada e o
estado de cada teste no PR. Sem aceite automático. Preservar os resultados
negativos mesmo se uma versão posterior resolver o mesmo caso.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_agenda52.py tests/test_luna_review52.py

## CP11 · autoridade, referência e efeitos

Ponta 17a82762d7a7771562991fb4f227258b2c768d01 conferida com divergência
0/0. A [jornada central](../evidence/52/central-cp10.md) e o
[parecer independente B](../evidence/52/parecer-b.md) reprovaram. Ver
[diálogos e efeitos](../evidence/52/amostra-b.md), inclusive a perda de
entrega na contenção local e as falhas de CRM e cálculo após respostas
conversacionalmente adequadas. A próxima amostra usa o catálogo B com
outros objetivos. As amostras C e D foram reservadas antes do próximo SHA.

- C · c44131c4c146b7eace26c1f4eabd8a639ad80f21c85cbdb5eeca8221f0604fc7
- D · 3396a7a113ffc0f5255dbc7d29aee826318340b6c30bedcbabcfffc0278e6334

Mudanças de contrato e riscos no [ADR](../decisions/0048-continuidade.md).
Os testes de integração têm de conferir também substituição de variante da
titular, pessoa distinta, exclusão de terceiros do consentimento, pedido externo
único e oferta distribuída por janela. Um resultado de CI não certifica a fala.

132 entradas com registro completo e uma suprimida conferida à parte.
323 chamadas, R$ 33,736704 em reservas acumuladas e R$ 1,764924 em uso
estimado por tokens até B. Não renovar a autorização de uma fila nem usar
orçamento pessoal. Registrar os próximos resultados por SHA no PR e preservar
a revisão avaliada entre a medição e a instalação. Sem liberação comercial.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_*52.py

## CP12 · prova de cálculo e de retorno

Ponta ea03b9e426772ed68ccc42607ac0db0cd43309f0 e origem conferidas, 0/0.
A [prova real](../evidence/52/central-cp11.md) conseguiu o pedido
externo completo e falhou na entrega da primeira cotação na própria.
O modelo pode citar os componentes publicados do cálculo. A soma, a ordem
e os valores continuam sujeitos à prova no servidor. Uma diferença exata
sem preço falado não autoriza projetar preço na ficha.

A revisão independente encontrou risco de afirmar o registro de retorno
sem materialização, perda de restrição condicional e contraprovas que
paravam no esquema antigo de pedido. Conferir o recibo da tarefa antes da
entrega e vincular o escopo do segundo voto ao pedido proposto. Testar
novamente em SHA congelado. As amostras C e D permanecem reservadas.

Na máquina local, a rodada maior foi interrompida com 68 aprovações sob
contenção de memória. Em separado passaram os três testes direcionados de
variantes. CI, validação do painel e resultados reais de cada revisão no PR.
Até ea03b9e foram 335 chamadas, R$ 34,990080 reservados e R$ 1,837476
estimados. A autorização pessoal segue isolada.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_crm52.py tests/test_luna_review52.py

## CP13 · efeitos propostos e confirmados

Ponta bc44a090ac9f952851d21ca1e9ba48eb6b1484f8, divergência 0/0.
[Jornada própria e externa](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8042468826)
completa, mas [amostra C](../evidence/52/amostra-c.md) e
[regressão B](../evidence/52/regressao-b-cp12.md) reprovadas. A leitura
da correção de um campo pessoal estava certa e o estado persistido errado.
Revisar divergências de agenda, retornos e preço também após a aprovação da
fala. [Contratos atualizados](../decisions/0048-continuidade.md). D permanece
reservada. Sem mudança remota fora do PR.

Até aqui foram 481 chamadas, R$ 50,239488 reservados, R$ 2,637420 em tokens.
O proprietário ampliou o teto preventivo conjunto dos ensaios para R$ 100.
A autorização pessoal é separada, segue em R$ 10 e exige confirmação ao iniciar.
A tela da instalação isolada mostrou zero chamadas pessoais em bc44a09.
Para a próxima ponta conferir testes, CI, estado por turno e uso acumulado
nos comentários do PR, sem trocar a revisão avaliada por um commit documental.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_*52.py

## Continuidade em 26/12 · missão 53

A [#53](TICKET-53.md) preservou 038656e como controle, inclusive o CP13.
A nova instalação, os orçamentos e as galerias são separados. D continua
reservada. A amostra E reprovou a primeira candidata. O novo vínculo de
origem da ficha, composição da agenda, retorno da equipe e interrupções
têm contraprovas no [diretório de evidências](../evidence/53). Parecer
humano, abertura comercial da agenda e ativação da IA continuam sujeitos
a decisões próprias. Não transportar os saldos desta missão.
