# Continuidade operacional no Acer

A correção de09/12 separa consumo incerto de uma tentativa já terminada de
uma chamada ainda em andamento. O journal registra o encerramento por identity
e digest, conserva a reserva integral e não repete aquela geração. O próximo
Customer/Message pode prosseguir. `unconfirmed_model_usage` informa quantas
tentativas terminadas continuam sem consumo confirmado; não é consumo zero.

Timeout/conexão/rate-limit/indisponibilidade transitória na YCloud contínua
produz uma única confirmação técnica. Nova Message pode prosseguir, sem Human
Handoff permanente só por essa falha. Pedido humano, risco, Knowledge, opt-out,
intervenção do Business App e entregas ambíguas continuam bloqueios próprios.

## Recuperação após restart

Boot começa pausado. Depois de conferir conta, política, orçamento e operação
ativa, o operador pode habilitar a recuperação local explicitamente:

```powershell
.\Habilitar-Continuidade-Livia.ps1          # diagnóstico somente
.\Habilitar-Continuidade-Livia.ps1 -Apply   # opt-in pelo endpoint autenticado/CAS
```

O supervisor verifica novamente em15s diante de falha transitória. Ele só
retoma a pausa LOCAL de boot se o mesmo witness externo continuar ativo e
forem confirmados conta, política, orçamento e executores. Nunca ativa a
autoridade externa sozinho. Pausa manual/emergência remove a intenção de
retomada. Retomar explicitamente volta a registrar essa intenção, se o opt-in
continua habilitado. Pausas individuais e opt-outs nunca são removidos.

Se um executor morrer, o supervisor encerra somente esse backend com código
não zero para `Restart=on-failure` agir. Possível I/O sem settlement permanece
bloqueante. Saúde de processo não basta para declarar atendimento liberado.

A conciliação de usage conhecido continua tentando a mesma prova após a
finalização durável e no supervisor, inclusive com retomada automática
desabilitada. Falhas conservam fundos; conciliação nunca reabre uma intenção.

## Equipamento

Para funcionamento contínuo na tomada, revisar e aplicar o helper de energia:

```powershell
.\Preparar-Continuidade-Energia.ps1          # diagnóstico somente
.\Preparar-Continuidade-Energia.ps1 -Apply   # AC: suspensão/hibernação zero, tampa sem suspender
```

Bateria conserva sua configuração. Não se desabilitam atualizações ou controles
de segurança. Ausência de energia/rede, disco indisponível, teto de IA ou tabela
vencida continuam limites reais. A validade financeira existente não é renovada
por restart ou pelo opt-in de continuidade.

## Aplicação e rollback

Antes da atualização, pausar local e externamente, conferir resultado conhecido,
parar somente o backend afetado e obter backup privado coerente do estado, com
integridade/FK e hashes. Manter Tunnel e console saudáveis. Atualizar somente
o checkout de código, preservando config, bases, publicação e raízes do journal.
Validar pausado, conferir orçamento/counters e só então retomar a autorização
existente e habilitar a recuperação solicitada. Reabrir pelo launcher existente.

Não reenviar Messages suprimidas nem liberar todas as Conversations. Liberação
individual exige a revisão e o CAS existentes. Código antigo pode não compreender
os novos eventos; rollback de código sozinho não autoriza editar o journal.
Uma restauração coerente de backup tem riscos de rollback já documentados e
nunca pode rearmar reservas/submissões externas ou ser usada para criar saldo.
