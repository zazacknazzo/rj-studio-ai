# 0042 · Catálogo e auditoria factual da Lívia

A decisão da [#42](https://github.com/zazacknazzo/rj-studio-ai/issues/42) substitui
a geração única da [0041](0041-luna.md) nas publicações com catálogo. A presença
da lista de serviços, inclusive vazia, identifica o formato novo. As versões
anteriores continuam legíveis para revisão e reversão. A cópia começa com a
voz de [referência](../../knowledge/rj-studio-c.json) e catálogo vazio.

O catálogo ativo publicado fornece preços exatos em centavos. As entradas antigas
de serviço e preço ficam para revisão. A empresa precisa conferir também os textos
livres e suas condições ao migrar. O software não tenta interpretar o texto para
resolver divergências. Orientações comerciais e diálogos completos são privados
do gerador. O perfil, os fatos e a revisão são congelados no início do turno.
A prévia de um rascunho salvo fica em uma conversa de teste própria, presa à
revisão editorial. A edição seguinte exige iniciar outro teste.

## Responsabilidades

- O [núcleo](../../src/rj_studio_ai/livia_pg/luna.py) faz dois pedidos Responses
  distintos com gpt-6-luna, low e store=false. Somente o segundo tem contrato
  factual. Um problema factual permite uma correção e outra auditoria. Uma segunda
  reprovação retém a resposta. O aprovador pode errar, inclusive pelos mesmos
  motivos do gerador. A [medição](../evals/V6/README.md) exige referência independente.
- A geração C não percorre combined_quote, finalize_reply, native_factual_guard,
  validação editorial da persona ou a correção antiga de ChannelResponder.
  Mantêm-se os limites do transporte e contrato, as regras de entrada PARE,
  pedido de pessoa, risco e alteração de agendamento. Reprovação, erro técnico,
  tempo, orçamento ou autorização superada nunca liberam texto não auditado.
- Sessão e papel, banco dedicado, pausa e intervenção, revisão, mensagem nova,
  posse e prazo da execução, política de público, recibos, testemunha e envio
  único permanecem sob controle do software. A aprovação não concede capacidade
  de reservar, consultar agenda, receber fotos para avaliação ou cobrar.
- No simulador, até 250 diagnósticos recentes por empresa ficam no banco local,
  preservando pendências de entrega. Acesso só para operador. No canal a prova
  de saída guarda versão, digest, estado e contabilização sem o rascunho recusado.
  Nunca copiar bancos, chaves, diários ou mensagens para o Git.
- Não há serviço novo. Duas a quatro inferências aumentam latência e custo.
  O Worker e o diário exigem reserva e liquidação independentes por finalidade.
  A ambiguidade mantém a reserva sem repetir a inferência. Preços e conversão
  seguem o [perfil existente](../../src/rj_studio_ai/waha_monthly_budget.py).
  Catálogos e históricos que excedem o limite do pedido real bloqueiam a chamada.
  O diagnóstico estima o custo com os tokens recebidos. Sem retorno de uso,
  o valor permanece pendente. O teste pontual não mede qualidade populacional.

## Teste privado no Mac

A cópia usa PostgreSQL 17.7 local dedicado, 127.0.0.1 porta 56442, com a senha do
administrador em .local/pg-owner, modo 0600, e o painel na porta 4242. Usar a
venv do projeto com requirements/ci.lock e requirements/pilot.txt. Com o banco
isolado pronto, na raiz do clone, iniciar com

    LIVIA_PG_PORT=56442 .venv/bin/python scripts/livia_c_private.py --init

Omitir --init nas próximas aberturas. Não inicializar sobre a instalação ativa.
O arquivo privado .local/private-c/operator.txt guarda usuário, senha e identificador
da empresa, nessa ordem. A sessão do painel é local à aba. O servidor não recebe
webhook e só tem captura sintética.

1. Em Serviços, abrir Novo serviço, informar nome, situação, disponibilidade e
   preço. Para variações, preencher cada opção e suas condições. Aplicar ao
   rascunho. Salvar para testar sem publicar.
2. Em Conversas, abrir um novo cliente de teste. Marcar Testar rascunho salvo
   para usar a versão ainda inédita. Sem a marcação, vale a publicação.
3. Mandar uma saudação e esperar a resposta. Depois perguntar por um horário.
   O simulador sem API usa falas programadas por turno. A segunda resposta
   demonstra uma reserva indevida recusada e corrigida. Ele não interpreta o
   texto nem atesta a precisão dos modelos. Abrir Diagnóstico para ver os dois
   textos, auditorias, evidência, custo e tempo. Avaliar cada proposta pelos
   fatos e ver Desempenho. Incidente grave requer interromper o piloto e
   comunicar o proprietário em privado.
4. Em Serviços, Revisar publicação e Confirmar publicação na cópia. Conferir
   Personalidade e Conhecimento juntos. Histórico permite republicar a versão
   anterior. Tratar conflito recarregando e comparando as alterações.
5. Para teste interativo com autorização específica e tarifas vigentes, usar
   --interactive e LIVIA_TEST_API_KEY de teste no processo. O padrão interativo
   é R$ 1. Apenas na cópia privada autorizada para R$ 10, usar
   --interactive --limit-brl 10. Sem --interactive, a simulação continua gratuita.
   Confirmar a sessão e usar somente dados fictícios. A cópia interativa dispõe
   de 25 segundos por turno dentro dos 30 segundos do processamento exclusivo.
   Ausência de auditoria válida retém a resposta sem nova tentativa automática.
6. A reserva conservadora de R$ 0,104448 por chamada limita a cópia de R$ 10 a
   95 tentativas, ou menos se o limite da empresa for inferior. Cada turno C usa
   até quatro chamadas. Geração e correção exigem espaço para a auditoria seguinte.
   Falhas contam, inclusive com custo incerto. Reiniciar não restaura a verba.
   O contador desconta somente simulações identificadas. Não recriar a base nem
   somar limites de cópias. A validade das tarifas também limita o uso.

## Integração futura e reversão

1. Exigir autorização separada, CI verde do SHA e aceite privado do proprietário.
   Pausar pelo painel e esperar esvaziar processamento e entrega. Investigar
   qualquer resultado incerto. Preservar backup e testar restauração isolada,
   inclusive selo, diário, revisões, política, testemunha e saldos. AUD-01 continua
   aberto para reversão conjunta. Não retroceder contadores nem reenviar.
2. Validar primeiro a atualização compatível da autoridade financeira em homologação.
   Conferir purpose_version=1 no status e preservar registros antigos. Conciliar
   generation, audit, correction e reaudit. Confirmar rejeição de duplicata e
   bloqueio de Worker legado antes da primeira reserva. Sem migração nesta entrega.
3. Ainda em pausa, promover o código revisado e reconciliar perfil e serviços
   com o proprietário. Recriar os valores aprovados a partir das propostas antigas.
   Conferir itens desativados e textos de políticas, sem importar a base de teste.
   Publicar pela interface, reler versão após reinício e validar em captura isolada.
4. Conferir público, permissões, intervenção, PARE, orçamento, fila, sugestões e
   ausência de reservas pendentes. Retomar apenas por decisão operacional expressa.
5. Para recuar, pausar e reconciliar novamente. Preservar edições novas antes de
   restaurar a publicação pelo Histórico. Manter Worker e leitor do diário capazes
   de ler os novos recibos. Repor binários somente após comprovar compatibilidade.
   A falta de evidência mantém a pausa.
