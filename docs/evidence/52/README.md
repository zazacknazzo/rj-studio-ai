# Continuidade na V2

## Antes de alterar a implementação

Em 3bb814f8fed00824225fdb374b3e53d74d390e97 executamos
[a regressão sintética](../../../checks/livia/regression52.py) via API da
recepção, PostgreSQL 17 e captura local. Em apply o dublê do autor identificou
f-23 e f-82 na cotação. O catálogo encontrou ambos na grafia publicada e nenhum
na formulação informal. A consulta seguinte produziu ask_service com dia, uma
correção deixou de carregar a composição, as 15h vieram sem data e a confirmação
terminou em expired. Esperávamos uma visita, ocorreram zero. É uma reprodução
programada do defeito de integração. Nenhuma fala privada foi usada.

O teste à parte da reconciliação comercial reteve as duas referências do autor,
aceitou a versão literal, não retirou um serviço indicado pela posição e perdeu
o retorno. Os 187 controles de interpretação, cotação e C passaram na mesma
base. Esse contraste motivou avaliar efeito e conversa por turno.

### Mapa da base e critério da substituição

| Superfície | Decisão incompatível | O que preservar |
| --- | --- | --- |
| turn.required, ycloud e suggestions | mudança de agenda detectada por texto | PARE, risco, pedido de pessoa, pausa, identidade e autorização de canal |
| ContextBuilder, memory.enrich | gasto de contexto com busca textual, terceira pessoa e lembrança decididas antes do autor | histórico entregue, revogação, classificação de dados e permissão |
| agenda_catalog, agenda_chat.prepare | inferência de serviço, pessoa, data e aceite antes do modelo | catálogo vigente, fuso, combinação inteira, oferta entregue, conflito, versão e recibo único |
| luna.writer e agenda_guidance | instrução de perguntar pelo que um pré-processador julgou ausente | voz publicada, fatos e capacidades reais |
| interpret, crm_turn, memory_extract, tasks | confirmação lexical de interesse, troca, retorno e preferência | origem verificável, proteção no ingresso, edição humana e revogação |
| quote_proof e crm_leads | variante e teto decididos pela redação da cliente | cálculo em centavos, vínculo por serviço, revisão e aceite do envio |
| Auditor e correção | referências só da cliente, omissões excluídas, pedido externo recalculado | evidência de ambos os lados, coerência objetiva, correção de texto isolada |
| Simuladores e perfis antigos | dublê decide por palavras | isolar a simulação, preservar histórico e recuo sem promovê-los à via contextual |

A regressão histórica é deliberadamente vermelha e executável separadamente.
A aceitação da nova via usa testes próprios em tests e diálogos congelados.

## O que mudou

Em `contextual` o servidor monta os fatos, a voz, o histórico autorizado, os
horários da conversa e as capacidades. A [leitura](../../../src/rj_studio_ai/livia_pg/dialogue.py)
do primeiro Luna entrega em conjunto fontes, itens para cálculo, eventos, indicação
de referências ainda abertas e, conforme a autoridade da empresa, uma operação
ou pedido para a equipe. Ele pode responder diretamente. Não há classificação de
cliente por expressão, seleção antecipada de fluxo nem próxima pergunta
obrigatória. Mantivemos a pausa, o bloqueio de canal, o comando de descadastro e
os bloqueios de risco obrigatórios. Um pedido de pessoa passou à interpretação
do autor com controle do auditor. Uma recusa de contato pode restringir a ficha
mesmo se a resposta falhar. Não há envio de retorno.

O [calendário](agenda.md) usa as chaves propostas. Uma leitura inconciliável com
uma desistência da mesma titular não pode incluir o serviço retirado em operação
positiva. O servidor calcula a cesta em centavos, confere o vínculo dos preços,
e consulta antes de oferecer. A primeira auditoria confere o plano antes de uma
gravação. Na volta da ferramenta o mesmo autor fala com o resultado e o mesmo
auditor verifica a fala. Um recibo de gravação não emite oferta. A correção
de texto nunca ganha acesso ao comando. Com quatro chamadas usadas, um novo veto
leva à revisão. Entrega e gravação são verificadas separadamente.

A [reconciliação da ficha](crm.md) usa os mesmos eventos com fonte atual e a
identidade do turno. O diálogo pode referir falas de ambos os lados. Até cinco
ponteiros escolhidos pelo autor podem preservar trocas completas quando o
contexto excede o limite da chamada. Só apontam para o histórico que já está
visível após os cortes de privacidade e a entrega verificável. Uma referência
antiga não equivale a permissão. Fora da janela de retenção, correções de
identidade e revogações prevalecem sobre a continuidade.

## Diagnóstico com modelos reais

Autorização específica de 24/12/2026 de até R$ 70 em reservas para a campanha
sintética. A estimativa inicial por tokens foi R$ 2 a R$ 5. Reserva separada
para o teste pessoal de até R$ 10, com confirmação por sessão, fora da campanha.
Inferência em captura local sem clientes. Mesma publicação central fictícia e
fuso de São Paulo. A base usou apply, a experiência nova usou contextual.
Valores medidos são estimativas pela tarifa local, sem presumir o faturamento.

| Revisão e ensaio | Observação | Chamadas | Reserva em R$ | Uso estimado em R$ |
| --- | --- | ---: | ---: | ---: |
| 3bb814f própria | Duas conversas independentes retidas antes do modelo e uma variação retida após duas aprovações | 4 | 0,417792 | 0,013656 |
| 3bb814f externa | Preço e dia preservados até o segundo turno. Retenção no terceiro | 10 | 1,044480 | 0,050820 |
| 4f95cb1 própria | Seis entradas, cinco entregas, uma visita gravada. A confirmação ficou retida | 20 | 2,088960 | 0,122040 |

A pergunta fictícia sobre o preço conjunto sem os termos publicados produziu
zero referências literais na base. A classificação de terceiros bloqueou a
consulta. Retirar apenas a ideia de conjunto impediu o bloqueio naquela
classificação. A variação de redação na base gerou os preços corretos, porém a
validação local não entregou a fala. Os controles estão separados do conjunto
reservado.

Em 4f95cb1 a primeira fala aceita cobrou R$ 90. O pedido de sábado 26/12/2026
consultou a combinação dos dois serviços sem gravar. A correção de período e
o limite de saída às 16h30 levaram à opção das 15h às 16h15. A pergunta
condicional seguinte confirmou a sequência, sem gravar. Houve uma atribuição
imprópria do serviço à recepcionista. A autorização atual com identificação
gerou uma visita com dois itens e um comprovante. A proposta de confirmação
aprovada pelo auditor ficou retida na validação posterior das ofertas. A
leitura indicava novamente a opção consumida. O diagnóstico antigo não guardava
a lista exata da continuação. O contrato do recibo agora só aceita a fala,
sem republicar ofertas. A revisão intermediária não passou no aceite.

Ver [revisão independente e protocolo](revisao.md), [painel local](mac.md)
e a atualização do [PR 50](https://github.com/zazacknazzo/rj-studio-ai/pull/50)
para as medições vinculadas à revisão congelada e a indicação de pendências.
