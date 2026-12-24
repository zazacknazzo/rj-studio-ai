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
