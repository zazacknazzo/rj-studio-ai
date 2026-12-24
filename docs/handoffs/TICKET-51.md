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
