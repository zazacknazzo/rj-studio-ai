# Roteiro de entrega e continuidade

[Voltar ao guia](README.md)

Estes são resultados esperados. Para afirmar que uma etapa foi concluída, indicar branch, SHA, testes e evidências verificáveis. Nenhuma etapa concede por si só autorização para implantação, uso de contas comerciais ou mensagens reais.

| Etapa | Resultado verificável |
| --- | --- |
| S0 · Base local | Comparar branches por histórico, funcionalidades e testes. Escolher uma base reproduzível no Mac, listar lacunas e resolver bloqueios prioritários. Registrar regressões e diferenças desconhecidas. |
| S1 · Experiência | Protótipo navegável com dados sintéticos em celular e desktop. Validar a jornada de assumir, resolver e devolver uma conversa. Pode avançar junto com S0 usando contratos combinados. |
| S2 · Integração | Interface ligada ao núcleo local. Validar conhecimento, personalidade, memória, mensagens agrupadas, áudio quando disponível, falhas e controle humano. Distinguir simulação de integração real. |
| S3 · Empresas e estabilidade | Três empresas fictícias isoladas. Testar módulos, reinício, perda de conexão, fila, replay, prevenção de duplicidade, limites e restauração segura. |
| S4 · Online e piloto | Primeiro homologar em nuvem. Verificar autenticação, canal, instalação da PWA, alertas, backup, recuperação e reversão. Após aprovação explícita, ativar uma empresa por vez com acompanhamento e aceite. |
| S5+ · Evolução | Vender e melhorar em ciclos curtos. Priorizar por impacto observado, custo e demanda. Liberar mudanças gradualmente e medir os efeitos por empresa. |

## Primeiro trabalho de engenharia

1. Ler as instruções da branch de trabalho. Comparar a branch padrão, a linha de continuidade e as branches relevantes de operação e mensagens. A data do último commit sozinha não define a melhor base.
2. Classificar cada capacidade como verificada, parcial, ausente ou desconhecida. Procurar por comportamento e testes mesmo quando um SHA citado em relato anterior não estiver disponível.
3. Verificar especialmente pendências humanas, personalidade, conhecimento fora do código, disponibilidade, áudio, recuperação após restauração e proteção contra reenvio. Reavaliar AUD-01 e AR-02 com evidências atuais.
4. Propor a menor fatia vertical que permita demonstrar o fluxo completo localmente. Seguir o processo de especificação do repositório. Não vincular o desenvolvimento ao acesso ao Acer.

## Passagem de trabalho entre pessoas e agentes

- Confirmar a branch e o SHA remoto. Conferir trabalho local antes de editar. Usar um escritor por branch e separar tarefas paralelas por responsabilidade.
- Ler somente as especificações, decisões e testes relevantes. Se uma decisão anterior conflitar com o piloto, explicitar o conflito e seu escopo antes de alterar contratos.
- Em cada checkpoint registrar objetivo, mudanças, comandos e resultados, limitações, riscos abertos e próxima ação exata. Não depender de caminhos privados ou de um chat anterior para retomar.
- Ao mudar de conta, confirmar que o escritor anterior parou e que a referência publicada contém o checkpoint. Preservar mudanças locais e histórico.
- Atualizar este guia quando a direção de produto mudar. Manter evidências de execução nas entregas correspondentes. Testes locais não comprovam disponibilidade real.
