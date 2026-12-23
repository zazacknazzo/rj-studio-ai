# Integração operacional · #49

Clone separado de https://github.com/zazacknazzo/rj-studio-ai.git. Único
integrador autorizado na codex/livia-v2-integracao-operacional. Antes de
retomar, confirmar exclusividade, executar git fetch origin e git status -sb,
conferir git rev-list --left-right --count 'HEAD...@{u}'. Sem força.
Base conferida do PR #48 em 55ded52fa4aa092180e7ce143e84ad2744092251
inclui #46 d7e12e37edc8819ca77a3f1e018007dbdb96657c. Orquestração na
main 994d6a7. Especificação V2 §8. Somente dados fictícios, captura e
Worker local. Sem verba, contato, deploy, instalação comercial ou merge.
Salon Soft oficial, AUD-01 aberto, AR-02 restrito. Reversão local por cópia
separada, preservando a escrita posterior.

## CP1 · Reprodução e regra temporal

Em PostgreSQL 17.12 com pgvector, a base passou os 14 casos anteriores
de test_agenda_chat e test_care_tasks. Na bateria test_integracao49
original, 16 falhas em 23, incluindo HTTP 200 para concluir visita futura,
oferta selecionada por ciência, identificação, três perguntas de memória,
orçamento próprio, intenções mistas, fragmentos e retorno cancelado.
Revisor independente confirmou reserva por descrição após escolher a
primeira vaga. Proteção temporal no painel, criação, edição e transição.
Presença e falta a partir do início, conclusão a partir do fim composto no
fuso da empresa. Ajustada a prova antiga de conversão para visita passada.
Próxima reprodução em cluster descartável configurado conforme ci_agenda.sh

    python -m pytest -ra tests/test_integracao49.py tests/test_crm.py

Ainda em integração, regressões de conversa, fila, login, canal, recuperação
e provas finais. Usar a aplicação do #48 para comparação sem alterar dados.

Reteste CP1, transições e tentativa de criação com baixa, 1/1 em 7,20 s.

## CP2 · Diálogo, memória e identificação

Referência anterior b1f948d. Oferta vinculada à pessoa, serviço, tempo e
publicação. Separação entre ciência de preço e autorização. Fragmentos,
interesses por trecho, fatos revogáveis e referência histórica. Na revisão
destacada, 46/46 em conversa e CRM. Na reexecução do último ajuste, 1/1
para oferta única, ciência, aceite, consulta, interesse e cancelamento.
A prova independente de memória exigiu corrigir uma declaração da massa
que referia serviço ausente. Repetir com a fila já integrada.

    python -m pytest -ra tests/test_agenda_independente.py tests/test_integracao49.py

Próximo CP integra o caminho do canal e recepção. Restam migração,
evidência de tela, ensaio sem verba e verificação de CI.

## CP3 · Mesa operacional e atualização pausada

Base do checkpoint 7df2705. Um único banco selado por canal para CRM,
Agenda, memória e Pendências. Entrada assinada e confirmação humana
externa por padrão. Ver ADR 0045. O modo próprio é explícito e restrito
à homologação. A conta de recepção exige concessão, independente dos
direitos por agenda. Sugestão fora da seção crítica com revalidação.
Migração aditiva pelo comando prepare-v2 somente com instalação pausada.

Reexecução local com PostgreSQL, pgvector, Worker local, MiniLM e
transporte capturado, 46/46 em 211,03 s.

    python -m pytest -ra tests/test_agenda_independente.py tests/test_integracao49.py tests/test_luna_desk49.py tests/test_luna_draft49.py tests/test_memory_dialog49.py tests/test_agenda_dialog49.py

Revisões destacadas, 8/8 de concorrência e revogação e 2/2 do navegador
integrado em Chrome. Migração detectou o bloqueio já mantido pelo emissor,
distinção entre pausa e revogação e dois destinatários distintos na massa
anterior. Reexecução corrigida de upgrade, 1/1. A CI exige o núcleo novo
em ci_agenda.sh. Rodar também com Playwright e Chrome instalados.

    python -m pytest -ra tests/test_connected_browser49.py
    bash scripts/ci_agenda.sh .venv/bin/python

Restam prova final do Mac, matriz, ensaio isolado e CI do PR. Não usar
chave nem serviço remoto. Sem autorização para gasto.
