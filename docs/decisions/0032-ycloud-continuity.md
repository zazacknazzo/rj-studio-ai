# ADR0032 — Continuidade após falha transitória de geração

Status: correção isolada autorizada pelo proprietário em 09/12/2026;
implantação e habilitação operacional pendentes da apresentação das evidências.

Uma chamada de modelo que terminou localmente com timeout pode ter sido cobrada,
mas não possui caminho independente para enviar WhatsApp: apenas a aplicação
pode finalizar uma resposta e criar uma Outbound Delivery. Manter seu máximo
financeiro reservado é obrigatório; bloquear todos os futuros Customers não é.

Adicionar um evento de encerramento vinculado ao identity/digest da reserva,
somente depois de settlement local incerto. Uso continua desconhecido, sem crédito
nem repetição da geração. Reserva sem settlement permanece bloqueante. No boot,
recuperar automaticamente apenas a última tentativa com métrica transitória e
processamento duravelmente terminal, sem entregas ambíguas. Nenhuma mensagem
suprimida é reativada. Downgrade que ignora o novo evento falha fechado na próxima
reserva; restaurar backup coerente é operação distinta de rollback de código.

Na YCloud contínua, uma falha transitória gera uma única confirmação técnica,
sem Human Handoff permanente. Gatilhos humanos/de risco continuam prioritários.
As demais composições conservam sua política anterior. A janela de processamento
passa a25s, inferior à lease30s, descontando reservas antes do modelo; a conciliação
remota acontece somente após finalização durável. Não mudar modelo, publicação,
personalidade, Knowledge, teto financeiro nem custódia.

A recuperação após restart exige opt-in administrativo por escopo/revisão,
com atendimento ativo e conta revalidada. Pausa manual/emergência remove a intenção
de retomada. Boot começa pausado; o supervisor pode remover essa pausa local
somente se a mesma autorização externa ainda estiver ativa, com identidade,
política, orçamento e executores verificados. Ele nunca ativa o witness sozinho.
Falha de rede é verificada novamente a cada15s. Somente worker comprovadamente
morto solicita saída não zero para a supervisão existente reiniciar o processo.
Possível I/O interrompido sem settlement continua exigindo análise operacional.

Para reduzir contenção em espera, comparar os bytes completos do journal e da
testemunha com a última versão autenticada antes de repetir JSON/HMAC. Qualquer
alteração de conteúdo exige verificação integral; tamanho/mtime não conferem
autoridade. A operação continua lendo ambos os arquivos e reconstruindo estado.

Disponibilidade24/7 exige o Acer ligado, conectado e sem suspensão na tomada.
O script de energia proposto é somente diagnóstico até receber `-Apply`.
Falhas de disco, ausência de energia/rede prolongada, orçamento esgotado, preços
vencidos, pausa humana e envio WhatsApp ambíguo continuam bloqueios legítimos.
