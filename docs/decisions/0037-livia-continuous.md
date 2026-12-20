# 0037 · Operação pessoal no PostgreSQL (#28)

Proposta local reversível. A janela privada permanece padrão. Seleção explícita
por empresa do modo contínuo dos ADRs 0026, 0027 e 0032, preservando o isolamento
do 0036. A janela histórica identifica o journal, sem renovar autorização.
Somente um contato e texto. A aprovação remota, reserva, política vigente,
plano e publicação devem coexistir. Reiniciar pausado. Sem recuperação automática
com raiz restaurada ou emissor anterior ainda capaz de enviar. AUD-01 aberto.

Manter janelas tem custo de intervenção por sessão e não atende uso diário.
Reutilizar o witness conserva deduplicação e exige manutenção de preços, backup
conjunto e confirmação independente da retirada das chaves anteriores. Novo
witness vazio perderia evidências e não é alternativa segura. Mac depende de
energia, sessão e Docker. VPS adiada até venda. Tempos e tarifas de terceiros
desconhecidos. Sem contratação. [Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/)
e [backup](https://www.postgresql.org/docs/17/backup-dump.html).
Saída por pausa, reconciliação, cópia final de todas as raízes e troca exclusiva
da rota. Reversão exige transportar também os dados posteriores ao corte.
