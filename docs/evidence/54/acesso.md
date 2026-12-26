# Acesso da equipe e recuperação

Em 26/12/2026, ensaio em cópia separada da linha do CP19, com PostgreSQL 17.12, pgvector 0.8.2, psycopg 3.3.2, PyOTP 2.9.0 e Playwright 1.66.1. Referência para o código consolidado no [CP6](https://github.com/zazacknazzo/rj-studio-ai/commit/4312ae3f965f7d3a37055fcbd6c5f860ff5247b9). Os [comandos e instruções de acesso](../../operations/acesso54.md) distinguem essas provas dos passos ainda necessários no endereço público.

## O que foi verificado

| Superfície | Evidência observada |
| --- | --- |
| [Entrada e autorização](../../../tests/test_agenda_online54.py) | Instalação sem caixa ou senha local, corpo de contexto com equipe sem captura, abertura rejeitada em modo laboratório. Host, esquema ou origem divergentes foram recusados. A execução normal reiniciou sem chamar o provisionador proprietário do banco. Fechar a conexão escritora fez a saúde passar de 200 para 503. |
| Contas | A administração não pôde fixar senha por convite. Só o código de e-mail permitiu criar a senha inicial. A senha sozinha não iniciou sessão. O código TOTP já aceito foi recusado no mesmo intervalo. Uma redefinição invalidou sessões e preservou o fator confirmado. Um fator ainda em configuração foi substituído ao redefinir a senha. A revogação offline manteve a conta suspensa. |
| Correio | O cliente recusou o certificado não confiável do servidor SMTP local no STARTTLS, antes de enviar credenciais. Com a confiança da prova instalada, o cliente entregou o código à caixa sintética. Os caminhos de TLS implícito e STARTTLS também foram verificados com transporte substituído. A falha de rede simulada invalidou o código sem expor a existência da conta. Um teto reduzido de duas tentativas não foi reiniciado ao reabrir o serviço e voltou a permitir envio quando o período venceu. |
| Turno | A profissional limitada não viu visita de outra coluna nem CRM. A recepção viu ambos. A conta suspensa recebeu 401 com o token anterior. Somente após suspensão e confirmação explícita foi possível trocar a gerência. A troca foi registrada uma vez. A visita sobreviveu ao reinício, e a repetição do pedido com a mesma chave não duplicou a ocupação. |
| Congelamento | A escrita da reserva recebeu 423. Em uma prova dirigida, foi criada uma memória fictícia já vencida. Consultas da fila e da memória ocultaram o conteúdo sem avançar a testemunha nem gravar a limpeza. A consulta após descongelar executou a limpeza. O teste dirigido foi repetido com essa última proteção e passou em 28,40 s. |
| [Navegadores](../../../checks/livia/browser54.py) | Em Chrome com 1366 e 390 px e WebKit com 1366 e 320 px, o administrador solicitou o próprio código, ativou o autenticador e convidou uma operadora. Ela concluiu o acesso e recebeu a gerência. A grade apareceu e a suspensão devolveu a aba aberta à tela de login. Sem rolagem horizontal do documento no cadastro do autenticador ou na grade. |

## Limites

Os testes de navegador levaram a requisição ao aplicativo por ASGI com configuração equivalente do cabeçalho de TLS e entrega de e-mail em memória. A prova SMTP usou loopback independente desse fluxo. Nenhuma delas confirma domínio, entrega em caixa de funcionário, celular físico, disponibilidade do host ou operação sem o Mac. O [ensaio de turno](turno.md) trata de concorrência e de escopo por coluna. A autorização de acesso e a conferência dos dados do salão continuam pendentes.

Na primeira execução ampliada, 15 casos passaram e a restauração local da #53 parou antes da cópia porque o executável pg_dump não estava no PATH. Com os binários compatíveis do PostgreSQL descartável, a repetição passou nos 16 casos em 124,68 s, incluindo as duas provas de navegador e a restauração. A última contraprova do congelamento foi executada separadamente. A primeira tentativa de navegador também precisou apontar para o WebKit correspondente à versão do Playwright e para o canal Chrome disponível.
