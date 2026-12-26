# Missão 54 · evidências e limites

[PR 55](https://github.com/zazacknazzo/rj-studio-ai/pull/55) ·
[Base CP19](https://github.com/zazacknazzo/rj-studio-ai/commit/aa1eea88c310f29729e4650577b78293840e14d9) ·
[Decisão 0050](../../decisions/0050-agenda-e-sessao.md) ·
[Passagem](../../handoffs/TICKET-54.md)

## Situação posterior ao CP7

[Inteligência, pausa pessoal e limites dos ensaios](inteligencia.md). Produção suspensa pelo proprietário.

## Inspeção histórica do CP7 em 26/12/2026

| Parte | Prova | Limite |
| --- | --- | --- |
| Transporte | Leitura de estado. Vínculo empresarial e coexistência informados pela YCloud. Uma inscrição ativa para mensagens, atualizações e ecos. Módulo remoto inclui a implementação da autoridade do CP19. Diário verificado em cópia temporária, sem mutação da instalação. Pausa, perfil, contadores de IA e público conferidos com a autoridade. | Painel e rota do webhook indisponíveis na sonda. Público anterior amplo, continuidade configurada, trava do titular ausente no Worker publicado. Sem prova atual do banco de transporte, resposta no telefone ou autorização de abertura. |
| Autorização em ensaio | 37 testes locais do Worker. Casos de sessão no PostgreSQL com Miniflare, confirmação de escopo, pausa, PARE, eco, orçamento, reinício, deduplicação, transferência e retorno. Revogação durante a inferência e após a autorização externa. Recusa de mensagem alterada e de destinatário trocado. | Modelos e envio simulados. Nenhuma chamada paga, reserva financeira ou envio ao titular ou a clientes pela missão. |
| Agenda | [Acesso e autenticação](acesso.md), [turno e concorrência](turno.md), ativação de contas e revogação em navegador. Reserva simultânea nas duas instalações em ensaio com transporte capturado. | Dados fictícios, SMTP de ensaio, navegadores desktop e emulação móvel. Sem convite ou homologação de funcionário. |
| Continuidade | Pacote Linux, duas instalações separadas e comparação das visitas e recibos da restauração após queda. | Sem servidor permanente, prova de restauração fora do host, certificado público, plantão medido ou teste físico com o Mac desligado. |
| Transição | [Carga conferida e retorno com alterações](turno.md). | O [site público do Salon Soft](https://www.salonsoft.com.br/) não permitiu confirmar o formato de exportação dos compromissos futuros do RJ. Obter cabeçalho vazio ou usar conferência assistida. Nenhum compromisso real transferido. |

## Execuções reproduzidas

O integrador repetiu inicialmente 130 provas do CP19 e depois uma seleção
de 149 casos em 156,71 s em PostgreSQL descartável, incluindo acesso online,
turno, sessão do titular, entrada manual, contexto e evidência. As seleções se
sobrepõem. Os resultados seguintes incluem novas contraprovas e revisões,
não somar contagens. A auditoria separada verificou turno, alterações em
sessão aberta e uma autorização perdida após o consumo no Worker. A evidência
da nova sessão real deve ser guardada fora do GitHub.

- [CP3](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51981304822)
  falhou no caminho de teste. [CP4](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51981549103)
  e [CP5](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51981901600)
  ficaram saudáveis e falharam na verificação dos dados. O ensaio dependia
  da ordem de snapshots agrupados por caminho. Passou a usar o ID exato
  retornado pelo backup. Exigir sempre equivalência após restaurar.
- [Linux CP6](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51981954276),
  revisão 4312ae3f965f7d3a37055fcbd6c5f860ff5247b9. Restic local cifrado,
  nova instalação em outro projeto Compose, 16 segundos do comando até
  o contexto saudável. Registros e recibos da visita conferidos após
  restauração e encerramento abrupto da aplicação. TLS de autoridade local,
  recusa anônima e ausência de laboratório verificadas. SHA-256 do arquivo
  agenda.tgz do [artefato de ensaio](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51981954276/artifacts/17924938346)
  `b098f30a1a01ccefa28a29deb206f6d39d63bc6f1a711c8be99b97aa0f9e61c6`.
  Retenção de 14 dias. Este tempo exclui contratação, transporte externo,
  conferência humana e recuperação de DNS.
- Na sequência o ensaio Linux usa S3 sobre TLS com Moto em loopback. Verificar
  o resultado no [SHA atual](https://github.com/zazacknazzo/rj-studio-ai/pull/55/checks).
  Não extrapolar a simulação de rede para a conta ou durabilidade do fornecedor.

## Antes de afirmar disponibilidade

Conferir o SHA remoto e os jobs da ponta. Separar artefato de serviço,
registro de webhook de entrega e confirmação do provedor de confirmação
no telefone. Não trocar a implementação durante a janela do titular.
Revisar a [tarifa do modelo](https://developers.openai.com/api/docs/models/gpt-6-luna)
e [franquia do número](https://www.ycloud.com/pt/pricing) a cada ativação.
Os valores públicos consultados em 26/12 são compatíveis com o perfil
[de referência](../../operations/prices-luna-20261221.json). A revisão
opcional apareceu no diário e na autoridade. Não renová-la automaticamente.
Manter vigentes todas as restrições da [ordem](https://github.com/zazacknazzo/rj-studio-ai/issues/54).
