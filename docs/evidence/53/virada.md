# Virada e volta da agenda em homologação

O Salon Soft permanece oficial. A prova usa uma lista manual fictícia no lugar da origem. A Agenda da Lívia recebe comandos autenticados em PostgreSQL pela API de equipe. Não há conector, formato de arquivo presumido, servidor público, IA, envio ou alteração de agenda real.

## Repetir a prova

Em um cluster descartável preparado conforme [acesso e restauração](acesso.md), executar na raiz do repositório.

```sh
LIVIA_PG_PORT=56653 LIVIA_PG_TEST=1 .venv/bin/python -m pytest -s tests/test_agenda_transition53.py
```

O [ensaio](../../../checks/livia/transition53.py) substitui os identificadores da lista fictícia pelos IDs de profissionais, serviços e clientes já conferidos. O calendário não tenta casar pessoas por palavras ou telefone. Uma chave estável por registro e revisão permite obter o identificador de destino do recibo, inclusive ao descartar o mapa local e repetir os comandos. A prova é restrita ao conjunto sintético e a uma única rodada de alterações entre leituras. Não importar dados do salão por esse caminho.

## O que foi confrontado

1. **Origem oficial.** Visita de duas etapas com sinal informado de R$ 25,00, segunda visita e bloqueio. Uma referência duplicada ou duas referências com conteúdo igual barraram a carga. A repetição após limpar o mapa de identificadores preservou os três registros. A equipe recebeu conflito ao tentar escrever no destino enquanto a origem estava aberta.
2. **Conferência final.** A visita composta mudou de horário, a simples foi cancelada e entrou uma nova visita de unhas. A ausência de uma linha não autorizou cancelamento. A troca de autoridade antes da pausa e a liberação com diferenças foram recusadas. A repetição da carga e das mudanças deixou seis recibos de importação, três visitas e um bloqueio.
3. **Contraprovas.** Mesmo com as contagens certas, retirar a nota do sinal ou diminuir em dez minutos a segunda etapa impediu a virada. O comparador exige identidade, dia, ordem, profissionais, serviços, minutos inicial e final, preço de cada item, situação e nota iguais, além de totais por profissional e situação.
4. **Uma escrita.** A prova fechou a origem antes de liberar a Agenda da Lívia. A tentativa de lançar na origem falhou. Na nova agenda houve uma marcação com sinal informado de R$ 10,00, uma remarcação e um bloqueio. Os sinais foram confrontados nas notas de visita. Não houve processamento financeiro ou conferência bancária.
5. **Volta.** Ambas pausadas. A tentativa de voltar com a lista defasada falhou. A lista relida mostrou três diferenças. A aplicação dessas mudanças na origem fictícia preservou o cancelamento anterior. Reaplicar deu zero diferenças. A prova só reabriu a origem depois da igualdade dos seis registros. A nova agenda voltou a recusar gravações.

| Profissional fictícia | Minutos reservados ao final | Minutos cancelados | Minutos de bloqueio |
| --- | ---: | ---: | ---: |
| Ada | 90 | 45 | 30 |
| Lia | 60 | 0 | 45 |

## Antes de qualquer mudança real

- O proprietário precisa autorizar outra janela, nomear responsável e suplente, definir cobertura e presenciar com a equipe a entrada por contas individuais em produção. Confirmar como o salão consegue extrair ou conferir manualmente as visitas futuras e alterações recentes. Incluir fuso, intervalos, encaixes, sinais, créditos e casos de homônimos. Registrar divergências e resolver cada uma com autoria.
- O executor prepara a cópia com acesso individual conferido. A recepção faz a segunda leitura por dia e profissional e confere os comprovantes financeiros separadamente. Onde faltarem dados ou vínculo unívoco, manter a origem e pedir revisão. O ensaio não resolve o formato real, a exportação ou a contabilidade.
- Suspender todas as entradas da origem antes da leitura final, inclusive lançamentos em outros dispositivos. Preservar cópia recuperável. Conferir as mudanças desde a primeira leitura, repetir o inventário e manter as duas agendas fechadas com qualquer diferença. Só o responsável pode liberar o novo destino depois de atestar que a origem continua bloqueada e que a equipe consegue trabalhar. Manter o atendimento automático desligado até decisão independente.
- Para voltar, fechar o novo destino, confrontar cada alteração posterior ao corte com a origem preservada e conferir recibos antes de aplicar uma vez. Verificar novamente todas as diferenças e reabrir somente a origem. Se não for possível determinar o que foi escrito ou entregue, preservar ambos os históricos para conciliação e manter cobertura manual sem duplicar contatos.
- Neste teste, o controle de escrita da origem vive em memória e a carga de manutenção ocorre em um único cliente isolado, sem outro acesso. A aprovação humana e o bloqueio efetivo do produto externo em todos os dispositivos continuam indispensáveis. A prova não demonstra uma trava distribuída ou recuperação do produto externo após queda.
