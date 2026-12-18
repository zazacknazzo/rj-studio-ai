# Como recomendar decisões técnicas na Lívia

[Voltar ao guia](README.md)

O proprietário quer conhecer alternativas antes de assumir custos de longo prazo. Priorizar manutenção simples, confiabilidade e uma saída viável. Uma entrega rápida que crie trabalho futuro previsível deve explicitar esse custo antes da escolha.

## Antes de recomendar

Para decisões com impacto duradouro em dados, infraestrutura, fornecedores, segurança, contratos, custos ou operação, apresentar ao proprietário um resumo curto em português antes de consolidar a escolha. Isso também se aplica quando a recomendação for adiar uma mudança.

1. Descrever o problema, evidências, restrições e hipóteses ainda sem validação.
2. Comparar opções viáveis pelos mesmos critérios. Incluir manter a solução atual quando pertinente. Se houver só uma opção viável, explicar as descartadas.
3. Para cada opção indicar tempo de implantação, custo inicial e recorrente, esforço de suporte, limitações, risco de indisponibilidade ou perda de dados, segurança, dependência de fornecedor e custo de saída. Usar faixas ou marcar desconhecido quando faltarem medições.
4. Recomendar uma opção para o piloto e explicar em que condição outra seria melhor. Indicar o que muda em escala. Incluir links para documentação primária ou referências para estudo.
5. Descrever a migração, teste de aceitação, reversão e como preservar alterações feitas após a troca. Para atalhos temporários registrar risco, responsável ou papel, prazo ou gatilho de revisão e caminho de substituição.

## Como executar

Registrar decisões estruturais em ADR e vincular à tarefa. Distinguir proposta, decisão aprovada, implementação e evidência de operação. Reaproveitar decisões explícitas do proprietário. Prosseguir com trabalho autorizado e reversível. Antes de assumir um compromisso externo, custo ou ação irreversível ainda sem autorização, apresentar a escolha necessária. Não transformar decisões triviais em burocracia.

Ao entregar, listar riscos abertos e evidências necessárias para encerrá-los. Se um risco depender de um serviço independente ou do hardware de destino, separar o resultado da simulação da comprovação nesse ambiente.

## Exemplo da S3.5

O proprietário escolheu PostgreSQL. Ainda cabe comparar tabelas compartilhadas com isolamento por empresa, esquemas separados e bancos separados. Para AUD-01, avaliar o que ocorre se o banco e a evidência de autorização voltarem juntos ao passado. A mudança de banco por si só não comprova proteção contra reenvio.
