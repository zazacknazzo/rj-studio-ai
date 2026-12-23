# 0044 · Memória no atendimento da Lívia

Em [#47](https://github.com/zazacknazzo/rj-studio-ai/issues/47), a unidade de
memória é a pessoa atendida, identificada pela ficha da [Agenda](0043-agenda.md).
A consulta parte do banco dedicado à empresa e do vínculo explícito da conversa.
No painel, a sessão e o papel de gerência ficam fixados até o final da operação.
A busca não cruza telefones, nomes, pessoas, perfis ou empresas. A instalação
continua exclusiva de homologação com captura local. AUD-01 e AR-02 permanecem.

## O que entra na conversa

- A entrada registra declarações claras por regras locais, sem chamada de modelo.
  A extração ocorre em um savepoint no mesmo recebimento. Ela considera a autora,
  a ordem, o horário, o fragmento imediatamente anterior e a configuração dos campos.
  Declarações incertas, sensíveis reconhecidas ou referentes a terceiros ficam de fora.
  Há risco residual de omissões e interpretações erradas. A equipe revisa a origem
  na ficha. A recusa suspende novas perguntas opcionais nessa ficha.
- A memória estruturada informa o que já foi dito. A busca de episódios exige uma
  visita finalizada da própria pessoa, inclusive quando a pergunta é sobre um evento.
  Um orçamento, agendamento ou lembrete não prova execução. Preço e duração atuais
  dependem do catálogo publicado. Vaga e reserva dependem da consulta e do recibo
  da Agenda. A memória não concede autorização de escrita.
- O contexto de atendimento leva até dez campos aplicáveis, três preferências
  ou condições vigentes e, em uma referência histórica inequívoca, detalhes
  verificados da visita. A conversa atual prevalece. Com mais de uma visita
  plausível, a Lívia deve esclarecer. [Luna 1](0042-livia-c.md) recebe os dados
  em uma mensagem separada das instruções. Luna 2 verifica afirmações factuais.
  O software confere vínculos e revisões antes de liberar a resposta. O texto livre
  de anotações, resumo interno, dados restritos e hipóteses fica fora do modelo.
- A versão da memória invalida a sugestão correspondente. A revisão da pessoa e
  a autorização da oferta na Agenda permanecem independentes de uma atualização
  de memória sem relação com o horário. A memória pode ser corrigida, desativada,
  restrita ou apagada sem alterar a história das visitas.

## Recuperação e custo

| Alternativa | Implantação e dependências | Manutenção e saída |
| --- | --- | --- |
| Só busca textual | PostgreSQL existente, custo de infraestrutura marginal | Pouco trabalho operacional. Perde consultas sem palavras em comum. Serve como contingência. |
| Vetorização remota | Nova autorização de dados, serviço, orçamento e disponibilidade | Custos por volume ainda desconhecidos. Exigiria rastrear retenção no provedor e reindexar ao sair. |
| MiniLM local, PostgreSQL e pgvector | Opção adotada. Cerca de 135 MB de arquivos do modelo e tokenizador. CPU e memória locais, nenhuma tarifa por inferência. | Fixar versões e testar por arquitetura. Atualizações exigem reavaliar limiares e reconstruir vetores. A saída preserva fatos e índice textual. |

O modelo [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
é publicado sob Apache 2.0. A [conversão ONNX da Xenova](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/tree/2c4055b12046f11709e9df2c122e59ffbdc2f900)
é baixada separadamente, sem credenciais. As somas SHA-256 correspondem aos
[metadados públicos dos arquivos LFS](https://huggingface.co/api/models/Xenova/paraphrase-multilingual-MiniLM-L12-v2/revision/2c4055b12046f11709e9df2c122e59ffbdc2f900?blobs=true).
Não versionar os binários. [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE)
usa MIT. Para distribuir uma instalação, preservar os avisos de cada componente,
incluindo a [licença do pgvector](https://github.com/pgvector/pgvector/blob/v0.8.2/LICENSE).
Esta homologação não concede autorização comercial nem de redistribuição.

A [implementação](../../src/rj_studio_ai/livia_pg/memory.py) combina o texto em
português com distância cosseno exata em 384 dimensões. A consulta restringe os
candidatos antes de ordenar. A [fusão de posições recíprocas](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)
usa k=10, limite de oito em cada lista, similaridade mínima de 0,34 na lista
vetorial e pequenos ajustes por atualidade e origem. Voltam até três resultados.
Esses limites foram ajustados em uma [amostra pequena](../evals/V2/README.md).
O tamanho por pessoa favorece a busca exata. Para volumes maiores, medir latência,
filtragem e cobertura antes de trocar por um índice aproximado.

O modelo opera com até 128 tokens por entrada, dois threads de CPU por sessão
e sem cache de consultas. A extração não aguarda embeddings. A carga da cópia e
as consultas complementam o índice, até oito entradas pendentes da pessoa por
consulta. A versão e a autorização são conferidas novamente na gravação. Se
faltarem os arquivos ou a extensão, permanece a busca textual. A ficha indica
a indisponibilidade. O primeiro carregamento pode ser mais lento. A tabela
memory_usage soma execuções, falhas, milissegundos e custo externo por finalidade,
sem guardar consultas ou trechos. Não houve aumento do limite da conversa.

## Retenção, atualização e reversão

1. Em homologação, restringir o PostgreSQL à cópia privada e instalar o pacote
   pgvector antes de iniciar. Somente o provisionador cria a extensão. A migração
   adiciona tabelas, índices e colunas sem tocar no digest de schema001.sql.
   Não importar conversas anteriores. A suíte mede a leitura dos mesmos registros
   pela base da Agenda depois de duas aplicações das migrações novas.
2. A validade dos campos obedece à configuração com teto de 730 dias para memória
   automática. Preferências extraídas duram até 365 dias, condições transitórias
   até sete e episódios até 730. A expiração bloqueia leitura e indexação de imediato.
   No próximo acesso de revisão ou processamento da ficha, limpar o texto expirado
   e o vetor. Não há prazo de remoção física em mídia ou backups nessa cópia.
3. A exclusão remove o texto derivado e o vetor na mesma transação. Permanecem
   o marcador sem conteúdo, o vínculo técnico da fonte e o controle de recebimento
   para impedir reprocessamento. A alteração manual prevalece sobre novos cálculos.
   A janela de diálogo omite as mensagens antigas afetadas. A fonte original,
   respostas já enviadas, registros financeiros, diagnósticos e comprovantes têm
   ciclos próprios. Não prometer apagamento desses registros por essa operação.
4. Para reconstruir na cópia sintética parada, manter juntos arquivos privados,
   testemunha e banco. Reinstalar o modelo validado e executar os comandos abaixo
   na raiz do projeto. Usar a porta do PostgreSQL dessa cópia. O script não inicia
   o servidor nem a entrega. O índice textual gerado acompanha cada alteração.
5. Para reverter, encerrar somente a cópia #47, manter seu volume e testemunha e
   reabrir a cópia separada da Agenda #46. Não remover tabelas ativas, restaurar
   saldos ou recuar contadores. Mudanças posteriores nas fichas e visitas exigem
   conciliação antes de eventual uso em outra instalação.

```bash
.venv/bin/python -m pip install -r requirements/memory.txt
.venv/bin/python scripts/livia_memory_model.py
LIVIA_PG_PORT=56448 .venv/bin/python scripts/livia_memory_rebuild.py
```
