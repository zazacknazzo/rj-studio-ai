# Reserva após identificação · CP10 e CP11

[Estado](estado.md) · [Missão #54](https://github.com/zazacknazzo/rj-studio-ai/issues/54) · [Voz do atendimento](atendimento.md#avaliação-privada-de-2612) · [Limites](operacao.md#missão-54)

**26/12/2026 · falha crítica aberta.** Nos dois testes pessoais relatados, houve pedido de reserva e nenhuma visita foi criada. O proprietário já forneceu as informações necessárias. Não pedir que ele mude a capitalização do nome como condição para o sistema funcionar. Não gravar nem reenviar o pedido antigo.

## Duas falhas observadas

- **[CP10](https://github.com/zazacknazzo/rj-studio-ai/pull/57).** Segundo o diagnóstico do executor, o CRM registrou a identificação e a opção continuou válida. A referência estruturada à última opção exibida se perdeu. Um veto simulado reproduziu os sinais, mas a justificativa histórica não foi guardada. A causa do primeiro insucesso permanece aberta.
- **CP11 local `f7e97316a1c296928f5fbb161871c8c01fc64a88`.** O orquestrador conferiu a revisão local e a base `1be5735`. A correção acrescenta a referência anterior e um diagnóstico restrito. No novo teste, o executor reportou plano autorizado, resultado `need_name`, contato sem nome e nenhuma visita. A fala usou o nome. O valor originalmente proposto para o cadastro não foi preservado. Não atribuir os dois incidentes à mesma causa.

## Contraprovas do orquestrador

Executei o caminho contextual do CP11 em cópia descartável com respostas programadas, oferta válida simulada e SQLite em memória para as operações de contato. Interceptei a escrita final da visita para verificar se seria chamada. A inicialização do PostgreSQL descartável foi impedida pela restrição local de memória compartilhada. O ambiente não permitiu consultar o Docker da sessão pessoal. Não houve acesso ao banco pessoal, teste com provedor ou envio.

| Origem do nome em um pedido autorizado | Resultado reproduzido |
| --- | --- |
| Nome em minúsculas, evento da titular com a mesma grafia no mesmo turno | Chegou à função de gravação. |
| Apenas as maiúsculas mudam no evento da titular, mesmo turno | `name_origin` antes do auditor. |
| Mensagem contém o nome, sem evento de apresentação nem cadastro prévio | Plano aprovado, `need_name`, nenhuma chamada à gravação. |
| Nome gravado corretamente em turno anterior | Chegou à função de gravação sem repetir o nome. |
| Evento de identificação anterior difere só nas maiúsculas, sem novo evento no pedido seguinte | A rotina do CRM devolveu sucesso sem preencher o nome. O pedido seguinte chegou a `need_name`. |

Uma referência explícita à mensagem anterior também passou com grafia idêntica e falhou com `name_origin` quando apenas as maiúsculas mudaram. Os 87 testes existentes de `test_luna_context53.py`, `test_luna_provenance54.py` e `test_luna_receipts54.py` passaram no mesmo código. Esses resultados não provam qual evento os modelos produziram no telefone.

**Leitura do código.** A [prova literal](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/crm52.py#L460-L518) distingue maiúsculas e minúsculas. A [validação do plano](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/dialogue.py#L1500-L1518) antecede a auditoria. A [Agenda](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/agenda52.py#L678-L711) devolve `need_name` quando a opção continua disponível e não há nome utilizável. Os links apontam para o código comum da base publicada. A ponta do PR #57 ainda era o CP10 nesta revisão.

## Próximo trabalho do executor

1. Preservar e publicar o CP11 em branch de trabalho antes de perder a referência local. Reconstruir em privado a sequência de entradas, grupos e tentativas. Correlacionar [membros do grupo e resultado do CRM](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/crm_turn.py#L373-L417), [eventos retidos](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/crm52.py#L306-L321), pareceres, resultado da ferramenta e recibo. Um evento pode ter sido omitido ou filtrado. Onde faltar evidência, registrar a incerteza.
2. Garantir que a identificação escolhida pelo Luna 1 chegue à ficha e à operação com origem verificável. Aceitar variação de caixa sem trocar a pessoa, completar apelidos, remover acentos indiscriminadamente ou usar a resposta da própria Lívia como prova. Resolver a perda silenciosa de dados e distinguir nome ausente, recusado, conflitante e já registrado. Não converter identificação em autorização.
3. Se faltar uma informação já declarada, recuperar a fonte válida. Se for necessário esclarecer uma ambiguidade, perguntar apenas o que falta. Se a operação falhar, comunicar o resultado e oferecer um próximo passo que o sistema possa executar. Não voltar a pedir confirmação sem motivo novo. Antes de repetir uma escrita incerta, reconciliar o recibo.
4. Demonstrar em PostgreSQL descartável a mesma jornada com nome e pedido juntos, separados e agrupados enquanto cada Luna processa. Conferir uma única ficha vinculada à visita, todos os serviços, horário, um recibo e a exibição no painel. Repetir entrada, trocar o titular, negar consentimento, expirar a oferta e simular perda de resposta. Nos casos sem autorização válida, conferir zero novas visitas.
5. Preservar D33, os dois Lunas e a D37. Conferir em paralelo a [voz publicada no teste](atendimento.md#avaliação-privada-de-2612). Dados, conversas e diagnósticos individuais permanecem privados. Sem ampliar autorizações de instalação, despesas, WhatsApp ou produção.
