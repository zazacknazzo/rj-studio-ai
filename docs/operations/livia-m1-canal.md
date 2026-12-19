# Homologação privada da Lívia · roteiro de segurança

**Estado em 19/12/2026** · Somente fronteiras externas simuladas. Nenhuma
chave comercial carregada na aplicação entregue. A janela real ainda não
foi iniciada. A autorização condicional desta sessão só cobre texto
em canal de teste com número secundário e um participante próprio autorizado,
30 minutos, até duas respostas e US$ 1 de modelo sem custo adicional.
Não reutilizar essa janela em outra sessão ou ampliar a audiência.

## Preparação

1. Identificar a pasta privada informada pelo proprietário, sem listar
segredos. Verificar titularidade, permissões, número de teste e participante,
origem do tráfego e inexistência de outra integração emissora. Não tocar em
webhook produtivo. Exigir testemunha HTTPS de teste já provisionada com
credenciais distintas e evidência de aposentadoria do emissor anterior.
Não criar uma nova autoridade ou simular essa evidência.
2. A pasta dedicada do gateway contém uma subpasta 0700 por chave
interna da empresa. channel.json em 0600 é lido por ChannelSettings
sem fontes de ambiente. Campos em [gateway.py](../../src/rj_studio_ai/livia_pg/gateway.py).
Confirmar modelos e preços vigentes antes de consumir, teto efetivo no
provedor e ausência de tarifas da mensageria. Não interpretar as reservas
do journal como fatura. A reserva adicional do piloto recusa chamadas
acima de US$ 0,50 no perfil privado histórico para dar margem de custo.
3. Testar offline com `LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_gateway.py`.
Selecionar modelo e WhatsApp na empresa autorizada. Verificar rascunhos
e versão efetiva. Só no processo assistido de homologação, com o servidor
local já em execução e o vínculo conferido, construir create_gateway com
a pasta privada e apenas o store da empresa em app.state.pumps.
O launcher diário não carrega esse componente nem habilita saída.
4. Conferir channel_status e limitar a entrada ao POST /webhooks/ycloud
da ASGI do gateway. Nunca expor a aplicação local, o banco ou os filhos.
O operador usa /ops/test, /ops/activate, /ready e /ops/pause do filho
via transporte ASGI interno autenticado. Verificar autorização corrente,
janela, orçamento e destinatário. Nunca enviar para iniciar uma conversa.
5. Pedir ao participante autorizado duas mensagens sintéticas de texto,
uma pergunta sobre fato publicado e uma continuação. Conferir recebimento,
agrupamento, contexto, envio único e status no provedor. Interromper no
primeiro erro, incerteza, teto ou fim da janela. Pausar local e remotamente,
fechar exposição temporária e verificar ausência de novas entregas.
Anotar apenas horários, contagens, reservas, falhas e estado de reconciliação.
Nunca repetir unknown nem reabrir automaticamente uma fila pendente.
6. Áudio privado bloqueado. Os testes de autorização, transcrição e erro
usam laboratório sintético com política histórica contínua e decodificação
limitada no Linux. Não ativar essa política para contornar o bloqueio.
O ensaio real requer um caminho autorizado compatível com modo privado.
A janela de texto não cobre áudio nem operação comercial.
