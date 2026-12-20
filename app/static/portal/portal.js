// Portal Comercial dentro do Escritório do Especialista (card "Portal Comercial", view "pc").
// Reconstruído do artefato "Portal Comercial" em 20/12/2026: mesma lógica, rodando num shadow DOM dentro do
// #pcView para o estilo do portal não se misturar com o dos outros cards. O conteúdo fica em dados.js.
// Mudanças em relação ao artefato estão marcadas com "ESCRITÓRIO:".
(function () {
"use strict";
var IMG = "/static/portal/img/";
var MARCACAO = "<div id=\"pc-app\">\n  <header>\n    <div class=\"brand\">\n      <div>\n        <div class=\"brand-name\" id=\"brand-home\" title=\"Ir para o Início do portal\" style=\"cursor:pointer\">Portal Comercial · Exodus Benefícios</div>\n        <div class=\"brand-sub\">Portal Comercial · use ao lado do WhatsApp</div>\n      </div>\n      <div class=\"header-actions\">\n        <button id=\"fields-toggle-btn\" title=\"Mostrar/ocultar dados do atendimento\">👤 Dados ▾</button>\n        <button id=\"expand-btn\" title=\"Expandir\">⤢</button>\n      </div>\n    </div>\n    <div id=\"fields-panel\">\n      <div class=\"field-row\">\n        <input id=\"f-nome\" type=\"text\" placeholder=\"[Nome] do cliente\" />\n        <input id=\"f-especialista\" type=\"text\" placeholder=\"[Especialista]\" />\n      </div>\n      <div class=\"field-row\">\n        <input id=\"f-veiculo\" type=\"text\" placeholder=\"[veículo]\" />\n      </div>\n    </div>\n  </header>\n\n  <div id=\"video-banner\">\n    <div id=\"video-banner-icon\">▶</div>\n    <div id=\"video-banner-text\">\n      <div id=\"video-banner-title\">Instruções: cotação, vistoria e adesão — Bike/Scooter</div>\n      <div id=\"video-banner-sub\">Vídeo explicando o passo a passo completo</div>\n    </div>\n    <a id=\"video-banner-btn\" href=\"https://drive.google.com/file/d/1_0VcObW9os-cIr1kP0EbcPsLYlXrs7Hz/view?usp=sharing\" target=\"_blank\" rel=\"noopener noreferrer\">Assistir vídeo ↗</a>\n    <button id=\"video-banner-close\" title=\"Fechar\">✕</button>\n  </div>\n\n  <nav id=\"tabs\">\n    <button class=\"tab active\" data-tab=\"home\">Início</button>\n    <button class=\"tab\" data-tab=\"objections\">Objeções</button>\n    <button class=\"tab\" data-tab=\"coverage\">Cobertura e Benefícios</button>\n    <button class=\"tab\" data-tab=\"avisos\">Informações Importantes</button>\n    <button class=\"tab\" data-tab=\"evolution\">Curso Evolution</button>\n    <button class=\"tab\" data-tab=\"meetings\">Reuniões - GO</button>\n    <button class=\"tab\" data-tab=\"apn\">Apresentação de Negócios - GO</button>\n  </nav>\n\n  <div id=\"search-wrap\"><input id=\"search-input\" type=\"text\" placeholder=\"Buscar...\" /></div>\n\n  <main id=\"body\"></main>\n</div>\n\n<div id=\"toast\">Copiado!</div>";

function montar(host, opcoes) {
  opcoes = opcoes || {};
  if (host.shadowRoot) return;                       // já montado: mantém a aba e a busca onde a pessoa parou
  var root = host.attachShadow({ mode: "open" });
  var css = document.createElement("link"); css.rel = "stylesheet"; css.href = "/static/portal/portal.css";
  root.appendChild(css);
  var wrapEl = document.createElement("div"); wrapEl.className = "pc-root"; wrapEl.innerHTML = MARCACAO;
  root.appendChild(wrapEl);
  function topo() { try { window.scrollTo(0, 0); if (document.fullscreenElement === host) host.scrollTop = 0; } catch (e) {} }

  var D = window.PORTAL_DADOS;
  var CADENCES = D.CADENCES, PRODUCTS = D.PRODUCTS, OBJECTION_NAMES = D.OBJECTION_NAMES, OBJECTIONS = D.OBJECTIONS,
      LINKS = D.LINKS, AVISOS = D.AVISOS, BIKE_SCOOTER = D.BIKE_SCOOTER, DOCS = D.DOCS,
      BENEFITS_CONTACT = D.BENEFITS_CONTACT, BENEFITS_CENTER = D.BENEFITS_CENTER, BENEFITS = D.BENEFITS,
      APNS = D.APNS, MEETINGS = D.MEETINGS, EVOLUTION = D.EVOLUTION;

  var body = root.getElementById("body");
  var nomeInput = root.getElementById("f-nome");
  var especialistaInput = root.getElementById("f-especialista");
  var veiculoInput = root.getElementById("f-veiculo");
  var searchInput = root.getElementById("search-input");
  var toast = root.getElementById("toast");
  var tabs = root.querySelectorAll(".tab");
  var expandBtn = root.getElementById("expand-btn");
  var fieldsToggleBtn = root.getElementById("fields-toggle-btn");
  var fieldsPanel = root.getElementById("fields-panel");
  var currentTab = "home";

  var videoBanner = root.getElementById("video-banner");
  var videoBannerClose = root.getElementById("video-banner-close");
  var VIDEO_BANNER_KEY = "pc-video-banner-closed";
  try {
    if (localStorage.getItem(VIDEO_BANNER_KEY) === "1") {
      videoBanner.classList.add("hidden");
    }
  } catch (e) {}
  videoBannerClose.addEventListener("click", function () {
    videoBanner.classList.add("hidden");
    try { localStorage.setItem(VIDEO_BANNER_KEY, "1"); } catch (e) {}
  });

  var FIELDS_OPEN_KEY = "pc-fields-open";
  var fieldsOpenPref = false;
  try { fieldsOpenPref = localStorage.getItem(FIELDS_OPEN_KEY) === "1"; } catch (e) {}
  if (fieldsOpenPref) {
    fieldsPanel.classList.add("open");
    fieldsToggleBtn.classList.add("open");
  }
  fieldsToggleBtn.addEventListener("click", function () {
    var isOpen = fieldsPanel.classList.toggle("open");
    fieldsToggleBtn.classList.toggle("open", isOpen);
    try { localStorage.setItem(FIELDS_OPEN_KEY, isOpen ? "1" : "0"); } catch (e) {}
  });

  expandBtn.addEventListener("click", function () {
    var isExpanded = wrapEl.classList.toggle("expanded");
    expandBtn.textContent = isExpanded ? "⤡" : "⤢";
    expandBtn.title = isExpanded ? "Compactar" : "Expandir";

    try {
      if (isExpanded && host.requestFullscreen) {
        host.requestFullscreen().catch(function () {});
      } else if (!isExpanded && document.exitFullscreen && document.fullscreenElement) {
        document.exitFullscreen().catch(function () {});
      }
    } catch (e) {}
  });

  document.addEventListener("fullscreenchange", function () {
    if (!document.fullscreenElement) {
      wrapEl.classList.remove("expanded");
      expandBtn.textContent = "⤢";
      expandBtn.title = "Expandir";
    }
  });

  // IDs estáveis para cada item, usados para anotações pessoais
  CADENCES.forEach(function (c, i) { c._id = "cad" + i; });
  OBJECTIONS.forEach(function (o, i) { o._id = "obj" + i; });
  PRODUCTS.forEach(function (p, i) { p._id = "prod" + (i >= 33 ? i + 1 : i); }); // card Terceiros unificado: mantém os ids das anotações dos demais itens
  AVISOS.forEach(function (cat) { cat.items.forEach(function (it, ii) { it._id = "avz-" + cat.key + "-" + ii; }); });
  BIKE_SCOOTER.forEach(function (cat, ci) { cat.items.forEach(function (it, ii) { it._id = "bike" + ci + "-" + ii; }); });

  var NOTES_KEY = "pc-notes-v1";
  var notes = {};
  try { notes = JSON.parse(localStorage.getItem(NOTES_KEY) || "{}"); } catch (e) { notes = {}; }

  function saveNotes() {
    try { localStorage.setItem(NOTES_KEY, JSON.stringify(notes)); } catch (e) {}
  }

  var PLACEHOLDERS = {
    cadences: "Buscar em todas as cadências...",
    objections: "Buscar objeção...",
    products: "Buscar tema, categoria ou palavra-chave...",
    bike: "Buscar regra de bike/scooter...",
    avisos: "Buscar regra, veículo ou contato...",
    benefits: "Buscar benefício...",
    partners: "Buscar parceiro...",
    coverage: "Buscar em regulamentos e benefícios...",
    meetings: "Buscar reunião...",
    apn: "Buscar líder ou equipe...",
    evolution: "Buscar aula do curso...",
    links: "Buscar link...",
    home: "Buscar..."
  };

  // Preferências salvas apenas neste navegador (não sincroniza entre pessoas/máquinas)
  try {
    var saved = JSON.parse(localStorage.getItem("pc-fields") || "{}");
    if (saved.nome) nomeInput.value = saved.nome;
    if (saved.especialista) especialistaInput.value = saved.especialista;
  } catch (e) {}
  if (!especialistaInput.value && opcoes.especialista) especialistaInput.value = opcoes.especialista;   // ESCRITÓRIO

  function persistFields() {
    try {
      localStorage.setItem("pc-fields", JSON.stringify({
        nome: "", // não persiste nome do cliente entre sessões
        especialista: especialistaInput.value
      }));
    } catch (e) {}
  }
  especialistaInput.addEventListener("change", persistFields);

  function fillPlaceholders(text) {
    var nome = nomeInput.value.trim() || "[Nome]";
    var especialista = especialistaInput.value.trim() || "[Especialista]";
    var veiculo = veiculoInput.value.trim() || "[veículo]";
    return text
      .split("[Nome]").join(nome)
      .split("[nome]").join(nome.toLowerCase())
      .split("[Especialista]").join(especialista)
      .split("[Seu Nome]").join(especialista)
      .split("[veículo]").join(veiculo)
      .split("[modelo]").join(veiculo);
  }

  function showToast() {
    toast.classList.add("show");
    setTimeout(function () { toast.classList.remove("show"); }, 1200);
  }

  function makeCopyBtn(text) {
    var btn = document.createElement("button");
    btn.className = "copy-btn";
    btn.textContent = "Copiar";
    btn.addEventListener("click", function () {
      var finalText = fillPlaceholders(text);
      function done() {
        btn.textContent = "Copiado!";
        btn.classList.add("copied");
        showToast();
        setTimeout(function () { btn.textContent = "Copiar"; btn.classList.remove("copied"); }, 1200);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(finalText).then(done).catch(function () { fallbackCopy(finalText); done(); });
      } else {
        fallbackCopy(finalText);
        done();
      }
    });
    return btn;
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (e) {}
    document.body.removeChild(ta);
  }

  function addContractRef(card, text, opts) {
    opts = opts || {};
    var icon = opts.icon || "📄";
    var showLabel = opts.showLabel || (icon + " Ver texto original do contrato");
    var hideLabel = opts.hideLabel || (icon + " Ocultar texto original do contrato");
    var sectionLabel = opts.sectionLabel || "Texto original (contrato/regulamento)";

    var wrap = document.createElement("div");
    wrap.className = "contract-wrap";

    var toggle = document.createElement("button");
    toggle.className = "contract-toggle";
    toggle.textContent = showLabel;

    var box = document.createElement("div");
    box.className = "contract-box";

    var label = document.createElement("div");
    label.className = "contract-label";
    label.textContent = sectionLabel;
    box.appendChild(label);

    var textEl = document.createElement("div");
    textEl.className = "contract-text";
    textEl.textContent = text;
    box.appendChild(textEl);

    box.appendChild(makeCopyBtn(text));

    toggle.addEventListener("click", function () {
      var isOpen = box.classList.toggle("open");
      toggle.textContent = isOpen ? hideLabel : showLabel;
    });

    wrap.appendChild(toggle);
    wrap.appendChild(box);
    card.appendChild(wrap);
  }

  function addAnnotatedBody(card, id, text, highlightBrands) {
    var textEl = document.createElement("div");
    textEl.className = "card-text";
    if (highlightBrands) { textEl.innerHTML = formatBrandList(text); }
    else { textEl.textContent = text; }
    card.appendChild(textEl);

    var actions = document.createElement("div");
    actions.className = "card-actions";
    var copyBtn = makeCopyBtn(text);
    actions.appendChild(copyBtn);

    var notesBtn = document.createElement("button");
    notesBtn.className = "notes-toggle-btn";
    var hasNotes = !!(notes[id] && notes[id].trim());
    notesBtn.textContent = hasNotes ? "📝 Ver anotação" : "📝 Anotação";
    if (hasNotes) notesBtn.classList.add("has-notes");
    actions.appendChild(notesBtn);
    card.appendChild(actions);

    var notesWrap = document.createElement("div");
    notesWrap.className = "notes-wrap";
    var notesLabel = document.createElement("div");
    notesLabel.className = "notes-label";
    notesLabel.textContent = "Sua anotação (só neste navegador)";
    notesWrap.appendChild(notesLabel);
    var textarea = document.createElement("textarea");
    textarea.className = "notes-textarea";
    textarea.placeholder = "Ex: cliente já ouviu esse argumento, funciona bem com perfil X...";
    textarea.value = notes[id] || "";
    notesWrap.appendChild(textarea);
    var savedHint = document.createElement("div");
    savedHint.className = "notes-saved-hint";
    savedHint.textContent = "Salvo";
    notesWrap.appendChild(savedHint);
    card.appendChild(notesWrap);

    notesBtn.addEventListener("click", function () {
      notesWrap.classList.toggle("open");
    });

    var saveTimer = null;
    textarea.addEventListener("input", function () {
      clearTimeout(saveTimer);
      saveTimer = setTimeout(function () {
        var val = textarea.value;
        if (val.trim()) { notes[id] = val; } else { delete notes[id]; }
        saveNotes();
        var nowHasNotes = !!(notes[id] && notes[id].trim());
        notesBtn.textContent = nowHasNotes ? "📝 Ver anotação" : "📝 Anotação";
        notesBtn.classList.toggle("has-notes", nowHasNotes);
        savedHint.classList.add("show");
        setTimeout(function () { savedHint.classList.remove("show"); }, 1000);
      }, 400);
    });
  }

  function emptyState() {
    var d = document.createElement("div");
    d.className = "empty";
    d.textContent = "Nada encontrado para essa busca.";
    return d;
  }

  var CADENCE_GROUPS = [
    { stage: "Tráfego Pago", step: "Origem do lead", desc: "Primeiro contato com leads que chegam pelos anúncios (tráfego pago)." },
    { stage: "Envio de Proposta", step: "Etapa 1", desc: "Primeiro contato, qualificação do lead e envio da proposta." },
    { stage: "Em negociação", step: "Etapa 2", desc: "Follow-up da proposta, condição especial e encerramento." },
    { stage: "Vistoria", step: "Etapa 3", desc: "Orientar vistoria e assinatura dos termos até a ativação." },
    { stage: "Pós-venda", step: "Etapa 4", desc: "Boas-vindas, indicações, rastreador e Centro de Benefícios." }
  ];
  var currentCadence = null;

  function cadenceMatches(c, q) {
    return !q || c.cadence.toLowerCase().includes(q) || c.objective.toLowerCase().includes(q) ||
      c.channel.toLowerCase().includes(q) || c.script.toLowerCase().includes(q) || c.stage.toLowerCase().includes(q);
  }

  function renderCadenceCards(container, items) {
    items.forEach(function (it) {
      var card = document.createElement("div"); card.className = "card";
      var badges = document.createElement("div"); badges.className = "badges";
      var b1 = document.createElement("span"); b1.className = "badge"; b1.textContent = it.cadence; badges.appendChild(b1);
      var b2 = document.createElement("span"); b2.className = "badge"; b2.textContent = it.channel; badges.appendChild(b2);
      card.appendChild(badges);
      var title = document.createElement("div"); title.className = "card-title"; title.textContent = it.objective; card.appendChild(title);
      addAnnotatedBody(card, it._id, it.script, false);
      container.appendChild(card);
    });
  }

  function openCadence(stage) {
    currentCadence = stage;
    searchInput.value = "";
    searchInput.placeholder = stage ? ("Buscar em " + stage + "...") : PLACEHOLDERS.cadences;
    render();
    topo();
  }

  function renderCadences(q) {
    body.innerHTML = "";

    // Dentro de uma cadência
    if (currentCadence) {
      var group = CADENCE_GROUPS.filter(function (g) { return g.stage === currentCadence; })[0] || { stage: currentCadence, desc: "" };
      var back = document.createElement("button");
      back.className = "cad-back";
      back.textContent = "← Voltar às cadências";
      back.addEventListener("click", function () { openCadence(null); });
      body.appendChild(back);

      var head = document.createElement("div"); head.className = "cad-head";
      var ht = document.createElement("div"); ht.className = "cad-head-title"; ht.textContent = group.stage; head.appendChild(ht);
      if (group.desc) { var hd = document.createElement("div"); hd.className = "cad-head-desc"; hd.textContent = group.desc; head.appendChild(hd); }
      body.appendChild(head);

      var items = CADENCES.filter(function (c) { return c.stage === currentCadence && cadenceMatches(c, q); });
      if (items.length === 0) { body.appendChild(emptyState()); return; }
      renderCadenceCards(body, items);
      return;
    }

    // Busca na tela inicial: procura em todas as cadências
    if (q) {
      var any = false;
      CADENCE_GROUPS.forEach(function (g) {
        var items = CADENCES.filter(function (c) { return c.stage === g.stage && cadenceMatches(c, q); });
        if (items.length === 0) return;
        any = true;
        var catEl = document.createElement("div"); catEl.className = "category";
        var h2 = document.createElement("h2"); h2.textContent = g.stage; catEl.appendChild(h2);
        renderCadenceCards(catEl, items);
        body.appendChild(catEl);
      });
      if (!any) body.appendChild(emptyState());
      return;
    }

    // Tela inicial: cards das cadências
    var catEl = document.createElement("div"); catEl.className = "category";
    var h2 = document.createElement("h2"); h2.textContent = "Escolha a cadência"; catEl.appendChild(h2);
    var grid = document.createElement("div"); grid.className = "cad-grid";
    CADENCE_GROUPS.forEach(function (g) {
      var list = CADENCES.filter(function (c) { return c.stage === g.stage; });
      var channels = [];
      list.forEach(function (c) { c.channel.split(" + ").forEach(function (ch) { ch = ch.charAt(0).toUpperCase() + ch.slice(1); if (channels.indexOf(ch) === -1) channels.push(ch); }); });
      var btn = document.createElement("button"); btn.className = "cad-card";
      var t = document.createElement("div"); t.className = "cad-card-title"; t.textContent = g.stage; btn.appendChild(t);
      var st = document.createElement("div"); st.className = "cad-card-step"; st.textContent = g.step; btn.appendChild(st);
      var d = document.createElement("div"); d.className = "cad-card-desc"; d.textContent = g.desc; btn.appendChild(d);
      var m = document.createElement("div"); m.className = "cad-card-meta"; m.textContent = list.length + " passos · " + channels.join(", "); btn.appendChild(m);
      btn.addEventListener("click", function () { openCadence(g.stage); });
      grid.appendChild(btn);
    });
    catEl.appendChild(grid);
    body.appendChild(catEl);
  }

  function renderObjections(q) {
    body.innerHTML = "";
    var byObjection = {}; var order = [];
    OBJECTIONS.forEach(function (o) {
      var matches = !q || o.objection.toLowerCase().includes(q) || o.script.toLowerCase().includes(q) || o.type.toLowerCase().includes(q);
      if (!matches) return;
      if (!byObjection[o.objection]) { byObjection[o.objection] = []; order.push(o.objection); }
      byObjection[o.objection].push(o);
    });
    if (order.length === 0) { body.appendChild(emptyState()); return; }
    order.forEach(function (objection) {
      var catEl = document.createElement("div"); catEl.className = "category";
      var h2 = document.createElement("h2"); h2.textContent = objection; catEl.appendChild(h2);
      byObjection[objection].forEach(function (it) {
        var card = document.createElement("div"); card.className = "card";
        var badges = document.createElement("div"); badges.className = "badges";
        var b1 = document.createElement("span"); b1.className = "badge"; b1.textContent = it.type; badges.appendChild(b1);
        card.appendChild(badges);
        addAnnotatedBody(card, it._id, it.script, false);
        catEl.appendChild(card);
      });
      body.appendChild(catEl);
    });
  }

  function thirdPartyHighlight() {
    function box(cls, name, total, pess, mat) {
      return '<div class="plan-hl-box ' + cls + '"><div class="plan-hl-name">' + name + '</div><div class="plan-hl-total">' + total + '</div>' +
        '<div class="plan-hl-row"><span>Danos pessoais</span><strong>' + pess + '</strong></div>' +
        '<div class="plan-hl-row"><span>Danos materiais</span><strong>' + mat + '</strong></div></div>';
    }
    var w = document.createElement("div"); w.className = "plan-hl";
    w.innerHTML = box("top", "Plano Top", "R$ 50.000", "R$ 25.000", "R$ 25.000") + box("elite", "Plano Elite", "R$ 100.000", "R$ 50.000", "R$ 50.000");
    return w;
  }

  function renderProducts(q) {
    body.innerHTML = "";
    var categories = [];
    PRODUCTS.forEach(function (p) { if (categories.indexOf(p.category) === -1) categories.push(p.category); });
    var any = false;
    categories.forEach(function (cat) {
      var items = PRODUCTS.filter(function (p) {
        return p.category === cat && (!q || p.topic.toLowerCase().includes(q) || p.copy.toLowerCase().includes(q) || p.manual.toLowerCase().includes(q) || cat.toLowerCase().includes(q));
      });
      if (items.length === 0) return;
      any = true;
      var catEl = document.createElement("div"); catEl.className = "category";
      var h2 = document.createElement("h2"); h2.textContent = cat; catEl.appendChild(h2);
      items.forEach(function (it) {
        var card = document.createElement("div"); card.className = "card";
        var title = document.createElement("div"); title.className = "card-title"; title.textContent = it.topic; card.appendChild(title);
        if (it.topic === "Proteção a Terceiros") card.appendChild(thirdPartyHighlight());
        addAnnotatedBody(card, it._id, it.manual, false);
        addContractRef(card, it.copy, {
          icon: "💬",
          showLabel: "💬 Ver texto comercial",
          hideLabel: "💬 Ocultar texto comercial",
          sectionLabel: "Linguagem comercial (para falar com o cliente)"
        });
        catEl.appendChild(card);
      });
      body.appendChild(catEl);
    });
    if (!any) body.appendChild(emptyState());
  }

  function escapeHtml(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function formatBrandList(text) {
    return text.split("\n").map(function (line) {
      var idx = line.indexOf(" – ");
      if (idx === -1) return escapeHtml(line);
      var brand = line.slice(0, idx);
      var rest = line.slice(idx);
      return '<strong class="brand-hl">' + escapeHtml(brand) + "</strong>" + escapeHtml(rest);
    }).join("\n");
  }

  function renderBike(q) {
    body.innerHTML = "";
    var any = false;
    BIKE_SCOOTER.forEach(function (cat) {
      var items = cat.items.filter(function (it) {
        return !q || it.topic.toLowerCase().includes(q) || it.copy.toLowerCase().includes(q) || it.manual.toLowerCase().includes(q) || cat.category.toLowerCase().includes(q);
      });
      if (items.length === 0) return;
      any = true;
      var catEl = document.createElement("div"); catEl.className = "category";
      var h2 = document.createElement("h2"); h2.textContent = cat.category; catEl.appendChild(h2);
      items.forEach(function (it) {
        var card = document.createElement("div"); card.className = "card";
        var title = document.createElement("div"); title.className = "card-title"; title.textContent = it.topic; card.appendChild(title);
        if (it.topic === "Proteção a Terceiros") card.appendChild(thirdPartyHighlight());
        addAnnotatedBody(card, it._id, it.manual, false);
        addContractRef(card, it.copy, {
          icon: "💬",
          showLabel: "💬 Ver texto comercial",
          hideLabel: "💬 Ocultar texto comercial",
          sectionLabel: "Linguagem comercial (para falar com o cliente)"
        });
        catEl.appendChild(card);
      });
      body.appendChild(catEl);
    });
    if (!any) body.appendChild(emptyState());
  }

  var currentAviso = null;

  function avisoItemCard(container, it) {
    var card = document.createElement("div"); card.className = "card";
    var title = document.createElement("div"); title.className = "card-title"; title.textContent = it.topic; card.appendChild(title);
    addAnnotatedBody(card, it._id, it.text, !!it.highlightBrands);
    container.appendChild(card);
  }

  function avisoMatches(g, it, q) {
    return !q || it.topic.toLowerCase().includes(q) || it.text.toLowerCase().includes(q) ||
      g.title.toLowerCase().includes(q) || (g.intro && g.intro.toLowerCase().includes(q));
  }

  function openAviso(key) {
    currentAviso = key;
    searchInput.value = "";
    var g = AVISOS.filter(function (x) { return x.key === key; })[0];
    searchInput.placeholder = g ? ("Buscar em " + g.title + "...") : PLACEHOLDERS.avisos;
    render();
    topo();
  }

  function renderAvisos(q) {
    body.innerHTML = "";
    if (currentAviso) {
      var g = AVISOS.filter(function (x) { return x.key === currentAviso; })[0];
      var back = document.createElement("button"); back.className = "cad-back";
      back.textContent = "← Voltar a Informações Importantes";
      back.addEventListener("click", function () { openAviso(null); });
      body.appendChild(back);
      var head = document.createElement("div"); head.className = "cad-head";
      var ht = document.createElement("div"); ht.className = "cad-head-title"; ht.textContent = g.title; head.appendChild(ht);
      var hd = document.createElement("div"); hd.className = "cad-head-desc"; hd.textContent = g.desc; head.appendChild(hd);
      body.appendChild(head);
      if (g.intro) { var intro = document.createElement("div"); intro.className = "info-intro"; intro.textContent = g.intro; body.appendChild(intro); }
      var items = g.items.filter(function (it) { return avisoMatches(g, it, q); });
      if (items.length === 0) { body.appendChild(emptyState()); return; }
      items.forEach(function (it) { avisoItemCard(body, it); });
      return;
    }
    if (q) {
      var any = false;
      AVISOS.forEach(function (g) {
        var items = g.items.filter(function (it) { return avisoMatches(g, it, q); });
        if (items.length === 0) return;
        any = true;
        var catEl = document.createElement("div"); catEl.className = "category";
        var h2 = document.createElement("h2"); h2.textContent = g.title; catEl.appendChild(h2);
        items.forEach(function (it) { avisoItemCard(catEl, it); });
        body.appendChild(catEl);
      });
      if (!any) body.appendChild(emptyState());
      return;
    }
    var catEl = document.createElement("div"); catEl.className = "category";
    var h2 = document.createElement("h2"); h2.textContent = "Informações Importantes"; catEl.appendChild(h2);
    var grid = document.createElement("div"); grid.className = "cad-grid";
    AVISOS.forEach(function (g) {
      var btn = document.createElement("button"); btn.className = "cad-card";
      var t = document.createElement("div"); t.className = "cad-card-title"; t.textContent = g.title; btn.appendChild(t);
      var st = document.createElement("div"); st.className = "cad-card-step"; st.textContent = g.step; btn.appendChild(st);
      var d = document.createElement("div"); d.className = "cad-card-desc"; d.textContent = g.desc; btn.appendChild(d);
      var m = document.createElement("div"); m.className = "cad-card-meta"; m.textContent = g.items.length + (g.items.length === 1 ? " tópico" : " tópicos"); btn.appendChild(m);
      btn.addEventListener("click", function () { openAviso(g.key); });
      grid.appendChild(btn);
    });
    catEl.appendChild(grid);
    body.appendChild(catEl);
  }

  function renderBenefits(q, group) {
    body.innerHTML = "";
    var items = BENEFITS.filter(function (b) {
      var inCenter = BENEFITS_CENTER.indexOf(b.name) !== -1;
      if (group === "center" && !inCenter) return false;
      if (group === "partners" && inCenter) return false;
      return !q || b.name.toLowerCase().includes(q) || b.desc.toLowerCase().includes(q) || (b.extraNote && b.extraNote.toLowerCase().includes(q));
    });
    if (items.length === 0) { body.appendChild(emptyState()); return; }

    var grid = document.createElement("div");
    grid.className = "benefits-grid";

    items.forEach(function (b) {
      var card = document.createElement("div");
      card.className = "benefit-card";

      var title = document.createElement("div");
      title.className = "benefit-title";
      title.textContent = b.name;
      card.appendChild(title);

      var desc = document.createElement("div");
      desc.className = "benefit-desc";
      desc.textContent = b.desc;
      card.appendChild(desc);

      if (b.extraNote) {
        var note = document.createElement("div");
        note.className = "benefit-extra";
        note.textContent = b.extraNote;
        card.appendChild(note);
      }

      var contact = document.createElement("div");
      contact.className = "benefit-contact";
      contact.textContent = "📞 " + BENEFITS_CONTACT;
      card.appendChild(contact);

      grid.appendChild(card);
    });

    body.appendChild(grid);
  }

  function renderMeetings(q) {
    body.innerHTML = "";
    var items = MEETINGS.filter(function (m) {
      return !q || m.title.toLowerCase().includes(q) || m.date.includes(q);
    });
    if (items.length === 0) { body.appendChild(emptyState()); return; }

    var catEl = document.createElement("div"); catEl.className = "category";
    var h2 = document.createElement("h2"); h2.textContent = "Reuniões - GO"; catEl.appendChild(h2);

    items.forEach(function (m) {
      var card = document.createElement("div"); card.className = "card";

      var badges = document.createElement("div"); badges.className = "badges";
      var b1 = document.createElement("span"); b1.className = "badge"; b1.textContent = m.date;
      badges.appendChild(b1);
      card.appendChild(badges);

      var title = document.createElement("div"); title.className = "card-title"; title.textContent = m.title;
      card.appendChild(title);

      var actions = document.createElement("div"); actions.className = "card-actions";
      var watchBtn = document.createElement("a");
      watchBtn.className = "copy-btn";
      watchBtn.style.textDecoration = "none";
      watchBtn.style.display = "inline-block";
      watchBtn.textContent = "▶ Assistir";
      watchBtn.href = m.url;
      watchBtn.target = "_blank";
      watchBtn.rel = "noopener noreferrer";
      actions.appendChild(watchBtn);
      card.appendChild(actions);

      catEl.appendChild(card);
    });

    body.appendChild(catEl);
  }

  function renderApn(q) {
    body.innerHTML = "";
    var items = APNS.filter(function (a) {
      return !q || a.team.toLowerCase().includes(q) || a.leader.toLowerCase().includes(q);
    });
    if (items.length === 0) { body.appendChild(emptyState()); return; }
    var catEl = document.createElement("div"); catEl.className = "category";
    var h2 = document.createElement("h2"); h2.textContent = "Apresentação de Negócios - GO"; catEl.appendChild(h2);
    items.forEach(function (a) {
      var card = document.createElement("div"); card.className = "card apn-card";
      var info = document.createElement("div"); info.className = "apn-info";
      var badges = document.createElement("div"); badges.className = "badges";
      var b = document.createElement("span"); b.className = "badge"; b.textContent = "Apresentação de Negócios";
      badges.appendChild(b); info.appendChild(badges);
      var title = document.createElement("div"); title.className = "card-title"; title.textContent = a.leader || a.team;
      info.appendChild(title);
      card.appendChild(info);
      var btn = document.createElement("a"); btn.className = "apn-btn";
      btn.href = a.url; btn.target = "_blank"; btn.rel = "noopener noreferrer";
      btn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg><span>Assistir no YouTube</span>';
      card.appendChild(btn);
      catEl.appendChild(card);
    });
    body.appendChild(catEl);
  }

  function renderLinks(q) {
    body.innerHTML = "";
    var items = LINKS.filter(function (l) { return !q || l.title.toLowerCase().includes(q) || l.text.toLowerCase().includes(q) || l.tag.toLowerCase().includes(q); });
    if (items.length === 0) { body.appendChild(emptyState()); return; }
    var catEl = document.createElement("div"); catEl.className = "category";
    var h2 = document.createElement("h2"); h2.textContent = "Links importantes"; catEl.appendChild(h2);
    items.forEach(function (l) {
      var a = document.createElement("a"); a.className = "link-card"; a.href = l.url; a.target = "_blank"; a.rel = "noopener noreferrer";
      var badges = document.createElement("div"); badges.className = "badges";
      var b1 = document.createElement("span"); b1.className = "badge"; b1.textContent = l.tag; badges.appendChild(b1);
      a.appendChild(badges);
      var title = document.createElement("div"); title.className = "link-title"; title.textContent = l.title; a.appendChild(title);
      var text = document.createElement("div"); text.className = "link-text"; text.textContent = l.text; a.appendChild(text);
      catEl.appendChild(a);
    });
    body.appendChild(catEl);
  }

  var COVERAGE_GROUPS = [
    { key: "products", title: "Regulamento Moto/Carro", step: "Regulamento", desc: "Coberturas, assistências, cotas, prazos e adicionais de carros e motos.",
      meta: function () { return PRODUCTS.length + " temas"; }, render: function (q) { renderProducts(q); },
      doc: { label: "Manual do Associado 2025.1", find: "Manual do Associado" } },
    { key: "bike", title: "Regulamento Bike/Scooters", step: "Regulamento", desc: "Planos Start e Top, aceitação, segurança, cotas e indenização.",
      meta: function () { var n = 0; BIKE_SCOOTER.forEach(function (c) { n += c.items.length; }); return n + " temas"; }, render: function (q) { renderBike(q); },
      doc: { label: "Regulamento Exodus Bike", find: "Regulamento Exodus Bike" } },
    { key: "benefits", title: "Clube de Benefícios", step: "Benefícios", desc: "Benefícios ofertados pela própria Exodus.",
      meta: function () { return BENEFITS_CENTER.length + " benefícios"; }, render: function (q) { renderBenefits(q, "center"); } },
    { key: "partners", title: "Clube de Parceiros Credenciados", step: "Parceiros", desc: "Saúde, bem-estar, estética, veículo, lazer e descontos com parceiros.",
      meta: function () { return (BENEFITS.length - BENEFITS_CENTER.length) + " parceiros"; }, render: function (q) { renderBenefits(q, "partners"); } }
  ];
  var currentCoverage = null;

  function openCoverage(key) {
    currentCoverage = key;
    searchInput.value = "";
    var g = COVERAGE_GROUPS.filter(function (x) { return x.key === key; })[0];
    searchInput.placeholder = g ? PLACEHOLDERS[g.key] : PLACEHOLDERS.coverage;
    render();
    topo();
  }

  function renderCoverage(q) {
    if (currentCoverage) {
      var g = COVERAGE_GROUPS.filter(function (x) { return x.key === currentCoverage; })[0];
      g.render(q);
      var top = document.createDocumentFragment();
      var back = document.createElement("button");
      back.className = "cad-back";
      back.textContent = "← Voltar a Cobertura e Benefícios";
      back.addEventListener("click", function () { openCoverage(null); });
      top.appendChild(back);
      var head = document.createElement("div"); head.className = "cad-head";
      var ht = document.createElement("div"); ht.className = "cad-head-title"; ht.textContent = g.title; head.appendChild(ht);
      var hd = document.createElement("div"); hd.className = "cad-head-desc"; hd.textContent = g.desc; head.appendChild(hd);
      top.appendChild(head);
      if (g.doc) {
        var link = LINKS.filter(function (x) { return x.title.indexOf(g.doc.find) === 0; })[0];
        if (link) {
          var note = document.createElement("div"); note.className = "doc-note";
          note.innerHTML = '<div class="doc-note-ic">📘</div><div class="doc-note-txt">Para aprofundamento e regras que não estejam nestes resumos, consulte o documento original: <a target="_blank" rel="noopener noreferrer"></a></div>';
          var a = note.querySelector("a"); a.href = link.url; a.textContent = g.doc.label + " ↗";
          top.appendChild(note);
        }
      }
      body.insertBefore(top, body.firstChild);
      return;
    }

    if (q) {
      var results = document.createDocumentFragment();
      var any = false;
      COVERAGE_GROUPS.forEach(function (g) {
        g.render(q);
        if (body.querySelector(".empty")) return;
        any = true;
        var sec = document.createElement("div");
        var hh = document.createElement("div"); hh.className = "cad-head-title"; hh.style.margin = "18px 0 6px"; hh.textContent = g.title;
        sec.appendChild(hh);
        while (body.firstChild) sec.appendChild(body.firstChild);
        results.appendChild(sec);
      });
      body.innerHTML = "";
      if (!any) body.appendChild(emptyState()); else body.appendChild(results);
      return;
    }

    body.innerHTML = "";
    var catEl = document.createElement("div"); catEl.className = "category";
    var h2 = document.createElement("h2"); h2.textContent = "Cobertura e Benefícios"; catEl.appendChild(h2);
    var grid = document.createElement("div"); grid.className = "cad-grid";
    COVERAGE_GROUPS.forEach(function (g) {
      var btn = document.createElement("button"); btn.className = "cad-card";
      var t = document.createElement("div"); t.className = "cad-card-title"; t.textContent = g.title; btn.appendChild(t);
      var st = document.createElement("div"); st.className = "cad-card-step"; st.textContent = g.step; btn.appendChild(st);
      var d = document.createElement("div"); d.className = "cad-card-desc"; d.textContent = g.desc; btn.appendChild(d);
      var m = document.createElement("div"); m.className = "cad-card-meta"; m.textContent = g.meta(); btn.appendChild(m);
      btn.addEventListener("click", function () { openCoverage(g.key); });
      grid.appendChild(btn);
    });
    catEl.appendChild(grid);
    body.appendChild(catEl);
  }

  var HOME_ICONS = {
    cadences: '<svg viewBox="0 0 24 24"><path d="M4 6h10M4 12h16M4 18h7"/><circle cx="18" cy="6" r="2"/><circle cx="15" cy="18" r="2"/></svg>',
    objections: '<svg viewBox="0 0 24 24"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.4"/><path d="M12 16.5h.01"/></svg>',
    coverage: '<svg viewBox="0 0 24 24"><path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6l7-3z"/><path d="M9 12l2 2 4-4"/></svg>',
    avisos: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 8h.01M11 12h1v5h1"/></svg>',
    evolution: '<svg viewBox="0 0 24 24"><path d="M3 9l9-5 9 5-9 5-9-5z"/><path d="M7 11.5V16c0 1.5 2.2 3 5 3s5-1.5 5-3v-4.5"/><path d="M21 9v5"/></svg>',
    meetings: '<svg viewBox="0 0 24 24"><rect x="3" y="6" width="13" height="12" rx="2"/><path d="M16 10l5-3v10l-5-3"/></svg>',
    apn: '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M10 8.5l4 2-4 2v-4z"/><path d="M8 20h8M12 16v4"/></svg>',
    portal: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18"/></svg>',
    pack: '<svg viewBox="0 0 24 24"><path d="M4 8l8-4 8 4v8l-8 4-8-4V8z"/><path d="M4 8l8 4 8-4M12 12v8"/></svg>',
    links: '<svg viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>'
  };

  // Logo: substituir LOGO_SRC pelo arquivo oficial (data URI) quando disponível
  var LOGO_SRC = IMG + "logo.png";
  var LOGO_HTML = LOGO_SRC
    ? '<img src="' + LOGO_SRC + '" alt=""><span class="home-logo-word">EXODUS<small>BENEFÍCIOS</small></span>'
    : '<span class="home-logo-mark"><svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="17"/><path d="M20 9 L29 26 H11 Z"/></svg></span><span class="home-logo-word">EXODUS<small>BENEFÍCIOS</small></span>';

  var HERO_PHOTO = IMG + "hero.webp";

  // (desenho HERO_ART do artefato não era usado: a capa usa a foto)

  root.getElementById("brand-home").addEventListener("click", function () { goTab("home"); });

  function goTab(key) {
    var t = root.querySelector('.tab[data-tab="' + key + '"]');
    if (t) { t.click(); t.scrollIntoView({ inline: "center", block: "nearest" }); }
  }

  function renderHome() {
    body.innerHTML = "";
    var nTopics = 0; AVISOS.forEach(function (g) { nTopics += g.items.length; });
    var hero = document.createElement("section"); hero.className = "home-hero has-photo";
    var esp = especialistaInput.value.trim();
    hero.innerHTML =
      '<div class="home-hero-text">' +
        '<div class="home-logo">' + LOGO_HTML + '</div>' +
        '<div class="home-title">Portal <span>Comercial</span></div>' +
        '<div class="home-sub">Encontre aqui as informações necessárias para o seu desenvolvimento como <strong>Especialista em Benefícios</strong>.</div>' +
      '</div>' +
      '<div class="home-photo-wrap"><img class="home-photo" alt="Carro, moto e scooter elétrica protegidos pela Exodus" src="' + HERO_PHOTO + '"></div>';
    body.appendChild(hero);

    var vals = document.createElement("section"); vals.className = "home-values";
    vals.innerHTML =
      '<div class="hv-head"><span class="hv-line"></span><span>Aqui existe uma equipe que</span><span class="hv-line"></span></div>' +
      '<div class="hv-row">' +
        '<div class="hv-item"><svg viewBox="0 0 48 48"><path d="M24 40 C10 31 5 23 5 16.5 A9.5 9.5 0 0 1 24 12 a9.5 9.5 0 0 1 19 4.5 C43 23 38 31 24 40z"/></svg><div class="hv-t">Se importa</div></div>' +
        '<div class="hv-sep"></div>' +
        '<div class="hv-item"><svg viewBox="0 0 48 48"><circle cx="24" cy="13" r="5"/><path d="M17 27 a7 7 0 0 1 14 0"/><path d="M4 20 v9 l9 9 h7 v-6 l-6-6 M9 28 l4 4"/><path d="M44 20 v9 l-9 9 h-7 v-6 l6-6 M39 28 l-4 4"/></svg><div class="hv-t">Acolhe</div></div>' +
        '<div class="hv-sep"></div>' +
        '<div class="hv-item"><svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="17"/><path d="M16 24.5 l5.5 5.5 L33 18.5"/></svg><div class="hv-t">Faz certo<small>do jeito certo</small></div></div>' +
      '</div>';
    body.appendChild(vals);

    var st = document.createElement("div"); st.className = "home-section-title"; st.textContent = "Acesso rápido"; body.appendChild(st);
    var items = [
      { key: "objections", title: "Objeções", desc: "Como isolar e refutar as principais objeções dos clientes.", foot: OBJECTION_NAMES.length + " objeções" },
      { key: "coverage", title: "Cobertura e Benefícios", desc: "Regulamentos, Clube de Benefícios e Clube de Parceiros Credenciados.", foot: "4 seções" },
      { key: "avisos", title: "Informações Importantes", desc: "Aceitação, excluídos, diferenciados, rastreador e contatos.", foot: AVISOS.length + " categorias · " + nTopics + " tópicos" },
      { key: "evolution", title: "Curso Evolution", desc: "Treinamento para novos especialistas: módulos, aulas e avaliações.", foot: "3 módulos · " + evoTotal() + " aulas" },
      { key: "meetings", title: "Reuniões - GO", desc: "Gravações dos treinamentos e reuniões da equipe.", foot: MEETINGS.length + " gravações" },
      { key: "apn", title: "Apresentação de Negócios - GO", desc: "Vídeos das APN de cada líder: assista e aprenda com as equipes.", foot: APNS.length + " vídeos" },
      { key: "portal", title: "Portal Comercial", desc: "Abrir o portal completo com cadências, objeções, produto e biblioteca de roteiros.", foot: "Abrir portal", url: "https://exodusbeneficios.com.br/portal-comercial" },
      { key: "pack", title: "Pack Marketing Digital", desc: "Materiais de marketing digital da equipe para usar nas redes e nos atendimentos.", foot: "Abrir no Canva", url: "https://www.canva.com/d/nCPTJ3u6etkUNgJ" }
    ];
    var grid = document.createElement("div"); grid.className = "home-grid";
    items.forEach(function (it) {
      var btn = document.createElement(it.url ? "a" : "button"); btn.className = "home-card";
      if (it.url) { btn.href = it.url; btn.target = "_blank"; btn.rel = "noopener noreferrer"; btn.style.textDecoration = "none"; } else { btn.type = "button"; }
      btn.innerHTML = '<div class="home-card-icon">' + HOME_ICONS[it.key] + '</div>' +
        '<div class="home-card-title"></div><div class="home-card-desc"></div>' +
        '<div class="home-card-foot"><span></span><span>→</span></div>';
      btn.querySelector(".home-card-title").textContent = it.title;
      btn.querySelector(".home-card-desc").textContent = it.desc;
      btn.querySelector(".home-card-foot span").textContent = it.foot;
      if (it.url) {
        btn.querySelector(".home-card-foot span:last-child").textContent = "↗";
      } else {
        btn.addEventListener("click", function () { goTab(it.key); });
      }
      grid.appendChild(btn);
    });
    body.appendChild(grid);
    var fn = document.createElement("div"); fn.className = "home-foot-note"; fn.textContent = "Exodus Benefícios · Portal Comercial"; body.appendChild(fn);
  }


  // ===== Curso Evolution =====
  var evoModule = null, evoLesson = null;
  var EVO_KEY = "pc-evo-done-v1";
  var evoDone = {};
  try { evoDone = JSON.parse(localStorage.getItem(EVO_KEY) || "{}") || {}; } catch (e) { evoDone = {}; }
  function evoSave() { try { localStorage.setItem(EVO_KEY, JSON.stringify(evoDone)); } catch (e) {} }
  function evoMod(k) { return EVOLUTION.filter(function (x) { return x.key === k; })[0]; }
  function evoModLessons(m) { var a = []; m.lessons.forEach(function (l) { if (l.sub) a = a.concat(evoModLessons(evoMod(l.sub))); else a.push(l); }); return a; }
  function evoTotal() { return evoAllLessons().length; }
  function evoDoneCount(list) { var n = 0; list.forEach(function (l) { if (evoDone[l.id]) n++; }); return n; }
  function evoAllLessons() { var a = []; EVOLUTION.forEach(function (m) { if (!m.parent) a = a.concat(evoModLessons(m)); }); return a; }
  function stripHtml(h) { var d = document.createElement("div"); d.innerHTML = h || ""; return d.textContent || ""; }

  function evoProgressBar(done, total, light) {
    var pct = total ? Math.round(done / total * 100) : 0;
    var w = document.createElement("div"); w.className = "evo-prog" + (light ? " light" : "");
    w.innerHTML = '<div class="evo-prog-bar"><span style="width:' + pct + '%"></span></div><div class="evo-prog-lbl">' + done + ' de ' + total + ' concluídas · ' + pct + '%</div>';
    return w;
  }

  function evoOpen(mod, lesson) {
    evoModule = mod; evoLesson = lesson;
    searchInput.value = "";
    render();
    topo();
  }

  function openDoc(key) {
    var d = DOCS[key]; if (!d) return;
    var ov = document.createElement("div"); ov.className = "doc-reader";
    ov.innerHTML = '<div class="doc-reader-box"><div class="doc-reader-head"><div class="doc-reader-title"></div><button class="doc-reader-close" type="button">✕ Fechar</button></div><div class="doc-reader-body"></div></div>';
    ov.querySelector(".doc-reader-title").textContent = d.title;
    ov.querySelector(".doc-reader-body").innerHTML = d.html;
    function close() { if (ov.parentNode) ov.parentNode.removeChild(ov); }
    ov.querySelector(".doc-reader-close").addEventListener("click", close);
    ov.addEventListener("click", function (e) { if (e.target === ov) close(); });
    wrapEl.appendChild(ov);
  }
  root.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#doc-"]');
    if (!a) return;
    e.preventDefault();
    openDoc(a.getAttribute("href").slice(5));
  });

  function evoZoom(src) {
    var ov = document.createElement("div"); ov.className = "evo-zoom";
    var im = document.createElement("img"); im.src = src; ov.appendChild(im);
    ov.addEventListener("click", function () { if (ov.parentNode) ov.parentNode.removeChild(ov); });
    wrapEl.appendChild(ov);
  }

  function evoBack(label, fn) {
    var b = document.createElement("button"); b.className = "cad-back"; b.textContent = "← " + label;
    b.addEventListener("click", fn); return b;
  }

  function evoLessonRow(m, l, idx) {
    if (l.sub) {
      var sm = evoMod(l.sub), sl = evoModLessons(sm), sd = evoDoneCount(sl);
      var srow = document.createElement("button"); srow.className = "evo-row evo-row-sub" + (sd === sl.length ? " done" : "");
      srow.innerHTML = '<span class="evo-num">' + (sd === sl.length ? "✓" : (idx + 1)) + '</span><span class="evo-row-txt"><span class="evo-row-t"></span><span class="evo-row-s">' + sl.length + ' etapas · ' + sd + ' concluídas</span></span><span class="evo-row-go">›</span>';
      srow.querySelector(".evo-row-t").textContent = l.title;
      srow.addEventListener("click", function () { evoOpen(sm.key, null); });
      return srow;
    }
    var row = document.createElement("button"); row.className = "evo-row" + (evoDone[l.id] ? " done" : "");
    var kind = l.form ? "Avaliação" : (l.videos && l.videos.length ? (l.videos.length > 1 ? l.videos.length + " vídeos" : "Vídeo-aula") : "Leitura");
    row.innerHTML = '<span class="evo-num">' + (evoDone[l.id] ? "✓" : (idx + 1)) + '</span><span class="evo-row-txt"><span class="evo-row-t"></span><span class="evo-row-s">' + kind + '</span></span><span class="evo-row-go">›</span>';
    row.querySelector(".evo-row-t").textContent = l.title;
    row.addEventListener("click", function () { evoOpen(m.key, l.id); });
    return row;
  }

  function renderEvolution(q) {
    body.innerHTML = "";

    // Aula aberta
    if (evoModule && evoLesson) {
      var m = EVOLUTION.filter(function (x) { return x.key === evoModule; })[0];
      var idx = 0; m.lessons.forEach(function (l, i) { if (l.id === evoLesson) idx = i; });
      var l = m.lessons[idx];
      body.appendChild(evoBack("Voltar a " + m.title, function () { evoOpen(m.key, null); }));
      var card = document.createElement("div"); card.className = "evo-lesson";
      card.innerHTML = '<div class="evo-lesson-kicker">' + m.step + ' · ' + m.title + ' · ' + (m.parent ? 'Etapa ' : 'Aula ') + (idx + 1) + ' de ' + m.lessons.length + '</div><div class="evo-lesson-title"></div>';
      card.querySelector(".evo-lesson-title").textContent = l.title;
      if (l.videos && l.videos.length) {
        var vids = document.createElement("div"); vids.className = "evo-videos";
        l.videos.forEach(function (v) {
          var a = document.createElement("a"); a.className = "evo-video"; a.href = v.url; a.target = "_blank"; a.rel = "noopener noreferrer";
          a.innerHTML = '<span class="evo-play">▶</span><span><span class="evo-video-t"></span><span class="evo-video-s">Assistir no YouTube ↗</span></span>';
          a.querySelector(".evo-video-t").textContent = v.label;
          vids.appendChild(a);
        });
        card.appendChild(vids);
      }
      if (l.form || (l.links && l.links.length)) {
        var lk = document.createElement("div"); lk.className = "evo-links";
        (l.form ? [{ label: "📝 Fazer a avaliação ↗", url: l.form }] : l.links).forEach(function (x) {
          var a = document.createElement("a"); a.className = "copy-btn"; a.href = x.url; a.target = "_blank"; a.rel = "noopener noreferrer";
          a.style.textDecoration = "none"; a.style.display = "inline-block"; a.textContent = x.label; lk.appendChild(a);
        });
        card.appendChild(lk);
      }
      var content = document.createElement("div"); content.className = "evo-content"; content.innerHTML = l.html || "";
      content.querySelectorAll("img[data-img]").forEach(function (im) { im.src = IMG + "evo_" + im.getAttribute("data-img") + ".jpg"; im.loading = "lazy"; im.addEventListener("click", function () { evoZoom(im.src); }); });
      card.appendChild(content);

      var doneBtn = document.createElement("button");
      function paint() { var d = !!evoDone[l.id]; doneBtn.className = "evo-done-btn" + (d ? " on" : ""); doneBtn.textContent = d ? "✓ Aula concluída" : "Marcar como concluída"; }
      paint();
      doneBtn.addEventListener("click", function () { if (evoDone[l.id]) delete evoDone[l.id]; else evoDone[l.id] = 1; evoSave(); paint(); });
      card.appendChild(doneBtn);
      body.appendChild(card);

      var nav = document.createElement("div"); nav.className = "evo-nav";
      if (idx > 0) { var pv = document.createElement("button"); pv.className = "notes-toggle-btn"; pv.textContent = "← Aula anterior"; pv.addEventListener("click", function () { evoOpen(m.key, m.lessons[idx - 1].id); }); nav.appendChild(pv); } else nav.appendChild(document.createElement("span"));
      if (idx < m.lessons.length - 1 && m.lessons[idx + 1].sub) { var nxs = document.createElement("button"); nxs.className = "copy-btn"; nxs.textContent = "Processo de Vendas →"; nxs.addEventListener("click", function () { evoOpen(m.lessons[idx + 1].sub, null); }); nav.appendChild(nxs); }
      else if (idx < m.lessons.length - 1) { var nx = document.createElement("button"); nx.className = "copy-btn"; nx.textContent = "Próxima aula →"; nx.addEventListener("click", function () { evoOpen(m.key, m.lessons[idx + 1].id); }); nav.appendChild(nx); }
      body.appendChild(nav);
      return;
    }

    // Módulo aberto
    if (evoModule) {
      var mod = EVOLUTION.filter(function (x) { return x.key === evoModule; })[0];
      var par = mod.parent ? evoMod(mod.parent) : null;
      body.appendChild(evoBack(par ? "Voltar a " + par.title : "Voltar ao Curso Evolution", function () { evoOpen(par ? par.key : null, null); }));
      var head = document.createElement("div"); head.className = "cad-head";
      head.innerHTML = '<div class="cad-head-title"></div><div class="cad-head-desc"></div>';
      head.querySelector(".cad-head-title").textContent = mod.step + " · " + mod.title;
      head.querySelector(".cad-head-desc").textContent = mod.desc;
      body.appendChild(head);
      var ml = evoModLessons(mod);
      body.appendChild(evoProgressBar(evoDoneCount(ml), ml.length));
      var list = document.createElement("div"); list.className = "evo-list";
      mod.lessons.forEach(function (l, i) {
        if (q && !(l.title.toLowerCase().includes(q) || stripHtml(l.html || "").toLowerCase().includes(q))) return;
        list.appendChild(evoLessonRow(mod, l, i));
      });
      if (!list.children.length) body.appendChild(emptyState()); else body.appendChild(list);
      return;
    }

    // Busca em todo o curso
    if (q) {
      var any = false;
      EVOLUTION.forEach(function (m2) {
        var hits = [];
        m2.lessons.forEach(function (l2, i2) { if (l2.sub) return; if (l2.title.toLowerCase().includes(q) || stripHtml(l2.html).toLowerCase().includes(q)) hits.push([l2, i2]); });
        if (!hits.length) return;
        any = true;
        var c = document.createElement("div"); c.className = "category";
        var h = document.createElement("h2"); h.textContent = m2.title; c.appendChild(h);
        var lst = document.createElement("div"); lst.className = "evo-list";
        hits.forEach(function (h2) { lst.appendChild(evoLessonRow(m2, h2[0], h2[1])); });
        c.appendChild(lst); body.appendChild(c);
      });
      if (!any) body.appendChild(emptyState());
      return;
    }

    // Capa do curso
    var all = evoAllLessons();
    var hero = document.createElement("section"); hero.className = "evo-hero";
    hero.innerHTML = '<div class="evo-brand">EVOLUTI<span class="evo-o"></span>N</div><div class="evo-tag">Treinamento para novos especialistas</div>';
    hero.querySelector(".evo-o").innerHTML = LOGO_SRC ? '<img src="' + LOGO_SRC + '" alt="O">' : 'O';
    hero.appendChild(evoProgressBar(evoDoneCount(all), all.length, true));
    body.appendChild(hero);

    var grid = document.createElement("div"); grid.className = "cad-grid";
    EVOLUTION.forEach(function (m3) {
      if (m3.parent) return;
      var btn = document.createElement("button"); btn.className = "cad-card evo-card";
      var m3l = evoModLessons(m3), d = evoDoneCount(m3l);
      btn.innerHTML = '<div class="cad-card-title"></div><div class="cad-card-step"></div><div class="cad-card-desc"></div><div class="cad-card-meta"></div>';
      btn.querySelector(".cad-card-title").textContent = m3.title;
      btn.querySelector(".cad-card-step").textContent = m3.step;
      btn.querySelector(".cad-card-desc").textContent = m3.desc;
      btn.querySelector(".cad-card-meta").textContent = m3l.length + (m3.key === "avaliacoes" ? " avaliações" : " aulas") + " · " + d + " concluída" + (d === 1 ? "" : "s");
      btn.addEventListener("click", function () { evoOpen(m3.key, null); });
      grid.appendChild(btn);
    });
    body.appendChild(grid);
  }

  function render() {
    var q = searchInput.value.trim().toLowerCase();
    body.classList.toggle("home-mode", currentTab === "home");
    root.getElementById("search-wrap").style.display = currentTab === "home" ? "none" : "";
    if (currentTab === "home") { renderHome(); return; }
    if (currentTab === "cadences") renderCadences(q);
    else if (currentTab === "objections") renderObjections(q);
    else if (currentTab === "products") renderProducts(q);
    else if (currentTab === "bike") renderBike(q);
    else if (currentTab === "avisos") renderAvisos(q);
    else if (currentTab === "benefits") renderBenefits(q);
    else if (currentTab === "coverage") renderCoverage(q);
    else if (currentTab === "evolution") renderEvolution(q);
    else if (currentTab === "meetings") renderMeetings(q);
    else if (currentTab === "apn") renderApn(q);
    else renderLinks(q);
  }

  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      tabs.forEach(function (t) { t.classList.remove("active"); });
      tab.classList.add("active");
      currentTab = tab.getAttribute("data-tab");
      currentCadence = null;
      currentCoverage = null;
      currentAviso = null;
      evoModule = null; evoLesson = null;
      searchInput.value = "";
      searchInput.placeholder = PLACEHOLDERS[currentTab];
      render();
    });
  });

  searchInput.addEventListener("input", render);
  render();
}

window.PortalComercial = { montar: montar };
})();
