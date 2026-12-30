# D84 · Comunicação dos Lunas e prazo para concluir a visita

30/12/2026 · #54 e #60 · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho

## Decisão

Isaac autorizou uma rodada de desenvolvimento com até US$ 3 adicionais de API. A autorização é compartilhada por todas as etapas. Tratamos os itens 2 e 3 da avaliação anterior. O protocolo de redação livre continua opcional, selecionado no laboratório. Não promovemos a versão para o canal do salão.

- O plano e sua auditoria continuam independentes. Quando os dois concordam sobre o alcance do aceite de uma visita com etapas, a redação e a revisão recebem a mesma leitura, o início da visita e os inícios internos. Só entram os dados da prévia da opção efetivamente autorizada. A síntese não libera ação nova, não substitui a conferência do recibo e não comanda texto.
- A simulação contextual e o laboratório usam o mesmo prazo de até 50 s, com 1 s reservado à finalização e 55 s de posse. Não há espera adicional no produto. Uma pane pode demorar até 55 s para permitir nova posse. O canal contínuo permanece com seus prazos anteriores. No fechamento, recusas de prazo, posse ou saldo desfazem a prévia sem interromper a fila. Erros inesperados continuam visíveis.
- Mantivemos a verificação de identidade, consentimento, condição, versão e concorrência da Agenda. O texto continua inteiramente a cargo dos Lunas. A alternativa de dispensar revisão após o aceite pouparia uma chamada, com risco de informar algo errado ou divulgar dados. Uma votação extra em todo turno acrescentaria custo e espera.

## Rodadas e evidência

Todas as etapas usaram o modelo gpt-6-luna nos dois papéis, com armazenamento no provedor desativado. Cada roteiro partiu de uma conversa fictícia e um PostgreSQL descartável. A avaliação confrontou a resposta efetivamente entregue com a proposta, o voto e o efeito persistido. Três revisores examinaram os grupos de jornadas. A avaliação de naturalidade é subjetiva. Completar um roteiro significa que todos os turnos receberam resposta. Não certifica a correção dos fatos ou a execução de todos os pedidos.

**D84, 01672d1.** Rodaram 93 roteiros anteriores e 15 inéditos. Chegaram ao fim 102 de 108. Foram 486 entregas em 492 turnos, cinco vetos finais e uma interrupção técnica. Houve 91 operações. Em 24 turnos o aceite comum passou às duas etapas seguintes. Uma dessas reservas foi vetada por reinterpretação da chegada como simultaneidade. Outro veto, em uma consulta, concluiu que o texto estava certo mas marcou reprovação. Houve também um campo interno visível em uma mensagem, uma presença pendente informada como resolvida, uma resposta contraditória sobre limite de saída, uma alternativa mal interpretada e pedidos não executados. Nenhuma mudança na Agenda sem entrega. A mediana dos turnos com resposta foi 10,2 s e o percentil 95 foi 15,5 s.

**D84b, d6d6517.** A revisão passou a conferir os fatos antes de votar. Os dados distinguem a busca atual da lista anterior e a presença pendente de uma operação de Agenda. O planejamento passou a considerar uma nova hora de chegada nas comparações e a evitar registrar novamente decisões antigas. A mesma bateria de 108 roteiros voltou ao início, inclusive as seis interrupções anteriores.

Foram 106/108 jornadas completas, 498/500 entregas, 97 alterações, 26/26 aceites compartilhados entregues. O turno D109.2 levou 27,768 s sem intervenção, dos quais 16,499 s de revisão. Os dois novos silêncios foram a margem de trajeto D832 e o voto de aprovação acompanhado de uma justificativa no campo de erro N069. Três pedidos de cancelamento em F830 e F902 tiveram resposta mas não foram executados. Nas 478 respostas pareadas, repetições subiram de 53 para 63, excessos de 47 para 50 e saídas não pedidas de 0 para 1.

**D84c, 68aa777.** A revisão passou a entregar uma decisão única de aprovação ou uma objeção com indicação de possibilidade de correção. Não existe justificativa de veto no ramo de aprovação. Um voto ambíguo ou malformado não libera uma mensagem. Os dois papéis recebem as mesmas margens já calculadas pela Agenda. A leitura e a revisão cega citam os serviços antes de vinculá-los ao cadastro.

Foram 38/41 jornadas completas, 184/187 entregas e 37 operações. Em 14/14 turnos com aceite compartilhado houve entrega. D832.2, N069.2 e F830.2 passaram, mas houve dois silêncios por previsão com margem zero e outro em D903 pela exigência de uma opção impossível de selecionar. Ficaram sem efeito dois cancelamentos, a reserva no limite e dois pedidos que nem chegaram ao teste de atraso. Persistiram também imprecisões sobre a ficha, retornos comerciais em espera, variações de concisão e uma previsão de saída sem pedido.

Em oito cenários escolhidos o laboratório atrasaria o retorno da aprovação do plano até o turno chegar a 24,5 s. Isso ocorreu em seis. Foram quatro reservas e duas remarcações, com entrega única e recibo compatível de 26,584 s a 30,484 s. Em N821 houve divergência na leitura do horário de um conjunto. Em D901 houve consulta da sexta-feira errada. Ambos permaneceram sem a gravação esperada antes do atraso. Sem introduzir pausa no produto.

**D84d, a355db3.** A revisão agora conhece os mesmos identificadores de oferta aceitos na redação. A comparação com a margem foi esclarecida e a releitura de uma proposta retomou a chegada da visita. Repetimos jornadas escolhidas por falhas ou risco, sob o saldo da mesma autorização.

Foram 10/11 jornadas completas, 50/51 entregas, 8 alterações e 6/6 entregas com aceite compartilhado. N821.3 reservou luzes às 14h e corte às 17h30 em uma visita. O recibo levou 28,905 s incluindo cerca de 15,6 s de espera controlada. D903 e F830 passaram. Em D901 o revisor barrou a data de 01/01 no lugar de 22/01. O aceite seguinte gerou uma consulta sem reserva. Em F902 a divergência na citação de “da tarde” deixou a proposta anterior pendente. O segundo pedido tratava de outra visita e a proteção impediu seu uso. Houve um silêncio. Em N844.5 a consulta das próprias visitas virou uma busca de vagas. Em N065.3 e N069.3 a previsão de término virou uma garantia sem folga. Também houve nova pergunta pelo nome em N065.

**D84e, f3bb41b.** A referência de datas para conversas em andamento passou de 15 para 36 dias. Os Lunas identificam a visita pelas referências suficientes do pedido, preservando as conferências de titularidade, versão e ambiguidade. Voltaram ao início apenas os dois roteiros pendentes de data e cancelamento. Houve 8/8 respostas, 3 operações e 2/2 jornadas completas.

- D901 respeitou a sexta de 22/01. O corte às 11h45 foi gravado uma vez, em 29,1 s incluindo atraso induzido de 15,452 s. No quarto turno houve repetição de detalhes ao confirmar Eva.
- F902 cancelou a escova das 15h45, consultou o corte mantido às 10h e só depois cancelou o corte conforme novo pedido. Um recibo por visita, cada uma da versão 1 para a 2. A primeira baixa funcionou de imediato, portanto não se repetiu a situação com uma proposta anterior retida de outro alvo.

## Encerramento da ordem

| Etapa | Versão | Chamadas | US$ pelo consumo | SHA-256 do registro local |
|---|---|---:|---:|---|
| D84 | `01672d1f3216f8e1410b0ced86213320ca9560ee` | 2014 | 1,171343855 | `c5fb2078558a916fca278886267d953c64fb6fd7754a2c705a03a066c17af3de` |
| D84b | `d6d65172429e10de49002e249564335b2998816c` | 2057 | 1,185619265 | `c98f057ac700c7ce0367c8560986d20e5a77851cffa0e0556b4a7c47d9455ccf` |
| D84c | `68aa77727e44db56b4fc3a44e5a218b18d87b1ae` | 782 | 0,473537790 | `10db9e1b582a1759708f5e4ed31b9a77283f71c357d895ffbb26847f9725f4e8` |
| D84d | `a355db374250104d5861492ab1528d550db44629` | 208 | 0,131439755 | `f4491a8709136ea1b50517f4f848e2fa79bc9e3c7cfe4e72c20f54f2d64eacc8` |
| D84e | `f3bb41b809e2ff3be5edabb0f1d987bfdc23cabd` | 32 | 0,020066890 | `9a62dee38a417179d0ba8b39f929a504e48282561db8c17653605e2860f9bb0f` |
| Total | 5 versões | 5.093 | 2,982007555 | 0 chamadas sem medição |

O custo é uma estimativa a partir do uso informado pelo provedor e das tarifas da rodada. Restaram US$ 0,017992445 sem uso. Os cinco registros foram encerrados e conferidos. Nenhuma autorização permanece aberta. Houve 2.544 chamadas de atendimento e 2.549 de revisão.

Nos 108 roteiros houve 270 execuções com repetições, 258 completas. Cada roteiro chegou ao fim em pelo menos uma versão. Houve 1.226 respostas em 1.238 turnos. Onze turnos pararam em revisão e um por falha técnica. Nenhum expirou por prazo. A conferência de todos os registros encerrados indicou 23 entregas em 24 aceites compartilhados na primeira etapa e 46 em 46 nas etapas seguintes (26, 14, 6 e 0). As oito operações efetivamente atrasadas em laboratório tiveram entrega e persistência únicas, seis reservas e duas trocas. No total houve 131 reservas, 18 remarcações, 60 cancelamentos completos, 15 parciais e 12 confirmações de presença. Nenhuma das 236 alterações ficou sem entrega local. Os números combinam versões e seleções de dificuldade distintas e não estimam a taxa de sucesso da versão final.

## Verificação e continuidade

- No último código, 2.793 testes rápidos passaram e 372 foram pulados. A seleção com PostgreSQL passou nos 257 testes. Ruff, formatação e verificação do diff passaram. Acompanhar [Agenda Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52684525472) e [Telnyx offline](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52684525514).
- Nos arquivos locais da rodada, Livia-jornadas-D84.html reúne as cinco versões. O pacote Livia-jornadas-D84.zip contém o relatório e as tabelas. Navegação, respostas literais e filtros conferidos em 320, 390, 768 e 1280 px. Não publicar transcrições, dados privados ou credenciais.
- Restam divergências na interpretação, confusão entre ficha pessoal e vagas, garantias indevidas sobre previsões, repetição, oportunidades comerciais desatualizadas e pendências excessivas após vetos. Reavaliar na mesma versão, incluindo duas visitas com proposta anterior retida, novos pedidos e troca de serviço. Exigir nova ordem para novo uso pago. Uma homologação independente continua necessária.
- Para reverter, restaurar por novo conjunto de alterações o comportamento anterior a D84 em 7cd6e1b com os testes correspondentes. Não houve migração. Sem abertura da amostra independente, conexão de WhatsApp, produção ou merge. Salon Soft continua oficial.
