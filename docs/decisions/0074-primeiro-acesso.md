# 0074 · Primeiro acesso antes de existir empresa

O custo da conversa começa quando existe identidade verificada e ainda
não há empresa. Criar um salão vazio a cada login ocuparia vagas mesmo
em caso de abandono. Cobrar na conta do canal exigiria um plano ativo e
misturaria limites e moedas de finalidades distintas.

Usamos um arquivo SQLite privado do serviço web, no disco persistente
da instalação única. O rascunho pertence à identidade verificada pelo
servidor. Antes da criação em PostgreSQL, o servidor salva o identificador
aleatório reservado para o salão. Na volta, somente a titularidade nesse
mesmo salão em preparação recupera uma confirmação interrompida. O recibo
de aplicação evita repetir escritas na Agenda. Após a conclusão, o rascunho
é removido e ficam os lançamentos de consumo, sem texto da conversa.

Cada chamada reserva o custo máximo estimado. A transação curta serializa
as reservas sem manter o banco ocupado durante a resposta do provedor.
A incerteza conserva a reserva. O painel soma chamadas, custo estimado e
pendências. O limite total contém o custo mesmo com várias identidades.
Revisar a tarifa e a margem de entrada antes de trocar de modelo.

A escolha pressupõe um único servidor web. O diretório exige custódia
separada da recuperação da Agenda. Se for perdido, interromper novos
cadastros até reconciliar o consumo do mês. Para múltiplos servidores,
migrar a reserva para uma transação compartilhada antes de replicar.
