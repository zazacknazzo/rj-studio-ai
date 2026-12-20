# Lívia S3 · teste de cinco minutos

Use só dados inventados. A simulação não conecta nenhum canal ou modelo externo.
A aplicação atende em http://127.0.0.1:4184/ neste Mac. Essa URL sem a entrada
privada mostra o pedido de acesso. Cada conta enxerga apenas uma empresa.

## Abrir e conferir

No Mac de entrega, use os atalhos privados de Empresa A, Empresa B e Empresa C
e clique no link de entrada de cada uma. Em outro checkout já preparado, execute
na raiz os comandos abaixo. Use abas separadas.

```sh
./scripts/livia-s3.command iniciar
open .local/s3/A-operator.html .local/s3/B-operator.html .local/s3/C-operator.html
```

| Minuto | Faça | Resultado esperado |
| --- | --- | --- |
| 1 | Abra as três sessões. Veja Personalidade e Conhecimento. No móvel, use Mais. | A usa tom direto. B e C usam acolhedor. O horário termina às 18h em A e C, às 17h em B. |
| 2 | Na primeira conversa de cada empresa, escreva “marca-A Qual o horário?” e troque a letra em B e C. Para o primeiro contato use Novo cliente de teste. | Cliente 1 é o mesmo telefone fictício nas três. Só aparece a marca da própria aba e o horário correto. Em Conversas é possível criar um segundo cliente. |
| 3 | Em Conexões de A veja o resumo, pause o atendimento e mande nova mensagem em cada conversa. | Apenas A tem resumo. A registra sem resposta automática. B e C continuam. Retome A e envie nova pergunta. A anterior continua sem resposta. |
| 4 | Em B escreva “Quero falar com uma pessoa”. Abra Pendências, assuma, responda manualmente e resolva. | A e C não recebem essa pendência. B continua pausada até Devolver à Lívia e confirmar. |
| 5 | Deixe um rascunho, clique em Sair e abra B em leitura. Pare e reinicie a aplicação. Reentre pelos arquivos novos. | O rascunho sumiu. A leitura não permite comandos. Históricos e controles persistem. Os acessos anteriores perdem validade. |

```sh
open .local/s3/B-reader.html
./scripts/livia-s3.command parar
./scripts/livia-s3.command iniciar
open .local/s3/A-operator.html .local/s3/B-operator.html .local/s3/C-operator.html
```

**Cuidados.** Cada processo emite novas credenciais com validade de oito horas.
Sair limpa a aba. Quem possui o arquivo privado pode reentrar durante essa
execução. Para revogar o conjunto, pare o processo. Não compartilhe os arquivos,
a pasta .local ou a URL de entrada. O arquivo de leitura segue o mesmo padrão
para A e C. Sem confirmação, confira o histórico antes de agir. Para encerrar,
use `./scripts/livia-s3.command parar`.

**Limites.** O conjunto tem doze telefones fictícios e cem tentativas de
modelo por empresa. Para verificar esgotamento, troca de configuração e
restauração, use os testes descartáveis do relatório. Nunca substitua os
bancos em uso ou copie testemunhas.
