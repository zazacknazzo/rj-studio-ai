# Recepção · evidência da #31

No Mac de homologação há dois caminhos. O atalho local Livia-CP2.command inicia o PostgreSQL descartável e a aplicação na porta 59631. Abrir http://127.0.0.1:59631/ enquanto estiverem ativos. O arquivo Livia-CP1.html abre a demonstração independente. Manter as pastas outputs e work lado a lado. Nada foi instalado para iniciar com o sistema.

## Roteiro de aceite

1. Na homologação, abra o contato com final 0101, exemplo já assumido. Veja a solicitação de sábado, o que conferir e a sugestão no próprio campo. Toque na seta para simular o envio. O balão aparece com autoria de simulação, sem resolver ou retomar a automação. Recarregue para repetir.
2. Digite para começar do zero. Apague o texto, escolha Editar e ajuste a sugestão. O × dispensa. Abra outro contato e retorne para conferir o rascunho. A seta de simulação aparece apenas no exemplo assumido. Nenhum canal de envio está instalado no laboratório.
3. Busque “Referência 15 ” no histórico. Volte, carregue mensagens anteriores, troque o contato e confira a posição. Em Pendências há seis conversas, incluindo um incidente técnico. Compare a espera e volte à mesma fila. O acesso de leitura em http://127.0.0.1:59631/#reader omite composição e sugestão.
4. Na prévia CP1, procure “escova”, abra Marina, assuma e teste a sugestão. Em Demonstração, selecione novas mensagens, intervenção, perda de confirmação, veto ou conflito. Resolver mantém a pausa. Devolver exige outra confirmação.

## Verificações executadas

| Superfície | Evidência |
| --- | --- |
| PostgreSQL 17.7 em loopback separado, Python 3.14.7 | 74 passaram em 113,03 s em test_pg_inbox, test_pg_gateway, test_pg_product, test_pg_identity, test_pg_store e test_pg_ycloud. Transporte e modelo substituídos em teste. |
| Nova execução focada | test_pg_inbox passou em 8,15 s com evento retroativo, rejeição de vínculo incorreto e composição com gateway indisponível. É repetição, não somar ao lote. |
| Seleção offline com guarda de rede | 94 passaram em 46,53 s em test_livia_*, test_native_quote, test_native_factual_guard e test_published_native. Ruff passou. |
| Dados sintéticos | Duas empresas, 36 contatos permitidos por empresa, endereço excluído, 120 mensagens no histórico longo, empates de horário, oito gravações concorrentes, cursor anterior rejeitado e delta de quatro mensagens do contato. Reinício invalida sessão e conserva o histórico. |
| Playwright 1.66.1 e Chromium 1259 | CP1 e CP2 em 1366×800, 390×780 e 320×780. Testes de lista e histórico, filtros, retorno, rascunho, foco, texto literal, envio simulado único, edição, dispensa, permissão, perda de rede e reconexão. No navegador a chegada durante digitação e a revogação entre render e clique usam respostas interceptadas. Sem acesso a conversas reais. |
| Revisões independentes | Arquitetura, segurança, UX e aderência. Corrigidos escopo por canal, estado da automação, ordenação pelo recebimento, revisão cruzada, rascunho ao reabrir, foco, posição após paginação e conflito de entrega. A inspeção visual detectou sobreposição em 390 px, corrigida com teste geométrico. |

## Reprodução em outro Mac

Usar um clone limpo, dependências de requirements/ci.lock e requirements/pilot.txt, PostgreSQL 17 descartável exclusivo em 127.0.0.1 porta 59531, usuário de provisionamento local conforme [procedimento](../../operations/livia-pg.md). Nunca usar a pasta .local da instalação. Para reproduzir o teste focado sem apontar para o cluster padrão, na raiz do clone de laboratório executar

```sh
LIVIA_PG_TEST=1 PYTHONPATH=src .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59531); import pytest; raise SystemExit(pytest.main(["tests/test_pg_inbox.py"]))'
.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_livia_*.py tests/test_native_quote.py tests/test_native_factual_guard.py tests/test_published_native.py
.venv/bin/ruff check .
LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python checks/livia/inbox_server.py
```

Com Playwright resolvível e CHROMIUM apontando para o executável local, rodar em outra janela, a partir de pasta temporária. Os testes escrevem PNG no diretório corrente.

```sh
node "$REPO/docs/evidence/ux31/inbox.cjs"
# Para CP1, manter também o servidor estático da prévia em 59731.
node "$REPO/docs/evidence/ux31/test.cjs" http://127.0.0.1:59731
```

## Limites

Não houve validação no WhatsApp ativo, dispositivo móvel físico, teclado físico de celular ou validação de inferência paga. A homologação usa autenticação real do piloto em contas de teste, acesso automático local e bases de canal sintéticas com adaptador próprio. O teste de gateway cobre à parte a sessão selada da #28. A troca do piloto operacional não foi executada. O laboratório não expõe comandos de operação. O texto digitado fica na sessão da aba e o envio de exemplo existe só na página. Não introduzir dados de clientes. A suíte completa de todas as versões não foi executada.

## Capturas sintéticas finais

| Largura | Conversas | Pendências |
| --- | --- | --- |
| 1366 px | [Histórico e campo](cp2/1366-conversas.png) | [Fila](cp2/1366-pendencias.png) |
| 390 px | [Histórico e campo](cp2/390-conversas.png) | [Fila](cp2/390-pendencias.png) |
| 320 px | [Histórico e campo](cp2/320-conversas.png) | [Fila](cp2/320-pendencias.png) |

[Prévia independente do CP1 após assumir](cp2/390-sugestao.png). A imagem da fila usa o relógio da homologação no momento da captura.
