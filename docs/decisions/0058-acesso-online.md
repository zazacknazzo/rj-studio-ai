# 0058 · Google ou código por e-mail para a Agenda online

O proprietário aprovou os dois métodos para a equipe e a administração na
[#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54). Substitui a exigência
de senha e TOTP da [0050](0050-agenda-e-sessao.md) na aplicação online.
[Critérios de aceite](../specs/AGENDA-ACESSO-54.md). A aprovação cobre desenvolvimento
e testes isolados. A homologação externa e a instalação continuam pendentes.

## Escolha e custo

Manter senha e TOTP preservaria um fator independente mesmo com o e-mail
comprometido. Exigiria cadastrar ou recuperar um autenticador por pessoa.
Somente Google excluiria contas sem Gmail verificado. Os dois métodos
independentes reaproveitam os provedores existentes, sem nova contratação.
O custo incremental e o tempo de entrega dependem do volume e do provedor SMTP.
A instalação limita tentativas a oito por conta em uma hora e até 80 no total
em 24 horas, incluindo convites e falhas. Revisar a cota antes de ampliar a equipe.

Quem controla a caixa pode entrar. Exigir proteção forte no provedor, sobretudo
para administração e gerência. Os métodos podem depender da mesma caixa e
compartilhar uma indisponibilidade. Se houver incidente, suspender a conta,
conferir o titular por outro canal e recuperar a caixa antes de reativar.
Reavaliar a garantia de identidade antes de operações financeiras ou expansão.

## Garantias e retorno

- [Google](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)
  conserva a verificação de assinatura, emissor, audiência, tempo, desafio,
  Gmail verificado e vínculo por sujeito. A escolha de perfil consome a prova
  uma vez. Sempre conferir situação e revisão sob trava antes de abrir a sessão.
- O [código por e-mail](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
  tem oito dígitos aleatórios. O campo existente `reset_hash` guarda um byte
  para o saldo de cinco tentativas e HMAC-SHA256 do endereço e código com chave
  aleatória por processo. Um único processo por instalação. O reinício limpa
  os códigos e encerra sessões. Login e consumo usam a mesma transação.
- Sem alteração de esquema. Para manter a consulta de primeiro acesso,
  `last_step` permanece nulo até a primeira entrada. O valor -1 indica primeiro
  acesso sem TOTP. Valores históricos e vínculos Google são preservados.
  `mfa_key` continua protegendo o selo da instalação. Nunca pedir essa chave à equipe.
- Para voltar à versão anterior, fechar o acesso externo e preservar os dados
  atuais. Antes de reabrir, identificar em privado as contas com `last_step = -1`
  e aplicar a revogação offline individual autorizada (`manage recover-factor`)
  para que possam criar senha e cadastrar o fator antigo. Verificar também as
  contas com fatores anteriores, a suspensão e as permissões. Ensaiar em cópia
  isolada antes de publicar. Não restaurar uma agenda antiga sobre dados novos.

A engenharia responde pelo ensaio de retorno e o responsável pela instalação
pela conferência das caixas e dos acessos antes da liberação.
