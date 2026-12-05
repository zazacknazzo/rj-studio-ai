# Handoff — itens2/3, política contínua YCloud e R$50/mês

- Origin: https://github.com/zazacknazzo/rj-studio-ai.git
- Branch autorizada: `codex/ycloud-continuous-budget-20261205`.
- Baseline exata: `e3a26a2fa115c6b5bdb9769fb6db4c2e95ecef4f`.
- Escritor exclusivo: chat no Mac, confirmado pelo proprietário após detectar
  publicação concorrente do Acer. `codex/ycloud-live-20261205` permanece do Acer.
- O WIP do Mac foi preservado fora do repo e levado para a nova branch a partir
  do avanço Acer, sem descartar arquivos ou reescrever commits. Nada na main.
- Spec aprovada: `docs/specs/YCLOUD-CONTINUOUS.md`; decisão ADR0027.

## Implementado

- Modo contínuo de allowlist, sem vencimento horário, usando a identidade antiga
  do journal e do Durable Object. Escopo privado, fatos/persona e modelo mantidos.
- Aprovação por CAS no witness, inicialmente pausada. Política/revisões e
  tombstones anteriores preservados; UUIDs antigos também retiram a intenção
  lógica canônica. Emergência revoga. Store/transporte AR-02 permanecem estritos.
- Reserva BRL mensal local e externa antes de OpenAI, mês America/Sao_Paulo,
  relógios verificados, limiteR$50, travas adicionais1000 modelos/1000 submissões.
  Totais antigos não são zerados; reserva perdida/incerta não é estornada.
- Carry inicial YCloud e de outro provedor separado na mesma política. A evidência
  original foi conferida no Mac por MAC do journal, witness e seal SQLite, sem
  alterar dados. Valores e hashes privados ficam fora do Git. Adoção após falha
  parcial usa o mesmo ID/mês aprovado, inclusive após a virada do mês.
- Console mostra política, reserva/saldo BRL e bloqueios mensais. Não aplica o
  antigo máximo de20 às estatísticas contínuas. Retomada reutiliza a política.

## Validação própria até este checkpoint

- 208 testes focados passaram antes dos ajustes finais;211 passaram após carry
  entre provedores e casos de recuperação. Todos no runner com HOME sintético
  e sockets IP bloqueados. Os recortes se sobrepõem e não devem ser somados.
- 15 casos novos de composição/financeiro/console passaram posteriormente.
- Worker: casos de concorrênciaR$50, counters antigos, migração de UUID,
  mês/retrocesso/preço e limite mensal. Conferir o resultado final do npm/CI
  no relato de entrega; não herdar o CI da baseline como prova deste incremento.
- Ruff, formatação, compileall, pip check e syntax JS verificados no checkpoint.
  Antes de publicar: repetir checks exigidos e scan de segredos da árvore pública.

Validação final focada:212 testes passaram em27,22s, com isolamento do runner,
após o caso de console. Worker:20 testes passaram, zero falhas/skips. O CI
integral da SHA publicada ainda deve ser conferido no relato final.

Aplicação real em05/12: Worker atualizado preservando o mesmo Durable Object;
política aprovada, carry local/externo com valores iguais e ambos pausados.
Backend e console reiniciados: mesmo ID de política, escopo, reserva mensal,
duas reservas YCloud e Knowledge v11 preservados. API administrativa e painel
Chrome confirmaram modo contínuo, limite/saldo BRL e ausência do falso bloqueio
de20 chamadas. Nenhum erro JavaScript observado. Nenhuma inferência paga ou
mensagem YCloud foi acionada nesta configuração. Evidências completas são privadas.

## Aplicação e integração no Acer

O JSON privado deve selecionar `ycloud_operation_mode=continuous` e orçamento
obrigatório, preservando as datas originais do escopo. Configurar no witness e
no journal com o backend pausado. Consultar o relatório de entrega para prova
da aplicação real e CI da SHA publicada; este documento não prevê seu hash.

No Acer, o proprietário desta branch operacional faz fetch e merge normal de
`origin/codex/ycloud-continuous-budget-20261205`, preservando qualquer avanço
posterior em WSL/Ubuntu. Não restaurar cópias anteriores à configuração do
orçamento. A transferência privada deve incluir JSON, banco/publicação e raízes
YCloud atualizadas. A lista atual de destinatários permanece igual.

Pausar e impedir emissão do Mac antes de iniciar o destino; locks de arquivo
não coordenam hosts. Validar o backend Acer pausado e só então mudar o destino
de ingresso do Worker, preservando endpoint público e identidade do witness.
Base, cópia privada, reinício do Windows, supervisão do WSL e capacidade real
ainda precisam ser comprovados no Acer. Não declarar24/7 por ter política contínua.

AUD-01 permanece tecnicamente aberto com aceite do proprietário. Perfil de
preços fixo exige revisão até01/01/2027 às21h de São Paulo (02/01 UTC); repetir a configuração não o prorroga.
Não apagar consumo, trocar ID de intenção para reenviar unknown, substituir os
fatos privados pelo YAML público ou ativar destinatários por inferência.

## Próxima ação exata

Commit/push normal somente desta branch, verificar SHA de origin e CI integral
do mesmo head. Registrar aplicação real/resultado final em evidência de entrega
fora do Git. Para retomada: ler este handoff, AGENTS e o handoff Acer atualizado;
confirmar posse humana e repetir os testes YCloud sem credenciais de operação.
