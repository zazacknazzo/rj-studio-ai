# Continuidade supervisionada da Lívia

Estado desta entrega: opção persistente local preparada, sem autorização ou
ativação concedida pela implantação. O diagnóstico do console não libera envios.
Backend disponível, ingresso pronto, WhatsApp conectado e saída autorizada são
estados distintos. O console mostra bloqueios observados e consumo desconhecido
como não verificado, sem substituir falhas por zeros.

## Limites atuais

A composição local, sem política persistente explicitamente aprovada, mantém
os limites anteriores de `WahaSafetyJournal` e
`LocalTestAuthority`: 20 chamadas e 20 intenções acumuladas, 500 mil tokens e
US$ 1 de reserva, com janela de até 60 minutos explicitamente autorizada.
Reinício, reconexão, troca de modo e publicação não zeram consumo nem renovam
prazo. Emergência revoga a janela. O valor financeiro é reserva conservadora
pela tabela versionada do projeto, sem reconciliação com faturamento OpenAI.
Saldo positivo não autoriza geração cujo tamanho exceda o saldo restante.

## Autorizar a opção persistente local

No diálogo de ativação, selecionar **Persistente local com tetos acumulados**,
conferir a conta comercial e preencher os tetos ABSOLUTOS de todo o histórico.
Os valores sugeridos são 100 chamadas, 1 milhão de tokens reservados, US$ 5 de
reserva e 100 intenções; são sugestões, nunca autorização automática. O consumo
anterior já ocupa esses limites. Aceitar expressamente o risco de restauração
conjunta e clicar **Autorizar política e manter pausada**. Somente então usar
**Retomar autorização vigente**, após revalidar a identidade. Não é necessário
novo QR quando a sessão permanece funcional.

Os máximos técnicos são 200 chamadas, 5 milhões de tokens, US$ 20 reservados e
200 intenções no histórico inteiro. Nenhum período diário/mensal zera contadores.
Tetos menores que consumo já acumulado, valores booleanos, fracionários nos
campos inteiros e valores acima dos máximos são recusados. Mudar um teto exige
nova autorização explícita. Ao atingir 200 intenções, este ledger de snapshots
precisa de evolução de armazenamento; não apagar registros para reabrir saldo.

A política tem versão, ID, conta, audiência, escopo, tetos e aceite registrados
no journal HMAC e no ledger pelo mesmo `advance` ancorado. O scope original
continua intacto: a entrada de política é a alteração explícita e versionada
dos tetos antigos nele descritos. Consumo e deduplicação permanecem acumulados.
Uma falha entre ledger e journal bloqueia a operação, sem recriar autorização.

Essa política não tem expiração horária. Cada tentativa conserva grant de até
120 segundos, vinculado à política e consumível uma vez. Boot/restart conserva
política e consumo, mas começa pausado. Pausa normal permite retomar a política
vigente; emergência a revoga no journal/ledger. Uma retomada antiga não remove
essa revogação; nova autorização explícita cria outra política sem apagar uso.
Mudança de conta/modo não herda a política. Ações administrativas verificam
escopo, origem/CSRF e revisões dos controles para negar confirmações obsoletas.

Pausa global e individual, handoff, opt-out, identidade e resultado desconhecido
continuam sendo controles independentes. Não reenviar uma tentativa ambígua.
Reconciliação exige a confirmação causal original e evidência real do provedor;
um GET com mensagem manual idêntica não prova que aquela tentativa foi aceita.
Um envio já em trânsito pode concluir depois de pausa ou emergência.

## Requisitos para independência e maior escala

- Autoridade e testemunha com custódia independente, atuais e verificadas no
  ambiente de destino. A composição local persistente não é B3 independente.
- Integração da factory estrita B3 ao console, sem delegação ao store genérico
  permissivo; nenhuma sobreposição de provedores respondendo ao mesmo inbound.
- Inventário externo escalável com tombstones/deduplicação e revogações
  preservados. O Worker atual libera uma intenção por vez, tem teto de 20 e
  transporta snapshots completos com limites de resposta de 16/32 KiB.
  Remover o teto ou ampliar o prazo sozinho não implementa continuidade segura.
- Ensaios no ambiente de destino para kill, indisponibilidade, duplicatas,
  prazo, orçamento, restore, crash e reconciliação; distinguir submissão,
  aceitação do provedor e entrega no aparelho.

## Dependência externa e risco residual

AUD-01/AR-02 permanecem abertos. A restauração conjunta de banco, journal,
ledger e testemunha locais pode perder consumo, revogações e submissões.
O proprietário informou nesta continuidade que não existe custodiante
independente e dispensou providenciá-lo nesta etapa. Essa decisão não comprova
proteção contra restauração conjunta nem fecha os gates.

O [ADR 0023](../decisions/0023-cloudflare-waha-authority-and-independent-witness.md)
e o [runbook B3](../runbooks/B3-CLOUDFLARE.md) exigem outra conta e administrador,
credenciais de deploy/recuperação e backups independentes, ou serviço equivalente
com CAS durável e custódia verificável. Outra conta sob a mesma recuperação
não basta. A implementação verifica contas distintas e assinaturas; isso não
prova separação administrativa humana. IAM e custódia não foram validados
por este diagnóstico.

Uma autorização operacional precisa apresentar escopo, limites e risco residual
concretos. A exceção temporária do ADR 0024 não se converte automaticamente em
autorização persistente. Preparar a interface ou publicar código não equivale
a clicar o aceite, ativar o ambiente ou comprovar entrega real.
