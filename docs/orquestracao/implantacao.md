# Como validar a Lívia fora do Mac

[Plano de infraestrutura](infraestrutura.md) · [Orçamento](custos-infra.md) · [Procedimento atual de troca de host](../operations/livia-2a.md) · [Riscos](operacao.md)

**Roteiro proposto em 23/12/2026.** Reúne critérios para uma futura missão. Nem a publicação do plano nem o aceite de uma etapa autoriza a seguinte. Guardar logs, dados de contas, números, credenciais e conversas em ambiente privado. No GitHub, registrar revisão, ambiente, teste, resultado agregado, lacuna e responsável.

Para disponibilizar a Agenda aos funcionários antes do atendimento automático, usar o [roteiro do modo manual](agenda-equipe.md). A migração do canal e as provas dos Lunas têm escopo próprio.

## 1. Preparar o pacote sem contratar

- [ ] Orquestrador confere a ponta de [#50](https://github.com/zazacknazzo/rj-studio-ai/pull/50), as dependências #46 e #48, a CI e a auditoria independente da #49. Marcar os casos reproduzidos e o que foi apenas relatado.
- [ ] Executor prepara em ambiente isolado as correções de [acesso, memória e restauração](infraestrutura.md). Fixar imagens e artefatos por versão e digest. Construir em CI, testar migrations a partir de base anterior e usar o mesmo pacote na homologação e na produção, com dados e credenciais diferentes.
- [ ] Demonstrar inicialização limpa com duas empresas fictícias, saída capturada, nenhum acesso a dados reais e contas individuais de gerência, recepção, profissional e leitura. Sem login automático de demonstração. Testar celular físico e computador.
- [ ] Medir separadamente qualidade e tempo dos dois Lunas reais em captura se houver autorização do ensaio. A [candidata](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/docs/evidence/operacao49/OPERACAO.md) prevê um ensaio de até R$ 9 sujeito a aprovação específica e tarifa válida. Não gastar por conta deste plano.

## 2. Ensaio privado em Linux com tempo limitado

Após aprovação de fornecedor, região e teto. Reservar, por exemplo, 24 h para validar a instalação remota com dados sintéticos. Se o destino comercial for outro, repetir carga e recuperação nele. Conferir renovação e remoção dos recursos de teste.

| Prova | Critério proposto |
| --- | --- |
| Acesso online | Com o Mac desligado, autenticar pelo endereço privado em rede móvel, recuperar acesso, testar expiração, revogar operador e trocar de função. Nenhuma leitura ou escrita cruzada. O site público não recebe sessão do painel. |
| Caminho operacional | Evento de teste assinado → registro durável → CRM e busca semântica → catálogo → resposta auditada ou fila → recibo capturado. Nova mensagem invalida a sugestão anterior. Verificar o estado persistido após reinício. |
| Integridade | Repetir evento, recibo atrasado, interrupção após escrita e disputa de horário. Zero operação sem autorização, destinatário errado, duplicação ou reuso de memória apagada. Uma conversa travada não pode bloquear outra empresa. |
| Capacidade | Exercitar 1, 2, 5 e 10 empresas fictícias. Para cada uma testar históricos de 1 mil, 10 mil e 100 mil mensagens, com 1, 5 e 10 clientes simultâneas no mesmo salão e depois entre salões. Incluir pico de 2× por 15 minutos e carga estável por 1 h. Simular tempo de IA e falhas sem gerar gasto. |
| Tempo e filas | Para eventos válidos, confirmar persistência antes do aceite. Meta de 95% dos aceites em até 1 s e 99% em até 3 s, com a [referência YCloud abaixo de 6 s](https://docs.ycloud.com/pt/api-reference/guides/api-fundamentals/implement-a-webhook-receiver). Medir separadamente fila, selo de integridade, recuperação, geração, auditoria e entrega. Testar 95% das ações comuns do painel abaixo de 1 s. |
| Margem | Manter 30% de folga em CPU, memória, disco e conexões na carga sustentada. Sem falta de memória. Drenar o pico em até 2 min. Registrar taxa de chegada, atrasos, consumo em repouso e maiores bases. Reduzir o grupo se falhar. Nunca pular assinatura ou selo. |
| Falhas externas | Interromper túnel, IA, banco, e-mail e autoridade de teste um por vez. Provar alerta externo, cobertura humana e retomada segura. Se o modelo falhar, encaminhar à equipe. Se a entrega for incerta, reconciliar sem reenviar. |

Esses números são metas de engenharia para medir. A capacidade liberável é o maior cenário que passou com folga e recuperação comprovada. Uma máquina de outro fornecedor ou um teste só com clientes distribuídas não comprova o pico do salão.

## 3. Recuperação e monitoramento

**Objetivos propostos para a pilotagem.** Detectar indisponibilidade em até dois minutos. Assumir pelo celular em até cinco minutos na janela coberta. Restaurar o serviço em até duas horas, com alvo de até 15 minutos de perda de alterações internas. Medir do incidente até a retomada conferida. Uma janela de perda de dados não dá autorização para repetir um envio. Se a prova de entrega estiver incompleta, manter a saída afetada pausada.

- **Cópias.** Base física e [arquivamento contínuo do WAL](https://www.postgresql.org/docs/17/continuous-archiving.html) para PostgreSQL, com referência consistente aos arquivos de configuração, publicações, diários e recibos. Fazer também cópia fria coordenada na mudança de versão. Validar retenção inicial de sete dias com o responsável pelos dados antes de ativar [Object Lock](https://docs.magalu.cloud/docs/storage/object-storage/access-control/object_lock/), pois o modo Compliance impede exclusão antecipada. Cifrar antes de transferir, isolar credenciais e manter chaves de recuperação separadas. Alertar se a última cópia recuperável passar de 10 minutos. Uma cópia fria diária sozinha não alcança a meta.
- **Prova de recuperação.** Simular perda do host. Restaurar em ambiente novo, sem saída, com o mesmo pgvector e modelo local. Reconciliar papéis, tabelas, autorizações, saldos, histórico, ações, selos, revogações, recibos e pendências posteriores. Confirmar ativação da memória semântica. Reconstruir uma empresa sem retroceder as demais. Medir o intervalo perdido, duração e volume. Repetir mensalmente e antes de migrar. Preservar exclusões após a restauração.
- **Risco residual.** AUD-01 continua aberto. Restaurar banco e evidência de autorização juntos pode apagar uma tentativa anterior. Manter a autoridade remota original e conferir evidência independente posterior à cópia. Sem conciliação completa, continuar manualmente. AR-02 se limita ao transporte estrito YCloud.
- **Observabilidade.** A cada 30–60 s, verificar externamente o acesso esperado e receber sinal do serviço, sem acionar IA ou consumir comandos do Worker. Acompanhar banco, fila, idade do último evento válido, erros de assinatura, entregas incertas, atraso de cópia, disco, validade e uso de cotas. Alertar operador e suplente por via independente do WhatsApp do salão. Testar recebimento. Usar identificadores técnicos e métricas sem conteúdo das clientes.
- **Reação.** Alertar em 70% e 90% das cotas e sete dias antes de expirar. Reavaliar tamanho do grupo se faltar margem ou houver fila crescente. O [gateway contínuo](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/gateway.py#L222-L239) pode ignorar mensagens anteriores ao corte ou com mais de cinco minutos. A recepção confere a lacuna no celular e trata cada conversa. Nunca reproduzir toda a fila de mensagens antigas.

## 4. Transferência supervisionada e volta

1. **Proprietário e equipe** definem janela, responsável pelo corte, suplente, orçamento, canal, público e critérios de pausa. Confirmar catálogo publicado, contas, cobertura, preços e política válida. Sem migração simultânea da agenda.
2. **Operador** pausa entradas e saídas da origem, confirma a pausa externa, encerra trabalhos em curso, resolve tentativas incertas, registra o último evento e faz cópia final. Impedir que o Mac antigo volte a emitir após reiniciar. Manter cobertura pelo celular.
3. **Executor** restaura em pausa no destino, compara estado e saldos, preserva identificador e autoridade conforme [ADR 0038](../decisions/0038-livia-installation.md). A [aprovação local do host](https://github.com/zazacknazzo/rj-studio-ai/blob/bcac182646cc3ba49e4867f46143509ab4eaf5d7/src/rj_studio_ai/livia_pg/recovery.py#L9-L24) é nova e específica. Não copiar autorizações da máquina anterior. Validar roteamento exclusivo e acesso.
4. **Recepção** executa um teste autorizado com participante interno consentido. Conferir no aparelho e no banco entrega única, gasto, intervenção pelo celular, PARE e pausa. Terminar em pausa. Ampliar somente por nova decisão de público, com acompanhamento e revisão após 7 a 14 dias de uso estável.
5. **Interromper imediatamente** por destinatário incorreto, quebra de isolamento, duplicidade, autoridade divergente, gravação sem confirmação, perda de controle humano ou orçamento inconsistente. Para voltar, pausar o destino, exportar e reconciliar tudo o que mudou desde o corte, validar compatibilidade e reativar uma única origem autorizada. Se não for possível, manter atendimento manual. Não apontar para uma cópia antiga com dados desatualizados.
6. **Substituição do Salon Soft pela Agenda da Lívia · [D30](decisoes.md).** Até a virada, só a equipe confirma no Salon Soft. Conferir o acesso dos funcionários à Agenda da Lívia em produção. Antes da mudança, comparar agendamentos futuros, alterações recentes, sinais, bloqueios, horários, duração e profissionais por visita. Exigir zero diferença pendente, congelamento breve e um único sistema de gravação. Fazer a mesma conciliação para voltar.
