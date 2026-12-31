# 0057 · Isolamento entre instalações do piloto

Proposta para #26. O piloto da segunda empresa começa com uma demonstração
local. Esta proposta não aprova infraestrutura, migração ou novos gastos.

## Problema

O canal da Agenda pressupõe serviços, profissionais e reservas. Um estúdio
audiovisual precisa organizar mudanças de escopo, contatos e aprovações por
projeto. Uma mesma pessoa pode participar de duas campanhas. O remetente
identifica o contato no canal, nunca o projeto por conta própria.

## Alternativas

| Caminho | Tempo e custo | Rotina e privacidade | Falha e saída |
| --- | --- | --- | --- |
| Demonstração offline | Imediato, sem serviço adicional | Exemplos fictícios e coleta local, sem integração | Perder a aba perde notas ainda não exportadas. Guardar a ata permite encerrar a experiência. |
| Uma instalação por empresa | Reaproveita o pacote e exige provisionamento e ensaio por empresa. Infra e IA dependem da carga medida. | Banco, domínio, canal, autoridade, credenciais, cópia e restauração separados. Mais atualizações e monitoramento. | Uma máquina compartilhada ainda concentra indisponibilidade e acesso administrativo. Transferir uma instalação inteira em pausa preserva seu histórico. |
| Tabelas compartilhadas | Prazo maior e custo de migração ainda desconhecido. Pode reduzir trabalho recorrente em escala. | Exige propriedade por empresa em cada associação, unicidade, recibo, fila, tarefa e consulta. Exige testes de autorização em todas as rotas. | Uma omissão pode expor duas operações. Restaurar só uma empresa e desfazer uma migração passam a exigir ferramentas específicas. |

Para validar o segundo contrato, manter um código comum com perfis de negócio
distintos e instalações separadas. A agência poderá emitir rascunhos de briefing
e pedidos de revisão. Sua lista de ações deve excluir reservas, orçamento final
e aprovações automáticas. O perfil deve vir da instalação verificada pelo servidor.
O protótipo atual apenas simula essas ações no navegador.

A opção por instalações separadas conserva a dependência do canal e da
autoridade já usados. Provar restauração e entrega sem duplicação antes de
substituir fornecedores. Reavaliar banco compartilhado no V7, quando medições
de custo, capacidade e tempo de manutenção justificarem a migração.

## O que já pode ser provado

O comando abaixo lê somente um inventário local em JSON pela entrada padrão.
Usar uma lista de dois ou mais objetos no formato de
[exemplo sintético](../../checks/livia/instalacoes-exemplo.json). Fornecer nomes de
recurso inequívocos, caminhos canônicos e identificadores opacos com 64 dígitos
hexadecimais para canal, autoridade e conjunto de credenciais. Não usar valores
de segredos, números de telefone ou dados de clientes.

```sh
PYTHONPATH=src python -m rj_studio_ai.livia_pg.installation_plan < checks/livia/instalacoes-exemplo.json
```

O verificador detecta conflitos declarados. Ele não resolve links simbólicos,
DNS ou aliases de recursos, nem comprova as permissões reais. Para produção,
o operador deve confrontar o plano com volumes, bancos, papéis, chaves,
destinos de cópia e limites reais. Medir carga conjunta e restauração em
Linux antes de autorizar duas instalações no mesmo host.

## Aceite e reversão

Em duas bases fictícias, repetir IDs de conversa e projeto e tentar cruzar
sessões, códigos de recuperação, tarefas, cópias e eventos. Exigir recusa ou
isolamento completo. Exercitar pausa e restauração de uma instância enquanto
a outra continua recebendo. Confirmar que a conversa aprovada do salão se
mantém. A simulação de inventário cobre apenas a primeira etapa dessa prova.

Na troca, impedir dois escritores, pausar o canal escolhido, reconciliar
recibos e custos e conferir uma cópia atualizada em ambiente isolado. Em
caso de retorno, manter o estado mais novo, inclusive as revisões posteriores
ao corte, e voltar o executável somente se for compatível. Caso contrário,
manter a pausa e migrar o estado verificado. Nunca reativar pelo backup.

Fontes do projeto consultadas em 30/12/2026 — [isolamento](0033-livia-local-isolation.md),
[autoridade por instalação](0038-livia-installation.md),
[atendimento integrado](0055-atendimento-integrado.md),
[regras do canal](../../src/rj_studio_ai/livia_pg/gateway.py) e
[D89](https://github.com/zazacknazzo/rj-studio-ai/blob/b0e43d73101f307ef0ba6883b0720e9dbcc876cc/docs/orquestracao/nuvits-saloes-d89.md).
