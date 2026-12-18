# Lívia S3 · isolamento local e estabilidade

Ordem aprovada [#24](https://github.com/zazacknazzo/rj-studio-ai/issues/24).
A exceção do [guia](https://github.com/zazacknazzo/rj-studio-ai/tree/fb17f4e/docs/piloto)
antecipa apenas isolamento e configuração do piloto. AGENTS e a arquitetura histórica
mantêm V0–V6 monoempresa. Manter S2 em 4183 e composição separada em 4184.

## Contrato e mapa de dependências

- CP0. Reproduzir tests/test_livia_local.py antes de editar. ADR 0033.
- CP1. Substituir o ticket único, operador constante e lease de __init__ por
  associação local com validade, papéis e diretório privado. Resolver canal
  em registro fechado. Negar escopo forjado, expirado ou sem vínculo em cada rota.
  Em app.js e integrated.js limpar snapshot, diálogo, rascunhos, hash, aviso,
  contador, sessão e resultados em voo ao sair ou trocar de identidade.
- CP2. CHANNEL, CUSTOMER, Capture, Pump.model.last_request e Profile de S2
  assumem um par. Ligar canal e telefone fictício ao store, perfil e executor.
  VersionedContext e institution (ContextVar) por execução. Não compartilhar
  lock, cache mutável, fila, consumo, PAUSA, artefato ou chave de operação.
  Verificar em A/B/C o mesmo telefone e operação, segundo contato, histórico,
  revisão, intervenção, tom A, horário B, reversão, capacidade exclusiva e quota.
  Preservar seis telas de leitura e controle e a prévia estática.
- CP3. Usar bases descartáveis, pausar durante inferência, atrasar entrada,
  concorrer e repetir, perder confirmação, conexão e escrita, simular timeout,
  recuperar fila válida e recusar restore sem evidência atual. Nunca repetir
  unknown. Medir tempo de aceite, CPU, RSS, erros e vazão local. ADR 0021/0026.
- CP4. Provar controles positivos e negativos API, executor e Chrome simultâneo
  desktop/móvel, inclusive após reinício. Rodar regressões Mac e Linux offline
  com prlimit, checks, revisões externas à implementação e corrigir achados.
  Entregar acessos privados, roteiro, relatório e pareceres separados.

Somente Mac, simulação em memória e dados genéricos. Sem Acer, ativação,
contas comerciais, tráfego real, deploy, merge, S2.5 ou S4. Aguardar auditoria.
