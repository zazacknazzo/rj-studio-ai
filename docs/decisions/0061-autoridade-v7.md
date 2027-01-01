# 0061 · Autoridade externa da V7

## Por que separar

Um recibo no mesmo PostgreSQL das conversas não impede repetir um envio se o
servidor for restaurado para antes do recibo. A instalação do piloto já separa
a autoridade operacional. A V7 precisa preservar essa propriedade e ainda
limitar o conjunto de empresas, com aprovações independentes de quem executa.

- Usar somente PostgreSQL custa menos e deixa a cópia local como único registro
  do que pode ter sido transmitido. Descartado para tráfego externo.
- Replicar cem vezes o mecanismo do piloto exigiria credenciais, aprovações e
  supervisão separadas. Não estabelece teto global de custo.
- Escolha para homologação, novo Worker da V7 e um Durable Object SQLite por
  instalação. A transação única serializa a decisão dos limites por empresa e
  da plataforma. O custo é uma ida à autoridade antes e outra após cada efeito.
  O objeto é um ponto comum de capacidade e disponibilidade. Medir a fila antes
  de fragmentar. Não há tráfego de mídia ou de texto para esse controle.

## Protocolo

Apenas a estação do operador detém a chave privada de aprovação. O Worker tem
a chave pública correspondente, segredo do executor e uma chave distinta de
assinatura das respostas. O executor não recebe a chave de aprovação. Verificar
a identidade da instalação, nonce, papel, data, empresa, ação e assinatura.
O escopo de uma autorização inclui número por referência, edição de operação,
época aleatória, vencimento, custo e quantidades. Requer nova liberação quando
essa referência muda. A permissão de um tenant não autoriza outro.

A autoridade registra uma intenção antes do efeito, por identificador estável
de empresa, tipo e origem. Até uma resposta HTTP perdida deixa essa intenção
consumida. A falta de comprovante mantém o teto reservado e bloqueia novos
efeitos para aquela empresa. Conciliação exige o registro exato daquela operação.
Nenhuma aprovação restaura a capacidade de repetir um identificador anterior
ou de enviar a uma pessoa que pediu interrupção.

Uma recusa reconhecida pode ocupar várias linhas entre o cumprimento e
a despedida. Conferir linhas inteiras, sem transformar uma palavra solta
no meio de uma frase em ordem. Uma instrução já completa basta por si.
Para reconhecer também uma instrução dividida entre mensagens, usar
somente a continuação que termina no evento atual, sem juntar conversas,
autores, números, épocas ou lados distintos de um corte do histórico.
Exigir ordem crescente ou empate nos horários de origem e de chegada, com
intervalo máximo de dois segundos a cada parte. Usar o histórico original
já disponível, sem criar arquivo auxiliar nem guardar novos dados quando
a empresa está suspensa. O leitor do legado usa o mesmo relógio e a mesma
ordem da importação, incluindo a atividade humana como separador.
Ver os [limites de reconhecimento](../operations/tribel-v7.md#recusas-após-troca-de-número).

Antes da ativação, sincronizar até cem recusas por passagem. Se restarem
outras, manter a solicitação fechada para envios e renovar todas as
verificações na passagem seguinte. Uma falha da autoridade continua
interrompendo a ativação.

## Limites

A chave do executor é sensível e o servidor de aplicação é confiável para
relatar recibos. A autoridade protege contra restauração local, não contra
comprometimento simultâneo da aplicação e da administração externa. Não
restaurar ou apagar o livro remoto como forma de reiniciar um canal.
Para mudar de fornecedor, congelar as emissões e transportar bloqueios, saldos
e todos os comprovantes antes de aceitar uma nova autorização. Sem a prova,
permanecer em quarentena.

Usar as [provas locais](../../infra/waha-authority/test/tribel.test.mjs) e a
[ponte Python](../../tests/test_tribel_authority.py). Não substituir o Worker
do piloto. A criação de recursos e custos externos continua pendente de
autorização, revisão de tarifas e homologação independente.
