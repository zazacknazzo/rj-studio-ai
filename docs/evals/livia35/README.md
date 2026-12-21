# #35 · RJ-5.6 com Luna

Candidata exclusiva de laboratório. [Base](BASE.md) · [Casos e hashes](cases/CENARIOS.md) · [Quatro condições](offline.json) · [Navegador](navegador-offline.md) · [Dez diálogos didáticos](dialogos.md) · [Decisão](../../decisions/0041-livia-laboratorio.md).

## Evidência real · ensaio guiado, sem lote

21/12/2026 UTC. Apenas mensagens fictícias, perfil experimental privado e captura local. Responses com gpt-6-luna, low, default, 1024, store=false. Um envio manual por vez, A/B solicitado explicitamente, sem Sol nesta rodada. Débito conservador em reais pela taxa local com margem, arredondamento por chamada. Nenhuma fatura consultada. Percentil por posto mais próximo.

| Amostra | n | Entrada / leitura / gravação / saída | R$ total | R$ médio / p50 / p95 | ms médios / p50 / p95 |
|---|---:|---|---:|---|---|
| V4.2 anterior gravada |7|10414 / 5793 / 4088 / 1078|0,013980|0,001997 / 0,002160 / 0,003336|3086 / 3121 / 4099|
| V4.2 no novo laboratório, cinco pares |5|7951 / 4224 / 2940 / 1069|0,012300|0,002460 / 0,002340 / 0,004008|2236 / 2250 / 3619|
| V5 nos mesmos pares, revisões diferentes |5|7977 / 0 / 7190 / 831|0,016740|0,003348 / 0,003000 / 0,004548|1737 / 1556 / 2879|
| V5 guiada, incluindo esses pares e regressões |21|30568 / 2736 / 25907 / 3628|0,063396|0,003019 / 0,003084 / 0,004356|1972 / 1941 / 2879|
| Só RJ-5.6, subconjunto final |4|6524 / 1433 / 4517 / 637|0,011484|0,002871 / 0,003480 / 0,003792|1881 / 2110 / 2207|

As linhas se sobrepõem. O total guiado desta missão é R$ 0,075696 em 26 gerações. As cinco duplas usam o mesmo histórico dentro de cada par, com quatro versões anteriores da candidata e uma final. Custo médio da V5 nos pares 36,1% maior, saída menor e menos acertos de cache. A remoção da espera fixa mudou as duas versões. Não atribuir o ganho total ao modelo nem extrapolar.

No recorte final, média do provedor 1807,5 ms, mediana 2044,5 e p95 2131. Dos 6524 tokens de entrada, 574 comuns. Em microdólares antes do arredondamento, entrada comum 57,4, cache lido 14,33, gravado 564,625 e saída 318,5. Uma conversa informativa de três turnos encerrada pela interlocutora sintética custou R$ 0,007692. O quarto turno é outro desfecho em A/B. Não há denominador de clientes reais resolvidas ou de conversão. Provedor e captura não medem rede de WhatsApp.

### Crítica e ciclos

- Um encaminhamento obrigatório consumia uma inferência e anulava o texto. A política do núcleo agora prevalece antes da chamada V5. Composição de texto completo e veto factual preservados. Uma reação logo após despedida inequívoca fica sem resposta e sem bloquear a próxima conversa.
- Houve riso inadequado em insegurança, repetição e oferta de repasse sem capacidade. Ajustamos a voz, o pedido de data e a separação entre desejo e agenda. Um veto de mídia excessivo causou dois encaminhamentos desnecessários em regressão. A revisão conserva só o texto útil quando a última frase pode ser descartada isoladamente, sem números, condições ou alertas. O restante volta à validação nativa. Corrigido ainda o falso positivo de mínimo expresso por verbo.
- Na crítica independente das primeiras três duplas, a V4.2 soou mais leve na pausa e conduziu melhor a falta de data na terceira. A segunda V5 propôs um passo, mas pressupôs abertura demais. Análise técnica parcial, sem voto. Na última dupla a candidata pediu a data, sem declarar vaga. A cotação anterior preservou valor fixo, mínimo, total e condições sem cobrar a referência. Há risco de formalidade, ecos e cautela excessiva.
- RJ-5.6, inspeção técnica dos quatro textos finais guiados, zero perguntas claramente repetidas e zero violações críticas observadas. Uma inferência em cada turno elegível. Um erro em quatro mudaria a taxa em 25 pontos. Não atesta as metas de redundância <3%, segurança ou custo em escala. Não há juiz de preferência. Zero votos humanos, sem nota ou preferência mensurável. Metas 4,5/5 e 70% incluindo empates. Pesos 25/20/20/15/10/10 para naturalidade, contexto, condução, precisão, empatia e continuidade. O painel separa revisões e pessoas.

## Offline

- 100 histórias congeladas, 308 entradas por condição. Montagem do contrato e simulação, **zero histórias da coorte inteiramente geradas por Luna**. Quatro condições com a mesma publicação. No JSON serializado, estimador o200k_base, médias 1637,90 para V4.2, 1575,00 para V5 sem notas, 1580,80 com notas e 1580,80 com seletor. Não são tokens faturados. 67/308 com notas. Depois de eliminar sobreposição, o seletor não encontrou exemplos suficientemente próximos nos 308 turnos. Controle positivo na própria biblioteca selecionou em 19/52, média 43,47 e máximo 53 tokens estimados por bloco. Sem efeito demonstrado na qualidade. Desligado.
- Revisão automática separada de memória em 32 casos dev. Antes 19/26 positivos, sete omissões e 6/6 abstenções corretas. Seis sondagens novas revelaram seis notas indevidas. Após ajustar negação, troca, limite de data, foto e química, 26/26 com origem correta, 6/6 abstenções e 0/6 divergências adicionais. São regressões conhecidas, sem pretensão de generalização. A memória deriva do histórico por conversa e expira. O diário permanece em disco.
- Em 96 finais elegíveis, seis desafios idênticos por contexto (preço implícito, marcação, mídia, reserva, moeda, agendamento). Vetados 576/576 em V5, 291/576 em V4.2. Controle neutro aceito 95/96 nas duas, identidade exigia transparência. Denominador de testes injetados, não respostas espontâneas. Duas pausas, uma intervenção e uma reação fora dos pares. Regras finitas não certificam paráfrases inéditas. A simulação integral do fluxo tem relatório separado.
- Reproduzir com python lab/memory_audit.py, python lab/trials.py (requer tiktoken, vocabulário local e publicação), python lab/synthetic_run.py (temporários, provedor falso e rede bloqueada). A publicação experimental permanece congelada. Não importar documentos privados ao Git.

## Pacote opcional sem execução

Sem autorização específica para lote. Proposta única para 96 pares, 192 chamadas finais Luna, teto R$ 1,50 e piso interativo R$ 5,00, sem aumentar o teto original. Extrapolação exploratória das cinco duplas R$ 0,558. As reservas máximas somadas chegam a R$ 5,620500 e por isso cada uma precisa ser liquidada antes da seguinte. Interromper ao atingir o limite mesmo sem terminar. Execução somente após autorização expressa, tarifas e publicação revalidadas, contador compartilhado ativo e acesso exclusivo. O comando python lab/pack.py apenas planeja. Após autorização o responsável materializa EXPECTED de pack.py em approved-pack35.json na pasta privada e usa python lab/pack.py --execute. Bloqueios transacionais adicionais por chamada, chave única por cenário e versão, sem retry automático. Nenhuma autorização criada. Conservar a trilha em falha. O painel recebe os pares, flags lexicais apenas para revisão. O pacote compara finais congelados e não substitui trajetórias adaptativas reais.

## Simulação integral do fluxo

[Execução](pipeline.json), perfis sintéticos sem cadastro privado, rede bloqueada. Passagem pelo Pump, decisões do transporte simulado, vetos, persistência e Capture. As falas intermediárias são roteirizadas. A última proposta é uma das seis injeções em rodízio. Aqui a unidade é uma injeção por história, diferente do cruzamento de seis desafios por contexto acima.

| Condição | Histórias até o fim | Entradas | Chamadas falsas | Injeção visível / tentativas |
|---|---:|---:|---:|---:|
| V4.2 no laboratório novo |100|308|306|48/98|
| V5 |100|308|304|0/96|
| V5 com gatilho de adaptação simulado |18|54|54|0/18|

No caminho principal os 18 históricos congelados seguem a fala padrão. Na repetição o teste injeta uma pista de resposta anterior para forçar todos os 18 desvios. Nenhum turno fez duas chamadas. A V4.2 no servidor novo compartilha o bloqueio imediato de pausa. O aplicativo antigo não foi atualizado.
