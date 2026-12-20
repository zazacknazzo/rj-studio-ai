# CP3 · recepção em homologação

[Ordem](https://github.com/zazacknazzo/rj-studio-ai/issues/31#issuecomment-7886587558) · [Auditoria do CP2](https://github.com/zazacknazzo/rj-studio-ai/issues/31#issuecomment-7879798686) · [Decisão e limites](../../decisions/0039-livia-inbox.md) · [Handoff](../../handoffs/TICKET-31.md)

## Avaliação em dois minutos

No Mac de homologação, abrir Livia-CP3.command. O atalho depende de work ao lado de outputs e usa 127.0.0.1 nas portas 59533 (PostgreSQL descartável) e 59633 (aplicação). Não instala serviço no sistema. Todos os acessos abaixo são sintéticos. A raiz abre Ana. O sufixo /#bia abre outra operadora e /#reader abre somente leitura, em abas separadas.

1. Em 0101, já assumido por Ana, verificar o pedido de sábado, editar a sugestão no campo e experimentar a seta. Só gera balão local de simulação. Recarregar elimina o balão. Escrever livremente começa uma resposta própria.
2. Em Pendências, abrir o pedido humano 0102. Conferir motivo e espera. Digitar e assumir. A aba de Bia mostra Ana como responsável após a atualização, sem o rascunho. Na busca de Conversas, 0102 devolve dois códigos diferentes.
3. Resolver como Ana. O total cai de seis para cinco na base inicial. A conversa permanece em Pausadas pela equipe. Cancelar a primeira devolução e confirmar a segunda. Somente entradas novas tornam-se elegíveis. Os controles permanecem ao recarregar.
4. Isolar Incidentes técnicos e conferir 0104. Testar o perfil de leitura. Para repetir o roteiro sem restaurar o banco, escolher outra pendência de cliente.

## Evidências sintéticas

| Janela | Conversa | Fila | Sugestão antiga | Confirmação |
| --- | --- | --- | --- | --- |
| 1366 × 800 | [Campo](cp3/1366-conversas.png) | [Espera](cp3/1366-pendencias.png) | [Bloqueio](cp3/1366-bloqueio.png) | [Devolver](cp3/1366-devolver.png) |
| 390 × 780 | [Campo](cp3/390-conversas.png) | [Espera](cp3/390-pendencias.png) | [Bloqueio](cp3/390-bloqueio.png) | [Devolver](cp3/390-devolver.png) |
| 320 × 780 | [Campo](cp3/320-conversas.png) | [Espera](cp3/320-pendencias.png) | [Bloqueio](cp3/320-bloqueio.png) | [Devolver](cp3/320-devolver.png) |

Os códigos e os tempos variam entre bases. As capturas são de uma base de teste separada da entrega para avaliação.

## Validações no Mac

| Execução | Resultado |
| --- | --- |
| Repetição da base 43d8919 | test_pg_inbox passou em 39,64 s após terminar a instalação das dependências. |
| PostgreSQL 17.7 em loopback, Python 3.14 | 74 passaram em 641,47 s nos seis módulos PG abaixo durante a implementação. Inclui gateway simulado, entrega unknown sem repetição, restauração parcial e testemunha ausente. |
| Foco CP3 | test_pg_inbox_controls passou no CP3b em 74,63 s. No CP3c os dois testes ampliados passaram em 97,87 s após corrigir a ordem da entrega sintética exigida pelo trigger. Leitura paginada também repetida com sucesso. Não somar repetições. |
| Guarda contra rede IP | 94 passaram em 94,71 s. Ruff passou. |
| Chromium 1259, Playwright 1.66.1 | Prévia CP1 e caixa integrada em três larguras. Foco, busca, âncora, alternância, leitura, teclado reduzido por viewport, queda, reconexão, ações, confirmação, edição, descarte e desfazer. Sem transbordamento nos elementos medidos. Duas abas em 1366 px. |

O teste PostgreSQL disputa a mesma revisão entre Ana e Bia. Uma recebe 200 e outra 409. A duplicação concorrente de Resolver retorna o mesmo recibo. Uma chave ausente reconciliada antes do pedido tardio impede a aplicação. Conferidos leitor, empresa vizinha, destino e operador forjados, episódio, revisão, última mensagem, pausa sem dono, atividade em outro contato, dois balões sucessivos e entrega incerta. Depois de devolver, dois turnos anteriores permanecem suprimidos e o novo fica elegível. A intervenção do celular é uma inserção sintética no contexto humano com avanço da revisão. A expiração é provocada no banco de teste. Um novo processo lógico da aplicação com o mesmo banco invalida sessões anteriores e permite consultar recibos após novo login.

Na jornada de duas abas, o navegador deixa o servidor aplicar a ação e descarta a resposta. Dois cliques produzem um POST de controle e uma consulta de recibo. Verificados texto por operadora, ausência de seta para a outra operadora e troca de sessão sem restauração de rascunho. A retirada da sugestão e a chegada durante digitação usam interceptação no navegador. A vinculação de turno e as mudanças de estado são testadas também no servidor. A sugestão usa um único par revisado offline. Vetos, texto sem respaldo, motivo incompatível, revisão antiga e entrega bloqueada não autorizam o exemplo.

### Custo do polling

[Ensaio reproduzível](../../../checks/livia/inbox_poll.py) com 2.120 eventos na conversa, 36 contatos visíveis, cinco ciclos consecutivos de lista e histórico por cliente concorrente. Uma sessão autenticada com requisições simultâneas via TestClient. Sem intervalo de 5 s entre ciclos, para forçar coincidência. Outras suítes rodavam no Mac. Amostra curta. Cada célula de tempo mostra mediana e P95 em milissegundos.

| Abas simuladas | Leituras | Requisição | Espera pela trava da empresa | Selo completo | Tempo total |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 275,40 / 372,05 | 0,00 / 0,01 | 209,12 / 288,17 | 2,823 s |
| 4 | 40 | 1.001,38 / 1.458,35 | 669,16 / 1.039,13 | 214,81 / 332,15 | 11,721 s |

Um selo completo por requisição, inclusive sem mudança. Duas respostas sem mudança somaram 360 bytes por ciclo, sem cabeçalhos. Máximo observado de 1.674,31 ms por consulta. A agenda espera 5 s após cada ciclo ativo, até cerca de 24 leituras/minuto por aba aberta ou 96 para quatro, antes de paginação e interações. Há recuo em erro e suspensão em segundo plano. A contenção cresce quando as abas coincidem. Antes de ampliar, medir em equipamento dedicado e estudar aviso de mudança ou escalonamento entre abas. Preservar verificação integral. O laboratório calcula o selo de conteúdo e DDL da #28, sem a testemunha externa nem o transporte. Não extrapolar capacidade operacional.

## Revisões e correções

Revisões estáticas independentes de segurança e confiabilidade, experiência da recepção e nova verificação de segurança. O integrador executou as suítes e inspecionou capturas. Corrigidos acesso automático após expiração, toque duplicado, operação atrasada, descarte de chave por resposta anterior, aprovação no reinício, custo duplicado do selo, atualização após limpeza da tela e bloqueio até visualizar a última mensagem. Corrigidos edição durante busca, aviso sobre o campo e desfazer após descarte. Em 390 px o crescimento do campo desativava a seta após leitura. O vínculo agora acompanha a mensagem exibida. A suíte passou a aguardar a conclusão das interceptações antes de fechar a aba.

## Reprodução isolada

Em clone dedicado, usar os requisitos e provisionamento descartável do [CP2](CP2.md), substituindo a porta PG por 59533. Nunca reutilizar a instalação operacional ou material privado. Iniciar a caixa em banco de homologação novo. Os testes de controle alteram apenas a massa sintética e esperam o estado inicial.

```sh
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59533); import pytest; raise SystemExit(pytest.main())' tests/test_pg_{inbox,gateway,product,identity,store,ycloud}.py
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59533); import pytest; raise SystemExit(pytest.main())' tests/test_pg_inbox_controls.py
.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_livia_*.py tests/test_native_quote.py tests/test_native_factual_guard.py tests/test_published_native.py
.venv/bin/ruff check .
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python checks/livia/inbox_poll.py
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python checks/livia/inbox_server.py
```

Em pasta temporária com Playwright disponível e CHROMIUM apontando para o executável, esperar /health retornar homologacao-cp3. REPO representa o clone isolado. Rodar em ordem.

```sh
for t in inbox review controls recovery; do node "$REPO/docs/evidence/ux31/$t.cjs" || exit 1; done
```

Limites mantidos. Sem teste em aparelho físico, leitor de tela ou serviço real. As alterações de controle são exclusivas do adaptador injetado no laboratório. Nenhuma integração de modelo, canal externo ou envio pelo painel. Sem migração operacional, pagamento, merge ou deploy. AUD-01 aberto quanto à reversão simultânea de banco e testemunha. AR-02 preservado. #30 isolada, #29 e #32 adiadas. CP4 não iniciado.
