# 0059 · Plataforma compartilhada, operação isolada

Decisão de engenharia para a V7. Não transfere uma instalação de campo.
Preserva [0035](0035-livia-pg.md), [0054](0054-agenda-compartilhada.md)
e o tratamento de instalações atuais descrito em [0057](0057-planejar-instalacoes.md).
Ver [custos medidos](../operations/fundacao-v7.md) e [escopo](../specs/V7.md).

## Alternativas

| Organização | Custo e prazo | Isolamento, retorno e limite |
| --- | --- | --- |
| Replicar o serviço do piloto | Menor mudança imediata, vários processos e dois gravadores permanentes por empresa | 200 sessões para 100 empresas antes de autenticação. Retorno físico conhecido. Não cabe no perfil testado de 100 conexões |
| Juntar tabelas operacionais com RLS | Mais barata em conexões e migrações. Exige adaptar todas as chaves, gatilhos e relações para incluir empresa | Um erro em um caminho privilegiado pode misturar agendas. Recuperação individual exige separar relações e histórico |
| Controle compartilhado e banco com papel dedicado por empresa | Um código, migrações por empresa, custo de abertura por operação, limite explícito de concorrência | Conserva o isolamento da Agenda. Permite extrair uma empresa e distribuí-la depois. Administrador do cluster, processos e disponibilidade continuam sendo dependências comuns |

Adotar a terceira opção para novas empresas. O PostgreSQL permanece a fonte
de verdade. Não introduzir cache distribuído, serviços pagos ou dependências
de um banco gerenciado para provar esta decisão.

## Contratos

- O controle conhece identidades, concessões, plano, ciclo de vida, vínculos
  de canal, métricas e auditoria administrativa. Telefone de cliente, prontuário,
  mensagens, compromissos e CRM não pertencem ao painel da plataforma.
  Contas administrativas não herdam acesso às conversas.
- Uma sessão vinculada deve ser conferida com a situação atual da pessoa,
  do vínculo e da empresa em cada operação. Escolher outra empresa em uma
  aba não troca a sessão de outra aba. O código do ramo e o canal são
  resolvidos no servidor. Nenhum corpo de requisição escolhe uma conexão.
- A permissão de criação de bancos pertence ao provisionador. O serviço web
  não recebe a senha desse papel. A operação usa uma credencial de empresa
  com identidade verificada dentro do banco. Limitar conexões por processo
  e transação. Toda escrita concorrente da Agenda passa pelo mesmo bloqueio
  e recibo. Não manter uma conexão bloqueada durante uma geração do modelo.
- O nome da atendente e os fatos publicados são dados, sem poder de liberar
  ferramentas. As ações disponíveis refletem a interseção entre segmento,
  plano, configuração da empresa, perfil da pessoa e estado da integração.
- A mesma identidade pode pertencer a várias equipes. Aprovação, teste e
  ativação do canal são etapas diferentes. Pausa, suspensão ou restauração
  invalidam a autorização de saída. Nunca reenviar um envio incerto.
- Assinatura mensal em centavos. IA em milionésimos de real, separando
  estimativa, reserva e confirmação. Não criar preços de venda ou registrar
  pagamento só porque a empresa ficou ativa.

## Migração e saída

Manter a implantação atual em sua própria autoridade. Criar o destino
congelado e sem credenciais de envio. Usar somente a Agenda comprovada do
canal. Nunca preencher lacunas pela simulação. Repetir a importação em ensaio,
comparar quantidades, associações e recibos e recusar divergência no destino.
A ausência de saldo conciliado ou a presença de trabalho em trânsito impede
o corte. Para reverter uma janela sem escritas, desativar o destino,
reconferir a origem e só então devolver o tráfego. Se houve escritas,
reconciliar o intervalo em quarentena antes de devolver o controle.
Mover o banco e papel de uma empresa para outro cluster é a saída quando o
limite de conexões, tempo de provisionamento, disco ou manutenção exigir.

Reavaliar com os números do ensaio de 100 empresas. A aprovação desta
arquitetura para implementação não é autorização de lançamento.
