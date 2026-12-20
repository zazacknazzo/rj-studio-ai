# Missão 1 · avaliação da Lívia no Mac

19/12/2026 · [Ordem #26](https://github.com/zazacknazzo/rj-studio-ai/issues/26)
· [Retomada](../handoffs/TICKET-26.md)
· [Banco e restauração](livia-pg.md) · [Canal privado](livia-m1-canal.md)

## Parecer para auditoria

| Área | Evidência e limite |
| --- | --- |
| Migração | Paridade aprovada no laboratório da S3. Corte reproduzível em três bancos sintéticos, com interrupção e repetição. As cópias ficam sem emissor. |
| Produto local | Pronto para avaliação pelo proprietário. A aplicação inicia vazia. Um administrador da plataforma cadastra empresas e contas. Cada conta da equipe tem um vínculo por vez. |
| Integrações | Caminhos OpenAI, YCloud, áudio protegido e status exercitados com fronteiras externas simuladas. Nenhuma validação com conta real. O painel diário opera somente no simulador. |
| Missão 2 | Aguardar auditoria e autorização. A continuidade técnica pode partir daqui. Faltam homologação externa, reconciliação e prova de operação no ambiente de destino antes de um piloto real. |

Sem Acer, S2.5, instalação histórica, clientes, pagamento, deploy, merge ou
operação comercial. AUD-01 aberto, AR-02 restrito. Nenhum canal produtivo modificado.

## Roteiro de avaliação

1. No Mac de entrega, abrir Livia.app e escolher **Ver acesso inicial**. O arquivo
privado tem o e-mail e a senha em linhas separadas. Selecionar **Abrir a Lívia**
ou entrar em [127.0.0.1:4185](http://127.0.0.1:4185/). Manter o atalho em
outputs junto do diretório de trabalho. Se o servidor estiver desligado,
o atalho verifica o Docker Desktop e inicia o serviço. Usar dados fictícios.
2. Criar uma [empresa](../evidence/livia-m1/1366-empresas.png) com 100 tentativas
e resumo ativo. Adicionar dois e-mails de teste distintos com papéis de operação
e leitura. O administrador gerencia usuários, pausa, módulos e cotas, sem
acesso direto ao histórico. Ele pode conceder vínculo de operador a outra
conta, o que exige confiança nessa função.
3. Sair e entrar como operador. Em [Personalidade](../evidence/livia-m1/390-personalidade.png)
ajustar tom, extensão, emojis, orientação e exemplos. Salvar rascunho.
No [Conhecimento](../evidence/livia-m1/1366-conhecimento.png) criar um horário
com o texto “Atendemos das 9h às 17h.”, um serviço Visita, um preço Visita
de R$ 50 e uma regra de atendimento. Prévia ilustrativa, publicação conjunta.
No celular as telas estão em Mais. Publicar em outra aba e tentar salvar o
rascunho antigo para conferir o aviso e a comparação.
4. Simular “Qual o horário?” e “Quanto custa a visita?”. Conferir o
[histórico](../evidence/livia-m1/1366-historico.png). Alterar o horário,
publicar e repetir. Em Versões restaurar o conteúdo anterior. A restauração
gera versão nova e conserva mensagens anteriores. O simulador propõe
referências ao núcleo por termos do assunto. A precisão em linguagem livre
e a naturalidade do modelo pago ainda dependem de avaliação real.
5. Simular “Quero falar com uma pessoa”. Abrir a
[pendência](../evidence/livia-m1/390-pendencia.png), assumir, responder,
resolver e verificar que a IA continua pausada. Devolver com confirmação.
Conferir que apenas mensagens novas podem gerar respostas.
6. Em [Conexões](../evidence/livia-m1/390-conexoes.png), consultar uso, testar
pausa, resumo e seleção de módulos de homologação. Essas escolhas não
conectam contas nem autorizam envio. Trocar para leitura, conferir histórico e
ausência de edição. Revogar a conta no painel administrativo e verificar a
invalidação da sessão. Uma segunda empresa deve iniciar sem histórico.
7. Para trocar a senha, sair e usar **Esqueci minha senha**. Em Livia.app
abrir a caixa de recuperação. Copiar o código do e-mail correspondente.
Validade de 15 minutos e uso único. Senha de 12 a 128 caracteres. A troca
invalida as sessões da conta e remove o acesso inicial do administrador.
A caixa é local e compartilhada pelo usuário do Mac. Não usar este mecanismo
em um computador compartilhado com usuários sem confiança.

## Reprodução e verificações

Em clone novo preparar venv conforme [S3](livia-s3.md), depois seguir o
[guia PostgreSQL](livia-pg.md). Executar os testes de navegador com a porta
livre e o Chrome instalado. A suíte PG exige o socket do Docker Desktop
para o ensaio de restauração. Os comandos do launcher são para manutenção.

```sh
p=.venv/bin/python
"$p" -m pip check
"$p" -m compileall -q src scripts tests
.venv/bin/ruff check .
.venv/bin/ruff format --check .
LIVIA_PG_TEST=1 "$p" -m pytest tests/test_pg_*.py
"$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_livia_companies.py \
  tests/test_livia_local.py tests/test_offline_recovery.py tests/test_ycloud_live.py \
  tests/test_ycloud_audio.py tests/test_openai_runtime.py tests/test_openai_native_efficiency.py \
  -k 'not actual_decoder_bounds'
npm ci --prefix checks/livia --no-audit --no-fund
npm test --prefix checks/livia
node checks/livia/pilot.js work/capturas
./scripts/livia.command iniciar
./scripts/livia.command parar
```

O wrapper local usa scripts/livia-mac.applescript. Para recompilar na mesma
estrutura de diretórios, usar `osacompile -o ../../outputs/Livia.app scripts/livia-mac.applescript`.
A assinatura local não é distribuição autenticada pela Apple. A parada
encerra o painel e mantém o banco no volume local. Proteger o volume e a
pasta .local. Nunca publicar essa pasta ou anexar seus arquivos a um chamado.

## Revisão e testes

- Base 63a3f20, Mac Python 3.14.7, 23 testes S2/S3 passaram em 47,48 s.
  Paridade em 90d2223. Produto em a695001. Canais em 3f57593. Limites em
  eed2680. Evidência visual em 7691e43. Verificar a ponta no origin.
- Chrome 158.0.8127.108, 1366 × 900 e emulação com toque 390 × 844.
  Duas empresas com o mesmo contato, papéis, senha, módulos, busca, publicação,
  reversões, intervenção e retomada. Vinte telas com axe WCAG 2.0/2.1 A e AA
  nos critérios selecionados, sem violações detectadas ou rolagem horizontal.
  Repetição com o código de CP4 passou. Sem aparelho físico ou certificação.
  Revisão de UX com respostas simuladas também em 320 e 760 px.
- Linux Docker Desktop sem rede, usuário 1000, tmpfs e loopback, imagem
  livia-22-git:local. No CP3, seguindo os grupos da S2 sem ponte ou testes
  PG dedicados, 671 em 122,61 s, 676 em 155,22 s, 749 em 194,85 s, 805
  em 163,82 s. Total 2.901, incluindo FFmpeg e prlimit. Ponte no Mac 20,
  Worker 29 e modelo da prévia 2. Não somar plataformas ou seleções sobrepostas.
- Mac sob concorrência de suítes, 174 passaram, um caso do decoder reservado
  ao Linux e falha em test_concurrent_recoveries_have_one_current_session.
  Ambas as tentativas foram recusadas. Repetição da recuperação isolada,
  42 passaram em 10,54 s. Nova execução da seleção completa no Mac,
  175 passaram em 64,65 s, com o mesmo caso reservado ao Linux.
  A causa da intermitência continua em aberto.
- Com o código final, os 71 testes PostgreSQL passaram juntos em 101,55 s.
  Incluem corte e restauração, isolamento, autenticação, jornada do produto,
  gateway e canal com fornecedores simulados.
- Revisões independentes de persistência, acesso e UX encontraram validação
  de canal insuficiente no corte, risco de composição sem perfil, preço sem
  assunto, nome antigo após edição, reativação com resposta pendente, falha de
  um canal afetando outros e inconsistência de commit entre bancos. Reforçadas
  as negativas e adicionadas provas de duas empresas, assinatura, colisão,
  revisão, integração e quarentena. Se um marcador pending persistir, preservar
  ambos os bancos e reconciliar antes de reabrir. Não apagá-lo para liberar.
- No Mac de entrega, lançar duas vezes, parar e reiniciar funcionou. Estado
  anônimo recusado com 401. Login real do administrador local no Chrome
  passou, zero empresas e logout confirmado. Ruff, formatação, sintaxe JS e
  zsh, compileall, pip check e git diff --check passaram. Assinatura local do
  atalho verificada. O teste de início e parada usou o script do atalho
  diretamente. A seleção das opções na janela do Mac ficou sem teste.

## Desempenho e orçamento

| Mesma carga HTTP sintética | S3 SQLite | PostgreSQL |
| --- | ---: | ---: |
| Capturas | 144/144 | 144/144 |
| Tempo total | 26,55 s | 26,00 s |
| Vazão | 5,42/s | 5,54/s |
| p95 de POST | 119 ms | 217 ms |
| p95 até captura | 5,46 s | 6,48 s |
| RSS máximo da aplicação | 111,36 MiB | 109,61 MiB |
| CPU média da aplicação por núcleo | 105,68% | 23,38% |

Contêiner de banco separado, pico amostrado com cache 379,48 MiB,
CPU 57,67% de um núcleo. Sem erro ou duplicação observada. A vazão próxima
conviveu com pior latência de cauda. O ensaio não inclui a selagem completa
do canal externo nem o login do painel. [Detalhes](livia-pg.md).

Custo incremental de APIs no simulador **R$ 0**. Não inclui Mac, eletricidade,
suporte nem eventual licenciamento do Docker. Para cenários de planejamento,
usar as hipóteses internas em [uso](../../src/rj_studio_ai/ycloud_usage.py),
[reserva](../../src/rj_studio_ai/waha_monthly_budget.py) e
[áudio](../../src/rj_studio_ai/ycloud_audio_budget.py).
Mil respostas de 1.000 tokens de entrada sem cache e 200 de saída, a US$ 2
e US$ 10 por milhão respectivamente, dariam US$ 4. Com a margem interna de
R$ 12/US$, R$ 48. Cem minutos de áudio a US$ 0,0045/min dariam US$ 0,45
ou R$ 5,40 adicionais. São cenários, sem cotação vigente ou compromisso.
O conjunto excederia o teto mensal histórico de R$ 50. A simulação usa
tentativas, sem recarga, cobrança ou reserva financeira. Preço real,
provedor WhatsApp, testemunha, hospedagem e suporte seguem desconhecidos.

## Pendências

A janela externa de texto depende de configuração privada e pré-requisitos
documentados. O fluxo diário não abre um webhook. Áudio real segue bloqueado.
A resposta humana no painel é capturada localmente. Acompanhamento do canal
real pelo painel e a reconciliação de entrega ainda exigem homologação.
Reter dados e backups apenas em ambiente controlado. Não há política final
de expurgo, monitoramento externo ou prova de recuperação conjunta. Acesso
ao usuário do Mac dá acesso à caixa e aos arquivos de migração. O papel
de banco é separado, mas o processo local tem capacidade de provisionar
bancos. Antes de escalar, rever privilégios de processo, pesquisa de fatos,
selagem integral por transação, histórico completo em polling, backups e
custo de migração por banco. Aguardar auditoria do orquestrador.
