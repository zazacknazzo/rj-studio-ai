# Testar a Lívia em cinco minutos

Use apenas dados fictícios. A Lívia usa o núcleo local. O modelo e o canal são simulados.
A resposta fica no Mac. Nenhuma mensagem sai para o WhatsApp.

No Finder, abra **scripts/livia-s2.command** e escolha **Entrar na Lívia local**.
O atalho inicia a aplicação ou abre a sessão desta cópia. O endereço é
[127.0.0.1:4183](http://127.0.0.1:4183/). A primeira entrada exige o arquivo
privado `.local/s2/Entrar.html`. Não compartilhe esse arquivo ou seu link interno.
Para abrir outra aba autorizada, abra o arquivo novamente.

| Tempo | O que fazer | O que conferir |
| --- | --- | --- |
| 0–1 min | No Início, digite **Qual o horário de atendimento?** em Cliente de teste e clique em **Simular mensagem**. Se já houver histórico, abra a conversa. | A mensagem aparece e, em alguns segundos, a Lívia usa o fato aprovado de segunda a sexta, das 9h às 18h. |
| 1–2 min | Simule **Quero falar com uma pessoa.** Abra **Pendências** e a conversa. | A fila mostra o motivo e a espera. A Lívia já está pausada. |
| 2–3 min | Clique em **Assumir conversa**. Em **Sua resposta manual**, escreva **Vou verificar com a equipe.** e clique em **Responder**. Depois, **Resolver pendência**. | A mensagem aparece uma única vez como **Você**. A fila fica vazia. A conversa continua com você e a IA permanece pausada. |
| 3–4 min | Recarregue, abra a conversa e simule **Ainda estou aqui**. Abra **Devolver à Lívia**, cancele, depois confirme. | O histórico e a pausa sobrevivem à recarga. A devolução não acrescenta respostas ao histórico anterior. |
| 4–5 min | Simule **E o horário?**. Confira **Conexões**, **Personalidade** e **Conhecimento**. No celular, use **Mais**. | Só a nova entrada recebe resposta. O canal real aparece indisponível. As duas abas de configuração permitem leitura. |

Se aparecer **Sem confirmação**, verifique o histórico antes de agir. O navegador
não repete a mensagem. Se a conversa mudar em outra aba, revise a versão atual.
Na perda de conexão, aguarde a reconexão automática. Após reiniciar o servidor,
abra de novo o atalho para entrar. A credencial é renovada a cada início e
expira após oito horas. Se expirar, encerre e inicie novamente.

Para uma prova adicional, encerre e inicie o servidor entre os minutos 3 e 4.
A pausa deve persistir também nesse caso. Os comandos abaixo partem da raiz do
checkout preparado conforme o [relatório](livia-s2.md).

```sh
./scripts/livia-s2.command parar
./scripts/livia-s2.command abrir
```

Para concluir o teste, use `./scripts/livia-s2.command parar`. O histórico
local permanece no disco. Fechar apenas a aba mantém a aplicação em execução.
