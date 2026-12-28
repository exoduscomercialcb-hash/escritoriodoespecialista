/* Escritório do Especialista: tela de login, cadastro pelo link, menu principal e painel do administrador.
   Tudo que vem do servidor entra na tela como texto (função h), nunca como HTML. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);

  function h(tag, attrs, ...filhos) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else if (k === 'value') el.value = v;
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const f of filhos.flat()) if (f !== null && f !== undefined && f !== false) el.append(f instanceof Node ? f : String(f));
    return el;
  }
  const svg = (html, cls) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('aria-hidden', 'true'); if (cls) s.setAttribute('class', cls); s.innerHTML = html; return s; };

  async function api(url, opcoes = {}) {
    const init = { credentials: 'same-origin', headers: {} };
    if (opcoes.metodo) init.method = opcoes.metodo;
    if (opcoes.corpo !== undefined) { init.method = init.method || 'POST'; init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(opcoes.corpo); }
    const r = await fetch(url, init);
    let dados = {};
    try { dados = await r.json(); } catch (e) { /* resposta sem JSON */ }
    if (!r.ok) { const err = new Error(dados.erro || 'Não foi possível concluir. Tente de novo.'); err.status = r.status; throw err; }
    return dados;
  }

  let toastT;
  function toast(msg) { const t = $('toast'); t.textContent = msg; t.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => { t.hidden = true; }, 2600); }

  function registrar(aba) { api('/api/acesso', { corpo: { aba } }).catch(() => {}); }

  /* ------------------------------------------------------------ login e cadastro */
  const G_ICON = '<path fill="#4285F4" d="M21.6 12.2c0-.7-.1-1.4-.2-2H12v3.8h5.4a4.6 4.6 0 0 1-2 3v2.5h3.2c1.9-1.7 3-4.3 3-7.3Z"/><path fill="#34A853" d="M12 22c2.7 0 5-.9 6.6-2.4l-3.2-2.5c-.9.6-2 1-3.4 1-2.6 0-4.8-1.8-5.6-4.1H3.1v2.6A10 10 0 0 0 12 22Z"/><path fill="#FBBC05" d="M6.4 14c-.2-.6-.3-1.3-.3-2s.1-1.4.3-2V7.4H3.1a10 10 0 0 0 0 9.2L6.4 14Z"/><path fill="#EA4335" d="M12 5.9c1.5 0 2.8.5 3.8 1.5l2.9-2.9A10 10 0 0 0 3.1 7.4L6.4 10c.8-2.4 3-4.1 5.6-4.1Z"/>';
  const botaoGoogle = (href) => h('a', { class: 'primary gbtn', id: 'go', href }, svg(G_ICON), 'Entrar com Google');

  function telaLogin(...conteudo) {
    $('app').hidden = true; $('login').hidden = false;
    $('loginBody').replaceChildren(...conteudo.flat().filter(Boolean));
  }

  const ERROS_URL = {
    google: 'O Google não confirmou o login. Tente de novo.',
    email: 'Sua conta Google não tem o e-mail confirmado. Use outra conta.',
  };

  // Entrada: CPF (acha o cadastro feito pela coordenação) e WhatsApp (contato). O botão do Google só libera
  // depois dos dois preenchidos (decisão de 08/11: senão as pessoas não preenchem o telefone).
  function formPrimeiroAcesso(jaEntrou) {
    const cpf = h('input', { class: 'field', id: 'paCpf', name: 'cpf', inputmode: 'numeric', autocomplete: 'off', required: true, maxlength: 14, placeholder: '000.000.000-00' });
    const whats = h('input', { class: 'field', id: 'paWhats', name: 'whatsapp', type: 'tel', inputmode: 'tel', autocomplete: 'tel', required: true, maxlength: 20, placeholder: '(21) 98765-4321' });
    const erro = h('p', { class: 'err', id: 'paErro', hidden: true });
    const enviar = jaEntrou ? h('button', { class: 'primary', type: 'submit', id: 'paEnviar', disabled: true }, 'Liberar meu acesso')
      : h('button', { class: 'primary gbtn', type: 'submit', id: 'paEnviar', disabled: true }, svg(G_ICON), 'Entrar com Google');
    const aviso = h('p', { class: 'hint', id: 'paAviso' }, 'Preencha o CPF e o WhatsApp para liberar o botão.');
    const numeros = v => v.replace(/\D/g, '');
    const confere = () => {
      const ok = numeros(cpf.value).length === 11 && numeros(whats.value).length >= 10;
      enviar.disabled = !ok; aviso.hidden = ok;
    };
    cpf.addEventListener('input', confere); whats.addEventListener('input', confere);
    return h('form', { class: 'pa', id: 'paForm', onsubmit: async ev => {
      ev.preventDefault(); erro.hidden = true; enviar.disabled = true;
      try { const r = await api('/api/primeiro-acesso', { corpo: { cpf: cpf.value, whatsapp: whats.value } }); location.assign(r.proximo); }
      catch (e) { erro.textContent = e.message; erro.hidden = false; enviar.disabled = false; }
    } }, h('label', { for: 'paCpf' }, 'CPF', cpf), h('label', { for: 'paWhats' }, 'WhatsApp (com DDD)', whats), erro, enviar, aviso);
  }

  function telaAnonimo(eu) {
    const erro = ERROS_URL[new URLSearchParams(location.search).get('erro')];
    telaLogin(
      eu.aviso ? h('p', { class: 'ok-msg' }, eu.aviso) : null,
      erro ? h('p', { class: 'err' }, erro) : null,
      eu.google_configurado === false ? h('p', { class: 'err' }, 'O login com Google ainda não foi configurado no servidor.') : null,
      h('p', { class: 'hint' }, 'Informe o seu CPF e o seu WhatsApp e entre com a sua conta Google. No primeiro acesso, essa conta Google passa a ser o seu acesso ao escritório.'),
      formPrimeiroAcesso(false),
      h('p', { class: 'hint adm-link' }, h('a', { href: '/auth/login', id: 'entrarAdmin' }, 'Acesso do administrador')));
  }

  function telaSemCadastro(eu) {
    if (eu.dica) return telaNaoLiberado(eu);
    telaLogin(
      h('p', { class: 'quem' }, 'Conta Google: ', h('b', {}, eu.email)),
      h('p', { class: 'hint', id: 'semCadastro' }, 'É o seu primeiro acesso. Informe o seu CPF e o seu WhatsApp para liberar o escritório nesta conta Google.'),
      formPrimeiroAcesso(true),
      h('a', { class: 'btn sec', id: 'outraConta', href: '/auth/sair' }, 'Entrar com outra conta'));
  }

  function telaNaoLiberado(eu, extra) {
    telaLogin(
      extra ? h('p', { class: 'ok-msg' }, extra) : null,
      eu.dica ? h('p', { class: 'ok-msg', id: 'dicaConta' }, eu.dica) : h('p', { class: 'err', id: 'naoLiberado' }, eu.mensagem || 'Seu acesso ainda não foi liberado. Fale com a coordenação.'),
      eu.email ? h('p', { class: 'quem' }, 'Conta Google: ', h('b', {}, eu.email)) : null,
      h('a', { class: 'btn sec', id: 'outraConta', href: '/auth/sair' }, 'Entrar com outra conta'));
  }

  /* ------------------------------------------------------------ app */
  let EU = null;


  function telaApp(eu) {
    EU = eu; $('login').hidden = true; $('app').hidden = false;
    const p = eu.pessoa;
    $('hName').textContent = p.nome;
    $('hWho').textContent = [p.tipo_nome, p.equipe ? 'Equipe ' + p.equipe : null].filter(Boolean).join(' · ');
    if (eu.vendo_como) faixaVerComo(eu.vendo_como);
    if (location.hash !== '#painel' || !eu.painel) { location.replace('/escritorio'); return; }
    carregarAtualizar();
    abrirPainel();
  }

  function faixaVerComo(vc) {
    const sair = h('button', { type: 'button', class: 'btn', id: 'verComoSair' }, 'Sair do ver como');
    sair.addEventListener('click', async () => { sair.disabled = true; try { await api('/api/admin/ver-como/sair', { corpo: {} }); } catch (e) { toast(e.message); } location.reload(); });
    $('app').prepend(h('div', { class: 'vercomo', id: 'verComo', role: 'status' },
      h('span', {}, 'Ver como ligado: a página dos cards abre como ' + vc.nome + ' vê. '), h('a', { href: '/escritorio', class: 'btn' }, 'Abrir a página dele'), sair));
  }

  async function verComo(p, btn) {
    btn.disabled = true;
    try { const r = await api('/api/admin/ver-como', { corpo: { pessoa_id: p.id } }); location.assign(r.ir); }
    catch (e) { toast(e.message); btn.disabled = false; }
  }

  async function carregarAtualizar() {
    try {
      const s = await api('/api/meus-dados/situacao');
      $('updTexto').textContent = s.texto;
      $('updUltima').textContent = s.ultima_atualizacao_txt ? 'Última atualização: ' + s.ultima_atualizacao_txt : 'Disponível em breve.';
      $('btnAtualizar').disabled = !s.disponivel;
    } catch (e) { $('upd').hidden = true; }
  }

  $('btnHome').addEventListener('click', () => { location.href = '/escritorio'; });

  /* ------------------------------------------------------------ painel do administrador */
  let OP = null; // opções: tipos, equipes, líderes
  const ABA_NOME = { entrada: 'Entrou', menu: 'Menu principal', admin_cadastros: 'Painel: Cadastros', admin_links: 'Painel: Links', admin_acessos: 'Painel: Acessos', admin_atualizacoes: 'Painel: Atualizações', portal: 'Portal Comercial' };
  const SIT_CHIP = { pendente: ['chip pend', 'Pendente'], ativo: ['chip ok', 'Ativo'], bloqueado: ['chip bloq', 'Bloqueado'] };

  async function abrirPainel(parte) {
    $('app').classList.remove('mhome'); $('adminView').hidden = false; $('btnHome').hidden = false;
    $('coverEyebrow').textContent = 'Painel do administrador'; $('coverTitle').textContent = 'Cadastros e acessos';
    if (location.hash !== '#painel') history.replaceState(null, '', '#painel');
    window.scrollTo(0, 0);
    try { OP = await api('/api/admin/opcoes'); } catch (e) { toast(e.message); return; }
    mostrarParte(parte || 'cad');
  }

  function mostrarParte(parte) {
    document.querySelectorAll('[data-adm]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.adm === parte)));
    $('admCad').hidden = parte !== 'cad'; $('admAcs').hidden = parte !== 'acs'; $('admAtu').hidden = parte !== 'atu';
    if (parte === 'cad') { registrar('admin_cadastros'); carregarCadastros(); }
    if (parte === 'acs') { registrar('admin_acessos'); prepararAcessos(); }
    if (parte === 'atu') { registrar('admin_atualizacoes'); carregarAtualizacoes(); carregarImportacao(); }
  }
  document.querySelectorAll('[data-adm]').forEach(b => b.addEventListener('click', () => mostrarParte(b.dataset.adm)));

  const opcoesSelect = (lista, atual, vazio) => [...(vazio !== undefined ? [h('option', { value: '' }, vazio)] : []),
    ...lista.map(o => h('option', { value: o.id, selected: String(o.id) === String(atual ?? '') }, o.nome))];

  /* Cadastros (tabela: uma linha por pessoa; E-mail Google e WhatsApp se preenchem no primeiro acesso) */
  let filtroSit = '', buscaT;
  document.querySelectorAll('#cadFiltro [data-sit]').forEach(b => b.addEventListener('click', () => {
    filtroSit = b.dataset.sit;
    document.querySelectorAll('#cadFiltro [data-sit]').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    carregarCadastros();
  }));
  $('cadBusca').addEventListener('input', () => { clearTimeout(buscaT); buscaT = setTimeout(carregarCadastros, 250); });

  const vazio = txt => h('span', { class: 'vazio' }, txt);
  const opcoesLider = (atual, menos) => opcoesSelect(OP.lideres.filter(l => l.id !== menos).map(l => ({ id: l.id, nome: l.nome + (l.equipe ? ' (' + l.equipe + ')' : '') })), atual, 'Sem líder');

  function caixasEquipes(marcadas) {
    const caixa = h('div', { class: 'equipes' }, ...OP.equipes.map(e => h('label', {}, h('input', { type: 'checkbox', value: e, checked: (marcadas || []).includes(e) }), e)));
    caixa.valor = () => [...caixa.querySelectorAll('input:checked')].map(i => i.value);
    return caixa;
  }

  async function carregarCadastros() {
    const q = new URLSearchParams({ situacao: filtroSit, q: $('cadBusca').value });
    let r;
    try { r = await api('/api/admin/pessoas?' + q); } catch (e) { toast(e.message); return; }
    $('cadTotal').textContent = r.pessoas.length + (r.pessoas.length === 1 ? ' cadastro' : ' cadastros');
    $('cadTabela').replaceChildren(
      h('thead', {}, h('tr', {}, ...['Nome', 'CPF', 'Telefone (WhatsApp)', 'E-mail Google', 'Tipo', 'Equipe(s)', 'Líder', 'Situação', ''].map(t => h('th', {}, t)))),
      h('tbody', {}, ...(r.pessoas.length ? r.pessoas.flatMap(linhasPessoa)
        : [h('tr', {}, h('td', { colspan: 9, class: 'empty' }, 'Nenhum cadastro encontrado.'))])));
    prepararNovo();
  }

  function linhasPessoa(p) {
    const eu = p.id === EU.pessoa.id;
    const [chipCls, chipTxt] = SIT_CHIP[p.situacao] || ['chip', p.situacao];
    const aguardando = p.aguardando_primeiro_acesso && p.situacao !== 'bloqueado';
    const editor = h('tr', { class: 'editor', hidden: true }, h('td', { colspan: 9 }, editorPessoa(p)));
    const botao = h('button', { type: 'button', class: 'btn', 'data-acao': 'editar', onclick: () => { editor.hidden = !editor.hidden; botao.textContent = editor.hidden ? 'Editar' : 'Fechar'; } }, 'Editar');
    const linha = h('tr', { class: 'pessoa ' + p.situacao, 'data-pessoa': p.id },
      h('td', {}, h('b', {}, p.nome), eu ? h('small', { class: 'sub' }, 'Você') : null),
      h('td', { class: 'nw' }, p.cpf || vazio('—')),
      h('td', { class: 'nw' }, p.whatsapp || vazio('no 1º acesso')),
      h('td', {}, p.email || vazio('no 1º acesso')),
      h('td', { class: 'nw' }, p.tipo_nome),
      h('td', {}, p.equipe || vazio('—')),
      h('td', {}, p.lider_nome || (p.tipo === 'especialista' ? vazio('sem líder') : '—')),
      h('td', {}, h('div', { class: 'chips' },
        aguardando ? h('span', { class: 'chip aguarda' }, 'Aguardando 1º acesso') : h('span', { class: chipCls }, chipTxt),
        p.faltando.length ? h('span', { class: 'chip alert', title: 'Falta: ' + p.faltando.join(', ') }, 'Falta: ' + p.faltando.join(', ')) : null),
        p.vinculado_em_txt ? h('small', { class: 'sub' }, '1º acesso: ' + p.vinculado_em_txt) : null),
      h('td', {}, botao));
    if (p.situacao === 'pendente') { editor.hidden = false; botao.textContent = 'Fechar'; }
    return [linha, editor];
  }

  function prepararNovo() {
    if ($('novoTipo').options.length) {  // só atualiza a lista de líderes
      $('novoLider').replaceChildren(...opcoesLider($('novoLider').value));
      return;
    }
    $('novoTipo').replaceChildren(...opcoesSelect(OP.tipos.filter(t => t.id !== 'admin' || EU.pessoa.tipo === 'admin'), 'especialista'));
    $('novoEquipes').replaceWith(Object.assign(caixasEquipes([]), { id: 'novoEquipes' }));
    $('novoLider').replaceChildren(...opcoesLider(''));
    const ajusta = () => { $('novoLiderCampo').hidden = $('novoTipo').value !== 'especialista'; };
    $('novoTipo').addEventListener('change', ajusta); ajusta();
  }

  $('novoForm').addEventListener('submit', async ev => {
    ev.preventDefault(); $('novoErro').hidden = true;
    const corpo = { nome: $('novoNome').value, tipo: $('novoTipo').value, cpf: $('novoCpf').value, equipe: $('novoEquipes').valor().join(', ') || null,
      whatsapp: $('novoWhats').value || null,
      email: $('novoEmail').value || null,
      lider_id: $('novoTipo').value === 'especialista' && $('novoLider').value ? Number($('novoLider').value) : null };
    try {
      await api('/api/admin/pessoas', { corpo });
      toast('Cadastro feito. No primeiro acesso, a pessoa informa o CPF e entra com o Google.');
      for (const id of ['novoNome', 'novoCpf', 'novoWhats', 'novoEmail']) $(id).value = '';
      $('novoEquipes').querySelectorAll('input').forEach(i => { i.checked = false; });
      OP = await api('/api/admin/opcoes'); carregarCadastros();
    } catch (e) { $('novoErro').textContent = e.message; $('novoErro').hidden = false; }
  });

  $('impArquivo').addEventListener('change', async ev => {
    const arq = ev.target.files[0]; if (!arq) return;
    $('impTexto').value = await arq.text(); ev.target.value = '';
  });

  $('impEnviar').addEventListener('click', async () => {
    const res = $('impResultado'); res.replaceChildren(); $('impEnviar').disabled = true;
    try {
      const r = await api('/api/admin/importar', { corpo: { texto: $('impTexto').value } });
      if (r.importado) {
        const extras = [r.lideres_pela_equipe ? r.lideres_pela_equipe + ' liderado(s) ligado(s) ao líder pela equipe' : null,
          r.ligado_ao_admin ? 'o CPF de administrador foi ligado ao seu cadastro' : null].filter(Boolean);
        res.replaceChildren(h('p', { class: 'ok-msg' }, 'Planilha importada: ' + r.criados + ' cadastro(s) novo(s) e ' + r.atualizados + ' atualizado(s)' + (extras.length ? '; ' + extras.join('; ') : '') + '.'));
        $('impTexto').value = ''; OP = await api('/api/admin/opcoes'); carregarCadastros();
      } else {
        res.replaceChildren(h('p', { class: 'err' }, 'Nada foi gravado. Corrija estas linhas da planilha e importe de novo:'),
          h('ul', { class: 'imp-res' }, ...r.erros.map(e => h('li', {}, 'Linha ' + e.linha + ': ' + e.mensagem))));
      }
    } catch (e) { res.replaceChildren(h('p', { class: 'err' }, e.message)); }
    $('impEnviar').disabled = false;
  });

  function editorPessoa(p) {
    const eu = p.id === EU.pessoa.id;
    const f = {
      nome: h('input', { class: 'field', value: p.nome, maxlength: 120 }),
      tipo: h('select', { class: 'field', disabled: eu }, ...opcoesSelect(OP.tipos, p.tipo)),
      equipes: caixasEquipes(p.equipes),
      lider_id: h('select', { class: 'field' }, ...opcoesLider(p.lider_id, p.id)),
      cpf: h('input', { class: 'field', value: p.cpf || '', inputmode: 'numeric', maxlength: 14 }),
      whatsapp: h('input', { class: 'field', value: p.whatsapp || '', type: 'tel', maxlength: 20 }),
      email: h('input', { class: 'field', value: p.email || '', type: 'email', maxlength: 254, disabled: eu }),
    };
    const campoLider = h('label', {}, 'Líder', f.lider_id);
    const ajustaLider = () => { campoLider.hidden = f.tipo.value !== 'especialista'; };
    f.tipo.addEventListener('change', ajustaLider); ajustaLider();
    const form = h('div', { class: 'pc-form' },
      h('label', {}, 'Nome', f.nome), h('label', {}, 'Tipo de conta', f.tipo),
      campoLider,
      h('label', {}, 'CPF', f.cpf), h('label', {}, 'Telefone (WhatsApp)', f.whatsapp),
      h('label', {}, 'E-mail Google ', h('small', {}, '(a pessoa só entra com este e-mail)'), f.email),
      h('fieldset', { class: 'equipes-campo' }, h('legend', {}, 'Equipe(s)'), f.equipes));
    const erro = h('p', { class: 'err', hidden: true });
    const valores = () => ({ nome: f.nome.value, tipo: f.tipo.value, equipe: f.equipes.valor().join(', ') || null,
      cpf: f.cpf.value || null, whatsapp: f.whatsapp.value || null, ...(eu ? {} : { email: f.email.value || null }),
      lider_id: f.tipo.value === 'especialista' && f.lider_id.value ? Number(f.lider_id.value) : null });

    async function salvar(btn, corpo, msg) {
      erro.hidden = true; btn.disabled = true;
      try { await api('/api/admin/pessoas/' + p.id, { metodo: 'PATCH', corpo }); toast(msg); OP = await api('/api/admin/opcoes'); carregarCadastros(); }
      catch (e) { erro.textContent = e.message; erro.hidden = false; btn.disabled = false; }
    }
    const botoes = [];
    const b = (txt, cls, fn) => { const el = h('button', { type: 'button', class: 'btn ' + cls, onclick: () => fn(el) }, txt); botoes.push(el); return el; };
    if (p.situacao === 'pendente') b('Aprovar', 'go', el => salvar(el, { ...valores(), situacao: 'ativo' }, 'Cadastro aprovado.'));
    if (p.situacao === 'bloqueado') b('Liberar acesso', 'go', el => salvar(el, { ...valores(), situacao: 'ativo' }, 'Acesso liberado.'));
    b('Salvar', '', el => salvar(el, valores(), 'Cadastro salvo.'));
    if (p.situacao !== 'bloqueado' && !eu) b('Bloquear', 'no', el => { if (confirm('Bloquear o acesso de ' + p.nome + '?')) salvar(el, { situacao: 'bloqueado' }, 'Acesso bloqueado.'); });
    if (p.situacao === 'ativo' && !eu) b('Ver como', '', el => verComo(p, el));
    if (!eu) b('Excluir', 'no', async el => {
      if (!confirm('Excluir o cadastro de ' + p.nome + '? Os acessos registrados dessa pessoa também são apagados. Não dá para desfazer.')) return;
      erro.hidden = true; el.disabled = true;
      try { await api('/api/admin/pessoas/' + p.id + '/excluir', { corpo: {} }); toast('Cadastro excluído.'); OP = await api('/api/admin/opcoes'); carregarCadastros(); }
      catch (e) { erro.textContent = e.message; erro.hidden = false; el.disabled = false; }
    });
    return h('div', { class: 'pc ' + p.situacao, 'data-editor': p.id }, form, erro, h('div', { class: 'pc-act' }, ...botoes));
  }

  /* Atualizações: última busca de cada fonte, erros, trava do SGA e teste de conexão */
  async function carregarAtualizacoes() {
    let r;
    try { r = await api('/api/admin/atualizacoes'); } catch (e) { toast(e.message); return; }
    $('atuBuscar').hidden = EU.pessoa.tipo !== 'admin';
    $('atuComprovantes').hidden = EU.pessoa.tipo !== 'admin';
    $('atuPrints').hidden = EU.pessoa.tipo !== 'admin';
    $('boxConferir').hidden = EU.pessoa.tipo !== 'admin';
    $('boxMeta').hidden = EU.pessoa.tipo !== 'admin';
    $('boxSemSga').hidden = EU.pessoa.tipo !== 'admin';
    if (EU.pessoa.tipo === 'admin') carregarSemSga();
    $('boxReat').hidden = EU.pessoa.tipo !== 'admin';
    $('boxPortal').hidden = EU.pessoa.tipo !== 'admin';
    if (EU.pessoa.tipo === 'admin') situacaoPortal();
    const pausa = $('atuPausa');
    $('atuPausaBox').hidden = !r.sga_pausado;
    $('atuRetirarPausa').hidden = EU.pessoa.tipo !== 'admin';
    if (r.sga_pausado) pausa.textContent = 'SGA pausado até ' + r.sga_pausado.ate_txt + ': ' + r.sga_pausado.motivo + '. Nenhuma busca chama o SGA antes disso.';
    $('atuProxima').textContent = r.busca_automatica ? 'Próxima busca completa do SGA: ' + r.proxima_busca_sga_txt + '.'
      : 'Busca automática desligada neste servidor (só roda pelo botão).';
    if (r.comprovantes_automatico) $('atuProxima').textContent += ' Comprovantes do Drive: de hora em hora, aos :25 (7h às 15h e 17h às 22h).';
    if (r.prints_automatico) $('atuProxima').textContent += ' Prints de reativação do Drive: nos mesmos horários, logo depois dos comprovantes.';
    $('atuFontes').replaceChildren(...r.fontes.map(f => h('div', { class: 'atu-fonte', 'data-fonte': f.fonte },
      h('b', {}, f.nome),
      h('span', { class: f.ultimo_ok_txt ? 'chip ok' : 'chip' }, f.ultimo_ok_txt ? 'Último sucesso: ' + f.ultimo_ok_txt + (f.ultimo_ok_tipo === 'teste' ? ' (teste)' : '') : 'Ainda sem busca'),
      f.rodando ? h('span', { class: 'chip aguarda' }, 'Rodando agora') : null,
      f.ultimo_erro ? h('small', { class: 'sub erro-fonte' }, 'Último erro (' + f.ultimo_erro_txt + '): ' + f.ultimo_erro) : null)));
    $('atuHistorico').replaceChildren(
      h('thead', {}, h('tr', {}, ...['Início', 'Fim', 'Fonte', 'Tipo', 'Resultado', 'Mensagem'].map(t => h('th', {}, t)))),
      h('tbody', {}, ...(r.historico.length ? r.historico.map(a => h('tr', {},
        h('td', { class: 'nw' }, a.inicio_txt), h('td', { class: 'nw' }, a.fim_txt || '—'), h('td', { class: 'nw' }, a.fonte_nome),
        h('td', {}, a.tipo), h('td', {}, a.ok === null ? h('span', { class: 'chip aguarda' }, 'rodando') : h('span', { class: a.ok ? 'chip ok' : 'chip bloq' }, a.ok ? 'ok' : 'erro')),
        h('td', {}, a.mensagem || '')))
        : [h('tr', {}, h('td', { colspan: 6, class: 'empty' }, 'Nenhuma busca registrada ainda.'))])));
  }

  // Importação dos dados do sistema atual (arquivo do Claude que tem o Kit)
  function resumoImportacao(r) {
    if (!r.importado) return [h('p', { class: 'hint' }, 'Ainda não houve importação.')];
    return [h('p', { class: 'ok-msg' }, 'Importado em ' + r.importado_em_txt + ': meses ' + r.meses.join(' a ') + ', ' + r.especialistas + ' especialistas, ' + r.linhas_remarketing + ' linhas no remarketing, equipes ' + r.equipes.join(', ') + '.'),
      ...(r.sem_ligacao.length ? [h('p', { class: 'err' }, 'Sem dados ligados (o nome do cadastro não bate com o nome no SGA): ' + r.sem_ligacao.map(x => x.nome).join(', ') + '.')] : []),
      ...ligacoes(r)];
  }
  /* 03/12: ligar à mão o cadastro ao especialista do sistema atual (ex.: vendedora interna com o apelido do Power CRM) */
  function ligacoes(r) {
    const partes = [];
    const pessoas = (r.sem_ligacao || []).filter(x => x.tipo !== 'lider');
    if (pessoas.length && (r.livres || []).length) {
      partes.push(h('p', { class: 'hint' }, 'Ligue cada cadastro ao especialista do sistema atual (a sugestão já vem marcada quando o nome parece o mesmo):'));
      for (const x of pessoas) {
        const sel = h('select', { class: 'field', 'aria-label': 'Especialista de ' + x.nome, 'data-ligar': x.id },
          h('option', { value: '' }, 'Escolha o especialista…'),
          ...r.livres.map(e => h('option', { value: e.chave, selected: e.chave === x.sugestao ? '' : null }, e.nome)));
        const b = h('button', { class: 'btn', type: 'button' }, 'Ligar');
        b.addEventListener('click', () => ligar(x.id, sel.value, b));
        partes.push(h('div', { class: 'row lig-row' }, h('span', { class: 'lig-nome' }, x.nome), sel, b));
      }
    }
    if ((r.ligados || []).length) {
      partes.push(h('p', { class: 'hint' }, 'Ligados à mão:'));
      for (const x of r.ligados) {
        const b = h('button', { class: 'btn sm', type: 'button' }, 'Desligar');
        b.addEventListener('click', () => ligar(x.id, '', b));
        partes.push(h('div', { class: 'row lig-row' }, h('span', { class: 'lig-nome' }, x.nome + ' → ' + x.especialista), b));
      }
    }
    return partes;
  }
  async function ligar(pessoaId, especialista, botao) {
    if (especialista === undefined) return;
    botao.disabled = true;
    try {
      const r = await api('/api/admin/ligar-especialista', { corpo: { pessoa_id: pessoaId, especialista } });
      $('impAtualSituacao').replaceChildren(...resumoImportacao(r));
      toast(especialista ? 'Cadastro ligado aos dados.' : 'Ligação desfeita.');
    } catch (e) { toast(e.message); botao.disabled = false; }
  }
  let ARQ_ATUAL = null;
  $('impAtualArquivo').addEventListener('change', ev => {
    ARQ_ATUAL = ev.target.files[0] || null; ev.target.value = '';
    $('impAtualNome').textContent = ARQ_ATUAL ? ARQ_ATUAL.name : ''; $('impAtualEnviar').disabled = !ARQ_ATUAL;
  });
  $('impAtualEnviar').addEventListener('click', async () => {
    const res = $('impAtualResultado'); $('impAtualEnviar').disabled = true; res.replaceChildren(h('p', { class: 'hint' }, 'Importando…'));
    try {
      let corpo; try { corpo = JSON.parse(await ARQ_ATUAL.text()); } catch (e) { throw new Error('O arquivo não é um JSON válido.'); }
      res.replaceChildren(...resumoImportacao(await api('/api/admin/importar-sistema-atual', { corpo })));
    } catch (e) { res.replaceChildren(h('p', { class: 'err' }, e.message)); }
    $('impAtualEnviar').disabled = !ARQ_ATUAL;
  });
  async function carregarImportacao() {
    try { $('impAtualSituacao').replaceChildren(...resumoImportacao(await api('/api/admin/importacao'))); } catch (e) { /* sem painel */ }
  }

  $('atuTestar').addEventListener('click', async () => {
    const b = $('atuTestar'); b.disabled = true; $('atuResultado').replaceChildren(h('p', { class: 'hint' }, 'Testando…'));
    try {
      const r = await api('/api/admin/atualizacoes/testar', { corpo: {} });
      $('atuResultado').replaceChildren(...[['SGA', r.sga], ['Power CRM', r.powercrm], ['Google Drive', r.drive]].map(([n, x]) => h('p', { class: x.ok ? 'ok-msg' : 'err' }, n + ': ' + x.mensagem)));
      carregarAtualizacoes();
    } catch (e) { $('atuResultado').replaceChildren(h('p', { class: 'err' }, e.message)); }
    b.disabled = false;
  });

  $('atuRetirarPausa').addEventListener('click', async () => {
    if (!confirm('Tire a pausa só se tiver certeza de que o acesso do SGA está funcionando (por exemplo: o sistema atual se atualizou normalmente). Se o SGA tiver bloqueado de verdade, insistir piora o bloqueio. Tirar a pausa?')) return;
    try {
      const r = await api('/api/admin/atualizacoes/retirar-pausa', { corpo: {} });
      $('atuResultado').replaceChildren(h('p', { class: r.ok ? 'ok-msg' : 'err' }, r.mensagem));
      carregarAtualizacoes();
    } catch (e) { $('atuResultado').replaceChildren(h('p', { class: 'err' }, e.message)); }
  });
  $('atuBuscar').addEventListener('click', async () => {
    if (!confirm('A busca completa usa o mesmo acesso do SGA que o sistema atual e leva alguns minutos. Não rode no mesmo horário das tarefas do sistema atual. Rodar agora?')) return;
    const b = $('atuBuscar'); b.disabled = true;
    try {
      const r = await api('/api/admin/atualizacoes/busca', { corpo: {} });
      $('atuResultado').replaceChildren(h('p', { class: r.ok ? 'ok-msg' : 'err' }, r.mensagem));
      carregarAtualizacoes();
    } catch (e) { $('atuResultado').replaceChildren(h('p', { class: 'err' }, e.message)); }
    b.disabled = false;
  });

  $('atuComprovantes').addEventListener('click', async () => {
    const b = $('atuComprovantes'); b.disabled = true; $('atuResultado').replaceChildren(h('p', { class: 'hint' }, 'Lendo os comprovantes do Drive…'));
    try {
      const r = await api('/api/admin/atualizacoes/comprovantes', { corpo: {} });
      $('atuResultado').replaceChildren(h('p', { class: r.ok ? 'ok-msg' : 'err' }, r.mensagem));
      carregarAtualizacoes();
    } catch (e) { $('atuResultado').replaceChildren(h('p', { class: 'err' }, e.message)); }
    b.disabled = false;
  });

  $('atuPrints').addEventListener('click', async () => {
    const b = $('atuPrints'); b.disabled = true; $('atuResultado').replaceChildren(h('p', { class: 'hint' }, 'Lendo os prints de reativação do Drive…'));
    try {
      const r = await api('/api/admin/atualizacoes/prints', { corpo: {} });
      $('atuResultado').replaceChildren(h('p', { class: r.ok ? 'ok-msg' : 'err' }, r.mensagem));
      carregarAtualizacoes();
    } catch (e) { $('atuResultado').replaceChildren(h('p', { class: 'err' }, e.message)); }
    b.disabled = false;
  });

  /* Conferir veículo no SGA: os campos que o SGA devolveu e o diagnóstico das regras da busca */
  const CONF_CAMPOS = [['codigo_veiculo', 'Código do veículo'], ['placa', 'Placa'], ['chassi', 'Chassi'], ['modelo', 'Modelo'],
    ['data_contrato', 'Data do contrato'], ['codigo_situacao', 'Código da situação'], ['descricao_situacao', 'Situação'],
    ['nome_voluntario', 'Especialista (voluntário)'], ['codigo_cooperativa', 'Cooperativa'], ['data_alteracao', 'Última alteração'],
    ['codigo_associado', 'Matrícula do associado']];
  function resultadoConferencia(r) {
    const partes = [h('p', { class: r.diagnostico.length && !r.diagnostico.some(i => i.ok === false) ? 'ok-msg' : 'err' }, r.conclusao)];
    for (const a of r.avisos || []) partes.push(h('p', { class: 'hint' }, a));
    if (r.sga || r.listagem) {
      const val = v => (v === null || v === undefined || v === '') ? '—' : String(v);
      partes.push(h('div', { class: 'tscroll' }, h('table', { class: 'vtab conf-tab', id: 'confCampos' },
        h('thead', {}, h('tr', {}, h('th', {}, 'Campo'), h('th', {}, 'Ficha do veículo'), h('th', {}, 'Lista por data de contrato'))),
        h('tbody', {}, ...CONF_CAMPOS.map(([c, nome]) => {
          const a = r.sga ? val(r.sga[c]) : '—', b = r.listagem ? val(r.listagem[c]) : '—';
          return h('tr', { class: r.sga && r.listagem && a !== b ? 'conf-dif' : null }, h('td', { class: 'nw' }, nome), h('td', {}, a), h('td', {}, b));
        })))));
    }
    if (r.diagnostico.length) {
      partes.push(h('div', { class: 'tscroll' }, h('table', { class: 'vtab conf-tab', id: 'confDiagnostico' },
        h('thead', {}, h('tr', {}, h('th', {}, 'Regra da busca'), h('th', {}, 'Resultado'), h('th', {}, 'Detalhe'))),
        h('tbody', {}, ...r.diagnostico.map(i => h('tr', { class: i.ok === true ? 'conf-ok' : i.ok === false ? 'conf-nao' : 'conf-aviso' },
          h('td', { class: 'nw' }, i.item),
          h('td', {}, h('span', { class: i.ok === true ? 'chip ok' : i.ok === false ? 'chip bloq' : 'chip aguarda' }, i.ok === true ? 'ok' : i.ok === false ? 'fica de fora' : 'atenção')),
          h('td', {}, i.texto)))))));
    }
    partes.push(h('p', { class: 'hint' }, r.chamadas + ' chamada(s) ao SGA.'));
    return partes;
  }
  $('confForm').addEventListener('submit', async ev => {
    ev.preventDefault();
    const busca = $('confBusca').value.trim(), res = $('confResultado');
    if (!busca) { res.replaceChildren(h('p', { class: 'err' }, 'Informe a placa, o chassi ou o código do veículo.')); return; }
    const b = $('confEnviar'); b.disabled = true; res.replaceChildren(h('p', { class: 'hint' }, 'Consultando o SGA…'));
    try {
      const r = await api('/api/admin/conferir-veiculo', { corpo: { busca, data: $('confData').value || null } });
      res.replaceChildren(...(r.ok ? resultadoConferencia(r) : [h('p', { class: 'err' }, r.mensagem)]));
      carregarAtualizacoes();
    } catch (e) { res.replaceChildren(h('p', { class: 'err' }, e.message)); }
    b.disabled = false;
  });

  /* Lista de reativação do mês (planilha "Recuperados" do SGA): a conferência dos prints usa esta lista (06/12) */
  const REAT = { arquivo: null };
  (() => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - 1); $('reatMes').value = d.toISOString().slice(0, 7); })();
  $('reatArquivo').addEventListener('change', async ev => {
    const arq = ev.target.files[0]; ev.target.value = ''; $('reatResultado').replaceChildren();
    if (!arq) return;
    const bytes = new Uint8Array(await arq.arrayBuffer()); let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    REAT.arquivo = btoa(bin); $('reatNome').textContent = arq.name;
  });
  $('reatForm').addEventListener('submit', async ev => {
    ev.preventDefault();
    const res = $('reatResultado');
    if (!REAT.arquivo) { res.replaceChildren(h('p', { class: 'err' }, 'Escolha a planilha.')); return; }
    $('reatEnviar').disabled = true; res.replaceChildren(h('p', { class: 'hint' }, 'Enviando…'));
    try {
      const r = await api('/api/admin/reativacao/lista', { corpo: { arquivo: REAT.arquivo, mes: $('reatMes').value } });
      res.replaceChildren(h('p', { class: 'ok-msg' }, 'Lista de ' + r.mes.split('-').reverse().join('/') + ' guardada: ' + r.linhas + ' associado(s) · ' + r.equipes.map(e => (e.t || 'sem equipe') + ' ' + e.n).join(' · ') + '.'));
    } catch (e) { res.replaceChildren(h('p', { class: 'err' }, e.message)); }
    $('reatEnviar').disabled = false;
  });

  /* Rastreador não cobrado por meta batida (comp/regras): confere a planilha e só grava quando o administrador pede */
  const META = { arquivo: null };
  (() => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - 1); $('metaMes').value = d.toISOString().slice(0, 7); })();
  $('metaArquivo').addEventListener('change', async ev => {
    const arq = ev.target.files[0]; ev.target.value = ''; $('metaGravar').hidden = true; $('metaResultado').replaceChildren();
    if (!arq) return;
    const bytes = new Uint8Array(await arq.arrayBuffer()); let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    META.arquivo = btoa(bin); $('metaNome').textContent = arq.name;
  });
  function resultadoMeta(r) {
    const partes = [h('p', { class: 'ok-msg' }, (r.gravado ? 'Gravado. ' : 'Conferência: ') + r.veiculos + ' veículo(s) na planilha · ' +
      r.novos + ' novo(s) · ' + r.atualizados + ' atualizado(s) · ' + r.iguais + ' já estavam assim' +
      (r.gravado ? ' · ' + r.adesoes_mudaram + ' adesão(ões) mudaram nos cards.' : '. Exemplo de observação: "' + r.exemplo + '".'))];
    const lista = (titulo, itens, txt) => { if (itens.length) partes.push(h('p', { class: 'hint' }, h('b', {}, titulo + ' (' + itens.length + '): '), itens.map(txt).join(' · '))); };
    lista('Contrato de outro mês no SGA: continuam cobrados', r.contrato_outro_mes, i => i.ref + (i.nome ? ' (' + i.nome + ')' : ''));
    lista('Não gravados', r.conflitos, i => i.ref + ': ' + i.motivo);
    lista('Linhas ignoradas', r.ignoradas, i => i.aba + ', linha ' + i.linha + ' (' + i.ref + '): ' + i.motivo);
    if (!r.gravado && !(r.novos + r.atualizados)) {  // 28/12: sem isto o botão Gravar some sem explicação
      const foraDoMes = r.ignoradas.some(i => i.motivo.startsWith('dia de meta fora do mês'));
      partes.unshift(h('p', { class: 'err' }, !r.veiculos && foraDoMes
        ? 'Nada para gravar: os dias de meta da planilha são de outro mês. Troque o "Mês da meta" e clique em Conferir de novo.'
        : 'Nada novo para gravar' + (r.iguais ? ': esses veículos já estavam gravados.' : '.')));
    }
    return partes;
  }
  async function enviarMeta(gravar) {
    const res = $('metaResultado');
    if (!META.arquivo) { res.replaceChildren(h('p', { class: 'err' }, 'Escolha a planilha.')); return; }
    $('metaConferir').disabled = $('metaGravar').disabled = true;
    res.replaceChildren(h('p', { class: 'hint' }, gravar ? 'Gravando…' : 'Conferindo…'));
    try {
      const r = await api('/api/admin/meta-batida', { corpo: { arquivo: META.arquivo, mes: $('metaMes').value, gravar } });
      res.replaceChildren(...resultadoMeta(r));
      $('metaGravar').hidden = gravar || !(r.novos + r.atualizados);
    } catch (e) { res.replaceChildren(h('p', { class: 'err' }, e.message)); }
    $('metaConferir').disabled = $('metaGravar').disabled = false;
  }
  $('metaForm').addEventListener('submit', ev => { ev.preventDefault(); enviarMeta(false); });
  $('metaGravar').addEventListener('click', () => enviarMeta(true));
  $('metaMes').addEventListener('change', () => { $('metaGravar').hidden = true; });

  /* Portal Comercial (20/12): o .html baixado do Claude (e o PDF), guardado no banco e aberto pelo card do menu */
  const PORTAL = { arquivos: [] };
  const tamanho = b => b >= 1048576 ? (b / 1048576).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + ' MB' : Math.max(1, Math.round(b / 1024)) + ' KB';
  function mostrarPortal(r) {
    const el = $('portalSituacao');
    if (!r.arquivos.length) { el.replaceChildren(h('p', { class: 'hint' }, 'Nenhum arquivo enviado ainda: o card mostra o aviso "ainda não foi colocado".')); return; }
    el.replaceChildren(h('p', { class: 'hint' }, h('b', {}, 'No escritório: '), r.arquivos.map(a => (a.nome === 'index.html' ? 'página do portal' : a.nome) + ' (' + tamanho(a.bytes) + (a.em ? ', ' + new Date(a.em).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '') + (a.por ? ', ' + a.por : '') + ')').join(' · ')));
  }
  async function situacaoPortal() { try { mostrarPortal(await api('/api/admin/portal')); } catch (e) { /* o painel segue sem a situação */ } }
  $('portalArquivos').addEventListener('change', async ev => {
    const lista = [...ev.target.files]; ev.target.value = ''; PORTAL.arquivos = [];
    for (const arq of lista) {
      const bytes = new Uint8Array(await arq.arrayBuffer()); let bin = '';
      for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      PORTAL.arquivos.push({ nome: arq.name, arquivo: btoa(bin) });
    }
    $('portalNome').textContent = lista.map(a => a.name).join(', ');
  });
  $('portalForm').addEventListener('submit', async ev => {
    ev.preventDefault();
    const res = $('portalResultado');
    if (!PORTAL.arquivos.length) { res.replaceChildren(h('p', { class: 'err' }, 'Escolha o arquivo do portal.')); return; }
    $('portalEnviar').disabled = true; res.replaceChildren(h('p', { class: 'hint' }, 'Enviando…'));
    try {
      const r = await api('/api/admin/portal', { corpo: { arquivos: PORTAL.arquivos } });
      res.replaceChildren(h('p', { class: 'ok-msg' }, 'Portal Comercial atualizado. Quem abrir o card agora já vê esta versão.'));
      mostrarPortal(r); PORTAL.arquivos = []; $('portalNome').textContent = '';
    } catch (e) { res.replaceChildren(h('p', { class: 'err' }, e.message)); }
    $('portalEnviar').disabled = false;
  });

  /* 28/12: especialistas sem SGA (as adesões dele no Power CRM ficam no nome dele) */
  function desenharSemSga(r) {
    const lista = r.lista || [];
    $('semSgaLista').replaceChildren(...(lista.length ? lista.map(x => {
      const b = h('button', { class: 'btn sm', type: 'button' }, 'Retirar');
      b.addEventListener('click', () => mudarSemSga(x.nome, x.eq, true, b));
      return h('div', { class: 'row lig-row' }, h('span', { class: 'lig-nome' }, x.nome + ' · ' + x.eq), b);
    }) : [h('p', { class: 'hint' }, 'Nenhum especialista na lista.')]));
  }
  async function carregarSemSga() {
    if (!$('semSgaEquipe').options.length) $('semSgaEquipe').replaceChildren(...opcoesSelect(OP.equipes.map(e => ({ id: e, nome: e })), '', 'Equipe…'));
    try { desenharSemSga(await api('/api/admin/sem-sga')); } catch (e) { toast(e.message); }
  }
  async function mudarSemSga(nome, equipe, retirar, botao) {
    botao.disabled = true;
    try {
      desenharSemSga(await api('/api/admin/sem-sga', { corpo: { nome, equipe, retirar } }));
      toast(retirar ? 'Retirado da lista.' : 'Adicionado. Vale a partir da próxima busca completa.');
      if (!retirar) $('semSgaNome').value = '';
    } catch (e) { toast(e.message); }
    botao.disabled = false;
  }
  $('semSgaForm').addEventListener('submit', ev => { ev.preventDefault(); mudarSemSga($('semSgaNome').value, $('semSgaEquipe').value, false, $('semSgaAdd')); });

  /* Acessos */
  async function prepararAcessos() {
    try {
      const todos = await api('/api/admin/pessoas');
      const atual = $('acsPessoa').value;
      $('acsPessoa').replaceChildren(...opcoesSelect(todos.pessoas.map(p => ({ id: p.id, nome: p.nome })), atual, 'Todas as pessoas'));
      if (!$('acsEquipe').options.length) $('acsEquipe').replaceChildren(...opcoesSelect(OP.equipes.map(e => ({ id: e, nome: e })), '', 'Todas as equipes'));
    } catch (e) { toast(e.message); return; }
    carregarAcessos();
  }
  $('acsForm').addEventListener('submit', ev => { ev.preventDefault(); carregarAcessos(); });

  async function carregarAcessos() {
    const q = new URLSearchParams();
    for (const [k, id] of [['pessoa_id', 'acsPessoa'], ['equipe', 'acsEquipe'], ['de', 'acsDe'], ['ate', 'acsAte']]) if ($(id).value) q.set(k, $(id).value);
    let r;
    try { r = await api('/api/admin/acessos?' + q); } catch (e) { toast(e.message); return; }
    const nomeAba = a => ABA_NOME[a] || a;
    $('acsResumo').replaceChildren(
      h('thead', {}, h('tr', {}, ...['Pessoa', 'Equipe', 'Entradas', 'Último acesso', 'Primeiro acesso', 'Abas abertas'].map((t, i) => h('th', { class: i === 2 ? 'r' : null }, t)))),
      h('tbody', {}, ...(r.resumo.length ? r.resumo.map(x => h('tr', { 'data-pessoa': x.pessoa_id },
        h('td', {}, x.nome, h('small', { class: 'sub' }, x.tipo_nome)), h('td', { class: 'nw' }, x.equipe || '—'),
        h('td', { class: 'r' }, x.entradas), h('td', { class: 'nw' }, x.ultimo_txt), h('td', { class: 'nw' }, x.primeiro_txt),
        h('td', {}, h('div', { class: 'abas' }, ...Object.entries(x.abas).map(([a, n]) => h('span', { class: 'chip' }, nomeAba(a) + ' · ' + n))))))
        : [h('tr', {}, h('td', { colspan: 6, class: 'empty' }, 'Nenhum acesso no período.'))])));
  }

  /* ------------------------------------------------------------ início */
  async function iniciar() {
    let eu;
    try { eu = await api('/api/eu'); } catch (e) { return telaLogin(h('p', { class: 'err' }, 'Não foi possível falar com o servidor. Aperte F5 para tentar de novo.')); }
    if (eu.estado === 'ativo') return telaApp(eu);
    if (eu.estado === 'anonimo') return telaAnonimo(eu);
    if (eu.estado === 'sem_cadastro') return telaSemCadastro(eu);
    return telaNaoLiberado(eu);
  }
  iniciar();
})();
