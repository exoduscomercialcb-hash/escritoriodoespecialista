/* Adaptador: a página dos cards (cards.js, vinda da página atual) usa window.claude.use('db' | 'user' | 'assets' |
   'downloads'), que existia na página publicada no Claude. Aqui, 'db' conversa com /api/banco do servidor
   (coleção + documento, mesmas operações); as mudanças de outras pessoas chegam a cada 20 segundos.
   Como num banco em tempo real, o onSnapshot só chama a página de novo quando o conteúdo mudou (a busca de 20 em 20
   segundos não redesenha a lista à toa, por exemplo com alguém digitando um valor pago) e nunca com uma resposta mais
   velha do que a última entregue.
   'assets' (envio de prints) e 'downloads' ficam para a etapa 4: devolvem null e a página usa o caminho alternativo. */
(() => {
  'use strict';
  const INTERVALO = 20000;
  const assinaturas = new Set();

  async function pedir(metodo, caminho, corpo) {
    const init = { method: metodo, credentials: 'same-origin', headers: { 'Content-Type': 'application/json' } };
    if (corpo !== undefined) init.body = JSON.stringify(corpo);
    const r = await fetch('/api/banco/' + caminho, init);
    let dados = {};
    try { dados = await r.json(); } catch (e) { /* sem corpo */ }
    if (!r.ok) { const e = new Error(dados.erro || ('erro ' + r.status)); e.code = r.status === 404 ? 'not-found' : 'erro'; throw e; }
    return dados;
  }

  const fotoDoc = (id, data, existe) => ({ id, exists: existe, data: () => (existe ? data : undefined) });

  function avisar(colecao) { assinaturas.forEach(a => { if (a.colecao === colecao) a.buscar(); }); }

  // pede o caminho e só entrega à página se mudou desde a última entrega desta assinatura.
  // 29/11: nunca dois pedidos da mesma assinatura ao mesmo tempo. Com o banco lento, a busca de 20 em 20 s empilhava
  // pedidos (22 assinaturas por aba) e o servidor ficou 45 min sem responder. Se pedirem de novo durante um pedido
  // (ex.: logo depois de gravar), faz só mais um ao terminar.
  function quandoMudar(caminho, entregar, falha) {
    let ultimo = null, emCurso = null, deNovo = false;
    const buscar = () => {
      if (emCurso) { deNovo = true; return emCurso; }
      emCurso = pedir('GET', caminho).then(r => {
        const texto = JSON.stringify(r);
        if (texto === ultimo) return;
        ultimo = texto;
        entregar(r);
      }, e => falha && falha(e)).finally(() => {
        emCurso = null;
        if (deNovo) { deNovo = false; buscar(); }
      });
      return emCurso;
    };
    return buscar;
  }

  // com a aba escondida não busca (o navegador junta os relógios atrasados e dispara tudo de uma vez ao voltar);
  // ao voltar, busca uma vez
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) assinaturas.forEach(a => a.buscar());
  });

  function assinar(colecao, buscar) {
    const a = { colecao, buscar };
    assinaturas.add(a);
    buscar();
    const t = setInterval(() => { if (!document.hidden) buscar(); }, INTERVALO);
    return () => { clearInterval(t); assinaturas.delete(a); };
  }

  function doc(colecao, id) {
    const caminho = encodeURIComponent(colecao) + '/' + encodeURIComponent(id);
    return {
      id,
      async get() { const r = await pedir('GET', caminho); return fotoDoc(id, r.data, r.exists); },
      async set(dados) { await pedir('PUT', caminho, dados); avisar(colecao); },
      async update(dados) { await pedir('PATCH', caminho, dados); avisar(colecao); },
      async delete() { await pedir('DELETE', caminho, {}); avisar(colecao); },
      onSnapshot(ok, falha) {
        return assinar(colecao, quandoMudar(caminho, r => ok(fotoDoc(id, r.data, r.exists)), falha));
      },
    };
  }

  function colecao(nome, limite) {
    return {
      doc: id => doc(nome, id),
      limit: n => colecao(nome, n),
      async add(dados) { const r = await pedir('POST', encodeURIComponent(nome), dados); avisar(nome); return doc(nome, r.id); },
      async get() { return fotoColecao(await pedir('GET', encodeURIComponent(nome)), limite); },
      onSnapshot(ok, falha) {
        return assinar(nome, quandoMudar(encodeURIComponent(nome), r => ok(fotoColecao(r, limite)), falha));
      },
    };
  }

  function fotoColecao(r, limite) {
    const docs = (r.docs || []).slice(0, limite || undefined).map(d => fotoDoc(d.id, d.data, true));
    return { docs, size: docs.length, empty: !docs.length, forEach: f => docs.forEach(f) };
  }

  const banco = { collection: nome => colecao(nome) };

  window.claude = {
    async use(nome) {
      if (nome === 'db') return banco;
      if (nome === 'user') {
        let eu = null;
        try { const r = await fetch('/api/eu', { credentials: 'same-origin' }); eu = await r.json(); } catch (e) { eu = null; }
        const id = eu && eu.pessoa ? String(eu.pessoa.id) : null;
        return { id: async () => id, can: async () => !!id };
      }
      return null;  // 'assets' e 'downloads': etapa 4
    },
  };
})();
