# Entrada condicionada e reversão · Lívia V2

**Limite atual.** O salão continua no Salon Soft. O Mac é uma demonstração privada, com transporte capturado e dados fictícios. A expressão “conectado” nos testes descreve o código operacional com as extremidades externas substituídas. Não houve instalação no salão, autorização de canal, envio real, alteração de Worker remoto, mudança de limites nem inferência paga.

## Parecer por capacidade

| Capacidade | Pode avançar | Bloqueio para produção |
| --- | --- | --- |
| Fila, sugestões, passagem de turno, CRM e agenda visual | Avaliação pessoal e treinamento local | Validar equipe, permissões e aparelho físico em homologação. |
| Memória, episódios e exclusão | Homologação com campos autorizados | Aprovar finalidade e retenção de cada campo, acesso da equipe e amostra independente ampliada. |
| Conversa livre, venda e factualidade | Ensaios com captura | Medir ambos os Lunas reais e revisar atendimento, recusas e custos. |
| Entrada YCloud e confirmação humana | Caminho técnico exercitado em isolamento | Conferir autoridade, janela, catálogo e teste supervisionado. A equipe registra e confirma no Salon Soft. |
| Agenda interna autônoma | Somente homologação | Reconciliar toda a agenda futura e escolher um único escritor. A integração não sincroniza o Salon Soft. |
| Operação online | Planejamento e validação privada | Hospedagem, domínio, acesso protegido, restauração, alertas e aceite do proprietário. |

## Configuração da mesa por empresa

Usar a composição do painel PostgreSQL com gateway e o arquivo privado existente de canal por empresa. O painel deve conhecer a empresa e a conta ativa de gerência antes de vincular. Em uma instalação contínua elegível, configurar os três campos abaixo em channel.json, de forma privada e sob pausa. O trecho é ilustrativo e não contém credenciais.

```json
{
  "v2_manager": "gestora@empresa.test",
  "v2_zone": "America/Sao_Paulo",
  "v2_schedule": "external"
}
```

1. Exigir instalação vinculada, público revisado, política válida e catálogo publicado para Arquitetura C. O modo externo é o padrão. A troca para internal só se aplica no laboratório até uma decisão formal de corte. Não editar a empresa, o número, a testemunha ou o livro financeiro para contornar um bloqueio.
2. Se a instalação anterior tem conversas, parar o ingresso e os processos do painel e do executor após pausa comprovada local e remota. Interromper se houver tentativa sem reconciliação. Fazer a cópia fria descrita abaixo. Ainda com a configuração antiga, o comando de manutenção local é `python -m rj_studio_ai.livia_pg.maintenance prepare-v2`. Ele requer o diretório e usuário privados da instalação, usa a concessão exclusiva, verifica o selo, compara os resumos de todas as tabelas anteriores e só então fecha o novo checkpoint. Manter pausado. Não usar em uma instalação comercial sem autorização.
3. Com a configuração nova, reiniciar em pausa. Checar gerente, fuso, empresa, remetente, público, perfil e versão do catálogo, extensões, saldos, recibos e lista de pendências. Contatos anteriores em escopo e sem revogação podem aparecer como provisórios. O histórico antigo não é uma fonte de declarações novas. Ausência de catálogo C retém a resposta. O marcador v2-required impede abrir a caixa legada quando a mesa está indisponível.
4. Administração cria logins próprios. Na equipe, a gerente concede Recepção e define leitura, escrita, encaixe ou bloqueio por profissional. Separar quem só consulta e quem trabalha em sua agenda. Tirar acesso e encerrar sessões em desligamentos. Testar dois usuários, outro estabelecimento e uma aba vencida antes de liberar a primeira conversa.

### Cópia, restauração e retorno

Fazer cópia fria consistente do cluster, arquivos das empresas, publicações, configuração, testemunhas e diários com o emissor parado. Criptografar e controlar acesso. Comparar hashes, selos, revisões, linhas por tabela, eventos por canal, contadores por finalidade, autorizações, saldo reservado e estado de recibos. Restaurar a cópia em rede isolada sem capacidade de enviar. Testar falha entre prepare e checkpoint. Em divergência, manter bloqueado e investigar usando registros externos. Não fabricar checkpoint, rearmar tentativa ou repor saldo.

Na reversão de configuração, parar o escritor e preservar toda a base atualizada. Voltar à configuração anterior **em pausa**. A prova automatizada preservou inclusive dados novos. A mesa desativada devolve indisponibilidade em vez de ampliar acesso. Rever contas e reconciliar alterações posteriores antes de considerar qualquer console legado. Não substituir o banco atual por uma cópia antiga. A volta de binários requer ensaio de compatibilidade separado.

### Site, operação e corte

- O painel atual é local. Escolher hospedagem e domínio da empresa, manter o painel privado, terminação TLS, origem verificada, sessões com expiração e revogação, acesso forte com segundo fator na fronteira e recuperação de conta ensaiada. Não expor diretamente o servidor local. Publicar exclusivamente a rota assinada de webhook autorizada. Separar monitoramento e administração do site público. Um novo site institucional não é requisito para a prova de atendimento.
- Antes de migrar a agenda, exportar o futuro em janela autorizada, comparar por profissional, cliente, fuso, intervalo, composições, bloqueios, encaixes e sinal. Registrar exceções por visita. Congelar mudanças no momento de corte, reconciliar o delta, exigir zero divergência aberta e definir o único escritor. Para voltar, repetir a conciliação das escritas posteriores na fonte que reassumirá.
- Alertar a gerência por painel monitorado sobre falha de assinatura, atraso de fila, tarefa vencida, janela encerrada, conflito de entrega, erro de modelo, divergência de selo, tentativa incerta ou perda da testemunha. Recomenda-se avisar em 70% e 90% de cada cota e sete dias antes de vencimento. O serviço externo de alertas não foi provisionado.
- Pausar diante de destinatário incorreto, duplicidade, revogação ignorada, escrita sem prova, incidente de dados ou divergência de autoridade. Conferir o bloqueio fora do painel. Uma entrega incerta exige recibo assinado e verificação, sem repetição. Antes da retomada, conferir se o corte exclui o backlog e se há um único emissor.
- Somente após autorização separada, testar um participante interno consentido, janela curta, pergunta simples, confirmação pela equipe, eco do celular, PARE, pausa e recibo. Comparar entrega no aparelho, registro no painel, SQL, diário, Worker e custo. Encerrar em pausa. [AUD-01](../../decisions/0026-ycloud-mandatory-submission-authority.md) permanece aberto pelo risco de controle comum das raízes. AR-02 continua restrito ao transporte estrito YCloud.

## Ensaio, custos e validade

A [tabela oficial de preços](https://developers.openai.com/api/docs/pricing) consultada em 23/12/2026 para [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), modalidade padrão de contexto curto, indica US$ 0,10 de entrada e US$ 0,50 de saída por milhão de tokens. O sistema reserva US$ 0,25 para a entrada com gravação de cache de 12h e usa teto de R$ 10/US$ mais 20%. Revalidar tarifa, modalidade, contexto e acréscimos antes de qualquer gasto.

A política inicial local vence em **02/01/2027 às 00h UTC**. O código reconhece revisão até 21/01/2027 somente com prova e conciliação. Isso não demonstra renovação na instalação. A autorização financeira corrente do salão e o saldo remoto não foram consultados.

- O canal limita 1.000 chamadas e 1.000 submissões por período. Duas chamadas por turno simples permitem no máximo 500 turnos, quatro com correção e nova auditoria permitem 250. Sugestões consomem o mesmo teto. Descontar os usos anteriores, inclusive as submissões humanas e a franquia do serviço. Cada conversa pode ter vários turnos.
- No envelope de 32.768 entradas e 1.024 saídas, a reserva máxima é R$ 0,104448 por chamada. Sem contar devoluções, R$ 30 suportam 287 chamadas, 143 turnos simples ou 71 corrigidos. R$ 50 suportam 478 chamadas, 239 simples ou 119 corrigidos. São exemplos de laboratório. O menor entre orçamento disponível, reserva por chamada, cota do modelo, franquia, prazo e permissão do canal prevalece. Medir o custo por atendimento resolvido com uso confirmado e avaliação humana.
- **Única autorização financeira pendente para o ensaio isolado** — até R$ 9 novos, exclusivamente dados sintéticos, dois Lunas, seis diálogos, 20 turnos e até 80 chamadas com reserva máxima total de R$ 8,35584. Sem WhatsApp, deploy ou verba reaproveitada. Se expirar a tarifa, rever a política antes do teste. O proprietário mantém a decisão comercial separada.

### Repetição segura

Na raiz da cópia de teste, com ambiente, Worker local, cluster descartável, pgvector e modelo local preparados como na CI, rodar sem chave.

```bash
export LIVIA_PG_PORT=56450 LIVIA_COMPOSE=0 LIVIA_PG_TEST=1
export LIVIA_WORKER_TEST=1 LIVIA_SEMANTIC_TEST=1 PYTHONPATH=src:tests
bash scripts/ci_agenda.sh .venv/bin/python
.venv/bin/python -m pytest -ra tests/test_connected_browser49.py
.venv/bin/python checks/livia/rehearsal49.py
```

A prova de navegador exige Playwright e Chrome. A suíte legada test_pg_pilot também usa o pacote Node playwright e a variável CHROMIUM. No Mac instalado, executar checks/livia/crm49.py com --browser chrome ou --browser webkit. Respeitar dez logins por conta a cada minuto. O script build_crm_mac.sh recusa sobrescrever uma cópia existente.

Somente com autorização específica nova e tarifário válido, a execução de [rehearsal49.py](../../../checks/livia/rehearsal49.py) aceita --paid, --approval e --key-file. Os dois arquivos privados têm modo 0600. O cabeçalho especifica o contrato. A autorização é consumida uma vez. A saída vai para captura local. Revisar cada proposta e o texto recebido, classificar fatos, correção, abstenção, naturalidade e resultado da ação em review.json, depois rodar --score com o diretório privado. Preservar os dados brutos em privado. Não usar um sucesso automático como avaliação humana.
