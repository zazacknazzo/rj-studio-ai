# 0064 · Aplicativo instalável e operação conectada

## Decisão

Uma origem dedicada à aplicação web da Tribel, diferente do site comercial,
da instalação anterior e do recebimento de webhooks. A mesma API HTTP em JSON
atende a navegação móvel e a de mesa. Autenticar a identidade e depois trocá-la
por acesso a uma empresa ou à administração. O servidor decide as permissões
em cada chamada. Permitir a mudança de empresa com nova troca de sessão.
Uma recepcionista só abre a Agenda.

O navegador conserva a sessão em memória e em `sessionStorage` da aba para
recarga. O token expira no servidor. Sair, trocar de contexto, perder o vínculo
ou voltar após uma alteração de acesso exige conferir novamente a permissão.
Revalidar a tela ao voltar do segundo plano e a cada 35 segundos em uso.
As operações continuam exigindo autorização individual, mesmo entre essas
verificações. A revogação não recolhe dados já vistos ou baixados.

O login por Google usa o quadro de autenticação antes da entrada na empresa.
O quadro recebe o identificador público e o desafio. O servidor confere a
prova. O acesso por e-mail usa uma caixa individual e um código descartável.
Nenhuma dessas opções concede por si mesma acesso à administração da Tribel.

O manifesto inicia na raiz. A lista explícita de arquivos públicos da versão,
as fontes com suas licenças e uma página sem dados são o único conteúdo que
o aplicativo guarda na Cache API. A versão incorpora os bytes dos arquivos.
A API responde com `no-store`. Sem conexão, a página explica como voltar.
Não há fila de escrita no telefone. Versões e chaves de operação pertencem
ao comando da tela e permitem identificar uma repetição.

## Consequências, alternativas e retorno

Uma aplicação nativa duplicaria de imediato as rotinas de atualização de
permissões. Uma réplica local da agenda implicaria reconciliação de reservas
e retenção de dados em dispositivos que podem ser compartilhados. O custo
da escolha é precisar de conexão mesmo para ler a grade e entrar de novo em
outra aba ou aparelho. Uma falha de execução de scripts na própria origem
poderia expor a sessão. Restringir scripts ao pacote, isolar o quadro do
login, escapar conteúdo e impedir carregamento em páginas de terceiros.

Para voltar, servir o pacote anterior compatível, inclusive o `sw.js` e o
manifesto da mesma revisão, sem reaproveitar caminhos com bytes alterados.
Fechar abas antigas e reabrir. Manter a conferência da versão no servidor.
A sessão pode ser invalidada sem apagar os dados da empresa. Em equipamento
compartilhado, sair pelo menu antes de entregar o dispositivo à próxima pessoa.

Os testes em `tests/test_tribel_surface.py` e `tests/test_tribel_setup_ui.py`
usam navegador, banco descartável e provedores de teste. A instalação a partir
de lojas, as notificações, a autenticação real do Google, o recebimento de e-mail
real e a ativação de linhas de terceiros ficam fora dessa prova.
