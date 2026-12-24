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
