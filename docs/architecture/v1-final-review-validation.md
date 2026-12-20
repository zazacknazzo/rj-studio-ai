# Revisão final V1 — validação de 06/12/2026

## Parecer

**Atualização da conferência independente:** dois defeitos foram reproduzidos
na baseline eae0b40 e invalidaram a conclusão de estabilidade sem ressalvas abaixo.
Correções, recuperação segura e limites estão em
[correções independentes](v1-independent-corrections.md); o handoff registra os
checks e a instalação efetivamente concluídos. Não houve liberação comercial.

Base técnica corrigida e instalada no Acer, preparada para a semana de
aprimoramento supervisionado no escopo autorizado. Atendimento global permanece
pausado, com a mesma allowlist. **Não liberada para atendimento comercial amplo.**
A aprovação final do proprietário e a ampliação autenticada do escopo/política
continuam necessárias; ativar a política atual não amplia a lista.

Baseline: `d7c0ef9e7c7b125f61d3689a6c471e78061939dd`.
Branch exclusiva confirmada: `codex/v1-final-review-20261206`.
Último checkpoint de código instalado e verificado:
`b57362a5e85d8826fad7d3982aa6a2aa46fd32b9`.
Nenhum merge na main, troca de provedor, novo serviço pago, rotação de chave,
reset de orçamento ou remoção de dados existentes.

## Problemas e correções

P = mudança pontual; M = múltiplos componentes/testes. A gravidade considera
impacto operacional/comercial. O esforço não é uma previsão de prazo.

| Problema reproduzido | Gravidade / impacto | Esforço | Resultado |
| --- | --- | --- | --- |
| Agrupamento só na composição WAHA | Alta: múltiplas respostas/chamadas e contexto fragmentado | M | Componente durável compartilhado na YCloud/WAHA, paridade e restart |
| Geração saudável interpretada como pausa | Alta: operador interrompia o atendimento | M | Pausa durável separada de geração observada e bloqueios |
| Leitura parcial do replay financeiro | Alta: saldo/carry e política exibidos incorretamente | M | Snapshot sob lock; teste para o intervalo entre estado-base e carry |
| Mensagens antigas retomadas após pausa/boot | Alta: resposta atrasada ou inadequada | M | Supressão de trabalho nunca iniciado, cutoff de admissão e contexto preservado |
| Texto da equipe ausente após retomada | Alta: perguntas repetidas e quebra de continuidade | M | Histórico humano privado, separado de AI Reply/outbox/journal |
| Entregas YCloud desconhecidas invisíveis no painel | Alta: diagnóstico e recuperação inadequados | M | Pendências visíveis, nenhum botão de reenvio |
| Envio sem digest durável para reconciliação | Alta: ausência de prova exata | M | SHA256 antes do HTTP; evidência imutável; unknown só vira aceite com correspondência autenticada |
| IDs locais de traces colidiam entre provedores | Alta: atribuição incorreta de fatos/versões | M | Escopo YCloud isolado e derivado localmente de forma estável |
| Claims críticos inventados atravessavam modo livre | Alta: informação comercial falsa | M | Veto mecânico estreito e handoff; sem certificação semântica geral |
| Texto humano aparecia no repr do novo evento | Alta: exposição acidental em diagnóstico | P | Campo privado excluído do repr; texto continua fora do journal operacional |
| Consulta da fila revalidava todo histórico repetidamente | Média: custo crescente no Acer | P | Somente candidatos pendentes e uma checagem por Customer |
| Consultas concorrentes ao relógio durante falha | Média: tempestade HTTPS e bloqueio falso | P | Amostra compartilhada e backoff curto, sempre fail closed |
| Backend saudável tratado como conexão YCloud comprovada | Média: decisão operacional equivocada | M | Probes de conta/número com validade; dimensões externas desconhecidas explícitas |
| Referências do LLM rotuladas como fatos usados/validados | Média: confiança indevida do avaliador | P | Candidatos, refs declaradas e fatos finalizados distinguidos |
| Export de regressão sem entrada/contexto/versões | Média: avaliação não reproduzível | M | Evidência congelada privada e limites do recorte explicitados |
| Comparação de versões só contra publicação atual | Média: limitações na semana de aprimoramento | P | Comparação entre snapshots históricos |
| Migração concorrente de avaliações no boot | Média: risco de falha do backend/console | P | Alteração aditiva serializada com BEGIN IMMEDIATE |
| Chave de envio ausente lançava exceção na autorização | Média: erro de operação em vez de negativa segura | P | Negativa antes de codificar; nenhum HTTP |

O contrato humano foi ampliado explicitamente para texto de contexto privado;
ele continua sem ser Customer input, AI Reply ou trabalho de geração. Gates
AR-02, witness, journal, lease/revisão, mensagem exata, opt-out e orçamento foram
preservados. Uma resposta só é superada com prova de ausência de submissão.

## Testes e CI

- [CI inicial 47667133825](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/47667133825):
  Worker passou; Python2757 passaram/7 falharam. Falhas preservadas e corrigidas:
  três expectativas antigas de head de migração, contrato/repr humano, relógio
  de fixture e negativa de autorização com chave ausente.
- [CI 47668482423](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/47668482423),
  `938d0f7`: Python2764 passaram;20 testes de protocolo Worker passaram, além
  dos testes reais workerd/npm. Lint/format/compile, pip check, auditoria de
  dependências e Gitleaks passaram.
- [CI 47669826368](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/47669826368),
  `b57362a`: Python2766 passaram, sem falhas; job Cloudflare também passou.
  Inclui os dois novos testes determinísticos da leitura financeira atômica.
- Execuções locais próprias: baseline YCloud1; relógio2; polling1;
  operacional7; agrupamento corrigido8; correções do primeiro CI24;
  atomicidade financeira2. Os conjuntos se sobrepõem: não somar como cobertura.
- Revisão independente: guard/Knowledge45 e versões/console30 passaram nas
  respectivas execuções focadas. O CI integral é a evidência consolidada.

O código de teste usa dados sintéticos e transportes interceptados. A suíte
integral roda sem interfaces de rede no kernel. Workerd usa loopback no job
separado. Nenhuma inferência paga foi necessária para a revisão.

## Carga e recursos do Acer

Acer Aspire E5-471, Core i3-5005U2GHz,2 núcleos/4 threads,4GB no host e
aproximadamente1,8GiB no WSL. Atualizações do SO disputaram CPU; não foram
interrompidas. Os ensaios usaram ASGI/SQLite selado reais em cópias isoladas,
modelo/API/witness falsos e sockets IP bloqueados.

| Medição | Concorrência ingress2 | Concorrência ingress4 |
| --- | --- | --- |
| Conversas / fragmentos únicos / requests com replay | 4 /20 /40 | 4 /20 /40 |
| Gerações / aceites mock | 4 /4 | 4 /4 |
| Redução observada contra um modelo por fragmento | 80% | 80% |
| ACK p95 / máximo inicial | 594 /850ms | 619 /854ms |
| Histórico adicional retido | 50 Messages | 200 Messages |
| ACK p95 / máximo durante crescimento | 2033 /6451ms | 400 /1146ms |
| Ready p95 após crescimento | 221ms | 162ms |
| SQLite antes → depois | 401408 →442368 bytes | 401408 →561152 bytes |
| Pico RSS do processo | 147768KiB | 151152KiB |
| CPU / tempo total do processo | 27,3 /55,5s | 40,1 /56,6s |

Deduplicação e membership20/20 preservados, sem erro HTTP. O debounce foi
avançado explicitamente para drenar o teste: isso não mede SLA de debounce em
tempo real. Geração/saída do runtime continuam conservadoras e seriais; não
confundir concorrência de ingress com quatro inferências simultâneas.
O tempo até aceite mock não é latência OpenAI, WhatsApp ou entrega ao cliente.
O pico de6,45s do primeiro ensaio é preservado; as amostras não provam24/7,
capacidade prolongada nem custo de um banco/journal de meses.

## Implantação e preservação

Backend, console e túnel ativos no Acer, runtime pausado e egress falso.
Publicação11,40 fatos e modo llm preservados por comparação de digest.
SQLite de conversas454656 bytes e inteligência327680 bytes: integrity_check
ok e zero violações FK na observação final. Histórico agregado29 entregas
inclui dados anteriores; somente3 são YCloud, todas delivered. Não havia
pending, unknown ou chamada de modelo não resolvida.

Conta/número e coexistência YCloud200; leitura de capacidade do modelo
OpenAI200, sem inferência; quatro conexões do túnel. Webhook público403 sem
assinatura,204 para diagnóstico autenticado sem Message e403 após mudar bytes.
Ready/docs públicos404; credencial runtime retirada do Mac continua403.
Nenhuma credencial ou configuração privada foi alterada.

Foram criados backups privados com serviços parados. Um primeiro checkout
precisou reconhecer o refspec da nova branch; só os metadados locais Git foram
ajustados, preservando a branch anterior. O auxiliar de instalação também
precisou de prazo maior que15s para o cold start deste Acer. Não houve reset,
restauração de snapshot ou remoção de bloqueio para resolver essas situações.

## Validação humana real

O proprietário enviou uma Message pelo WhatsApp Business do salão, na conversa
de teste existente. O eco autenticado criou uma pausa individual e guardou o
texto privado. A revisão confirmou o registro, exercitou resume por CAS e
restaurou a pausa individual, mantendo a pausa global o tempo todo. O texto
continuou presente. Reservas e entregas IA permaneceram3/3; zero novas gerações
ou submissões IA. A equipe aparece identificada no console real autenticado.
As corridas durante geração/HTTP e o contexto no próximo turno foram validados
em fixtures; não se alega um novo teste pago em voo.

## Reserva financeira e divergência corrigida

O witness já registrava25074228microBRL no começo da revisão. O painel local
mostrou temporariamente1982940 durante um replay parcialmente observado.
O carry anterior é1924274microUSD ×12 =23091288microBRL; somado ao uso local,
resulta exatamente25074228. Nove leituras concorrentes do runtime corrigido
mostraram a mesma política e o mesmo saldo do witness.

Teto preservadoR$50; reserva conservadora totalR$25,074228; saldoR$24,925772.
Essa reserva inclui uso anterior e não é cobrança efetiva comprovada. Nenhuma
chamada adicional, estorno ou reset foi usado para corrigir a apresentação.

## Preparação da inteligência e limites restantes

Console real autenticado e smoke de navegador com dados fictícios confirmaram
edição de persona/Knowledge, snapshots e comparação histórica, rollback com
pausa, avaliação/correção pelos dez critérios e export privado de regressões.
A publicação privada vigente não foi reformulada nem substituída. Avaliações
não treinam o modelo e não viram fatos aprovados automaticamente.

Texto livre preserva naturalidade. Valores/condições detectáveis sem suporte,
confirmações de operação inexistente e garantias técnicas universais reconhecidas
podem gerar handoff. O guard não prova a relação valor/serviço, não detecta
toda omissão/negação/paráfrase e pode escalar uma frase negada corretamente.
Precisão semântica e qualidade comercial exigem a semana de revisão humana.

AUD-01 permanece tecnicamente aberto com o aceite residual anterior. Um HTTP
já submetido não pode ser recolhido. Unknown histórico sem digest não ganha
prova retroativa nem reenvio. Feedback/exports/backups podem conter dados
privados e têm retenção explícita; nenhum purge foi executado. Não houve novo
envio ou inferência paga da versão revisada, nem repetição do reboot físico já
comprovado no handoff anterior. Queda prolongada de rede,24/7 e grande volume
permanecem sem comprovação longitudinal.

A auditoria técnica não libera todos os contatos. Após a semana, a abertura
comercial requer decisão do proprietário, escopo/política autenticados,
supervisão e confirmação dos gates de consentimento, opt-out, janela,
orçamento e emissor exclusivo. A configuração atual permanece restrita.
