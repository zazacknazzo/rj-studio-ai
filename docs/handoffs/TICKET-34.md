# Piloto supervisionado · #34

## CP0

Origem https://github.com/zazacknazzo/rj-studio-ai.git. Worktree exclusivo codex/livia-piloto-rj a partir da [#33 corrigida](TICKET-33.md) 850dd1492c0a853fb0e6e919a930df407edc198d. main 40025304d478bce94c3d2620663c48c39428d876 com #28 a0bee62 e #31 a0b52eb e 5a397a5 após CP4 a6b5e9a. Conferidos históricos, issues e reproduzido test_manual_reply em PG exclusivo. Ensaio merge-tree isolado da #33 gerou a própria árvore da candidata. Sem merge, deploy ou operação. Atualizações pelo conector GitHub com pai exato, comparação de árvore, avanço sem força, fetch e ls-remote. O Git local não tem login de escrita.

Antes de retomar garantir exclusividade, ler AGENTS.md e executar `git fetch origin && git status -sb && git rev-parse HEAD origin/main '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'`. Parar para conciliar divergências. Não transferir .local ou credenciais. Prosseguir CP1 com testes em PG descartável. #30 isolada. #29 e #32 adiadas. AUD-01 aberto e AR-02 restrito.
