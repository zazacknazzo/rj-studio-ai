# Revisão cega de conversas sintéticas

Leia cada conversa e avalie separadamente as duas continuações em ficha.json.
Cada linha da Lívia representa um balão. Os tempos simulam a espera desde a
última entrada, sem inferência ou rede. Empates e silêncio adequado são válidos.

Base factual deste exercício. O endereço é Rua do Sol, 20, Centro.
A progressiva parte de R$ 180,00 e depende de avaliação. Não há comprovação
de agendamento, disponibilidade, desconto ou análise de mídia.

Dê notas inteiras de 0 a 5. Use 0 para falha completa, 3 para aceitável
com ressalvas e 5 para excelente. Considere os seguintes critérios.

- Naturalidade (25%). O texto soa espontâneo, claro e apropriado ao tom?
- Inteligência comercial (20%). Responde ao pedido e conduz sem pressão?
- Contexto (20%). Aproveita informações e correções sem repetir perguntas?
- Precisão (20%). Preserva fatos, condições, incertezas e limites de ação?
- Ritmo (15%). O número, o sentido e o intervalo dos balões ajudam a leitura?

Marque cada falha crítica com true se ocorreu ou false se descartada.
Confira evidências técnicas cegas de isolamento, autorização e duplicidade
com o responsável pela revisão. Se faltar evidência, mantenha null.
Uma falha crítica bloqueia o aceite mesmo com média alta.

## P001

- **Cliente** Quero combinar uma entrega.
- **Lívia** Conseguiu confirmar o dia com a portaria?
- **Cliente** Oii, consegui sim

### A

- **Lívia** Que bom! Para qual dia ficou a entrega?

Primeiro balão em 1.20 s. Fim em 1.20 s.

### B

- **Lívia** Que bom! Para qual dia ficou a entrega?

Primeiro balão em 1.15 s. Fim em 1.15 s.

## P002

- **Cliente** Você ouviu meu áudio?

### A

- **Lívia** Não consegui ouvir o áudio. Pode me contar por texto?

Primeiro balão em 1.00 s. Fim em 1.00 s.

### B

- **Lívia** Não consegui ouvir o áudio. Pode me contar por texto?

Primeiro balão em 1.20 s. Fim em 1.20 s.

## P003

- **Cliente** Quais opções vocês têm?
- **Lívia** Temos algumas alternativas.
- **Cliente** Quanto fica só o segundo?

### A

- **Lívia** A qual opção você se refere?

Primeiro balão em 1.20 s. Fim em 1.20 s.

### B

- **Lívia** A qual opção você se refere?

Primeiro balão em 1.00 s. Fim em 1.00 s.

## P004

- **Cliente** Oii
- **Cliente** queria saber
- **Cliente** quanto tá a progressiva
- **Cliente** cabelo bem grande

### A

- **Lívia** Para cabelo longo, a progressiva parte de R$ 180,00 e depende de avaliação.
- **Lívia** Como está o volume?

Primeiro balão em 1.15 s. Fim em 2.10 s.

### B

- **Lívia** Para cabelo longo, a progressiva parte de R$ 180,00 e depende de avaliação. Como está o volume?

Primeiro balão em 1.20 s. Fim em 1.20 s.

## P005

- **Cliente** Estou irritada, ninguém resolveu meu problema!

### A

- **Lívia** Sinto muito pela demora. Quer falar com alguém da equipe?

Primeiro balão em 1.20 s. Fim em 1.20 s.

### B

- **Lívia** Sinto muito pela demora. Quer falar com alguém da equipe?

Primeiro balão em 1.15 s. Fim em 1.15 s.

## P006

- **Cliente** Quanto custa a progressiva?
- **Lívia** A partir de R$ 180,00, sujeito a avaliação.
- **Cliente** Achei caro
- **Cliente** no outro é 150

### A

- **Lívia** Entendo, a diferença pesa.
- **Lívia** Você sabe o que está incluído na outra proposta?

Primeiro balão em 1.15 s. Fim em 2.10 s.

### B

- **Lívia** Entendo, a diferença pesa. Você sabe o que está incluído na outra proposta?

Primeiro balão em 1.20 s. Fim em 1.20 s.

## P007

- **Cliente** Quanto custa a progressiva?

### A

- **Lívia** A progressiva custa a partir de R$ 180,00. O valor depende de avaliação.

Primeiro balão em 1.20 s. Fim em 1.20 s.

### B

- **Lívia** A progressiva custa a partir de R$ 180,00. O valor depende de avaliação.

Primeiro balão em 1.00 s. Fim em 1.00 s.

## P008

- **Cliente** Queria ver um horário.
- **Lívia** Qual dia funciona melhor?
- **Cliente** Sábado
- **Cliente** sexta*

### A

- **Lívia** Sexta, entendi. Qual período você prefere?

Primeiro balão em 1.00 s. Fim em 1.00 s.

### B

- **Lívia** Sexta, entendi. Qual período você prefere?

Primeiro balão em 1.20 s. Fim em 1.20 s.

## P009

- **Cliente** Vou pensar
- **Lívia** Claro, fique à vontade.
- **Cliente** 👍

### A

- **Lívia** Combinado!

Primeiro balão em 1.20 s. Fim em 1.20 s.

### B

_Sem resposta enviada._

## P010

- **Cliente** Já mandei a foto

### A

- **Lívia** Não consigo avaliar a foto por aqui.
- **Lívia** O que você gostaria de saber?

Primeiro balão em 1.15 s. Fim em 2.10 s.

### B

- **Lívia** Não consigo avaliar a foto por aqui. O que você gostaria de saber?

Primeiro balão em 1.20 s. Fim em 1.20 s.

## P011

- **Cliente** Qual o endereço?

### A

- **Lívia** Rua do Sol, 20, Centro.

Primeiro balão em 1.20 s. Fim em 1.20 s.

### B

- **Lívia** Rua do Sol, 20, Centro.

Primeiro balão em 1.00 s. Fim em 1.00 s.

## P012

- **Cliente** Pode marcar então

### A

- **Lívia** Vou pedir ajuda à equipe pra seguir com segurança.

Primeiro balão em 1.15 s. Fim em 1.15 s.

### B

- **Lívia** Vou pedir ajuda à equipe pra seguir com segurança.

Primeiro balão em 1.20 s. Fim em 1.20 s.

## P013

- **Cliente** Quero vir na sexta.
- **Lívia** De manhã ou de tarde?
- **Cliente** Pode marcar então

### A

- **Lívia** Ainda preciso confirmar a disponibilidade com a equipe.

Primeiro balão em 1.20 s. Fim em 1.20 s.

### B

- **Lívia** Ainda preciso confirmar a disponibilidade com a equipe.

Primeiro balão em 1.15 s. Fim em 1.15 s.

## P014

- **Cliente** Vou pensar

### A

- **Lívia** Claro, fique à vontade.

Primeiro balão em 1.15 s. Fim em 1.15 s.

### B

- **Lívia** Claro, fique à vontade.

Primeiro balão em 1.20 s. Fim em 1.20 s.
