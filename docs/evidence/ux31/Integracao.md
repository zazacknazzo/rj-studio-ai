# Consolidação da Lívia na main

[CP4 e reversão](CP4.md) · [Execução integrada](cp4/integrada.json) · [Inventário](cp4/arquivos.tsv) · [Contagem e digest do diff](cp4/escopo.json) · [Registro de publicação](https://github.com/zazacknazzo/rj-studio-ai/issues/31)

## Histórico e abrangência

A main af1c9eb862a4180ca6b9e537349e4f8abaa2bb29 é ancestral da base integrada 141cb34a961dac3cbc83e7f3c4388025a536643a. Os 303 commits iniciais abrangiam 289 da base e 14 da recepção. O CP4 e o merge da #31 elevaram o total para 305, incluindo cinco merges. Nenhum commit exclusivo da linha comercial c970012 foi incorporado. As linhas anteriores de mensageria, Acer e piloto já faziam parte da base autorizada. Não houve importação de branches adicionais.

Antes deste registro, 771 arquivos novos e 27 modificados, sem exclusão. O inventário cobre os 798 arquivos da diferença, com modo, adições, remoções e objeto Git conferido contra o arquivo local. O digest usa git diff --binary --no-ext-diff entre as duas pontas acima. A auditoria combinou inspeção automatizada do conjunto inteiro, revisão dirigida dos trechos críticos e testes. Não houve leitura humana linha a linha dos 134.644 acréscimos.

## Evidências de decisão

- Na árvore integrada foram aprovados novamente 2.923 testes Linux isolados, 8 do módulo que exige psycopg no Mac, 76 PostgreSQL, 1 de restauração, 31 Node e 20 de integração local. Chromium repetiu a prévia e as cinco jornadas da caixa, incluindo 12 avaliações com axe. O ensaio de reversão do merge na base reproduziu exatamente o primeiro pai. A branch não precisou de resolução de conflitos.
- As 313 fontes Python do diff passaram pela análise sintática. Executados Ruff, verificação de formato, compilação, pip check e controles de rede das suítes. Conferida sintaxe de 32 arquivos JavaScript, scripts shell e YAML de cinco composições e do workflow. Os lançadores Windows não foram executados.
- Revisão dirigida de configuração, assinatura de entrada, retenção, migrações 0003 a 0028, esquema PostgreSQL, tentativas de entrega e quarentena. A presença das migrações no Git não as aplica à instalação existente. A importação sintética desliga e restaura gatilhos na transação de corte. Os comandos de exclusão localizados nos ensaios se referem a bancos descartáveis. Os usos de exec no Worker conferidos são chamadas à API SQL local.
- Acesso da caixa vinculado à empresa e ao perfil, autorização do canal restrito, destinatário único, revisão, plano, orçamento, interrupção e testemunha continuam exigidos nos caminhos aplicáveis. O painel Compose publica somente em loopback. O gateway aceita conexões em todas as interfaces no modo restrito. Revisar exposição antes de qualquer execução fora da topologia isolada. A política de script inline observada pertence à prévia estática. A caixa integrada carrega módulos locais.
- GitHub sem hooks do repositório, ambientes, implantações registradas ou Pages na consulta anterior. O único workflow versionado tem lista explícita de branches para push que exclui os três destinos. Nenhuma configuração de infraestrutura foi alterada. Não houve execução de deploy ou chamadas pagas.
- Gitleaks 8.30.1 examinou os 300 commits sem merge do intervalo original. Os três alertas históricos coincidem em caminho, regra, linha e conteúdo da linha com o conjunto conhecido. A árvore exportada confere também os hashes integrais exigidos por scripts/check_gitleaks_report.py. O intervalo da CI desde f1496be passou sem alertas. Não foram acrescentadas exceções. Os dois arquivos .env rastreados são exemplos com campos fictícios ou vazios.
- O diff integral apresentou seis linhas vazias finais e um espaço excedente herdados em cinco documentos e um lançador. Foram removidos neste registro. Conferido diff vazio ao desconsiderar apenas fim de linha e linhas vazias nesses seis arquivos. O lançador perdeu somente um LF final. As demais mudanças deste registro são evidências e continuidade.

## Riscos e saída

A aprovação cobre a integração Git. AUD-01 aberto e AR-02 restrito. Não autoriza promoção, tráfego, corte de banco, atualização de máquinas ou alteração de permissões. O histórico contém integrações externas que exigem validação própria antes da ativação. A análise não certifica comportamento em hardware físico, desempenho em produção, acessibilidade assistiva completa ou ausência de toda falha.

No caso de regressão, aplicar o [roteiro do CP4](CP4.md) em branch de reversão sobre a main vigente, conferir o primeiro pai e preservar alterações posteriores. A reversão de código não representa uma restauração dos dados. Comprovar o resultado no clone descartável e registrar a SHA publicada na #31.

## Conferência final

A triagem por OCR local cobriu 78 PNGs sintéticos. Seis sinais numéricos na lista de contatos correspondem à leitura conjunta de seis rótulos de dois dígitos. Nenhum indício de credencial nos padrões verificados. O OCR é auxiliar e pode deixar de reconhecer texto.

Após limpar espaços, repetidos 137 testes de continuidade Acer, autenticação Telnyx e guarda de testes externos com rede bloqueada em 3,76 s. Repetidos também os três casos de inbox e controles com PostgreSQL descartável em 23,03 s. Esses resultados são subconjuntos da regressão, sem adição ao total.
