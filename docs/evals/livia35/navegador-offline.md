# Navegador e API do laboratório

Teste de integração em 20 de dezembro de 2026 no Mac. Código conferido em `cf3d8450552f6998824bed0a760a9329d38c9f64`. Python 3.14.7, Node 26.10.0, Playwright 1.66.1 e Chrome 159.0.8154.112 em modo sem janela, com perfil temporário.

| Área visível | Resultado | Chamadas simuladas Luna | Chamadas simuladas Sol | Erros HTTP ou do navegador |
| --- | --- | ---: | ---: | ---: |
| 1.280 × 800 | Passou | 4 | 1 | 0 |
| 375 × 812 | Passou | 4 | 1 | 0 |

Os números registram a execução sobre a revisão indicada, depois de um ensaio preliminar. Cada tamanho recebeu outro processo e um diretório temporário vazio. A API FastAPI, o JavaScript da interface e a persistência SQLite foram exercitados com Uvicorn em 127.0.0.1 na porta 58766. O provedor foi substituído por `Double.client` de `lab/test_experiment.py`, com `httpx.MockTransport`. O processo Python rejeitou conexões de saída e a página só pôde requisitar a origem do teste. Perfil e credencial sintéticos. O processo terminou, os bancos temporários foram removidos e a porta estava livre ao final.

## O que foi verificado

- Conversa nova V5 com Luna e foco na caixa de texto. Duas linhas no mesmo envio consumiram uma única chamada simulada.
- Boa, Melhorar, edição, motivo, aprovação explícita e recarga. Nova edição retirou a aprovação. Exclusão em outra conversa manteve a conversa ativa. As marcas da edição e do motivo ficaram ausentes das entradas do modelo.
- Par sobre dois turnos preservados, duas chamadas simuladas e doze notas a preencher. A API manteve as versões ocultas até o voto. No papel de proprietário, o teste registrou empate. No papel de fundadora, o teste viu o mesmo par ainda oculto e registrou preferência por A, sem nova geração. A recarga preservou o voto inicial e o painel mostrou a média ponderada esperada.
- Retorno a V4.2, seleção deliberada de Sol, recarga, ramificação do segundo turno com contexto herdado, reprodução ligada ao original e nova ramificação do contexto herdado. Reinício criou outra conversa vazia. Retorno à V5 com Luna.
- PARE em linha isolada bloqueou envio e ramificação mesmo após recarga, sem chamada adicional.

## Como repetir

Colocar `browser_offline.cjs` em `lab/`. Usar o ambiente Python de desenvolvimento e Playwright com Chromium instalado. O argumento opcional `LAB_BROWSER=chrome` escolhe uma instalação existente do Chrome. O script usa a porta 58766 e inicia a própria API de teste. Na raiz do repositório, executar

```sh
PYTHON=.venv/bin/python LAB_BROWSER=chrome node lab/browser_offline.cjs
```

A aprovação aqui é exclusiva do fluxo técnico. Os votos, textos e métricas desse teste são fictícios e não devem integrar resultados humanos nem medições reais de modelos.
