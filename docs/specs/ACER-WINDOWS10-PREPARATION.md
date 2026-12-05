# Preparação do Acer Windows 10 — escopo aprovado

Status: approved

O proprietário aprovou a personalidade local v11, pediu continuidade 24/7,
definiu teto de R$50/mês para IA e escolheu usar um Acer próprio para evitar
hospedagem paga. Exigiu manter o Windows. Nenhuma contratação de nuvem foi
autorizada. Este checkpoint publica a preparação existente e sua continuidade;
não configura orçamento mensal, migração ou24/7. O incremento de código para
orçamento e portabilidade está em `ACER-OPERATIONS-BUDGET.md`; implantação real
continua separada do pacote de preparação da base.

## Preparação entregue

O relatório fornecido informa Windows10 Home Single Language build19045, x64,
3,9GB de RAM utilizável, virtualização habilitada e aproximadamente171GB livres.
Provavelmente há4GB instalados, sem medição direta dos módulos. A checagem
inicial foi rígida ao comparar RAM utilizável com4GB e não prova inviabilidade.

O pacote `scripts/windows/livia-acer-base/` prepara WSL2 com Ubuntu24.04 amd64
e Docker Engine dentro do Linux, sem Docker Desktop. O Windows é preservado,
sem formatação, reparticionamento, exclusão de distribuições ou reinício
automático. A atualização/habilitação de componentes Windows usa a confirmação
UAC do sistema; a distribuição é importada pela conta Windows original.

O download Ubuntu usa HTTPS oficial e SHA-256 fixado. O Linux dedicado chama-se
`Livia-Acer`. Configuração WSL ou distribuição pessoal preexistente leva à
revisão em vez de sobrescrita. A retomada verifica marcador e caminho registrado
da distribuição própria. Em um perfil WSL novo, a configuração global limita
memória a2GB, dois processadores e swap a2GB. Isso é preparação para teste,
não validação de capacidade no Acer. Nenhum WhatsApp, segredo, histórico ou
política operacional é transferido/ativado pelo pacote.

## Estado comprovado e continuidade

O primeiro `Resultado-Preparacao.txt` fornecido pelo proprietário chegou a
`Etapa: windows_wsl` / `Resultado: restart_required`. Isso comprova esse
relatório da etapa Windows; não comprova instalação completa de WSL, Ubuntu,
Docker, aplicação ou atendimento no Acer. Próximo passo físico é reiniciar
quando o proprietário puder, reabrir o mesmo `Preparar-Acer.cmd` e ler o novo
resultado. Se já houver um resultado mais novo, ele prevalece.

O modo de resposta livre do LLM e a personalidade acolhedora aprovada devem
ser preservados. A aceitação de erro/alucinação não remove proteção de envio,
pausa, opt-out, intervenção humana, orçamento e deduplicação. A migração deve
ter somente um ambiente emissor, preservando sessão e inventários de tentativas.

O código agora oferece reserva mensal em reais com conversão/taxas explícitas,
console compatível com Docker Engine no WSL e seleção de imagem WEBJS x64
fixada por digest. Isso não comprova implantação ou execução no Acer.
Continuam pendentes configuração do orçamento no destino, armazenamento que não
pare no limite acumulado de teste, build/carga real da imagem x64, retomada após
falha sem desfazer pausa e teste de reinício sem login no Windows.
Não ampliar contadores apagando evidência, remover cercas por configuração ou
prometer limite real de faturamento usando apenas reservas estimadas.

## Verificação

Parser dos scripts PowerShell; casos de RAM/build/disco/arquitetura e proteção
de perfil WSL; preservação de argumentos com espaços; `bash -n`; recusa da
etapa Linux fora do WSL antes de instalar. Testar no Acer separadamente.
O relatório final deve distinguir testes locais/simulados da execução Windows.
