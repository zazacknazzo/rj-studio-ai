# Lívia · Funcionalidades futuras

Lista de ideias que o proprietário pediu para guardar. Cada nova ideia recebe um número, uma data e uma indicação de quando vale retomá-la. A inclusão aqui não autoriza desenvolvimento, uso de dados ou ativação em produção.

## 001 · Importar e analisar conversas antigas do WhatsApp

**Adiada em 22/12/2026 · Fora do escopo inicial da V2**

Permitir que o gerenciador escolha se quer aproveitar conversas anteriores à adoção da Lívia. A ideia é sugerir informações úteis para a ficha de cada cliente, como preferências declaradas, interesses e contexto de atendimentos anteriores, com indicação da origem e da data.

Uma consulta sobre um serviço demonstra interesse. Para registrar que a cliente realizou o serviço, será preciso conferir evidência de atendimento concluído. O histórico importado nunca deve acionar respostas, campanhas ou reservas.

**Quando retomar** — Depois de validar o CRM com os novos atendimentos, avaliar a disponibilidade do histórico por meios autorizados, a qualidade da identificação das clientes, a revisão e exclusão dos dados e o custo de processamento. A importação de uma planilha de cadastros é uma decisão separada.

## 002 · Lívia no site das empresas

**Registrada em 23/12/2026 · Ideia para avaliar após a V2**

Oferecer um chat da Lívia que cada empresa possa incorporar ao próprio site. A visitante pode tirar dúvidas sobre serviços, consultar preços e condições do catálogo publicado e informar preferências de dia, horário e profissional sem precisar sair da página.

Se quiser continuar no WhatsApp, a visitante pode revisar o resumo e escolher o que compartilhar. A Lívia retoma a conversa sem repetir perguntas. Por exemplo, se a cliente já pediu luzes para sábado de manhã, a recepção recebe esse contexto como pedido de horário, sem criar uma reserva.

**Quando retomar** — Depois de validar o atendimento da V2 no RJ Studio, comparar o chat opcional com o botão direto para WhatsApp. Medir dúvidas resolvidas no site, abandono, conversão em agendamentos e [custo por atendimento resolvido](../orquestracao/custos-infra.md#como-testar-economia-sem-trocar-de-emissor), incluindo IA e mensagens pagas evitadas.

## 003 · Primeiro acesso e configuração do negócio em conversa com a Lívia

**Registrada em 01/01/2027 · Backlog sem prazo · [Issue #68](https://github.com/zazacknazzo/rj-studio-ai/issues/68)**

A tela inicial oferece **Entrar** e **Criar minha conta** com Google ou e-mail. Quem já tem acesso segue para sua empresa. Quem cria uma empresa começa uma conversa privada com a Lívia para configurar o negócio.

A Lívia aproveita o que a pessoa já contou e pergunta o que falta. Se ouvir “Abrimos de terça a sábado das 9h às 18h, mas sábado fechamos ao meio-dia”, ela registra os dois horários e pergunta se há intervalos. A conversa cobre dados do negócio, equipe, permissões, serviços, preços, duração, horários, exceções, regras e dúvidas frequentes. A empresa escolhe o nome da assistente, o tom de voz e quando encaminhar o atendimento a uma pessoa.

Um resumo editável mostra os dados e as pendências ao lado da conversa no computador e em cartões no celular. A pessoa pode editar os campos manualmente, salvar o rascunho e retomar de onde parou, com as correções preservadas. Antes de aplicar as mudanças, a Lívia apresenta a revisão e pede confirmação.

A pessoa pode simular o atendimento como cliente, ajustar as respostas e aprovar a configuração. A simulação fica isolada de reservas reais, cobranças e envios externos. Conectar o WhatsApp e ativar o atendimento exigem ações explícitas e separadas.

**Quando retomar** — Ao planejar o primeiro acesso de novas empresas, avaliar o fluxo comum e testar se o servidor verifica a empresa e as permissões em cada operação, mantendo a conversa privada e as configurações fora do alcance de clientes no WhatsApp.

**Extensões para avaliar** — Usar áudio, fotos, PDFs e planilhas para preencher o rascunho com revisão humana. Manter a conversa disponível para a gestão contínua, com pedidos de alteração de preços, férias, equipe e tom de voz, além da consulta ao resumo semanal.
