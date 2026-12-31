# AGENTS.md — manual da obra do Escritório do Especialista

Arquivo para quem vai trabalhar neste repositório (pessoa ou agente de IA). Lendo só ele, dá para saber
onde está cada coisa, o que não pode, como testar e publicar, e o que já deu errado.
Dono: **Rafael Veiga** (coordenador, Exodus Benefícios). Tudo em português do Brasil.

## Onde estamos (atualize esta seção a cada entrega)

- **25/11: VIRADA FEITA.** A equipe usa só https://escritorio.exodusbeneficios.com.br. O sistema atual (claude.ai) ficou como
  cópia de segurança, com o aviso de mudança de endereço e as 3 tarefas agendadas **desativadas** (não apagadas).
  Exportação final importada às 10:53 (100 especialistas, 3.411 linhas do remarketing, tokens do Apps Script).
  E-mails de cancelados **ligados** (`EMAILS_CANCELADOS=ligado`). Falta: prints antigos de reativação (176 imagens,
  via pasta do Drive) e registrar no card os prints novos que chegam ao Drive pelo botão.
- **No ar** em https://escritorio.exodusbeneficios.com.br (e no endereço `.onrender.com`), publicando a `main` só
  depois dos testes ("After CI Checks Pass"). PRs #1 a #4 aprovados em 08/11.
- **Etapa 1** concluída: login com Google, cadastro pela coordenação, entrada com CPF + WhatsApp, painel do
  administrador (Cadastros, Acessos, Atualizações).
- **Etapa 2, parte 1** no ar: trava do SGA, registro das buscas e teste de conexão. **Teste de 08/11, 02:33: SGA e
  Power CRM conectaram.**
- **Cards e busca automática** no ar: dados importados em 09/11; a busca roda sozinha às 06:00 e às 16:00 (PRs #5 a #9).
- **25/11 (branch `paridade-2411`):** script e página iguais ao sistema atual de 24/11 (inadimplente/inativo/retirada,
  Inside Sales, Cadastro com 2 telas, plantão por condição, reativação pelo boleto, Power CRM < 100, gravação de novembro).
  Plantão por condição e créditos fixados vêm do banco (`plt_cond`, `creditos_fixados`, pela importação), porque têm nomes.
- **25/11 (branch `comprovantes-drive`):** comprovantes lidos do Drive pela conta de serviço (`app/comprovantes.py`), de
  hora em hora como no sistema atual, e botão "Ler comprovantes agora" no Painel > Atualizações.
- **25/11 (branch `botoes-google`):** botões "Anexar comprovante" e "Enviar prints" (Apps Script) com os tokens que vêm
  prontos pela importação (`tokens_gas`, nunca as chaves); cada pessoa recebe só os seus em `/api/dados` (campo `gas`).
- **25/11 (branch `prints-reativacao`):** prints de reativação lidos do Drive (`app/prints.py`), nos horários dos
  comprovantes e pelo botão "Ler prints agora": imagem antiga (subpasta, nome = id do asset) liga ao registro da `reativ`,
  print novo do Apps Script vira registro em `reativ/drive-<mês>`; a imagem abre por `/api/print/<id>` só para quem pode
  ver (gestão: todos; líder: as equipes dele; especialista: os dele), e a lista da `reativ` vem filtrada do mesmo jeito.
- **Falta para a virada:** publicar a leitura dos comprovantes (conta de serviço `escritorio-leitura@…` criada em 25/11), e-mails
  de cancelados pelo servidor, acesso próprio do SGA e a exportação final do sistema atual.
- **09/11:** cópias do sistema atual atualizadas (eram de 07/11): regra da adesão do liderado no nome do líder
  (`app/busca/liderado.py`), plantão sem placa (chassi ou nome) e séries sempre com `base[]`. A busca automática
  roda com elas.
- **10/11:** link curto de campanha `/bf` (Black Friday): abre o WhatsApp do especialista com a mensagem do lead
  já escrita. Lista em `LINKS_CURTOS` (`app/rotas.py`); teste `tests/test_links_curtos.py`.
- **27/11 (branch `conferir-veiculo`):** Painel > Atualizações > "Conferir veículo no SGA" (só administrador, `POST /api/admin/conferir-veiculo`, `app/busca/conferir.py`): ficha pela placa, chassi ou código + 1 página da lista por data de contrato (até 4 chamadas), diagnóstico com as regras do `retorno.py` e se está no `all.ades`; registra só a conclusão.
- **01/12 (branch `meta-batida-rastreador`):** Painel > Atualizações > "Rastreador não cobrado por meta batida" (só administrador, `POST /api/admin/meta-batida`, `app/meta_batida.py`): a planilha do mês (.xlsx, colunas Placa, Chassi, Associado e Dia(s) da meta) grava em `comp/regras` `{nc: true, obs: "Meta batida DD/MM", mes}` (chave: placa; sem placa, chassi; sem os dois, `NOME:<nome>`), mantendo o que a regra já tinha (plantão, validação). Primeiro confere, só grava no botão Gravar. Vale só para adesão do mês da meta (regra de 31/10). A planilha nunca vai para o repositório.
- **03/12 (branch `comprovante-ja-pago`):** card "Comprovante de adesões" em tela cheia (`#app .wrap:has(#cpView:not([hidden]))`) e "Marcar como já pago" / "Retirar já pago" no lote da coordenação e do financeiro: grava `pa`, `paby`, `paat` em `comp/<mês>`, a linha fica preta (`tr.cpp`, vale sobre as outras cores), coluna e filtro "Já pago"; `pa*` passa para o `mk` das adesões (`app/comprovantes.py` e `retorno.py`, ADAPTAÇÃO). Não muda o "a receber".
- **03/12 (branch `leitura-claude`):** valor dos comprovantes lido pelo Claude (`app/leitura_claude.py`, modelo `claude-opus-5-5`, effort low, saída estruturada, `fallbacks: "default"`), dentro da leitura de hora em hora, até 25 arquivos por rodada, os mais novos primeiro. Grava `compconf` `{lido, conferido, data, id, por: "claude"}`: igual ao informado = azul; diferente = divergente (vale o lido). Ilegível/recusa/tipo não lido (HEIC) fica no pacote `ler_comprovantes` para a coordenação; erro de API tenta até 3 vezes; chave recusada para a rodada e avisa. Precisa de `ANTHROPIC_API_KEY` no Render (sem ela o passo não roda). SDK `anthropic==2.17.0`.
- **03/12 (branch `ja-pago-no-total`):** no card de comprovantes, a adesão marcada como "já pago" sai do "a receber": `cpCalc` dá `liq` (valor − instalação), `ja` (= `liq` quando `pa`) e `rec = liq − ja`. Nova caixa "Já pago" no topo, coluna "Já pago" no resumo por especialista e no PDF. Conta do Rafael: valores recebidos − instalação do rastreador − já pago = total a receber.
- **06/12 (branch `reativacao-lista`):** reativações voltam a entrar. Painel > Atualizações > "Lista de reativação do mês" (só administrador, `POST /api/admin/reativacao/lista`, `app/reativacao.py`): a planilha "Recuperados" do SGA (.xls que é uma tabela HTML, ou .xlsx; Nome, Placa, Voluntário, Cooperativa, Telefone) vira o pacote `rt_lista:<mês>`. No card Reativação, a gestão (não o cadastro) escolhe o associado da lista em cada print e confirma (grava no registro do print `res: "Reativado"`, `assoc`, `pl`, `tel`, `t`, `conf`, `confat`); associado de outra equipe é recusado. `montar_entrada` junta as confirmadas em `old["reat"]` (`origem: "print"`; desfeita sai; a que já existe fica com a validação) e a busca confere o boleto seguinte. `GET /api/reativacao/listas` só para a gestão.
- **06/12 (branch `reativacao-lista`): conferência pelo Claude DAQUI, sem chave de API** (pedido do Rafael: "tem que ser por aqui, não por API"). A leitura pela API do PR #28 (`app/leitura_claude.py`, `ANTHROPIC_API_KEY`, SDK `anthropic`) foi retirada. Ponte: planilha "Escritório – conferência pelo Claude" (id em `PLANILHA_CONFERENCIA`, compartilhada como editora com a conta de serviço; o escopo de Planilhas passou a leitura e escrita, mas só escreve no que foi compartilhado como editor). `app/conferencia.py`: na leitura de hora em hora o servidor escreve as filas (`comprovantes_fila`, `prints_fila` com os candidatos da lista da equipe) e aplica os resultados (`comprovantes_resultado` → `compconf`; `prints_resultado` → Reativado / Não está na lista / sugestão). Uma tarefa agendada do Claude (claude.ai/code) lê a fila, abre cada arquivo pelo conector do Google Drive e escreve o resultado.
- **06/12 (branch `ver-como`):** "ver como". Painel > Cadastros > Editar > **Ver como** (só quem abre o painel, `POST /api/admin/ver-como`) guarda `como` na sessão: as rotas da página dos cards recebem o liderado (`pessoa_logada`), e `request.state.vendo_como` guarda o administrador. Só para olhar: `so_leitura` recusa gravar no banco da página (403), `/api/dados` vem sem os tokens do Apps Script, `/api/acesso` não registra. O painel (`exige_painel`, por `pessoa_real`) e o `/api/eu` continuam sendo do administrador. Acaba em "Sair do ver como" (`POST /api/admin/ver-como/sair`), ao sair do escritório, ou sozinho se o liderado for bloqueado. No card de comprovantes, o aviso depois do clique em Anexar agora diz "Anexo aberto às HH:MM" e, depois de 2 horas sem o comprovante chegar, fica vermelho pedindo para anexar de novo.
- **09/12 (branch `instalacao-manual`):** no card "Comprovante de adesões", a coordenação e o financeiro (quem grava em `comp`) corrigem à mão, na coluna Instalação, o **local da instalação** (Do SGA / Base / Residência / Sem instalação) e o **valor do desconto** (vazio = tabela: base R$ 50, residência R$ 100, Lagos R$ 50). Grava `il`, `dv`, `ilby`, `ilat` em `comp/<mês>`; o que veio do SGA (`inst`) não é apagado. "Não será cobrada" e Inside Sales continuam zerando o desconto; "Sem instalação" não desconta nem com valor guardado. O bônus da vendedora interna usa o mesmo desconto corrigido (`dcheio`). `il`/`dv` passam para o `mk` (`app/comprovantes.py` e `retorno.py`, ADAPTAÇÃO).
- **10/12 (branch `claude/project-thread-vfc2gn`): critério do print e lote de prints antigos.** Regra do Rafael (10/12): o print só prova que o especialista **enviou** ao associado a mensagem de inadimplência pedida pelo financeiro; não se confere pagamento no print (a busca confere o boleto: 1º pago = reativado, 2º = validada). A tarefa agendada "Conferência dos comprovantes e prints (Claude)" segue esse critério. Prints de antes da virada não passam pela fila: o Claude escreve na aba `prints_lote` da planilha ponte (`arquivo_id, mes, lider, associado, placa, mensagem_enviada, enviado_em`) e `aplicar_lote` (`app/conferencia.py`, na leitura dos prints) acha o associado na lista do mês da equipe do líder (placa; ou nome com 2+ palavras e um só candidato) e grava `Reativado` (`conf: "Claude (lote)"`) em `reativ/drive-<mês>`; o que a gestão conferiu no card não muda. O que aconteceu com cada linha vai para `prints_lote_resultado`.
- **10/12:** envio de prints de **outubro reaberto** (pedido do Rafael). O prazo de cada mês vem do `rtcfg` importado; os meses de `PRINTS_REABERTOS` (`app/rotas.py`) saem dos prazos na página. Para fechar de novo, tire o mês da lista. O botão do Apps Script também volta a aparecer; se o próprio Apps Script tiver prazo, ele fica fora deste repositório.
- **30/12:** envio de prints de reativação **sem prazo em nenhum mês** (pedido do Rafael: "não trave mais nenhum print"). `_rtcfg_da_pagina` (`app/rotas.py`) manda `prazos: {}` para a página; `PRINTS_REABERTOS` saiu. Se o próprio Apps Script tiver prazo, ele fica fora deste repositório.
- **10/12:** Região dos Lagos desconta **R$ 50** por padrão (base ou residência), também nas adesões de novembro; a correção à mão do local e do valor (PR #34) vale em qualquer mês, inclusive novembro (o PR #36 tinha travado novembro; o Rafael pediu para liberar: "uma coisa não exclui a outra").
- **20/12 (branch `claude/project-thread-ew7eng`): Portal Comercial dentro do escritório.** Card "Portal Comercial" no menu principal (todas as contas), que abre `/portal/` num quadro (`#pcFrame`) com o "Menu principal" para voltar. A página é o artefato do Rafael no Claude e tem nomes da equipe, então **não entra no repositório**: o administrador baixa o .html (e o PDF do regulamento) e envia em Painel > Atualizações > "Portal Comercial" (`POST /api/admin/portal`, `app/portal.py`), que guarda em pacotes `portal:<nome>` (origem `painel`; o .html vira `index.html`). `/portal/` e `/portal/<arquivo>` só para quem entrou; CSP própria (`CSP_PORTAL`: script dentro do HTML, `frame-ancestors 'self'`, `X-Frame-Options: SAMEORIGIN`). Ao servir, `com_ajuste` põe no `<head>` um `window.storage` sobre o `localStorage` e faz link para outro site abrir em outra aba. A abertura conta nos acessos (aba `portal`). Para atualizar o portal: baixar do Claude e enviar de novo no painel.
- **26/12:** a meta batida aceita também a planilha de dezembro: "1º dia de meta" e "Contrato no SGA" em célula de data do Excel, e os outros dias de meta do veículo em "Pontos no rank 2" (ex.: "Contrato 04/12, Ativação 07/12" → "Meta batida 04/12 e 07/12").
- **28/12 (branch `claude/project-thread-9hu8rx`): especialistas sem SGA.** Painel > Atualizações > "Especialistas sem SGA" (só administrador, `GET/POST /api/admin/sem-sga`, pacote `sem_sga` com origem "painel", que a importação não apaga; nomes nunca no código). Na busca, depois da regra do liderado (`app/busca/liderado.py`, `aplicar(..., sem_sga)`): adesão da equipe indicada, a partir de set/26, cuja cotação concretizada no Power CRM tem esse especialista como afiliado **ou** vendedor responsável (`responsibleSalesman`) passa para o nome dele, qualquer que seja o nome no SGA (líder ou outro especialista), e vale sobre a regra do liderado. Acerta `propria`/`liderados`/`lid:`, `vesp` e tira do pacote pessoal de quem estava no SGA; sem Power CRM, vale o que a busca anterior já tinha passado. Pedido do Rafael para um liderado da Recreio.
- **28/12:** a conferência da meta batida diz por que o botão Gravar não aparece (mês da meta diferente do da planilha, ou nada novo). O "Mês da meta" vem com o mês anterior: para a planilha do mês corrente, trocar antes de conferir.
- **28/12 (branch `claude/project-thread-qzdcqs`): remarketing estático sem as placas da Evolução da base.** Pedido do Rafael ("tudo que tiver no dinâmico sai, independente da situação"): placa que está no Remarketing dinâmico (`all.canc`), em qualquer situação (cancelado recente, inadimplente, inativo, retirada ou ativo de novo), sai da lista do remarketing de todo mundo (`placas_fora_do_remarketing` em `app/dados.py`, na hora de montar `/api/dados`; placa comparada só com letras e números). O mesmo associado com outra placa continua, marcado "No Remarketing dinâmico" (matrícula ou WhatsApp). O `rm:` guardado não muda: se a placa sair da Evolução da base, volta para a lista.
- **29/12:** na Evolução da base, o botão "Abrir WhatsApp" dos **inativos** abre com a mensagem da virada do ano e o primeiro nome do associado (`msgInativo`/`waStatus` em `app/static/cards.js`) até 30/12 às 18h (Brasília, `INAT_FIM`); depois disso mostra "Condição encerrada" e não abre nada (pedido do Rafael). Inadimplente e retirada continuam sem mensagem.
- **29/12:** quem estava inativo e voltou a ficar ativo já sai da relação (vira "Ativo novamente", sem botão de WhatsApp) na busca seguinte. Para o último dia da mensagem dos inativos, **30/12/2026** tem buscas a mais às 10:00, 13:00 e 17:00 (`HORARIOS_EXTRAS` em `app/atualizacoes.py`); nos outros dias, só 06:00 e 16:00. Pode tirar a data da lista depois.
- **29/12:** no card "Comprovante de adesões", quadro **Ticket médio por mês** (só a coordenação/administrador, `CP.role === 'coord'`; o financeiro não vê): todos os meses desde `CP_DESDE`, seguindo a equipe e o especialista escolhidos; conta só adesão paga (`cpCalc`: `tem` e `v > 0`, valor lançado `pg` ou o do comprovante): adesões pagas, total pago, ticket médio (valor ÷ adesões), ticket sem a instalação (`v − desc`) e mensalidade média (`cota` do Power CRM). Pedido do Rafael.
- **31/12 (branch `claude/project-thread-loov04`): acesso do Marketing.** Tipo de conta novo `marketing` ("Marketing", `TIPOS` em `app/config.py`), cadastrado pelo painel como os outros (sem equipe nem líder). Vê só os cards de `CARDS_MARKETING` em `app/static/cards.js` (hoje `crm` e `pc`, o Portal Comercial; o card do CRM é feito em outra branch com `data-view="crm"`): para liberar um card novo ao marketing, acrescente o `data-view` dele nessa lista. Nenhum dado: `/api/dados` vem sem pacote, listas, tokens, motivos e `rtcfg` (`TIPOS_SEM_DADOS`), e `/api/banco/*`, `/api/print/*` e `/api/reativacao/listas` respondem 403 (`exige_pessoa_com_dados`). Pedido do Rafael.
- **31/12:** menu principal em **lista**: cada card é uma faixa fina, de um lado ao outro, um embaixo do outro, com a explicação do que é (CSS no fim de `cards.css`). Novo 1º card **Power CRM** (`data-view="crm"`, `HOME_CARDS.crm` com `href`): é só um link para `https://app.powercrm.com.br/login` em outra aba, para todas as contas; o Portal Comercial vem em 2º. O card Reativação virou **Prints de reativação**. Pedido do Rafael.
- **31/12:** o nome que as pessoas veem passou de "Escritório do Especialista" para **Escritório Exodus** (título da aba, tela de entrada, topo dos cards, e-mails dos cancelados, PDF). Endereço, repositório, serviço no Render e nomes do Drive não mudaram. Pedido do Rafael.
- **Próximo:** parte 2.4, o botão "Atualizar meus dados". Plano e ordem: `docs/PLANO_ETAPAS_2_E_3.md`.

## Antes de mexer em qualquer coisa

1. Leia esta página inteira. Pronto quando você souber responder: onde está o banco, como publicar e qual é a
   próxima etapa.
2. Leia a seção da `docs/ESPECIFICACAO.md` da etapa em que vai trabalhar, incluindo as **decisões do Rafael de
   08/11** (bloco citado na seção 4): elas mudaram o cadastro e o login e valem mais que o texto original.
3. Para regras de negócio (adesões, validação, bônus, cores, Região dos Lagos), use `docs/MANUAL_SISTEMA_ATUAL.md`,
   seção 5. Elas não mudam no sistema novo.
4. Rode os testes (ver "Como trabalhar") antes de mudar código. Pronto quando todos passarem na sua máquina.

## Regras obrigatórias

| Regra | Por quê |
|---|---|
| Escrever e responder em português do Brasil. Termos: "especialista" (não voluntário), "equipe" (não cooperativa), "liderado" (não afiliado). A Exodus é **Proteção Veicular**, nunca "seguradora" nem "empresa". | Linguagem da Exodus. |
| SGA, Power CRM e BI são **somente leitura**. Se o SGA responder `BLOQUEADO` ou 401 seguido: parar, registrar no painel e só tentar no próximo horário agendado. Um "bloqueado" numa consulta é conferido com 1 login novo: só é bloqueio se o login também for recusado (10/11). Bloqueio no trecho final da busca (instalações e detalhes dos cancelados, opcional no script original): para de chamar o SGA, grava o que já leu (instalações da busca anterior) e pausa até o próximo horário. | O token do SGA já foi bloqueado por excesso de extração (30/10). |
| Senhas, tokens e chaves só em variáveis de ambiente do Render. No repositório, `.env.example` com os **nomes**. | O repositório é público. |
| Dados pessoais (nome, CPF, telefone, e-mail, placa) de associados **e da equipe** nunca entram no repositório, nem em testes. Nos testes, use `cpf_inventado()` e nomes como "Especialista Inventado". Planilhas recebidas do Rafael ficam fora do repositório e são apagadas depois do uso. | LGPD e repositório público. |
| Todo erro corrigido ganha um **teste** e uma **linha no Kit de erros** (abaixo). | Não redescobrir o que já foi resolvido. |
| Nada entra na `main` sem todos os testes passarem (GitHub Actions `Testes`). | O Render publica a partir do que estiver na branch configurada. |
| Fuso horário: `America/Sao_Paulo`. No banco, datas em UTC; na tela, no horário de Brasília (`app/tempo.py`). | Todas as datas da Exodus são de Brasília. |
| Não mostrar na conversa nem no código valores de variáveis secretas, nem trechos do registro do Render que contenham senha. | Um pedaço da senha do banco já vazou no registro (07/11). |
| A página dos cards foi gerada uma vez (08/11) da página atual por `scripts/gerar_pagina_cards.py`. Daqui em diante, edite `app/static/cards.js` e `cards.css` direto; não rode o gerador de novo (ele apagaria as edições). | O gerador fica só como registro do que foi trocado. |
| Para **apagar coluna** do banco: publicar primeiro o código que não usa a coluna; só na publicação seguinte colocar a coluna em `COLUNAS_REMOVIDAS`. | Na troca de versão, a versão antiga ainda atende por alguns segundos (08/11). |

## Review guidelines (diretrizes para os robôs revisores dos PRs)

Vale para qualquer revisor automático (hoje, o Codex no GitHub). Pedido do Rafael (09/11): o foco da revisão é
**segurança e exposição de dados**. O revisor só comenta: não muda código, não aprova e não fecha PR.

**Como comentar:** em português do Brasil, em linguagem simples (o Rafael não é programador). Cada comentário diz o
arquivo e a linha, **o que pode vazar ou dar errado, para quem**, e um exemplo concreto de como aconteceria. Marque
como P0/P1 só o que expõe dado ou acesso de verdade; estilo e preferência, no máximo P3, ou não comente.

**O que procurar, nesta ordem:**

1. **Segredos:** senha, token ou chave escritos no código, nos testes, no `.env.example`, em comentários ou em
   mensagens de erro e de registro (log). O repositório é **público**.
2. **Dados pessoais** (nome, CPF, telefone, e-mail, placa de associado e da equipe) entrando no repositório (testes,
   exemplos, arquivos de referência), no registro do Render ou em mensagens de erro. Erros do SGA, do Power CRM e do
   banco não podem ter o texto original repetido na tela nem no log (pode conter dados ou pedaços de senha).
3. **Quem vê o quê** (`app/dados.py`, `app/rotas.py`, `app/rotas_admin.py`, `app/dependencias.py`):
   - especialista e vendedora interna: só o próprio pacote e a própria lista do remarketing;
   - marketing: nenhum dado de associado nem da equipe (só os cards de `CARDS_MARKETING`, como o Portal Comercial);
   - líder: só as equipes do seu cadastro;
   - administrador, coordenação e cadastro: tudo; financeiro: o pacote geral, sem as listas do remarketing;
   - tudo em `/api/admin` exige o painel; importar o sistema atual e rodar a busca completa, só o administrador;
   - gravar nas coleções `comp` e `compconf`, só administrador, coordenação e financeiro;
   - a rota `/teste/entrar` nunca pode existir no Render (`modo_teste` desligado em produção).
   Aponte qualquer caminho em que uma pessoa logada consiga ler ou gravar dado de outra equipe ou de outra pessoa
   (por exemplo, trocando um número ou um nome no endereço).
4. **Login e sessão:** conta Google presa ao CPF depois do primeiro acesso; cookie só por HTTPS no Render; e-mail do
   Google precisa estar verificado; pedidos que gravam exigem JSON (proteção contra envio de formulário de outro site).
5. **Página no navegador:** dado vindo do banco ou do SGA inserido como HTML (`innerHTML` com texto de fora) ou JSON
   dentro de `<script>` sem escapar `</`; afrouxar a política de conteúdo (`Content-Security-Policy`) em `app/main.py`
   e `CSP_CARDS` em `app/rotas.py`.
6. **Banco:** SQL montado com texto vindo do usuário; apagar coluna fora da regra dos dois passos (Regras obrigatórias).
7. **SGA:** qualquer chamada que não seja leitura; qualquer caminho que continue chamando o SGA depois de
   `SGABloqueado` (inclusive novas tentativas, renovação de login e consultas em paralelo); limite de chamadas.

**Não comentar:** as regras de negócio dos cards copiadas do sistema atual (`app/busca/retorno.py`,
`app/static/cards.js`), a não ser que exponham dado ou acesso: elas foram copiadas de propósito, sem mudança.

## Mapa da obra

| Peça | Onde | O que saber |
|---|---|---|
| Código | GitHub `exoduscomercialcb-hash/escritoriodoespecialista` | Branch de trabalho: `etapa-1-esqueleto-login` (PR #1). |
| Servidor | Render, serviço `escritorio-do-especialista` (`srv-dbnqb0rrjlhs739ikqog`), workspace "Exodus's workspace", plano Starter, região Virginia | Publica sozinho a cada push na branch configurada. Verificação de saúde: `/saude`. |
| Banco | Supabase, projeto `qrgoeoquwqdpwsxgdrzx` (região us-east-1), numa **organização separada** do projeto `monitoramento-painel` | O conector do Supabase desta conta só enxerga a outra organização: não dá para consultar o banco do escritório por ele. As tabelas são criadas e migradas pelo próprio servidor ao ligar. RLS ligada em todas. |
| Login | Google Cloud, cliente OAuth "Escritório no Render" | URIs de retorno: `https://escritorio-do-especialista.onrender.com/auth/callback` e `https://escritorio.exodusbeneficios.com.br/auth/callback`. |
| Domínio | Hostinger: CNAME `escritorio` → `escritorio-do-especialista.onrender.com`; verificado no Render (08/11) | O código já aceita o domínio (`HOSTS_ESCRITORIO` tem esse padrão). |
| Variáveis no Render | `DATABASE_URL` (endereço do Session pooler, colado com `[YOUR-PASSWORD]`), `DATABASE_PASSWORD`, `SESSION_SECRET`, `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `ADMIN_EMAILS` (hoje: `exoduscomercialcb@gmail.com` e `rafaelveiga.exodus@gmail.com`), `TZ` | Lista completa e comentada em `.env.example`. |
| Sistema atual (antigo) | Artefatos no Claude (página e Kit privado), ver `docs/MANUAL_SISTEMA_ATUAL.md`, seção 2 | Continua no ar até o Rafael aprovar o novo. |
| Referência do sistema atual | `referencia/`: página (`pagina_atual.html`, sem dados), scripts Python que montam os dados e testes de regressão | É de onde se porta a lógica (etapas 2 a 5) e o visual. Não roda no servidor. |

### Código (o que cada parte decide)

| Arquivo | Responsável por |
|---|---|
| `app/main.py` | Monta o app, escolhe a página pelo host (desconhecido → página neutra), cabeçalhos de segurança, mensagem clara se o banco não conecta. |
| `app/config.py` | Lê as variáveis de ambiente; no Render (variável `RENDER`) exige as obrigatórias e desliga a rota de teste. |
| `app/db.py` | Tabelas `pessoas`, `acessos` (e `links_cadastro`, hoje sem uso) e as migrações automáticas (`COLUNAS_NOVAS`, `COLUNAS_REMOVIDAS`, `AJUSTES_POSTGRES`). |
| `app/servicos.py` | Regras de login, entrada por CPF + WhatsApp, edição/aprovação/bloqueio, registro de acessos. |
| `app/cadastro.py` | Cadastro pela coordenação: um por um, importação da planilha (tipos e títulos aceitos) e a planilha para baixar. |
| `app/rotas.py`, `app/rotas_admin.py` | Endereços da API; tudo em `/api/admin` exige o painel. |
| `app/static/escritorio.*` | Tela de entrada (CPF + WhatsApp + Google) e painel do administrador (`/#painel`). |
| `app/paginas/cards.html`, `app/static/cards.js`, `app/static/cards.css` | Os cards (`/escritorio`): a página atual com o login trocado. Pede o pacote da pessoa em `/api/dados`. |
| `app/static/claude_banco.js` | Faz o `window.claude.use('db')` da página atual conversar com `/api/banco` (marcações). |
| `app/dados.py` | Importação dos dados do sistema atual e o pacote de cada pessoa (geral, equipe ou especialista). |
| `app/banco_pagina.py` | Banco de marcações (enviados, comp, compconf, reativ, cancenv) e quem pode gravar em cada coleção. |
| `app/atualizacoes.py`, `app/fontes/` | Clientes do SGA, do Power CRM e do Google (Drive e Planilhas pela conta de serviço `escritorio-leitura@escritorio-do-especialista.iam.gserviceaccount.com`), todos somente leitura; trava do SGA, registro das buscas, teste de conexão. Ids das pastas e da planilha ficam no Render (`DRIVE_PASTA_COMPROVANTES`, `DRIVE_PASTA_REATIVACAO`, `PLANILHA_INSIDE_SALES`), não no repositório. |
| `app/comprovantes.py` | Comprovantes de adesão lidos do Drive (descrição JSON de cada arquivo da pasta dos comprovantes), registro `comp_registro` (valor lido e conferência da `compconf`) e `cp`/`mk` nas adesões de `all`, `t:*` e `e:*` (porta do `pix.py`). Roda aos :25, das 7h às 15h e das 17h às 22h, e pelo botão "Ler comprovantes agora"; nunca com a busca completa rodando. |
| `app/portal.py` | Portal Comercial enviado pelo painel (pacotes `portal:<nome>`), servido em `/portal/` só para quem entrou, com o ajuste de `window.storage` e links externos em outra aba. |
| `app/prints.py` | Prints de reativação lidos do Drive (pasta `DRIVE_PASTA_REATIVACAO` e subpastas): liga as imagens antigas aos registros da `reativ`, cria os registros dos prints novos (`reativ/drive-<mês>`), índice do servidor `prints_drive`, a regra de quem vê cada print (`/api/print/<id>` e a lista da `reativ`). Roda logo depois dos comprovantes, nos mesmos horários; nunca com a busca completa rodando. |
| `app/busca/` | A busca completa. `retorno.py` é o script do sistema atual adaptado (regras intactas; só a entrada e a saída mudaram, ver `entrada.py`). `completa.py` monta a entrada a partir do banco, roda, aplica a regra do liderado (`liderado.py`, porta do `liderado_pc.py`), grava os pacotes e agenda (06:00 e 16:00; `BUSCA_AUTOMATICA=0` desliga). |
| `tests/` | Testes de API, Postgres de verdade (`test_postgres.py`) e navegador (`test_interface.py`). |

### Como o acesso funciona hoje (decisões de 08/11)

1. A coordenação cadastra antes: nome, tipo de conta e CPF (equipe, líder, WhatsApp e e-mail se tiver).
2. A pessoa abre o endereço, informa **CPF e WhatsApp** (o botão só libera com os dois) e clica em **Entrar com Google**.
3. No primeiro acesso, a conta Google fica ligada ao CPF; depois, só essa conta entra. O WhatsApp informado atualiza o
   cadastro. Se a coordenação já colocou o e-mail, só esse e-mail entra.
4. E-mails em `ADMIN_EMAILS` entram sempre como administrador. O link "Acesso do administrador" leva direto ao Google;
   quem não tem conta ligada recebe o pedido de CPF e WhatsApp depois.

## Como trabalhar

### Rodar os testes na sua máquina
1. `pip install -r requirements-dev.txt` e `python -m playwright install chromium`.
2. `python -m pytest -q`. Pronto quando aparecer "passed" sem "failed".
3. Para incluir o Postgres de verdade, suba um Postgres local descartável e rode com
   `TESTE_POSTGRES_URL=postgresql://postgres@127.0.0.1:PORTA/postgres?sslmode=disable` (o teste apaga as tabelas e
   recusa endereço que não seja local). No GitHub Actions isso já roda sempre.

Na sessão de nuvem do Claude Code: o Chromium já instalado é usado com `NAVEGADOR_CHROMIUM=/opt/pw-browsers/chromium`,
e o Postgres local costuma desligar entre uma mensagem e outra (religar antes de rodar).

### Publicar
1. Commit e push na branch configurada no Render (hoje `etapa-1-esqueleto-login`).
2. Espere o GitHub Actions `Testes` terminar com sucesso.
3. Confira no Render (conector `list_deploys` / `list_logs`) que a publicação ficou `live` e que o registro mostra
   `Application startup complete`. Pronto quando os dois aparecerem.

A sessão de nuvem do Claude Code **não alcança** o endereço `.onrender.com` nem o banco do Supabase (rede bloqueada):
confira sempre pelo registro do Render, não com `curl`.

### Mudar o banco
1. Coluna nova: acrescente no modelo (`app/db.py`) **e** em `COLUNAS_NOVAS` (o `create_all` não mexe em tabela que já
   existe no Supabase).
2. Coluna a apagar: veja a regra das duas publicações acima e use `COLUNAS_REMOVIDAS`.
3. Teste a migração a partir do formato anterior (`tests/test_banco_config.py`). Pronto quando o teste passar no SQLite
   e no Postgres.

## Kit de erros (sistema novo)

Erros do sistema atual (artefato no Claude): `docs/MANUAL_SISTEMA_ATUAL.md`, seção 6.

| Data | Sintoma | Causa | Correção | Teste |
|---|---|---|---|---|
| 07/11 | Servidor no Render não ligava: "failed to resolve host" e depois "password authentication failed"; um pedaço da senha do banco apareceu no registro | Senha do banco escrita à mão no meio do `DATABASE_URL` (com `@`, colchete e quebra de linha); depois, colchetes `[ ]` em volta da senha | Senha em variável separada (`DATABASE_PASSWORD`), encaixada pelo servidor no lugar de `[YOUR-PASSWORD]`; falha de conexão explicada em português, com o tamanho da senha recebida e nunca a senha; senha do banco trocada | `tests/test_banco_config.py` |
| 08/11 | Link de cadastro aberto já logado ia para o menu; ao trocar de conta, voltava "acesso não liberado" | O link se perdia ao sair e entrar de novo | Links de cadastro substituídos pela entrada única com CPF + WhatsApp (decisão do Rafael) | `tests/test_cadastro.py`, `tests/test_interface.py` |
| 08/11 | Importação da planilha de acessos "não gravava" | Títulos (`Equipe(s)`), tipos (`SENHA MASTER`, `INSIDE SALES`, `SENHA FINANCEIRO`) e várias equipes por pessoa que o importador não conhecia; uma linha com CPF de 13 números | Importador aceita esse formato; a lista de erros por linha diz o que corrigir | `test_planilha_no_formato_do_sistema_atual` |
| 08/11 | Um erro 500 em `/api/eu` durante a publicação que tirou Matrícula e Nome no SGA | A versão nova apagou as colunas enquanto a antiga ainda atendia | Passou sozinho; virou a regra das duas publicações | `tests/test_banco_config.py` (migração) |
| 08/11 | Rafael informou o CPF de master, entrou com a conta rafaelveiga.exodus e viu "acesso não liberado" | O CPF de master está ligado à conta exoduscomercialcb; a outra conta tinha um cadastro de líder pendente que sobrou de teste | As duas contas em `ADMIN_EMAILS`; a tela diz com qual conta Google o CPF entra (e-mail parcialmente escondido) | `test_cpf_de_outra_conta_mostra_qual_conta_usar` |
| 09/11 | (pego antes de publicar) No script adaptado, "nenhum boleto" do SGA virava "erro SGA" e página do Power CRM sem `items` parava a busca de descontos | Os clientes de `app/fontes/` só aceitavam o 406 "encontrad" e exigiam `items`; o script atual aceitava 404/406 "nenhum" e `items` ausente como "sem resultado" | Clientes iguais ao script nesses dois casos. Regra: ao trocar um pedaço de I/O do script, comparar o tratamento de cada código de resposta | `test_consultas_do_sga_renovam_o_login_e_param_no_segundo_recusado`, `test_teste_do_powercrm` |
| 09/11 | (apontado na revisão do PR #5) Na busca em paralelo, depois de um BLOQUEADO, uma consulta que estava esperando para tentar de novo ainda chamava o SGA | A trava só era conferida na entrada de cada consulta, não antes de cada nova tentativa e da renovação do login | O cliente do SGA guarda o bloqueio e confere antes de toda chamada (`ClienteSGA.bloqueio`) | `test_bloqueio_para_a_consulta_que_esperava_nova_tentativa` |
| 09/11 | (pego antes da busca automática) As cópias do sistema atual no projeto eram de 07/11: a busca automática gravaria por cima dos dados importados sem a regra do liderado (09/11), sem o plantão sem placa e podia deixar série sem `base[]` | Mudanças feitas no Kit depois da cópia não vieram para o projeto | Porta do `liderado_pc.py` em `app/busca/liderado.py` (se o Power CRM falhar, mantém o que a busca anterior já tinha movido), `plt_()` com chassi e nome, `referencia/` atualizada. Regra: toda mudança no script do Kit vem para `app/busca/` e `referencia/` no mesmo dia, até a virada de chave | `tests/test_busca_liderado.py` |
| 10/11 | 1ª busca automática (03:52) parou com "o SGA respondeu BLOQUEADO em listar" e pausou o SGA no sistema novo, sem gravar nada | Alarme falso: a lista de status de atendimento do SGA (resposta boa, código 200) tem um status chamado "Bloqueado", e o cliente procurava a palavra em qualquer resposta | Só conta como bloqueio a palavra numa resposta de erro (ou no login sem token) | `test_palavra_bloqueado_nos_dados_nao_e_bloqueio` |
| 10/11 | Busca manual das 08:45 parou de novo no mesmo ponto ("BLOQUEADO em listar"), já com a correção anterior | O SGA recusa só a consulta `/listar/status-atendimento/todos` com uma resposta de erro que diz "bloqueado"; o login e as outras consultas funcionam (o script original ignora essa consulta) | Antes de pausar, o cliente confere com um login novo: login recusado = bloqueio de verdade (pausa); login aceito = só aquela consulta recusada (`SGAErro`, a busca segue) | `test_consulta_recusada_com_login_aceito_nao_pausa` |
| 10/11 | Busca das 08:55 recusada já no login ("BLOQUEADO no login"): bloqueio de verdade por excesso, não alarme falso | As 3 buscas de 10/11 (03:52, 08:45, 08:55), somadas às do sistema atual no mesmo acesso, estouraram o limite; o limite aparecia sempre no trecho final. O script antigo engolia a falha nesse trecho e publicava; o novo jogava a busca fora. O cliente novo também reaproveita a conexão e consulta mais rápido que o antigo | Trecho final: grava o que leu, para de chamar o SGA e pausa. 0,4 s entre chamadas. O registro mostra quantas chamadas cada busca fez. **Não tirar a pausa logo depois de um bloqueio** | `test_bloqueio_no_trecho_final_termina_sem_insistir_e_mantem_as_instalacoes`, `test_intervalo_entre_chamadas_ao_sga` |
| 25/11 | (pego antes de publicar) A busca de 20 em 20 s da página redesenharia a lista de comprovantes e tiraria o foco de quem digita o valor pago | O `onSnapshot` do `claude_banco.js` avisava a página a cada busca, mesmo sem mudança | Só avisa quando o documento muda e ignora respostas mais velhas | `test_banco_da_pagina_so_avisa_quando_o_documento_muda` |
| 25/11 | Botões "Anexar comprovante" e "Enviar prints pela página da Exodus" não apareciam no sistema novo | Os links do Apps Script levam um token calculado na página com as chaves do login antigo (`RING.keys`), que o sistema novo não tem | Tokens já calculados pelo sistema atual na importação (`tokens_gas`; o arquivo com chave no lugar do token é recusado); `/api/dados` entrega só os da pessoa (`gas`) e a página usa esses tokens (`// SISTEMA NOVO:` em `cards.js`) | `test_cada_um_recebe_so_os_seus_tokens_do_apps_script`, `test_especialista_anexa_comprovante_com_o_token_da_equipe`, `test_lider_envia_print_com_o_token_do_especialista_escolhido` |
| 26/11 | Rafael não conseguia escolher a si mesmo como líder de um liderado da Recreio | A lista de líderes só tinha cadastros do tipo Líder; o Rafael é Administrador | Administrador e coordenação também podem ser escolhidos como líder (`TIPOS_QUE_LIDERAM`) | `test_administrador_pode_ser_lider_de_um_especialista` |
| 27/11 | Adesão do associado que se indicou (afiliado = o próprio associado no Power CRM) saiu do líder e virou um "liderado"; a 1ª correção (só especialistas com acesso) juntou com o líder também os liderados de verdade sem acesso | A regra do liderado aceitava qualquer nome de afiliado; e a lista de especialistas com acesso não tem todos os liderados | O afiliado que é o próprio associado fica com o líder; os demais continuam separados. Regra completa do Rafael (só é liderado quem tem consultor no cadastro de afiliados do Power CRM) espera o nome do campo: a busca registra `campos_do_afiliado` (só nomes) | `test_associado_que_se_indicou_fica_com_o_lider_e_liderado_sem_acesso_fica_separado` |
| 29/11 | Das 10:20 às 11:06 o site ficou sem responder ("QueuePool limit ... timed out"); o Render reiniciou o serviço depois de 5 falhas da conferência de saúde | A página dos cards consulta o servidor 22 vezes a cada 20 s por aba aberta; com o banco lento, cada volta do relógio somava pedidos novos aos que ainda esperavam conexão (5 conexões, espera de 30 s), as linhas de execução esgotaram e nem o `/saude` respondia | `claude_banco.js`: no máximo um pedido por assinatura e nada com a aba escondida; banco: keepalive e `tcp_user_timeout` (conexão pendurada cai em < 1 min), espera por conexão de 10 s; `/saude` assíncrono | `test_banco_da_pagina_nao_empilha_pedidos_com_o_servidor_lento`, `test_conexao_pendurada_cai_rapido_e_saude_nao_espera_o_banco`, `test_motor_do_postgres_aceita_os_tempos_limite` |
| 30/11 | Às 18:15 o site parou de novo por 3 min (500 nos prints, "QueuePool limit"); o Render reiniciou o serviço | Abrir a lista de prints de reativação pede dezenas de imagens de uma vez, e a rota `/api/print` segurava a conexão do banco durante todo o download do Drive | A rota devolve a conexão antes de ir ao Drive; imagens já baixadas ficam na memória do servidor (até 40 MB), sempre depois da conferência de quem pode ver | `test_print_nao_segura_o_banco_enquanto_baixa_e_fica_na_memoria`, `test_memoria_dos_prints_tem_limite` |
| 03/12 | A vendedora interna entrava e via "Os seus dados ainda não foram carregados no sistema novo" | O cadastro é ligado aos dados pelo nome completo, e ela está no sistema atual com o apelido do Power CRM | Painel > Atualizações > Dados do sistema atual: o administrador liga o cadastro ao especialista (pacote `vinculos`, origem "painel", não some na importação), com sugestão quando o apelido está no 1º nome | `test_ligar_cadastro_ao_especialista_quando_o_nome_nao_bate`, `test_sugestao_do_especialista`, `test_so_o_administrador_liga`, `test_ligar_cadastro_ao_especialista_no_painel` |
| 03/12 | Comprovantes ficavam amarelos para sempre: nenhum ficava azul desde a virada (25/11) | A leitura do valor (o Claude do sistema atual gravava a `compconf`) não foi portada; o sistema novo só lia a descrição do arquivo | Leitura pelo Claude dentro da leitura de hora em hora (`app/leitura_claude.py`) | `test_leitura_de_hora_em_hora_le_o_valor_e_deixa_o_card_azul`, `test_ilegivel_recusa_tipo_e_erro`, `test_chave_recusada_para_a_rodada_e_avisa` |
| 03/12 | "descontos não recalculados: o Power CRM não respondeu depois de 3 tentativas" em 6 de 14 buscas (26/11 a 02/12) | Uma página que falha 3 vezes seguidas (5 e 10 s entre elas) derruba os descontos da busca toda | 6 tentativas com esperas de 10, 20, 40, 60 e 90 s; cada falha registra só o motivo (código ou tipo do erro); token recusado continua parando na hora | `test_power_crm_insiste_mais_antes_de_desistir` |
| 06/12 | A vendedora interna anexou 2 comprovantes e o administrador não via no card | O comprovante liga à adesão por mês + placa; ela anexou na lista de dezembro (mês da competência) uma adesão que no SGA é de novembro, e o comprovante ficava sem adesão, sem aviso | Comprovante sem adesão no próprio mês liga pela placa à adesão sem comprovante do mês mais próximo (`_ligar_pela_placa`, também depois de cada busca); o que não acha adesão nenhuma fica em `comp_orfaos` e aparece no card para a gestão | `test_comprovante_de_outro_mes_liga_pela_placa_e_o_que_sobra_vira_aviso`, `test_busca_reaplica_os_comprovantes_ligados_pela_placa`, `test_comprovantes_sem_adesao_so_para_a_gestao`, `test_card_mostra_comprovantes_que_nao_acharam_a_adesao` |
| 06/12 | Reativações do sprint (prints desde 25/11) não entravam na meta nem no bônus: a lista ficou em 41 reativações desde a virada | A conferência print × lista do mês × boleto era feita pelo Claude do sistema atual e não foi portada; o sistema novo só copiava `reat` da busca anterior | Lista do mês pelo painel, conferência dos prints no card e junção em `old["reat"]` antes da busca (`app/reativacao.py`) | `test_le_a_planilha_recuperados_do_sga`, `test_confirmadas_entram_na_lista_que_a_busca_confere`, `test_busca_recebe_as_reativacoes_confirmadas`, `test_coordenacao_confere_print_com_a_lista_de_reativacao` |
| 06/12 | A vendedora interna via o comprovante "amarelo" na conta dela e o administrador não via nada | O aviso amarelo ("Anexado agora · conferência em até 1 hora") nascia no clique em Anexar, guardado só no navegador dela, por 3 dias, mesmo quando o envio não terminava na página do Apps Script; o arquivo nunca chegou ao Drive | O aviso diz "Anexo aberto às HH:MM · se o envio foi concluído, aparece aqui em até 1 hora" e, depois de 2 horas sem chegar, vira vermelho: "O comprovante não chegou · anexe de novo" | `test_aviso_de_anexo_vira_vermelho_quando_o_comprovante_nao_chega` |
| 09/12 | Teste do navegador "corrige local e desconto da instalação" falhou uma vez no GitHub: a escolha "Do SGA" não gravou | O teste trocava o local enquanto a releitura do banco da gravação anterior ainda redesenhava a lista: a escolha caía num campo já trocado | O teste espera o aviso de salvo e a rede parar antes de cada troca | `test_coordenacao_corrige_local_e_desconto_da_instalacao` |
| 10/12 | Rafael viu instalações de novembro da Região dos Lagos (residência) descontando R$ 100 em vez de R$ 50 | Desde a busca de 09/12 06:00 o Power CRM respondia 500/504 nas 6 tentativas: as adesões ficavam sem cotação ("sem cotação: 593" no registro) e, sem cotação, sem cidade (`cid`); sem cidade, a regra da Região dos Lagos não reconhecia ninguém | Sem cidade nova, a adesão fica com a cidade da busca anterior (`CID_ANT` em `app/busca/retorno.py`), como já acontecia com as instalações. As cidades perdidas voltam na primeira busca em que o Power CRM responder | `test_sem_power_crm_a_adesao_mantem_a_cidade_da_busca_anterior` |
| 10/12 | Rafael viu a adesão validada de outubro da Nalva e da Camila errada, sem o nome da Nalva | Na busca das 16h o Power CRM falhou nas 6 tentativas e a busca foi gravada sem cotação nenhuma: sem cotação, as adesões da carteira ficavam sem a vendedora interna (`vs`) e as duas zeravam | Sem Power CRM, a adesão fica com a cotação da busca anterior (nome, telefone, mensalidade, desconto e `vs`: `PC_ANT` em `app/busca/retorno.py`). O que já foi gravado sem cotação volta na primeira busca em que o Power CRM responder | `test_sem_power_crm_a_adesao_mantem_a_cotacao_e_a_vendedora_interna_da_busca_anterior` |
| 26/12 | Planilha de meta batida de dezembro recusada no painel (400, "não tem as colunas Placa e Dia(s) da meta") | O título mudou para "1º dia de meta" e as datas vieram como célula de data do Excel (número), não como texto DD/MM | `app/meta_batida.py` aceita "1º dia de meta", converte a data do Excel e junta os dias de "Pontos no rank 2" | `test_planilha_de_dezembro_com_1o_dia_de_meta_em_celula_de_data` |

### Armadilhas de configuração (não são erros do código)

| Situação | O que fazer |
|---|---|
| Painel do Supabase dá erro "removeChild" ou cliques não funcionam | É o tradutor do Chrome: mostrar a página original (inglês) e marcar "Nunca traduzir este site". |
| Render não conecta no banco ("Network is unreachable") | Usar o endereço do **Session pooler**, não o da conexão direta (o Render não tem IPv6). |
| Hostinger recusa o CNAME ("content is not valid") | No "Aponta para", só `escritorio-do-especialista.onrender.com`, sem `https://` e sem `/`. |
| Pessoa vê "acesso não liberado" mesmo cadastrada | Ver na tabela de Cadastros com qual e-mail ela está ligada; se trocou de conta, mudar o e-mail pelo **Editar**. |

## Próximo passo

Confirme com o Rafael se os pendentes da seção "Onde estamos" foram feitos; depois abra a seção 3 e a etapa 2 da
seção 10 de `docs/ESPECIFICACAO.md` e o script `referencia/scripts/atualizar_retorno.py` (a lógica a portar).
