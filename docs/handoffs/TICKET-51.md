# Missão 51 · dois Lunas

[Issue](https://github.com/zazacknazzo/rj-studio-ai/issues/51) · [PR 50](https://github.com/zazacknazzo/rj-studio-ai/pull/50)
· origem https://github.com/zazacknazzo/rj-studio-ai.git · codex/livia-v2-integracao-operacional.
Um integrador exclusivo autorizado pelo proprietário, com agentes em arquivos
separados. Conferir a exclusividade antes de retomar. Sem merge, implantação,
canal real, produção, uso de saldos anteriores ou alteração do Worker remoto.

## CP1 · contrato em observação

Base 6399d51c90f601f1c65221023226b69de8c953ea conferida na origem com
divergência 0/0 e ancestrais d7e12e3 e 55ded52. Main 665d702. Clone
separado no Mac, Python 3.14 e PostgreSQL 17.12 local. A seleção de CP12 da
#49 passou com os 97 testes. Em 6399d51 reproduzimos preço falso sem cálculo,
perda de duas cotações, reserva por preferência e diferenças de data, identidade,
revogação e consulta de episódio. Os novos contratos e test_luna_c passaram
em 65 casos, com respostas programadas. Sem inferência paga neste checkpoint.
A integração de escrita, contraprovas completas e galeria continuam em trabalho.
Não habilitar aplicação nesta revisão intermediária.

    git fetch origin && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'
    PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_interpret51.py tests/test_luna_c.py

## CP2 · integração em cópia descartável

CP1 7b5ad03a2efd7176665b4c64a0d96a0ad0f3af29 publicado por atualização
fast-forward do conector, árvore idêntica ao índice local, divergência 0/0.
Rodada separada em observação com dois Lunas reais, três falas sintéticas
sobre comprimento, preço e despedida, seis chamadas, três aceites e custo
estimado de R$ 0,026436. O autor leu a iniciativa da cliente como temporária.
O contrato do CP2 distingue a recusa e a objeção explícita.

Durante a integração, 32 turnos por lado com webhook sintético e Worker
local reproduziram 13/20 na base e 20/20 com propostas programadas.
Conferidos antes e depois os três caminhos de cotação e o veto sem cesta.
A agenda interna recebeu prévia condicional e a escrita aguarda a leitura
do autor. Sete controles de memória passaram após corrigir o corte de
histórico que apagava mensagens legítimas dentro do minuto da revogação.

Em revisão, ainda sem aceite. A equipe de testes reproduziu preço invertido,
resposta afirmativa a pergunta alternativa e profissão interpretada como
nome ao completar a identificação. Corrigir e repetir antes da comparação.
Ainda pendentes o fechamento da revisão cruzada, a galeria, a CI e o
parecer. Somente arquivos fictícios no laboratório. Não reaproveitar
autorizações de custo. Reprodução gratuita em cluster de teste preparado

    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_SEMANTIC_TEST=1 LIVIA_PG_PORT=56551 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_*51.py

## CP3 · congelamento para o par privado

CP2 bdae53a44c76961c846870eb0b5dc7b100ade1e8 confirmado 0/0.
A revisão cruzada trouxe controles novos de agenda, cobrança e retorno em
docs/evidence/51. Corrigida a regressão local da prova de profissional seguida
de pergunta e repetidos 14 controles com visita composta e Worker.
O reteste de memória com busca semântica passou, assim como o de pedido
externo com o autor em aplicação. Os 162 testes de interpretação, preços
e núcleo C passaram offline. A disponibilidade inventada identificada na
revisão de preço ficou retida mesmo com auditor permissivo. Mantidas as
perguntas e a oferta de consulta. CI ampla e parecer ainda pendentes.

Congelar este binário e os casos separados da regressão. A autorização
posterior do proprietário permite ensaios de inferência e avaliação.
Teto preventivo da missão R$ 10 repartido em 1 + 4 + 5, sem reutilização.
Não repetir a rodada paga nem misturar os resultados de observação com
a comparação. Verificar a saída privada e o painel, sem envio a terceiros.

    git diff --check && .venv/bin/ruff check . && .venv/bin/ruff format --check .
    PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_interpret51.py tests/test_quote51.py tests/test_luna_c.py

## CP3b · separar reconhecimento de variantes e persistência

23d3b8000a3edaf5666579fa3df277e7b70544eb confirmado 0/0. Antes da
medição, a conferência do índice detectou a extração final de duas funções
de preço e a atualização do relatório. Congelar o CP3b em seu lugar.
Mesmos comandos do CP3. Nenhuma inferência adicional entre CP3 e CP3b.

## CP4 · corrigir e congelar outra versão

CP3b 96b7871fb188cd66740146000415fbcdbf4fc409 confirmado 0/0.
O primeiro par independente revelou regressão. Foram 16/17 mensagens aceitas
na base e 11/17 na candidata. Não adotar esse binário. No CP4 a prova de
preço associa um teto à fala atual, uma oferta única pode herdar o serviço
inequívoco da pergunta, recusa de retorno não retira sozinha o serviço e
uma referência comparativa ambígua permite esclarecer sem dados pessoais.
O pedido de retorno ainda pendente de validação não é recibo. A medição C
com fontes textuais antigas agora distingue o voto do auditor do veto do
software. Preservamos os 100 rótulos, inclusive as falhas induzidas.

Passaram 233 controles de núcleo e a reprodução de veto e supressão com
Worker local e fila sob conferência. CI CP2 encontrou duas falhas, a da visita
e a da medição acima. O proprietário autorizou especificamente até R$ 9
adicionais para o segundo par sintético, em novas cópias, sem alterar os
contadores anteriores. Congelar o CP4 antes de avaliar. Não repetir ensaios
pagos. Próximos passos são verificar a CI completa e a galeria no navegador.

    PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_measurement.py tests/test_quote51.py tests/test_luna_interpret51.py tests/test_luna_c.py tests/test_luna_crm_review51.py tests/test_luna_contact51.py

## CP5 · candidata para avaliação humana

CP4 b34531c687bc41d572946d862008216d8042b974 publicado 0/0. Ver
[parecer e medições](../evidence/51/README.md), [ADR](../decisions/0047-interpretacao.md)
e [V2](../specs/V2.md). Segundo par completo, em duas parcelas na base.
Encerradas as chamadas pagas. Nenhuma autorização deste ensaio é reutilizável.
Um aceite repetindo o serviço não era reconhecido e o prazo podia parecer
um beneficiário. Corrigidos e testados no CP5. O recebimento pendente
agora chega aos dois papéis sem comprovar criação de tarefa. O CP4 também
expôs importação de psycopg durante a prova offline. Isolamos a dependência
na execução da agenda e passaram 150 controles sem o driver. Passaram a
reversão a frio e a retomada assinada, além dos dois fluxos de reserva
e retorno com painel e banco após as mudanças.

Conferir o SHA do CP5 na ponta do PR e os três jobs da CI. O resultado final
deve ser registrado no PR, sem um commit recursivo para apontar a própria CI.
Reprodução gratuita no laboratório preparado com pesos locais e Worker

    git fetch origin && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'
    .venv/bin/ruff check . && .venv/bin/ruff format --check .
    export PYTHONPATH=src:tests LIVIA_PG_PORT=56551 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_SEMANTIC_TEST=1
    .venv/bin/python -m pytest -ra tests/test_*51.py tests/test_luna_measurement.py
    .venv/bin/python -m pytest -ra tests/test_pg_pilot_restore.py tests/test_pg_pilot.py::test_signed_recovery_never_replays

No Mac desta entrega o atalho Lívia 51 abre Recepção em localhost na porta
4251. Banco próprio na porta 56552. A instalação e a galeria da #49 são
separadas. O painel usa simulação programada. As duas galerias HTML locais
mostram capturas reais dos pares congelados. Em cinco minutos, avaliar um par,
registrar o primeiro turno a mudar, abrir Pendências, assumir e devolver uma
conversa e verificar na ficha o efeito de uma mensagem fictícia. Não testar
com dados reais. Os votos são locais e a recepção e Isaac têm a palavra final.

Recuo sob pausa, com acompanhamento das saídas pendentes e incertas,
recibos, recusas e edições. Manter os dados e usar o mesmo leitor em off,
sem reiniciar contadores. Conversas sob a nova proteção permanecem sob
conferência. A anterior só abre com seu próprio banco. A candidata não está
liberada para produção. Não houve merge nem alteração da main ou do Worker remoto.

## CP6 · isolar a nova leitura de oferta

CP5 087740cdd860c3d76d84baa43a330cd5515336e7 confirmado 0/0, 289/289
locais e CI offline verde. A CI de agenda do CP4 apontou a regressão em
test_offer_repair_and_price_flow_through_capture. O CP6 mantém a herança
direta do serviço só na aplicação. Os contratos dos três modos receberam
prova específica. Passaram 153 testes com o driver de PG indisponível.
O novo SHA substitui CP5 como ponta para verificar na CI, no PR e no Mac.
Sem alteração dos pares privados nem retomada de gastos.

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56551 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_interpret51.py tests/test_luna_rehearsal49.py
