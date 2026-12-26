# 0050 · Agenda autônoma e sessão pessoal no canal existente

Decisão do executor da [#54](https://github.com/zazacknazzo/rj-studio-ai/issues/54)
em 26/12/2026, com base na [D34](https://github.com/zazacknazzo/rj-studio-ai/blob/04cdfcd97a6558a2f660b5f506251438dee3879d/docs/orquestracao/decisoes.md).
Escopo de engenharia. O fornecedor e a despesa continuam em avaliação
pelo proprietário. [D33 e ADR 0049](0049-recepcao.md) permanecem vigentes.

## Agenda

Conservar FastAPI, PostgreSQL 17, pgvector e a grade da equipe. Uma imagem Linux por
revisão, um processo escritor, uma empresa por instalação e uma trava local.
O servidor da Agenda tem bancos, usuários, arquivos e credenciais independentes.
Só Caddy publica portas. A aplicação verifica origem HTTPS fixa, não carrega canais,
não processa mensagens e não recebe a chave de administração do cluster.
Provisionamento separado. E-mail autenticado por TLS, senha individual, TOTP e
recuperação de fator fora do navegador. A gerência controla a grade. A função de
recepção expõe o CRM inteiro. Uma coluna não concede recepção.

Um servidor é simples de operar, mas a queda do host interrompe o salão.
Supervisão, verificação de escrita, cópia cifrada fora do host e conciliação
manual são requisitos para a primeira operação. A captura só é válida se os
bancos e a testemunha concordarem antes e depois. Se a empresa escrever durante
a cópia, repetir com limite. O controle e a empresa vêm de dumps distintos.
Congelar e drenar para a cópia de corte. Revalidar concessões e credenciais
depois de qualquer restauração. O identificador completo do snapshot acompanha o SHA.
Fazer um ensaio mensal e antes de cada migração. Não restaurar sobre uma base em uso.

| Opção para o RJ | Custo de referência | Consequência |
| --- | --- | --- |
| Mac atual | Sem contratação nova | Depende da energia, rede e sessão locais. Aproveitar para prova pessoal. |
| VPS 4 GB em SP | R$ 54,90/mês mais cópias | Medir pico e restauração com 2 vCPU antes de reduzir a margem. |
| VPS 8 GB em SP | R$ 99,90/mês mais cópias | Proposta mensal com 4 vCPU e 100 GB. Operação, correções de segurança e plantão ficam com a equipe designada. |
| VM e banco gerenciado | Estimativa anterior de R$ 202,99/mês antes da cópia | Reavaliar se a gestão do banco exceder a economia. Exige adaptar provisionamento, rede e permissões. |

Referências de [VPS](https://nuvits.net/vps/vps-8-gb-sao-paulo),
[retenção e tráfego](https://docs.magalu.cloud/docs/storage/object-storage/additional-explanations/price),
[Resend](https://resend.com/pricing), [Healthchecks](https://healthchecks.io/pricing/)
e [comparação do projeto](https://github.com/zazacknazzo/rj-studio-ai/blob/04cdfcd97a6558a2f660b5f506251438dee3879d/docs/orquestracao/custos-infra.md).
50 GiB médios a R$ 0,10 e 10 GiB de saída a R$ 0,10 somam R$ 6.
No cenário de 8 GB com subdomínio próprio e serviços gratuitos suficientes,
R$ 105,90 iniciais e por ciclo nas mesmas condições, antes de suporte, excedentes
e eventual reajuste. A cópia é cobrada por uso, sem teto rígido comprovado.
Rever retenção, preço e alertas no fechamento e antes de renovar. Projeção
de um a dois dias de configuração e testes após os acessos, fora a conferência
da equipe. Sem contrato ou renovação automática pela missão. Para sair,
restaurar a mesma imagem e estado em outro Linux compatível, conferir diferenças
e só então mudar o DNS exclusivo. Não manter dois escritores.

## Canal

Reusar a mesma autoridade YCloud e o mesmo diário, bloqueando o público
amplo pelo vínculo externo do titular. Uma segunda autoridade ignoraria
marcadores anteriores. Uma cópia do CRM poderia revelar histórico de terceiros.
A transferência explícita em pausa guarda o selo de origem, tentativas e hashes
de deduplicação e seleciona banco novo para a persona. O catálogo é de ensaio.
A entrada, o Worker e a última etapa de saída exigem o mesmo titular. Os dois
Lunas continuam no caminho contextual, sem classificador linguístico adicional.
Limites da sessão são cumulativos e brutos. O acerto de custo não renova
uma sessão. Um reinício exige reabertura deliberada. Desligar continuidade
antes de retomar a instalação e manter registros de entregas incertas.

Se a instalação não estiver conciliada ou a troca não puder ser isolada,
manter o atendimento humano. Uma linha empresarial separada dependeria de
disponibilidade, vínculo, validação e custo a aprovar. A volta à origem
exige o selo anterior, mantendo recibos, restrição ao titular e gastos.
AUD-01 aberto, AR-02 restrito ao [transporte autorizado](0026-ycloud-mandatory-submission-authority.md).
Procedimentos de [canal](../operations/canal54.md), [Agenda](../operations/agenda54.md)
e [virada](../evidence/54/turno.md).
