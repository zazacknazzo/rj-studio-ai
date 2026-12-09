# Corrigir interrupções técnicas sem perder controles comerciais

Status: done

Spec aprovada no contexto do pedido do proprietário:
`docs/specs/LIVIA-CONTINUITY.md`. Branch exclusiva deste chat:
`codex/livia-continuity-20261209`.

Critérios: timeout não paralisa novas gerações; reserva incerta integral;
mesmo inbound nunca é rearmado; nenhuma retirada de pausa humana/opt-out;
conciliação posterior à finalização; opt-in revogável para recuperação local;
ajustes AC propostos; testes offline e observação real separada da entrega.

## Comments

- Diagnóstico e rodadas de teste em `docs/handoffs/LIVIA-CONTINUITY.md`.
- Confirmar recorte final antes de aplicação e preservar evidência da instalação.
- Código c54d8bc validado (66 locais;2873 no CI), aplicado e observado ativo.
  Backup, comparação de37 tabelas, orçamento, controles humanos e energia
  documentados no handoff. Liberação individual do contato de teste aguarda
  decisão explícita; não faz parte da retirada da trava global já concluída.
