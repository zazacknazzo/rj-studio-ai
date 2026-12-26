# Agenda do RJ Studio · preparação para os funcionários

[Próximos passos](proximos-passos.md) · [D30](decisoes.md) · [Missão #53](https://github.com/zazacknazzo/rj-studio-ai/issues/53) · [Revisão de referência](https://github.com/zazacknazzo/rj-studio-ai/commit/aa1eea88c310f29729e4650577b78293840e14d9)

**Proposta do orquestrador em 26/12/2026.** Preparar o uso da agenda manual em paralelo à avaliação da conversa. Não há autorização de compra, instalação pública, convite ou migração neste roteiro. O Salon Soft segue como única agenda oficial. A ativação da IA e do WhatsApp terá decisão própria.

**Atualização de escopo.** A [#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) leva esse roteiro à execução para a equipe. A [especificação](producao-agenda-whatsapp.md) distingue preparação, serviço remoto em teste e virada autorizada. O uso pessoal do WhatsApp tem sua própria agenda fictícia.

## 1. O que podemos preparar agora

| Quem | Trabalho | Resultado esperado |
| --- | --- | --- |
| Gerência | Definir quem administra, quem faz as reservas e quem só consulta. Conferir e-mail individual e aparelho usado por cada pessoa. | Uma matriz de acesso privada e um responsável pela recuperação de acesso. |
| Recepção | Revisar os serviços mais frequentes com os profissionais, incluindo duração real, variações, pausas, intervalos, combinações e bloqueios. | Catálogo testável. Uma visita com duas etapas precisa reservar o tempo certo de cada pessoa. |
| Recepção e gerência | O proprietário confirmou em 26/12 que consegue exportar do Salon Soft. Conferir em privado se o arquivo inclui todas as visitas futuras e os bloqueios por profissional. | Identificar formato, campos e lacunas. Ensaiar com dados fictícios na mesma estrutura. Se for necessário copiar manualmente, cronometrar um dia fictício e dimensionar a conferência. |
| Orquestração e executor | Revisar o pacote de execução, o acesso e a restauração fora do laboratório. | Demonstração reproduzível com equipe fictícia, sem provedor de IA, sem adaptador de captura e sem WhatsApp. |

### Ficha de configuração para copiar em ambiente privado

Não preencher no repositório. Deixar dados de funcionários, endereços, nomes de clientes e agenda real nos sistemas privados. Nunca incluir senhas ou códigos. Abaixo estão sugestões de acesso inicial para a gerência revisar.

| Função | Pode consultar | Pode alterar | Restrições iniciais |
| --- | --- | --- | --- |
| Gerência | Toda a agenda e cadastros | Permissões, horários, catálogo e agenda | Conta individual. Definir quem e como recupera a administração em caso de ausência. |
| Recepção | Colunas necessárias para atender e ficha de cliente | Reservas, remarcações e cancelamentos nas colunas concedidas | Conceder bloqueio e encaixe apenas a quem efetivamente decide isso. Sem gestão da equipe. |
| Profissional | Própria coluna e sua parte das visitas compartilhadas | Começar com consulta | Sem CRM geral ou edição de visita de terceiros. Ampliar por necessidade demonstrada. |

**Atenção às permissões.** No [código da Agenda](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/src/rj_studio_ai/livia_pg/agenda.py#L136-L149), a função de recepção dá acesso ao cadastro de clientes da empresa. Restringir colunas não restringe esse cadastro por profissional. Uma profissional que só precisa enxergar horários deve receber acesso à coluna, sem a função de recepção. [Concessões distintas](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/src/rj_studio_ai/livia_pg/agenda.py#L314-L333) controlam leitura, alteração, bloqueio e encaixe.

Copiar uma linha por conta e por serviço. Deixar em branco o que precisa ser conferido.

| Pessoa | E-mail individual confirmado | Função | Colunas e permissões | Dias, turnos e pausas | Aparelho | Quem valida |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

| Serviço e variante | Profissionais habilitados | Minutos por etapa | Intervalo e espera | Pode combinar com | Preço ou avaliação | Conferido |
| --- | --- | ---: | --- | --- | --- | --- |
| | | | | | | |

**Pergunta para o suporte do Salon Soft se houver dúvidas sobre a cobertura**

> Conseguimos exportar todas as visitas futuras por data e profissional, incluindo início, fim, etapas de serviço, situação, bloqueios e identificadores dos registros? Existe um relatório separado para sinais e créditos? Como conferimos o que mudou depois da primeira exportação? Por enquanto, precisamos só do caminho no sistema e, se disponível, do modelo de colunas sem dados de clientes.

## 2. Pendências técnicas do modo manual

A revisão 558bea7 contém [provas de perfis](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/docs/evidence/53/ux.md), [recuperação em ambiente isolado](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/docs/evidence/53/acesso.md) e [agenda comum à equipe e à captura](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/docs/evidence/53/compartilhada.md). Essas provas usam PostgreSQL descartável, toque emulado, e-mail em caixa local e, quando necessária, IA programada. Não comprovam a rotina do salão pela internet.

- [x] **Inicialização local independente.** No CP19 o [comando da aplicação](https://github.com/zazacknazzo/rj-studio-ai/blob/aa1eea88c310f29729e4650577b78293840e14d9/src/rj_studio_ai/livia_pg/__main__.py#L10-L39) aceita `--team` em pasta própria, sem canal nem captura. [Instruções e limites](https://github.com/zazacknazzo/rj-studio-ai/blob/aa1eea88c310f29729e4650577b78293840e14d9/docs/evidence/53/manual.md). O orquestrador conferiu o código e a ajuda do comando. O [teste automatizado](https://github.com/zazacknazzo/rj-studio-ai/blob/aa1eea88c310f29729e4650577b78293840e14d9/tests/test_agenda_entry53.py) substitui o servidor e o socket. Não demonstra acesso pela internet.
- [ ] **Instalação privada remota.** O comando manual escuta apenas em `127.0.0.1:4186` e deixa recuperação desativada. Preparar instalação adequada ao destino com endereço HTTPS, contas individuais, recuperação e persistência após reinício. Conferir `mode=team` e `capture=false`, sem gateway ou chaves de IA. Preservar o ambiente de avaliação separado.
- [ ] **Acesso e recuperação.** Usar endereço privado configurado, HTTPS válido e login individual. O [remetente atual](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/src/rj_studio_ai/livia_pg/identity.py#L149-L159) e a caixa de ensaio servem aos testes locais. Preparar remetente verificável, entrega transacional e recuperação administrativa. Ensaiar sem envio externo agora. Antes da virada, demonstrar entrega autorizada em caixa real, validade do código, uso único e revogação de acesso.
- [ ] **Instalação e dados.** Conferir o [Compose existente](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/compose.continuous.yaml#L1-L35) contra o ambiente de ensaio com PostgreSQL e pgvector. Provar instalação limpa, atualização e restauração externa cifrada em ambiente isolado, incluindo configurações, permissões, testemunhas e recibos. O tempo de restauração da base pequena de teste não serve como promessa de recuperação.
- [ ] **Operação.** Definir monitoramento, responsável, suplente e procedimento de indisponibilidade. Combinar perda máxima tolerável de alterações e tempo máximo de interrupção. Garantir cópia externa e testar a recuperação com novas reservas, incluindo o que foi criado após a última cópia. Durante uma indisponibilidade, registrar pedidos num controle único para revisão e evitar confirmar horários sem prova.

Enquanto a #53 estiver em andamento, manter um único integrador no PR #50. Os itens acima podem ser especificados e ensaiados em cópia isolada. Um ensaio remoto exige infraestrutura e autorização próprias. Não transformar uma demonstração local em serviço aberto.

## 3. Ensaio de um turno

Depois de disponibilizar uma instalação privada de teste autorizada, usar apenas dados fictícios. Fazer uma passagem no computador e em celular físico usando dados móveis, com o Mac de desenvolvimento desligado. Em cada etapa, anotar resultado, responsável e motivo de eventual falha.

| Passo | Ação | Critério |
| --- | --- | --- |
| 1 | Entrar como gerência, recepção e profissional em sessões distintas. Recuperar um acesso e revogar outro com a sessão aberta. | Cada perfil vê apenas o permitido. A revogação tem efeito no servidor. |
| 2 | Cadastrar uma visita com duas etapas e profissionais diferentes. | Horários e duração corretos. Cada profissional vê só o trecho autorizado. |
| 3 | Duas sessões tentam a última vaga. Perder a conexão depois de salvar e tentar novamente. | Uma única visita por vaga. O conflito é visível e recuperável. |
| 4 | Mover uma visita para um horário que outra pessoa ocupou e depois escolher uma alternativa. | A original permanece até a nova vaga ser aceita e gravada. |
| 5 | Bloquear uma pausa, cancelar uma visita, reiniciar e conferir a grade do dia seguinte. | Permissões, bloqueios, reservas e histórico preservados. A agenda funciona sem os Lunas. |
| 6 | Restaurar uma cópia em ambiente isolado e confrontar cada etapa de visita, bloqueios e recibos. | Diferenças identificadas e resolvidas antes de qualquer decisão de troca. |

## 4. Troca da agenda oficial

A [prova de transição](https://github.com/zazacknazzo/rj-studio-ai/blob/558bea76188b9822aa0b8cacaf4ad626f84423ee/docs/evidence/53/virada.md) usou lista fictícia e controle da origem em memória. Não há importador comprovado para o formato real do salão. Comparar totais ajuda a achar diferenças, mas um total igual pode esconder uma troca de profissional ou uma duração errada.

1. Conferir o último dia com reservas futuras. Preparar a cópia ou o lançamento assistido em ambiente autorizado. Uma pessoa transfere e outra revisa por dia e profissional. Manter o Salon Soft como único ponto de marcação.
2. Conferir identidade, serviços, sequência, início e fim, bloqueios, horários excepcionais, cancelamentos e alterações recentes. Conferir sinais e créditos contra o controle financeiro. Uma observação na visita não comprova pagamento.
3. Somente na janela autorizada, suspender gravações na origem em todos os aparelhos, revisar as mudanças finais, obter o aceite da equipe e liberar a Lívia como única agenda de escrita. Se houver divergência sem explicação, manter a origem.
4. Se for preciso voltar, pausar novas escritas, reconciliar tudo o que mudou desde a troca e reabrir apenas a origem conferida. Não cancelar acesso ao sistema anterior antes de garantir a consulta histórica necessária.

## 5. Despesa a decidir depois da preparação

A [#27](https://github.com/zazacknazzo/rj-studio-ai/issues/27) mantém a contratação de VPS condicionada à primeira venda externa confirmada. Antecipar o gasto para o uso do RJ depende de nova decisão. O acesso da equipe pode ser preparado localmente enquanto isso.

**Cenário de teste para a agenda manual em 26/12.** Medir a aplicação sob limites de 2 vCPU e 4 GB antes de escolher o tamanho. A [Nuvits em São Paulo](https://nuvits.net/vps/vps-4-gb-sao-paulo) anuncia R$ 54,90 mensais sem backup. A [Magalu Cloud](https://docs.magalu.cloud/docs/storage/object-storage/additional-explanations/price) anuncia R$ 0,10 por GiB-mês Standard e R$ 0,10 por GiB de saída externa. Com 50 GiB médios de cópias e 10 GiB de saída, o subtotal ilustrativo é R$ 60,90/mês. [Com 8 GB](https://nuvits.net/vps/vps-8-gb-sao-paulo), seria R$ 105,90/mês nas mesmas hipóteses. Exclui domínio, e-mail, eventuais serviços adicionais, suporte e excedentes. Nenhum tamanho foi validado com a carga real. Confirmar preço e condições antes de decidir.
