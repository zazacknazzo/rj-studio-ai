# 0060 · Acesso, módulos e assinaturas fixas

Decisão reversível da V7. Complementa [0059](0059-fundacao-v7.md). O piloto
de campo conserva credenciais e lógica de login próprias.

## Alternativas

- Duplicar contas por empresa facilita o controle local. Impõe novo cadastro,
  recuperação e autorização ao trocar de empresa.
- Resolver a empresa só pela URL ou por um identificador selecionado no cliente
  tem baixo custo de interface. Deixa a escolha de origem de dados em cada rota.
- Fazer a pessoa comprovar a identidade uma vez, escolher um vínculo e receber
  um token que vale só para aquela empresa permite checar a revogação dentro
  da operação. Custa uma consulta ao controle por requisição e torna o controle
  uma dependência comum. Essa é a escolha implementada.

## Critérios

A caixa de e-mail precisa ser individual. O código vale para a mesma
solicitação, por dez minutos. A identidade Google precisa ter e-mail verificado
sob autoridade do provedor. Conferir o identificador estável, público, emissor
e desafio de uso único. Contas fora desse recorte usam e-mail. Seleção de
empresa revoga o token anterior. A sessão exclusiva Tribel requer também
a chave privada de operador, rotacionável, e não herda acesso de empresa.

O primeiro titular verificado solicita provisionamento. Cadastro aberto depende
de configuração explícita. O fluxo reserva uma empresa pendente ou em ensaio
por titular, dentro da capacidade declarada. Um perfil de Agenda pode marcar,
remarcar e cancelar sem transferir a titularidade ou consultar a ficha. O
perfil gerente precisa do módulo CRM. Módulos comerciais são a interseção
entre oferta e segmento. Não criar uma oferta que retire o CRM da gerência.
Pendências de conversa sobrevivem à indisponibilidade da fonte.

## Mensalidade e continuidade

Sem preços aprovados, existe apenas a demonstração sem consumo pago. Um plano
comercial é cadastrado por administrador em centavos e o teto de IA é em
milionésimos de real. O plano em uso não pode ser reescrito. Uma alteração
contratada entra no próximo aniversário mensal e respeita o último dia de
meses curtos, retornando ao dia original nos meses longos.

A ativação comercial gera a primeira fatura e não vincula um WhatsApp.
A conciliação é manual e tem trilha de correções. Nenhum meio de pagamento,
nota fiscal ou débito automático é gerado. MRR reflete contratos ativos,
inclusive os com valores a receber. Recebido é uma métrica separada.
Suspender invalida os vínculos em uso e interrompe a renovação. Retomar
após um vencimento durante a suspensão inaugura novo ciclo na data da
retomada, sem emitir mensalidades retroativas pelo período suspenso.

Antes de comercializar, aprovar termos, prazos, cobrança, retenção e limites.
Uma integração financeira futura precisará deduplicar notificações verificadas
e reconciliá-las com as faturas. Nunca derivar pagamento de um clique externo.
