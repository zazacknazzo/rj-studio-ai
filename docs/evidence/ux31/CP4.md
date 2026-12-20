# CP4 da recepção · auditoria e reversão

[Ordem #31](https://github.com/zazacknazzo/rj-studio-ai/issues/31) · [CP3](CP3.md) · [Decisão 0039](../../decisions/0039-livia-inbox.md) · [Continuidade](../../handoffs/TICKET-31.md)

## Revisão independente da entrega anterior

Em 20/12/2026, nova sessão e clone limpo, com um único integrador. Comparei 43d8919 com 9ccb27026364f4a2c398e1bdb0951c5c21d22e75 e revisei a fronteira da #31 com a base a0bee62cc2914fe7447cef73a3601c335b361f23. Reproduzi os dois testes de controles no CP3 antes de editar. Não houve segunda assinatura humana. A autorização posterior do proprietário contempla CP4 da #31 e as duas integrações condicionais. Não abrange a janela externa da #26.

| Ponto verificado | Evidência e conclusão |
| --- | --- |
| Identidade | A conta fixa empresa e papel. A transação mantém o vínculo da sessão. O canal deve corresponder ao armazenamento e perfil. Usuário de leitura não comanda. Empresa vizinha não encontra o identificador. Consultas e origem indevidas recebem 403. A validação 422 omite o conteúdo enviado. |
| Separação | A composição com gateway rejeita o laboratório. A aplicação normal não registra control ou receipt. O servidor de arquivos estáticos rejeita o POST com 405. A primeira asserção esperava 404. Conferi o roteador e passei a exigir também ausência das duas rotas. Teste repetido com sucesso. Sem dados reais nas capturas. |
| Disputa e recuperação | Duas operadoras na mesma revisão produzem 200 e 409. Duas resoluções idênticas convergem. A mesma chave com outro comando conflita. Consulta de chave ausente impede execução tardia. O teste novo força falha depois de alterar estado e antes do recibo, verifica revisão intacta, reconcilia a negativa e confirma bloqueio do pedido atrasado. |
| Sessão e histórico | Revalidação adicional de expiração depois da projeção custosa e antes da decisão no laboratório. Reinício invalida a sessão, novo login recupera recibos. Intervenção humana simulada e novas mensagens invalidam a seleção antiga. Resolver conserva a pausa. Devolver exige confirmação e não reproduz os turnos suprimidos. |
| Privacidade e UX | O ensaio verificou um erro ao ocultar a aba depois que a sessão já havia limpo o documento. Eventos tardios de visibilidade, navegação, teclado e layout agora ignoram a tela removida. Teste de descarte determinístico, foco com Enter e Escape e isolamento de rascunhos. A confirmação tem nome acessível. Corrigido o título principal ausente ao abrir histórico em 390 e 320 px. |

## Contenção e custo

A espera medida é pela trava da empresa na aplicação. Ela abrange a consulta de integridade do PostgreSQL. O ensaio não identifica um bloqueio de linha do banco. A lista e o histórico usavam duas requisições com o mesmo selo completo. Num ciclo ocioso, o servidor continua autenticando e calculando o selo integral de conteúdo e DDL da lista. Se o cursor for confirmado sem mudança e o histórico exibido corresponder à mesma versão e seleção, a página dispensa a leitura redundante. Pesquisa do histórico, paginação, troca, reconexão, comandos e revalidação da sugestão conservam seus caminhos próprios. A atualização periódica usa 5 a 6 segundos para reduzir coincidências. Não há cache de autorização ou selo compartilhado entre sessões.

[Dados de todas as rodadas](cp4/poll.json) · [Medição](../../../checks/livia/inbox_poll.py). Mesma base sintética com 2.120 eventos na conversa, 36 contatos, cinco ciclos por cliente e rodada. Ordem de leituras por ciclo 2, 1, 1, 2. As duas rodadas de cada estratégia foram somadas. Barreira por ciclo, sem intervalo, mesma sessão, com outras suítes em execução. O ensaio não mede o benefício do intervalo variável. O navegador verificou separadamente dois ciclos com uma única consulta cada.

| Clientes | Leituras por ciclo | Consultas e selos | Espera acumulada em ms | Duração somada em s | Bytes por ciclo sem cabeçalho |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 20 | 0,03 | 5,120 | 360 |
| 1 | 1 | 10 | 0,02 | 2,502 | 180 |
| 4 | 2 | 80 | 41.121,93 | 19,801 | 360 |
| 4 | 1 | 40 | 12.966,53 | 9,457 | 180 |

Com quatro clientes, os P95 da espera nas rodadas duplas foram 979 e 1.216 ms. Nas simples foram 728 e 712 ms. A amostra é curta. A carga do Mac variou e a espera acumulada soma clientes simultâneos. A queda de 50% nas consultas sem mudança decorre do protocolo. A latência observada não é uma garantia para operação. Preservados o bloqueio por divergência e o custo linear de ler os dados para o selo. O laboratório mede o cálculo sem a testemunha externa.

## Limites e reversão

- AUD-01 continua aberto para reversão conjunta de banco e testemunha. AR-02 continua restrito. Nenhum contato, janela, permissão, orçamento, áudio ou poder de agenda adicional. #30 permanece isolada. Sem incorporação de #29 ou #32.
- A engenharia deve repetir a medição em equipamento dedicado antes de ampliar o piloto. Colisões no rótulo curto, responsável indisponível, retenção dos recibos e perda da chave ao fechar a aba exigem revisão antes da promoção. A chave opaca continua obrigatória. Não se deve deduzir entrega pelo desaparecimento de um aviso.
- Chromium emulado cobre geometria e teclado. Não houve ensaio com telefone físico, leitor de tela, modelo pago, testemunha remota ou transporte real. Os controles novos e as simulações pertencem ao laboratório.
- Se houver vazamento entre empresas, inconsistência de recibo ou selo, duplicação ou regressão impeditiva, interromper o laboratório e suspender a integração. Preservar banco, diário, recibos e testemunha juntos. Registrar revisões e chaves sem conteúdo privado. Não retroceder o banco, apagar o histórico, reenviar estados incertos ou emitir credenciais.
- Para reverter código já integrado, confirmar as duas pontas e os pais com git show --no-patch --pretty=raw. Criar branch de reversão a partir do destino vigente e executar git revert -m 1 sobre a SHA do merge naquele destino. Reverter o merge da main para retirar a consolidação inteira. Para retirar só a #31, reverter o merge da #31 na linha que contém suas alterações. Não aplicar os dois inversos na mesma árvore. Preservar alterações posteriores, revisar conflitos e repetir os testes antes de publicar a reversão. Sem reset ou force. Antes dos merges, pode-se apenas descartar o candidato local.
- Interface e API devem voltar juntas. Conferir isolamento, orçamento, sessões, pendências, recibos, integridade e ausência de replay em cópia isolada. Havendo divergência, manter o canal bloqueado até conciliação. Qualquer implantação ou ação operacional requer autorização separada.

## Verificação reproduzível

[Resultados sanitizados por execução](cp4/results.json) · [Teste de acessibilidade](accessibility.cjs) · [Roteiro anterior](CP3.md)

| Conjunto | Resultado |
| --- | --- |
| Linux isolado, quatro grupos, Python 3.12 | 2.923 passaram. Um módulo exigia psycopg e foi executado separadamente no Mac, com 8 aprovações. Guarda de rede, sem interfaces externas, compilação, pip check, Ruff e formato. |
| PostgreSQL 17.7 e Python 3.14 | 76 passaram. Controles e privacidade ampliados repetidos à parte, sem somar repetições. Mais um teste de corte e restauração com pg_dump e pg_restore em contêiner descartável, incluindo interrupção e recusa de divergência. |
| Worker local e integração com Python | 31 Node e 20 Python passaram. Provedores substituídos por fixtures. |
| Dependências e segredos | npm audit e pip-audit nas versões fixadas de ci.lock e pilot.txt sem alertas conhecidos. Gitleaks 8.30.1 no intervalo da #31 sem achados. A árvore contém os três falsos positivos conhecidos, validados por arquivo, linha, regra e hash. |
| Chromium | Prévia, caixa, acessibilidade, edição, controles e recuperação. Duas abas, resposta descartada após commit, um comando e uma reconciliação. 12 verificações axe-core 4.10.3 sem violações detectadas. |

Usar o [provisionamento local](CP2.md) em clone sem credenciais e PostgreSQL descartável, conforme [CP3](CP3.md). O ensaio deste checkpoint usou portas dedicadas 59544 e 59644 em cópias temporárias dos lançadores e roteiros. A restauração usou 59545 e substituiu exclusivamente o nome do contêiner em cópia de test_pg_cutover.py. Não executar o teste de restauração apontando para serviço existente.

1. Repetir os seis módulos PG do CP3 mais tests/test_pg_inbox_controls.py com LIVIA_PG_TEST=1. Executar checks/livia/inbox_poll.py com as mesmas dependências. Rodar a suíte de scripts/ci_offline.sh sem rede, separando os módulos PG e o Worker. Para o Worker, seguir o job de fixtures locais do workflow.
2. Executar test.cjs contra a prévia estática, depois accessibility.cjs, inbox.cjs, review.cjs, controls.cjs e recovery.cjs nessa ordem contra a caixa recém-semeada. Disponibilizar Playwright e axe-core no NODE_PATH e informar CHROMIUM. Usar diretório temporário para as capturas.
3. Validar a árvore com scripts/check_gitleaks_report.py sobre o relatório da exportação limpa, verificar o intervalo Git, conferir os pais dos merges e a ponta no remoto. As verificações da consolidação ficam registradas na [issue](https://github.com/zazacknazzo/rj-studio-ai/issues/31).

## Capturas sintéticas

- 1366 px · [bloqueio](cp4/1366-bloqueio.png) · [conversas](cp4/1366-conversas.png) · [devolver](cp4/1366-devolver.png) · [offline](cp4/1366-offline.png) · [pendencias](cp4/1366-pendencias.png) · [sugestao](cp4/1366-sugestao.png)
- 390 px · [bloqueio](cp4/390-bloqueio.png) · [conversas](cp4/390-conversas.png) · [detalhes](cp4/390-detalhes.png) · [devolver](cp4/390-devolver.png) · [lista](cp4/390-lista.png) · [pendencias](cp4/390-pendencias.png) · [sugestao](cp4/390-sugestao.png)
- 320 px · [bloqueio](cp4/320-bloqueio.png) · [conversas](cp4/320-conversas.png) · [detalhes](cp4/320-detalhes.png) · [devolver](cp4/320-devolver.png) · [lista](cp4/320-lista.png) · [pendencias](cp4/320-pendencias.png) · [sugestao](cp4/320-sugestao.png)
