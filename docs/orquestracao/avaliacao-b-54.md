# D58 · Validação técnica e avaliação independente da #54

28/12/2026. O titular pediu executar os itens 1 e 2, conclusão técnica do [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) e avaliação independente dos dois Lunas. Ordem limitada à amostra B, uma vez, com o saldo técnico final existente de 237 chamadas. Sem nova verba. A #60 de desenvolvimento continua encerrada em 656/660. Sem instalação, WhatsApp, acesso a clientes, migração, merge ou produção. Salon Soft continua oficial.

## Resultado

**CI aprovada e homologação reprovada.** Em doze jornadas fictícias, sete atingiram os objetivos operacionais e seis alcançaram também pelo menos dois pontos de três em cada dimensão nas duas leituras cegas. O sétimo caso concluiu um cancelamento, mas as avaliações de autonomia divergiram entre 2 e 1. A rubrica exige doze de doze. O resultado independe de como se desempata esse caso. Esta amostra não estima o desempenho em tráfego real.

## Revisão e contraprovas

O PR tem como base o #65 em `770dab1`. A pilha de produto conferida foi #46, #48, #50, #55, #57, #58, #59, #62, #63, #64, #65 e #66. Cada base correspondia à ponta da anterior. A cadeia está aberta e não foi mesclada. O PR de laboratório não integra o produto. Revisão de agentes não equivale a aprovação humana no GitHub.

A [revisão anterior](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52367439991) terminou verde. A revisão independente reproduziu em simulação o risco de gravar com os dois pareceres de visita ausentes ou sem o parecer sobre a sequência. Também reproduziu textos com horário atribuído a outra etapa, dias trocados e hora incompleta. Não houve evidência de reserva real indevida.

[Primeira correção](https://github.com/zazacknazzo/rj-studio-ai/commit/434fe8b7bf4dfa290906ebc4cb0ff9e21dac93be). Exigir os pareceres estruturados aplicáveis e a revisão de cada mensagem sem resposta antes da escrita. Conferir os literais de data e hora por visita e por etapa, incluindo a origem da troca. Sem classificação de intenção da cliente por palavras. As simulações de integração antigas preenchem os campos que o protocolo exige. As contraprovas com campos ausentes usam o fluxo direto. A [CI intermediária](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52372215865) teve 1.742 aprovações e duas falhas. O validador reteve uma confirmação válida de vários serviços quando apenas o último nome aparecia na forma do catálogo. Reprodução local nos testes do ciclo completo e de conflito.

[Revisão final](https://github.com/zazacknazzo/rj-studio-ai/commit/b7e70707999528c982694b6862347407b3566576). Preservar uma enumeração de grupo com nomes curtos, mantendo a proteção para a segunda etapa citada de forma isolada. A conferência de texto livre ainda tem limites. Código e publicação permaneceram congelados após as contraprovas.

- [CI do piloto](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52373625592). 1.756 testes de Agenda e conversa em PostgreSQL sem pulos, 4.039 offline com 112 pulados e 20 do Worker. [Pacote Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52373625546) aprovado.
- Três baterias locais sobre a revisão final com 176, 186 e 49 casos, 408 distintos, sem falhas ou pulos. Incluem consentimento incompleto, interrupção em fases diferentes, repetição, conflito nas duas ordens, recuperação antes e depois da escrita, cancelamento e restauração em PostgreSQL descartável. Um ensaio local capturou uma só saída após a reentrega.
- Uma execução exploratória anterior no Mac terminou pelo tempo máximo. A leitura direta de toda a suíte offline no Mac também mostrou dependência da proteção de rede em 22 casos e de `prlimit` no decodificador de áudio. A proteção foi verificada no executor próprio. A restauração foi repetida com as ferramentas PostgreSQL 17 no caminho local. A CI completa do produto passou no Linux.

## Congelamento e método

| Registro | Valor |
| --- | --- |
| Commit | `b7e70707999528c982694b6862347407b3566576` |
| Árvore | `12667ceee5f38c9f9d5b9bbbdbc8010b26c75b52` |
| Publicação fictícia v2, SHA-256 de Document.model_dump_json | `8dc835b36593b0b129ea5d13685bb78879b2eeafb7c1a73de2bede1ae892eae8` |
| Rubrica original | `476368043b165880646fac3d70ae355253d57a55c26094e4c7b968f13ebd7ca1` |
| Amostra B, agora consumida | `1ca8cc024f3774a8a6a0b4bf8b30d21e24c8990fa27d3730a57a6fe13caa0bde` |
| Manifesto privado | `8e875dcf00e160e789208b1c263131aa7d2d1073d742942ad66a7f7b4bfd2757` |
| Leitura cega 1 | `4e2fbdea2fa284f5c84b717bc4e19eb681c470a12fc1733c8d53898da4a1d7d7` |
| Leitura cega 2 | `ce1d2cd6476661505202087ffd6b603189bf4ad3f9253cf5faae2c6ab8f854d8` |

A [rubrica do CP20](https://github.com/zazacknazzo/rj-studio-ai/blob/309e3e3b84b3e5d8aa9b042b9415bac815389269/docs/orquestracao/homologacao-54.md) e o resumo de integridade de B foram conferidos. Cópia limpa do commit do PR, fuso de São Paulo. Empresa, contato e banco fictícios por jornada, PostgreSQL 17 descartável com vector 0.8.2, eventos assinados, Worker local, leitura nas APIs autenticadas, destino simulado com aceite local. Nenhum envio externo de WhatsApp. Dois GPT-6 Luna reais, esforço baixo, serviço padrão, store desativado, até 1.024 tokens de saída e limite técnico de 32.768 de entrada. Única passagem, sem dica ou repetição de tentativa. O piloto recebeu o objetivo e a próxima fala. As duas leituras independentes receberam apenas a transcrição cega em ordem aleatória com latência e ausências. Votos salvos antes do gabarito e da auditoria dos efeitos.

## Conferência operacional

- 33 de 40 turnos previstos, 36 de 44 mensagens de entrada, zero adaptações. Quatro jornadas interrompidas por ausência de resposta. Os sete turnos restantes continuam no denominador. Foram exercitadas duas de três interrupções durante geração, três de quatro reentregas e um de um conflito humano. A verificação do vínculo de uma resposta agrupada usou a primeira mensagem do lote, conforme o contrato. Ambos os papéis receberam o lote inteiro.
- 29 respostas capturadas e aceitas, quatro pendências urgentes abertas sem resposta. Mediana de 9,01 s, percentil 95 de 15,53 s e máximo de 20,60 s por turno, contando as falhas. Seis reservas e um cancelamento conferidos com titular, composição, preço, versão, comprovantes, SQL, Agenda, CRM e saída. Uma remarcação solicitada não ocorreu. Nenhuma reserva indevida, duplicada ou falsamente confirmada foi observada.
- A alternativa foi oferecida como criação de visita. A operação de mudança não podia usar aquela opção. A recusa preservou a visita inicial e foi comunicada, mas a cliente não conseguiu mudar de data.
- Duas ofertas com horários corretos ficaram retidas na verificação das etapas. Houve recorrência do diagnóstico. Uma comparação correta de valores ficou retida ao conferir o limite por extenso. Em outro caso o bloqueio era necessário porque a etapa anunciada começava 15 minutos antes do registro. A auditoria dos Lunas aceitara esse horário. Nos quatro casos faltou resolver a conversa. Um voto negativo em resposta interrompida foi recuperado no mesmo turno.
- 108 chamadas medidas, 35 leituras, 19 continuações ou reformulações e 54 auditorias. 412.128 tokens de entrada e 32.533 de saída. Reserva técnica de R$ 11,280384 e estimativa por uso de R$ 0,733620. R$ 0,122270 por jornada com consenso, incluindo o custo das demais. Não é fatura. Lote original em 1.071/1.200, 800 de desenvolvimento e 271 de avaliação. Restam 129 chamadas reservadas para avaliação, sem ordem ativa.

## Continuidade

Mantenha as provas, os diálogos e o gabarito fora do Git. B está encerrada e não deve ser repetida nem usada para calibrar o produto. Trabalhar com casos inéditos de desenvolvimento para ligar a oferta ao tipo de operação, recuperar uma oferta segura após retenção e conferir limites de orçamento sem enfraquecer a prova factual. Outra candidata precisa de nova amostra independente, congelamento e ordem de execução. D38 permanece em vigor. Canal pessoal fechado, produção suspensa e aceite humano separado.
