# ADR 0034 · recuperação local, autorização e consumo

Aceita para #24. Complementa 0021, 0026 e 0033 apenas na simulação.

O banco pode voltar a um instante anterior à pausa ou captura. Conferir marca,
canal e nonce aleatório por empresa antes de migrar ou iniciar executores.
Manter o nonce também fora da pasta da empresa. Cada transação de escrita
da composição local troca o valor no SQLite e publica o novo arquivo com
fsync, troca atômica e fsync do diretório antes do commit. O lock abrange o
commit, não a inferência. Falha entre os dois recursos pode sacrificar a
disponibilidade da empresa. Nunca recriar evidência ausente para banco antigo.
Por isso uma fila válida sobrevive a restart, e uma cópia antiga isolada
entra em quarentena. A proteção cobre mutações por _connect da aplicação,
não edição direta do arquivo, downgrade de schema ou controle do host.

A testemunha local não é uma autoridade externa. Rollback conjunto de pasta
e testemunha após encerrar o processo pode restaurar um par internamente
coerente e repetir efeitos simulados. AUD-01 segue aberto. Não transformar
essa solução em autorização comercial. Uma raiz independente, autenticada
e monotônica e reconciliação auditável seguem necessárias.

Para cada captura, conferir os dados exatos da entrega e autorização do
núcleo. Consumir a permissão efêmera uma única vez, no mesmo lock, para o
mesmo objeto imutável e nonce. Perda da resposta após aceitação é unknown,
sem retry. Uma tentativa iniciada sem confirmação durável pode bloquear a
conversa até revisão. AR-02 histórico continua restrito ao transporte estrito.

Uma unidade sintética é uma tentativa de modelo, inclusive timeout ou nova
tentativa. Reservar antes da chamada e nunca estornar automaticamente.
O limite acumulado por empresa impede nova geração sem descartar a entrega
da última tentativa autorizada. Sem cobrança, ciclo mensal ou custo em reais.
Pausa geral usa as operações existentes por conversa em transação única.
Retomar só libera revisões ainda pertencentes àquela pausa, sem pendências
ou entrega ambígua. Manter admissões e cortes temporais sobre novos eventos.
