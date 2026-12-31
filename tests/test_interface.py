"""Teste da tela no navegador (Playwright): login, primeiro acesso pelo CPF, menu e painel.

Sobe o servidor de verdade (uvicorn) num banco SQLite temporário e usa a rota de login de teste.
Se o Playwright não estiver instalado, o teste é pulado; no GitHub Actions ele é obrigatório
(EXIGE_NAVEGADOR=1). Para usar um Chromium já instalado: NAVEGADOR_CHROMIUM=/caminho/do/chrome.
"""
from __future__ import annotations

import json
import os
import re
import socket
import threading
import time
from contextlib import contextmanager

import pytest
import uvicorn

from app.dados import guardar
from app.db import Documento, Pessoa
from app.fontes.google import ClienteGoogle
from app.main import criar_app

from .conftest import ADMIN, cfg_teste, cpf_inventado
from .test_google import CHAVE
from .test_prints import DriveFalso as DriveFalsoDosPrints

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


@contextmanager
def _subir_servidor(banco, preparar, cfg_extra=None, **estado):
    # Google "configurado" com valores inventados: o teste vê o redirecionamento, mas nada sai da máquina.
    app = criar_app(cfg_teste(database_url=f"sqlite:///{banco}", google_client_id="id-inventado",
                              google_client_secret="segredo-inventado", **(cfg_extra or {})))
    for nome, valor in estado.items():  # ex.: google_prints (o Drive simulado da rota /api/print)
        setattr(app.state, nome, valor)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=porta, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    with app.state.Sessao() as s:
        preparar(s)
        s.commit()
    yield f"http://127.0.0.1:{porta}"
    srv.should_exit = True
    t.join(timeout=5)


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    def preparar(s):  # um líder já aprovado, para ligar o especialista novo
        s.add(Pessoa(nome="Lider Inventado", email="lider.inventado@exemplo.com.br", tipo="lider", equipe="Elite",
                     situacao="ativo"))
    with _subir_servidor(tmp_path_factory.mktemp("banco") / "teste.db", preparar) as url:
        yield url


@pytest.fixture(scope="module")
def navegador():
    if sync_playwright is None:
        if os.environ.get("EXIGE_NAVEGADOR"):
            pytest.fail("Playwright não instalado")
        pytest.skip("Playwright não instalado")
    with sync_playwright() as p:
        caminho = os.environ.get("NAVEGADOR_CHROMIUM")
        try:
            b = p.chromium.launch(executable_path=caminho) if caminho else p.chromium.launch()
        except Exception as e:  # pragma: no cover
            if os.environ.get("EXIGE_NAVEGADOR"):
                raise
            pytest.skip(f"Chromium indisponível: {e}")
        yield b
        b.close()


def _pagina(navegador, largura=1300):
    ctx = navegador.new_context(viewport={"width": largura, "height": 900})
    pg = ctx.new_page()
    erros: list[str] = []
    pg.on("pageerror", lambda e: erros.append(str(e)))
    # 400 = recusa esperada de uma regra (o teste digita um CPF que não tem cadastro)
    # ignorados: 400 (recusa esperada de uma regra) e ERR_FAILED (o teste corta a internet: fontes do Google)
    pg.on("console", lambda m: erros.append(m.text) if m.type == "error" and "status of 400" not in m.text
          and "net::ERR_FAILED" not in m.text else None)
    pg.route("https://**/*", lambda r: r.abort())  # nada sai da máquina durante o teste
    return ctx, pg, erros


def _sem_rolagem_lateral(pg):
    return pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


def test_tela_de_login(servidor, navegador):
    for largura in (1300, 390):
        ctx, pg, erros = _pagina(navegador, largura)
        pg.goto(servidor + "/")
        botao = pg.locator("#paEnviar")  # o único botão do Google, travado até preencher CPF e WhatsApp
        expect(botao).to_have_text("Entrar com Google")
        expect(botao).to_be_disabled()
        pg.fill("#paCpf", "123.456.789-09")
        expect(botao).to_be_disabled()
        pg.fill("#paWhats", "(21) 98765-4321")
        expect(botao).to_be_enabled()
        assert pg.locator("#go").count() == 0
        expect(pg.locator(".login-head h1")).to_have_text("Escritório do Especialista")
        expect(pg.locator(".brand")).to_have_text("EXODUS BENEFÍCIOS")
        assert pg.locator("#app").is_hidden()
        assert _sem_rolagem_lateral(pg), largura
        assert not erros, erros
        ctx.close()


def test_fluxo_completo_planilha_primeiro_acesso_e_acessos(servidor, navegador):
    adm_ctx, adm, erros_adm = _pagina(navegador)
    adm.goto(servidor + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")

    # menu principal com o card do painel e o lugar do botão "Atualizar meus dados"
    # quem entra cai nos cards (a página atual); sem dados importados, aparece o aviso
    expect(adm).to_have_url(servidor + "/escritorio")
    expect(adm.locator("#hName")).to_have_text("Admin Teste")
    expect(adm.locator(".aviso-dados")).to_contain_text("ainda não foram carregados")
    painel = adm.locator('#home a[data-painel="1"]')
    expect(painel.locator("h3")).to_have_text("Painel do administrador")

    # o admin importa a planilha (colada do Excel) e faz um cadastro avulso
    painel.click()
    expect(adm.locator("#adminView")).to_be_visible()
    expect(adm.locator("#btnAtualizar")).to_be_disabled()
    expect(adm.locator("#updTexto")).to_contain_text("Pode usar 1 vez a cada 15 minutos")
    cpf_esp, cpf_cad = cpf_inventado(501), cpf_inventado(502)
    adm.click("#boxImportar summary")
    adm.fill("#impTexto", "Nome\tTipo de conta\tCPF\tEquipe\tNome no SGA\tLíder\n"
                          f"Especialista Novo Inventado\tEspecialista\t{cpf_esp}\tElite\tespecialista novo inventado\tLider Inventado\n")
    adm.click("#impEnviar")
    expect(adm.locator("#impResultado")).to_contain_text("1 cadastro(s) novo(s)")
    adm.click("#boxNovo summary")
    adm.fill("#novoNome", "Cadastro Avulso Inventado")
    adm.select_option("#novoTipo", "cadastro")
    adm.fill("#novoCpf", cpf_cad)
    adm.click("#novoForm button[type=submit]")
    adm.click('#cadFiltro [data-sit="aguardando"]')
    expect(adm.locator("#cadTabela tr.pessoa")).to_have_count(3)
    expect(adm.locator("#cadTabela tr.pessoa", has_text="Especialista Novo Inventado")).to_contain_text("Aguardando 1º acesso")

    # a pessoa abre o endereço do escritório no celular: primeiro acesso com CPF e WhatsApp, depois o Google
    ctx, pg, erros = _pagina(navegador, 390)
    pg.goto(servidor + "/")
    pg.fill("#paCpf", cpf_inventado(999))
    pg.fill("#paWhats", "(21) 98765-4321")
    pg.click("#paEnviar")
    expect(pg.locator("#paErro")).to_have_text("Não encontramos um cadastro com esse CPF. Fale com a coordenação.")
    pg.fill("#paCpf", cpf_esp)
    assert _sem_rolagem_lateral(pg)
    with pg.expect_request(lambda r: r.url.endswith("/auth/login")):
        pg.click("#paEnviar")
    # volta do Google (aqui, login de teste) já com acesso
    pg.goto(servidor + "/teste/entrar?email=especialista.novo@exemplo.com.br&nome=Nome%20Google")
    expect(pg.locator("#hName")).to_have_text("Especialista Novo Inventado")
    expect(pg.locator("#hWho")).to_contain_text("Equipe Elite")
    expect(pg).to_have_url(servidor + "/escritorio")
    expect(pg.locator(".aviso-dados")).to_contain_text("Fale com a coordenação")
    assert pg.locator('#home a[data-painel="1"]').count() == 0  # especialista não vê o painel
    # 31/12: o 1º card é o Power CRM, um link que abre o login em outra aba; os cards ficam um embaixo do outro
    crm = pg.locator("#home .pcard").first
    expect(crm).to_have_attribute("href", "https://app.powercrm.com.br/login")
    expect(crm).to_have_attribute("target", "_blank")
    expect(pg.locator("#home .pcard").nth(1)).to_have_attribute("data-go", "pc")  # Portal Comercial em 2º
    caixas = [c.bounding_box() for c in pg.locator("#home .pcard").all()]
    assert len(caixas) >= 2 and all(abs(c["x"] - caixas[0]["x"]) < 1 and c["width"] > c["height"] * 2 for c in caixas)
    assert _sem_rolagem_lateral(pg)
    assert not erros, erros
    ctx.close()

    # quem clica direto em "Entrar com Google" no primeiro acesso informa o CPF depois
    ctx, pg, erros = _pagina(navegador, 390)
    pg.goto(servidor + "/teste/entrar?email=cadastro.avulso@exemplo.com.br")
    expect(pg.locator("#semCadastro")).to_be_visible()
    pg.fill("#paCpf", cpf_cad)
    pg.fill("#paWhats", "21 99999-0000")
    pg.click("#paEnviar")
    expect(pg.locator("#hName")).to_have_text("Cadastro Avulso Inventado")
    assert not erros, erros
    ctx.close()

    # o admin vê o WhatsApp e o 1º acesso no cadastro
    adm.click('[data-adm="cad"]')
    # filtro "Já acessou" (26/11): quem entrou aparece; quem só foi cadastrado, não
    adm.click('#cadFiltro [data-sit="acessou"]')
    expect(adm.locator("#cadTabela tr.pessoa", has_text="Especialista Novo Inventado")).to_have_count(1)
    expect(adm.locator("#cadTabela tr.pessoa", has_text="Aguardando 1º acesso")).to_have_count(0)
    adm.click('#cadFiltro [data-sit="ativo"]')
    ativo = adm.locator("#cadTabela tr.pessoa", has_text="Especialista Novo Inventado")
    expect(ativo).to_contain_text("(21) 98765-4321")  # WhatsApp e e-mail Google preenchidos no primeiro acesso
    expect(ativo).to_contain_text("especialista.novo@exemplo.com.br")
    expect(ativo).to_contain_text("1º acesso:")
    expect(ativo).to_contain_text("Lider Inventado")
    # editar abre o cadastro na própria tabela
    ativo.locator('[data-acao="editar"]').click()
    expect(adm.locator(f'[data-editor="{ativo.get_attribute("data-pessoa")}"]')).to_be_visible()

    # os acessos mostram quem entrou
    adm.click('[data-adm="acs"]')
    linha = adm.locator("#acsResumo tbody tr", has_text="Especialista Novo Inventado")
    expect(linha.locator("td.r")).to_have_text("1")
    assert adm.locator("#acsEventos").count() == 0  # só o registro "Quem entrou" (pedido de 08/11)
    adm.select_option("#acsEquipe", "Elite")
    adm.click("#acsForm button[type=submit]")
    expect(adm.locator("#acsResumo tbody tr")).to_have_count(1)

    adm.click("#btnHome")  # "Menu principal" do painel volta para os cards
    expect(adm).to_have_url(servidor + "/escritorio")
    expect(adm.locator('#home a[data-painel="1"]')).to_be_visible()
    assert not erros_adm, erros_adm
    adm_ctx.close()


# ---------------------------------------------------------------- cards com dados (mudanças da página atual até 24/11)

def _cancelado(n, pl, mat, dc, **extra):
    """Uma linha de E.data.canc inventada (nomes, placas, matrículas e telefones de mentira)."""
    linha = {"n": n, "mod": "Carro Inventado", "ano": "2020", "pl": pl, "mat": mat, "dc": dc,
             "esp": "Especialista Inventado", "t": "LUA", "wa": "55219000000" + mat[-2:], "mp": 0.8, "b": 5}
    linha.update(extra)
    return linha


PACOTE_ALL = {
    "atualizado": "2026-11-24T06:00-03:00", "meses_base": ["2026-09", "2026-10", "2026-11"],
    "meses_ad": ["2026-10", "2026-11"], "val_ate": 0, "teams": ["LUA"], "nomes": {"LUA": "Lua"},
    "leaders": {"LUA": "Lider Inventado"},
    "series": {"ALL|equipe": {"base": [3, 4, 4], "ad": [1, 1], "va": [1, 0]},
               "LUA|equipe": {"base": [3, 4, 4], "ad": [1, 1], "va": [1, 0]}},
    "pend": None, "det": {}, "desc": {"d": {}, "tk": {}},
    "ades": [{"m": "2026-11", "t": "LUA", "esp": "Especialista Inventado", "n": "Associado Adesao Inventado",
              "pl": "TST2B01", "dc": "05/11/2026"}],
    # Inside Sales (20/11): a coordenação vê o bônus de cada vendedora interna
    "vib": [{"t": "EXODUS", "key": "VENDEDORA INVENTADA", "nome": "Vendedora Inventada", "first": "Vendedora",
             "meta": 15}],
    "vesp": {"EXODUS": {"VENDEDORA INVENTADA": {"va": [16, 3]}}},
    "canc": [
        _cancelado("Associado Cancelado Inventado", "TST1A01", "9001", "2026-11-10", mot="Financeiro"),
        _cancelado("Associado Inadimplente Inventado", "TST1A02", "9002", "2026-11-11", st="inad"),
        _cancelado("Associado Inativo Inventado", "TST1A03", "9003", "2026-11-12", st="inat", wa="", mp=None, b=None),
        _cancelado("Associado Retirada Ok Inventado", "TST1A04", "9004", "2026-11-13", st="ret", moto=True,
                   rr={"ok": True, "st": "Concluído", "d": "20/11/2026"}),
        _cancelado("Associado Retirada Pendente Inventado", "TST1A05", "9005", "2026-11-14", st="ret",
                   rr={"ok": False, "st": "Aberto", "d": ""}),
        _cancelado("Associado Voltou Inventado", "TST1A06", "9006", "2026-10-20", st="inad",
                   rs={"dc": "2026-11-20", "sit": "ATIVO"}),
    ],
}


@pytest.fixture(scope="module")
def servidor_com_dados(tmp_path_factory):
    def preparar(s):
        guardar(s, "all", PACOTE_ALL, "importacao")
        # lista do remarketing (estático) de um especialista: um ex-associado que também está nos cancelados recentes
        # (mesma matrícula, outra placa) e um inadimplente da Evolução da base, que sai da lista pela placa (28/12)
        guardar(s, "esp:ESPECIALISTA INVENTADO", {"id": 1, "nome": "Especialista Inventado", "sga": [], "eqs": ["LUA"]},
                "importacao")
        guardar(s, "rm:ESPECIALISTA INVENTADO", [
            {"mat": "9001", "n": "Associado Cancelado Inventado", "pl": "TST1A09", "wa": "5521900000001",
             "eq": "Lua", "mod": "Carro Inventado", "ano": "2018"},
            {"mat": "9002", "n": "Associado Inadimplente Inventado", "pl": "TST1A02", "wa": "5521900000002",
             "eq": "Lua", "mod": "Carro Inventado", "ano": "2019"},
            {"mat": "8001", "n": "Associado Antigo Inventado", "pl": "TST3C01", "wa": "5521900000081", "eq": "Lua",
             "mod": "Carro Inventado", "ano": "2015"}], "importacao")
        s.add(Pessoa(nome="Cadastro Inventado", email="cadastro.inventado@exemplo.com.br", tipo="cadastro",
                     situacao="ativo"))
        s.add(Pessoa(nome="Marketing Inventado", email="marketing.inventado@exemplo.com.br", tipo="marketing",
                     situacao="ativo"))
    with _subir_servidor(tmp_path_factory.mktemp("banco_dados") / "teste.db", preparar) as url:
        yield url


@pytest.fixture(scope="module")
def servidor_inativo_com_whatsapp(tmp_path_factory):
    pacote = dict(PACOTE_ALL, canc=[_cancelado("JOANA Inativa Inventada", "TST1A07", "9007", "2026-12-12", st="inat")])

    def preparar(s):
        guardar(s, "all", pacote, "importacao")
    with _subir_servidor(tmp_path_factory.mktemp("banco_inativo") / "teste.db", preparar) as url:
        yield url


@pytest.mark.parametrize("agora,abre", [("2026-12-30T17:59:00-03:00", True), ("2026-12-30T18:00:00-03:00", False)])
def test_whatsapp_do_inativo_abre_com_a_mensagem_da_virada_ate_o_prazo(servidor_inativo_com_whatsapp, navegador,
                                                                        agora, abre):
    """29/12: o botão do inativo na Evolução da base abre com a mensagem e o primeiro nome até 30/12 às 18h
    (Brasília); depois disso não abre nada."""
    from datetime import datetime
    ctx, pg, erros = _pagina(navegador)
    pg.clock.set_fixed_time(datetime.fromisoformat(agora))
    url = servidor_inativo_com_whatsapp
    pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    pg.click('#home [data-go="evo"]')
    card = pg.locator("#cancList article.cx.inat")
    if abre:
        href = card.locator("a.btn.wa").get_attribute("href")
        assert href.startswith("https://wa.me/5521900000007?text=")
        from urllib.parse import unquote
        texto = unquote(href.split("?text=", 1)[1])
        assert texto.startswith("Olá, Joana! 👋\n\nNão passe a virada de ano")
        assert "*amanhã (30/12), às 18h*" in texto and texto.endswith("Exodus Benefícios 💙")
    else:
        expect(card.locator("a.btn.wa")).to_have_count(0)
        expect(card.locator(".btn.wa.off")).to_have_text("Condição encerrada")
    assert not erros, erros
    ctx.close()


def test_cards_do_admin_com_cancelados_de_cada_tipo(servidor_com_dados, navegador):
    ctx, pg, erros = _pagina(navegador)
    pg.goto(servidor_com_dados + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    expect(pg).to_have_url(servidor_com_dados + "/escritorio")
    assert pg.locator(".aviso-dados").count() == 0
    expect(pg.locator('#home [data-go="evo"] .pfs')).to_have_text("1 cancelados recentes")  # só os cancelados (sem st)

    # cancelados recentes: um card de cada tipo, com a cor do tipo
    pg.click('#home [data-go="evo"]')
    lista = pg.locator("#cancList")
    expect(lista.locator("article.cx")).to_have_count(6)
    expect(lista.locator("article.cx.inad")).to_contain_text("INADIMPLENTE")
    expect(lista.locator("article.cx.inat")).to_contain_text("Sem celular válido")
    expect(lista.locator("article.cx.ret")).to_have_count(2)
    expect(lista.locator("article.cx.ret .rrbox.ok")).to_contain_text("já pode fazer nova adesão")
    expect(lista.locator("article.cx.ret .rrbox.no")).to_contain_text("não pode fazer nova adesão")
    expect(lista.locator("article.cx.ret", has_text="Retirada Pendente").locator("a.btn.wa")).to_have_attribute(
        "href", "https://wa.me/5521900000005")
    expect(lista.locator("article.cx.resg", has_text="Voltou")).to_contain_text("Voltou a ficar ativo!")
    soma = pg.locator("#cancSum")
    for texto in ("1 cancelados", "1 inadimplentes", "1 inativos", "2 em retirada", "1 voltaram a ficar ativos"):
        expect(soma).to_contain_text(texto)
    # filtros novos
    for filtro, rotulo, n in (("inad", "Inadimplentes (1)", 1), ("inat", "Inativos (1)", 1), ("ret", "Retirada (2)", 2),
                              ("resg", "Reativados (1)", 1)):
        botao = pg.locator(f'#cancSit [data-cs="{filtro}"]')
        expect(botao).to_have_text(rotulo)
        botao.click()
        expect(lista.locator("article.cx")).to_have_count(n)
    pg.click('#cancSit [data-cs="all"]')
    expect(lista.locator("article.cx")).to_have_count(6)

    # adesões validadas: bônus do Inside Sales na visão da coordenação
    pg.click("#btnHome")
    pg.click('#home [data-go="va"]')
    expect(pg.locator("#vaBonus")).to_contain_text("Bônus do Inside Sales")
    expect(pg.locator("#vaBonus")).to_contain_text("Vendedora Inventada")
    expect(pg.locator("#vaBonus .pill.ok")).to_have_text("Meta batida")

    # comprovante de adesões: o valor pago grava sozinho 0,9 s depois da última tecla e cria o documento do mês
    pg.click("#btnHome")
    pg.click('#home [data-go="cp"]')
    ler = "m => fetch('/api/banco/comp/' + m).then(r => r.json())"
    assert pg.evaluate(ler, "2026-11") == {"exists": False, "data": None}
    campo = pg.locator('#cpList input[data-pg="TST2B01"]')
    campo.click()
    campo.press_sequentially("150,00")
    expect(pg.locator("#toast")).to_have_text("Pagamento salvo: R$\xa0150,00 ✓")
    doc = pg.evaluate(ler, "2026-11")
    assert doc["exists"] and doc["data"]["TST2B01"]["pg"] == 150 and doc["data"]["TST2B01"]["pgl"] == "avulso"
    # outra pessoa marca outra adesão no mesmo mês; a próxima gravação daqui não apaga a marcação dela
    pg.evaluate("""() => fetch('/api/banco/comp/2026-11', {method: 'PATCH', headers: {'Content-Type': 'application/json'},
                  body: JSON.stringify({OUTRA: {ok: true}})})""")
    campo = pg.locator('#cpList input[data-pg="TST2B01"]')
    campo.fill("")
    campo.press_sequentially("200")
    expect(pg.locator("#toast")).to_have_text("Pagamento salvo: R$\xa0200,00 ✓")
    doc = pg.evaluate(ler, "2026-11")["data"]
    assert doc["TST2B01"]["pg"] == 200 and doc["OUTRA"] == {"ok": True}
    assert _sem_rolagem_lateral(pg)
    assert not erros, erros
    ctx.close()


def test_acesso_cadastro_ve_remarketing_estatico_e_dinamico(servidor_com_dados, navegador):
    ctx, pg, erros = _pagina(navegador)
    pg.goto(servidor_com_dados + "/teste/entrar?email=cadastro.inventado@exemplo.com.br")
    expect(pg).to_have_url(servidor_com_dados + "/escritorio")
    expect(pg.locator('#home [data-go="list"] h3')).to_have_text("Remarketing estático")
    expect(pg.locator('#home [data-go="evo"] h3')).to_have_text("Remarketing dinâmico")
    pg.click('#home [data-go="list"]')
    # placa que está na Evolução da base (qualquer situação) sai do remarketing estático; o mesmo associado com
    # outra placa fica, marcado
    expect(pg.locator("#list article.card")).to_have_count(2)
    expect(pg.locator("#list article.card", has_text="Associado Inadimplente Inventado")).to_have_count(0)
    no_dinamico = pg.locator("#list article.card", has_text="Associado Cancelado Inventado")
    expect(no_dinamico.locator(".chip.warnc")).to_have_text("NO REMARKETING DINÂMICO")
    expect(no_dinamico.locator(".dynbox")).to_contain_text("como cancelado recente · TST1A01")
    expect(pg.locator("#list article.card", has_text="Associado Antigo Inventado").locator(".chip.warnc")).to_have_count(0)
    # o botão leva aos cancelados recentes já filtrados pela placa, com o filtro de situação limpo
    no_dinamico.locator("[data-goc]").click()
    expect(pg.locator("#evoTitle")).to_contain_text("Remarketing dinâmico · ")
    expect(pg.locator("#cancQ")).to_have_value("TST1A01")
    expect(pg.locator('#cancSit [data-cs="all"]')).to_have_attribute("aria-pressed", "true")
    expect(pg.locator("#cancList article.cx")).to_have_count(1)
    assert not erros, erros
    ctx.close()


def test_acesso_marketing_ve_so_os_cards_dele(servidor_com_dados, navegador):
    """31/12 (Rafael): o marketing vê só os cards de CARDS_MARKETING (CRM e Portal Comercial), sem dado de associado."""
    ctx, pg, erros = _pagina(navegador)
    pg.goto(servidor_com_dados + "/teste/entrar?email=marketing.inventado@exemplo.com.br&nome=Marketing")
    expect(pg).to_have_url(servidor_com_dados + "/escritorio")
    expect(pg.locator('#home [data-go="pc"]')).to_be_visible()
    vistos = pg.locator("#home [data-go]").evaluate_all("cs => cs.map(c => c.dataset.go)")
    assert set(vistos) <= {"crm", "pc"}, vistos
    assert pg.locator('#home [data-painel]').count() == 0
    expect(pg.locator("#home .pcard").first).to_have_attribute("data-link", "crm")  # o Power CRM, primeiro da lista
    expect(pg.locator("#home .pcard")).to_have_count(2)
    expect(pg.locator("#hName")).to_have_text("Marketing Inventado")
    assert pg.locator(".aviso-dados").count() == 0
    assert "Associado" not in pg.locator("body").inner_text()
    pg.click('#home [data-go="pc"]')
    expect(pg.locator("#pcView")).to_be_visible()
    assert not erros, erros
    ctx.close()


def test_banco_da_pagina_so_avisa_quando_o_documento_muda(servidor_com_dados, navegador):
    """A busca de 20 em 20 s não chama a página à toa (redesenhar a lista apagaria o foco de quem está digitando)."""
    ctx, pg, erros = _pagina(navegador)
    pg.clock.install()
    pg.goto(servidor_com_dados + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    expect(pg).to_have_url(servidor_com_dados + "/escritorio")
    pg.evaluate("""async () => { window._avisos = [];
        const db = await window.claude.use('db');
        db.collection('enviados').doc('teste-foco').onSnapshot(d => window._avisos.push(d.exists ? d.data().n : null)); }""")
    pg.wait_for_function("() => window._avisos.length === 1")
    pg.clock.run_for(65_000)  # três buscas sem mudança
    pg.wait_for_timeout(200)
    assert pg.evaluate("window._avisos") == [None]
    pg.evaluate("""() => fetch('/api/banco/enviados/teste-foco', {method: 'PUT',
                  headers: {'Content-Type': 'application/json'}, body: JSON.stringify({n: 1})})""")  # outra pessoa grava
    pg.clock.run_for(21_000)
    pg.wait_for_function("() => window._avisos.length === 2")
    assert pg.evaluate("window._avisos") == [None, 1]
    assert not erros, erros
    ctx.close()


def test_banco_da_pagina_nao_empilha_pedidos_com_o_servidor_lento(servidor_com_dados, navegador):
    """29/11: com o banco lento, a busca de 20 em 20 s empilhava pedidos e o servidor parou 45 min. Agora cada
    assinatura tem no máximo um pedido em andamento, e a aba escondida não busca."""
    ctx, pg, erros = _pagina(navegador)
    pg.clock.install()
    pg.goto(servidor_com_dados + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    expect(pg).to_have_url(servidor_com_dados + "/escritorio")
    presos = []
    pg.route("**/api/banco/enviados/teste-lento", lambda rota: presos.append(rota))  # o servidor "não responde"
    pg.evaluate("""async () => { window._lentos = [];
        const db = await window.claude.use('db');
        db.collection('enviados').doc('teste-lento').onSnapshot(d => window._lentos.push(d.exists)); }""")
    pg.wait_for_timeout(300)
    pg.clock.run_for(65_000)  # três voltas do relógio com o primeiro pedido ainda sem resposta
    pg.wait_for_timeout(300)
    assert len(presos) == 1
    presos.pop().fulfill(status=200, content_type="application/json", body='{"exists": false, "data": null}')
    pg.wait_for_function("() => window._lentos.length === 1")
    pg.wait_for_timeout(300)
    assert len(presos) == 1  # pediram de novo durante o pedido: faz só mais um ao terminar
    presos.pop().fulfill(status=200, content_type="application/json", body='{"exists": false, "data": null}')
    pg.wait_for_timeout(300)
    # aba escondida: não busca; ao voltar, busca uma vez
    pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                           document.dispatchEvent(new Event('visibilitychange')); }""")
    pg.clock.run_for(65_000)
    pg.wait_for_timeout(300)
    assert presos == []
    pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});
                           document.dispatchEvent(new Event('visibilitychange')); }""")
    pg.wait_for_timeout(300)
    assert len(presos) == 1
    presos.pop().fulfill(status=200, content_type="application/json", body='{"exists": false, "data": null}')
    assert not erros, erros
    ctx.close()


# ---------------------------------------------------------------- botões do Apps Script (anexar comprovante e prints)

GAS_INVENTADO = "https://script.google.com/macros/s/INVENTADO/exec"
TOK_LUA, TOK_ESP, TOK_LIDER = "0a0a0a0a0a0a0a0a", "1b1b1b1b1b1b1b1b", "2c2c2c2c2c2c2c2c"  # inventados
PRINT_ID = "arquivo-print-novo-01"


@pytest.fixture(scope="module")
def servidor_com_tokens(tmp_path_factory):
    def preparar(s):
        guardar(s, "rtcfg", {"meses": [], "prazos": {}, "comp": True, "gas": GAS_INVENTADO}, "importacao")
        guardar(s, "t:LUA", dict(PACOTE_ALL, team="LUA"), "importacao")
        pessoal = dict(PACOTE_ALL, team="", teams=[], leaders={}, series={"ALL|equipe": PACOTE_ALL["series"]["ALL|equipe"]})
        guardar(s, "e:ESPECIALISTA INVENTADO", dict(pessoal, esp="Especialista Inventado", eq="LUA"), "importacao")
        guardar(s, "e:SEM TOKEN INVENTADA", dict(pessoal, esp="Sem Token Inventada", eq="ELITE",
                                                 ades=[dict(PACOTE_ALL["ades"][0], t="ELITE", esp="Sem Token Inventada")]),
                "importacao")
        for nome, eq in (("Especialista Inventado", "LUA"), ("Outro Especialista Inventado", "LUA"),
                         ("Lider Inventado", "LUA"), ("Sem Token Inventada", "ELITE")):
            guardar(s, "esp:" + nome.upper(), {"id": None, "nome": nome, "sga": [], "eqs": [eq]}, "importacao")
            guardar(s, "rm:" + nome.upper(), [], "importacao")
        # como a importação guarda: chaves normalizadas. Sem token para o "Outro" e para a equipe ELITE.
        guardar(s, "tokens_gas", {"comp": {"LUA": TOK_LUA},
                                  "rt": {"ESPECIALISTA INVENTADO": TOK_ESP, "LIDER INVENTADO": TOK_LIDER}}, "importacao")
        for nome, tipo, equipe in (("Especialista Inventado", "especialista", "Lua"), ("Lider Inventado", "lider", "Lua"),
                                   ("Sem Token Inventada", "especialista", "Elite")):
            s.add(Pessoa(nome=nome, email=nome.split()[0].lower() + ".tok@exemplo.com.br", tipo=tipo, equipe=equipe,
                         situacao="ativo"))
        # prints de reativação: um do especialista da equipe (já no Drive), um do líder ainda nos assets do sistema
        # atual e um de outra equipe (o líder não recebe)
        s.add(Documento(colecao="reativ", doc_id="dono-inventado", dados=json.dumps({"p": {
            "pa": {"id": "assetinventado01", "url": "/_blob/assetinventado01", "esp": "Lider Inventado",
                   "mes": "2026-10", "at": 1792497600000},
            "pb": {"id": "assetinventado02", "url": "/_blob/assetinventado02", "esp": "Sem Token Inventada",
                   "mes": "2026-10", "at": 1792497600000}}})))
        s.add(Documento(colecao="reativ", doc_id="drive-2026-11", dados=json.dumps({"p": {"d" + PRINT_ID: {
            "id": PRINT_ID, "drive": PRINT_ID, "url": "/api/print/" + PRINT_ID, "esp": "Especialista Inventado",
            "mes": "2026-11", "at": 1794312000000, "assoc": "", "res": "", "conf": "", "nota": ""}}})))
        guardar(s, "prints_drive", {PRINT_ID: {"mime": "image/png", "esp": ["ESPECIALISTA INVENTADO"]}}, "drive")
    drive = ClienteGoogle(CHAVE, http=DriveFalsoDosPrints().cliente())
    with _subir_servidor(tmp_path_factory.mktemp("banco_tokens") / "teste.db", preparar, google_prints=drive) as url:
        yield url


def _entrar_com_tokens(navegador, servidor, email):
    ctx, pg, erros = _pagina(navegador)
    ao_google: list[str] = []
    pg.on("request", lambda r: ao_google.append(r.url) if "script.google.com" in r.url else None)
    pg.goto(servidor + "/teste/entrar?email=" + email)
    expect(pg).to_have_url(servidor + "/escritorio")
    return ctx, pg, erros, ao_google


def test_especialista_anexa_comprovante_com_o_token_da_equipe(servidor_com_tokens, navegador):
    ctx, pg, erros, ao_google = _entrar_com_tokens(navegador, servidor_com_tokens, "especialista.tok@exemplo.com.br")
    pg.click('#home [data-go="cp"]')
    botao = pg.locator("#cpList a[data-cpsent]")
    expect(botao).to_have_text("Anexar comprovante (foto ou PDF)")
    expect(botao).to_have_attribute("href", GAS_INVENTADO + "?tipo=comp&k=" + TOK_LUA + "&m=2026-11&pl=TST2B01"
                                    "&n=Associado%20Adesao%20Inventado&esp=Especialista%20Inventado&eq=Lua")
    assert pg.locator('[data-view="rt"]').is_hidden()  # especialista não envia print de reativação
    assert not ao_google and not erros, (ao_google, erros)
    ctx.close()


def test_sem_token_nao_aparece_o_botao(servidor_com_tokens, navegador):
    ctx, pg, erros, ao_google = _entrar_com_tokens(navegador, servidor_com_tokens, "sem.tok@exemplo.com.br")
    pg.click('#home [data-go="cp"]')
    expect(pg.locator("#cpList .pill.bad")).to_have_text("Sem comprovante")
    assert pg.locator("#cpList a[data-cpsent]").count() == 0
    assert "k=" not in pg.locator("#cpList").inner_html()
    assert not ao_google and not erros, (ao_google, erros)
    ctx.close()


def test_lider_envia_print_com_o_token_do_especialista_escolhido(servidor_com_tokens, navegador):
    ctx, pg, erros, ao_google = _entrar_com_tokens(navegador, servidor_com_tokens, "lider.tok@exemplo.com.br")
    # comprovante: o token do líder da equipe da adesão
    pg.click('#home [data-go="cp"]')
    expect(pg.locator("#cpList a[data-cpsent]")).to_have_attribute("href", re.compile(r"\?tipo=comp&k=" + TOK_LUA + "&"))
    # print de reativação: começa no próprio líder e troca pelo especialista escolhido
    pg.click("#btnHome")
    pg.click('#home [data-go="rt"]')
    expect(pg.locator("#rtEspL")).to_be_visible()
    expect(pg.locator("#rtEsp")).to_have_value("Lider Inventado")
    mes = pg.input_value("#rtMes")
    expect(pg.locator("#rtGas")).to_have_attribute("href", GAS_INVENTADO + "?k=" + TOK_LIDER + "&m=" + mes)
    pg.select_option("#rtEsp", "Especialista Inventado")
    expect(pg.locator("#rtGas")).to_have_attribute("href", GAS_INVENTADO + "?k=" + TOK_ESP + "&m=" + mes)
    expect(pg.locator("#rtGasBox")).to_be_visible()
    pg.select_option("#rtEsp", "Outro Especialista Inventado")  # sem token: o botão some
    expect(pg.locator("#rtGasBox")).to_be_hidden()
    assert pg.locator("#rtGas").get_attribute("href") is None
    assert not ao_google and not erros, (ao_google, erros)
    ctx.close()


def test_lider_ve_os_prints_da_equipe_vindos_do_drive(servidor_com_tokens, navegador):
    ctx, pg, erros, ao_google = _entrar_com_tokens(navegador, servidor_com_tokens, "lider.tok@exemplo.com.br")
    pg.click('#home [data-go="rt"]')
    expect(pg.locator("#rtList .rt-item")).to_have_count(2)  # o de outra equipe não vem do servidor
    expect(pg.locator("#rtListT")).to_have_text("Seus prints enviados (2)")
    imagem = pg.locator("#rtList img")
    expect(imagem).to_have_attribute("src", "/api/print/" + PRINT_ID)
    expect(pg.locator("#rtList a", has=pg.locator("img"))).to_have_attribute("href", "/api/print/" + PRINT_ID)  # abrir
    imagem.scroll_into_view_if_needed()
    pg.wait_for_function("() => { const i = document.querySelector('#rtList img'); return i && i.complete && i.naturalWidth === 2; }")
    expect(pg.locator("#rtList .rt-rm")).to_have_text("Imagem ainda não copiada para o sistema novo. O registro continua valendo.")
    assert "Sem Token" not in pg.locator("#rtList").inner_html()
    assert not ao_google and not erros, (ao_google, erros)
    ctx.close()


# ---------------------------------------------------------------- Painel > Atualizações > Conferir veículo no SGA

def test_conferir_veiculo_no_painel(tmp_path, navegador):
    """O quadro mostra os campos do SGA e o diagnóstico (verde ok, vermelho o motivo). SGA falso, dados inventados."""
    from .test_conferir_veiculo import PLACA, SGAFalso, veiculo

    outro = veiculo(codigo_veiculo=900002, placa="TST2B34")
    falso = SGAFalso([veiculo()], {"veiculos": [outro], "total_veiculos": 1})  # não vem na lista do dia
    sga = {"sga_token": "token-inventado", "sga_usuario": "usuario-inventado", "sga_senha": "senha-inventada"}
    with _subir_servidor(tmp_path / "teste.db", lambda s: None, cfg_extra=sga, http_sga=falso.cliente()) as url:
        ctx, pg, erros = _pagina(navegador, 390)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        pg.click('#home a[data-painel="1"]')
        pg.click('[data-adm="atu"]')
        pg.click("#boxConferir summary")
        pg.fill("#confBusca", PLACA.lower())
        pg.click("#confEnviar")
        expect(pg.locator("#confResultado .err").first).to_contain_text("fica de fora porque o SGA não devolve")
        expect(pg.locator("#confCampos tbody tr")).to_have_count(11)
        expect(pg.locator("#confCampos")).to_contain_text("SCOOTER INVENTADA")
        linha = pg.locator("#confDiagnostico tr", has_text="Vem na listagem por data de contrato")
        expect(linha).to_have_class("conf-nao")
        expect(linha.locator(".chip")).to_have_text("fica de fora")
        expect(pg.locator("#confDiagnostico tr.conf-ok").first).to_be_visible()
        expect(pg.locator("#atuHistorico")).to_contain_text("conferência")
        assert _sem_rolagem_lateral(pg)
        assert not erros, erros
        ctx.close()
    assert len(falso.pedidos) == 3


# ---------------------------------------------------------------- Painel > Atualizações > Rastreador por meta batida

def test_meta_batida_no_painel(tmp_path, navegador):
    """O administrador envia a planilha, confere o resumo e grava (planilha e nomes inventados)."""
    from .test_meta_batida import _planilha

    with _subir_servidor(tmp_path / "teste.db", lambda s: None) as url:
        ctx, pg, erros = _pagina(navegador, 390)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        pg.click('#home a[data-painel="1"]')
        pg.click('[data-adm="atu"]')
        pg.click("#boxMeta summary")
        pg.fill("#metaMes", "2026-11")
        pg.set_input_files("#metaArquivo", files=[{"name": "meta.xlsx", "buffer": _planilha(),
                                                   "mimeType": "application/octet-stream"}])
        expect(pg.locator("#metaNome")).to_have_text("meta.xlsx")
        pg.click("#metaConferir")
        expect(pg.locator("#metaResultado .ok-msg")).to_contain_text("Conferência: 6 veículo(s) na planilha · 6 novo(s)")
        expect(pg.locator("#metaResultado")).to_contain_text("Contrato de outro mês no SGA: continuam cobrados (1)")
        expect(pg.locator("#metaResultado")).to_contain_text("dia de meta fora do mês escolhido (03/12)")
        expect(pg.locator("#metaGravar")).to_be_visible()
        pg.click("#metaGravar")
        expect(pg.locator("#metaResultado .ok-msg")).to_contain_text("Gravado. 6 veículo(s) na planilha · 6 novo(s)")
        expect(pg.locator("#metaGravar")).to_be_hidden()
        pg.click("#metaConferir")  # de novo: o botão Gravar some e a tela diz por quê
        expect(pg.locator("#metaResultado .err")).to_have_text("Nada novo para gravar: esses veículos já estavam gravados.")
        pg.fill("#metaMes", "2026-10")  # 28/12: mês errado escondia o Gravar sem explicação
        pg.click("#metaConferir")
        expect(pg.locator("#metaResultado .err")).to_contain_text("os dias de meta da planilha são de outro mês")
        expect(pg.locator("#metaGravar")).to_be_hidden()
        assert _sem_rolagem_lateral(pg)
        assert not erros, erros
        ctx.close()


def test_especialista_sem_sga_no_painel(tmp_path, navegador):
    """28/12: o administrador põe e tira um especialista sem SGA da lista (nome inventado)."""
    with _subir_servidor(tmp_path / "teste.db", lambda s: None) as url:
        ctx, pg, erros = _pagina(navegador, 390)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        pg.click('#home a[data-painel="1"]')
        pg.click('[data-adm="atu"]')
        pg.click("#boxSemSga summary")
        expect(pg.locator("#semSgaLista")).to_contain_text("Nenhum especialista na lista.")
        pg.fill("#semSgaNome", "Marcos Inventado")
        pg.select_option("#semSgaEquipe", "Recreio")
        pg.click("#semSgaAdd")
        expect(pg.locator("#semSgaLista")).to_contain_text("Marcos Inventado · RECREIO")
        pg.click("#semSgaLista button")
        expect(pg.locator("#semSgaLista")).to_contain_text("Nenhum especialista na lista.")
        assert _sem_rolagem_lateral(pg)
        assert not erros, erros
        ctx.close()


# ---------------------------------------------------------------- Painel > Atualizações > Dados do sistema atual: ligar

def test_ligar_cadastro_ao_especialista_no_painel(tmp_path, navegador):
    """Quem está sem dados aparece com a lista dos especialistas livres e a sugestão marcada (nomes inventados)."""
    def preparar(s):
        guardar(s, "importacao", {"gerado_em": "2026-12-03 06:00", "importado_em": "2026-12-03T09:00:00+00:00"},
                "importacao")
        guardar(s, "all", PACOTE_ALL, "importacao")
        guardar(s, "esp:NALVA", {"nome": "Nalva", "sga": [], "eqs": ["EXODUS BENEFICIOS"]}, "importacao")
        guardar(s, "e:NALVA", {"esp": "Nalva", "vi": {"t": "VI"}}, "importacao")
        guardar(s, "rm:NALVA", [], "importacao")
        s.add(Pessoa(nome="Jucinalva Inventada Costa", email="juci@exemplo.com.br", tipo="especialista",
                     equipe="Exodus Benefícios", situacao="ativo"))
        s.commit()

    with _subir_servidor(tmp_path / "teste.db", preparar) as url:
        ctx, pg, erros = _pagina(navegador, 390)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        pg.click('#home a[data-painel="1"]')
        pg.click('[data-adm="atu"]')
        pg.click("#boxSistemaAtual summary")
        seletor = pg.locator('#impAtualSituacao select[aria-label="Especialista de Jucinalva Inventada Costa"]')
        expect(seletor).to_have_value("NALVA")  # sugestão: o apelido está dentro do 1º nome
        pg.locator("#impAtualSituacao .lig-row button", has_text="Ligar").click()
        expect(pg.locator("#impAtualSituacao")).to_contain_text("Jucinalva Inventada Costa → Nalva")
        expect(pg.locator("#impAtualSituacao .err")).to_have_count(0)
        assert _sem_rolagem_lateral(pg)
        assert not erros, erros
        ctx.close()


# ---------------------------------------------------------------- comprovante de adesões: tela cheia e "já pago" (03/12)

def test_comprovantes_em_tela_cheia_e_ja_pago_em_lote(servidor_com_dados, navegador):
    """A lista de comprovantes usa a largura toda da tela; a coordenação marca várias adesões como "já pago" de uma vez
    (liderado que adiantou a adesão) e a linha fica preta. Dados inventados."""
    ctx, pg, erros = _pagina(navegador, 1600)
    pg.goto(servidor_com_dados + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    expect(pg).to_have_url(servidor_com_dados + "/escritorio")
    pg.wait_for_load_state("networkidle")
    pg.evaluate("""() => fetch('/api/banco/comp/2026-11', {method: 'PATCH', headers: {'Content-Type': 'application/json'},
                  body: JSON.stringify({TST2B01: {pg: 300}})})""")  # valor pago lançado
    pg.reload()
    pg.click('#home [data-go="cp"]')
    stat = lambda nome: pg.locator("#cpStats .stat", has=pg.locator(f'span:text-is("{nome}")')).locator("b")  # noqa: E731
    expect(stat("Total a receber")).to_have_text("R$\xa0300,00")
    expect(stat("Já pago")).to_have_text("0 · −R$\xa00,00")
    # 29/12: ticket médio por mês das adesões pagas, só para o administrador
    linha_tk = pg.locator("#cpTk tbody tr")
    expect(linha_tk).to_have_count(1)
    expect(linha_tk.locator("td").nth(1)).to_have_text("1")
    expect(linha_tk.locator("td").nth(3)).to_have_text("R$\xa0300,00")
    largura = pg.evaluate("() => document.querySelector('#cpView').getBoundingClientRect().width")
    assert largura > 1500, largura  # antes ficava em 1240 px
    linha = pg.locator("#cpList tr", has=pg.locator('input[data-sel="TST2B01"]'))
    pg.check('#cpList input[data-selall]')
    expect(pg.locator("#cpBkPa")).to_be_enabled()
    pg.click("#cpBkPa")
    expect(pg.locator("#toast")).to_contain_text("marcada(s) como já paga(s)")
    expect(linha).to_have_class("cpp")
    expect(linha.locator(".pill.pa")).to_have_text("Já pago · R$\xa0300,00")
    # 03/12: o que já foi pago sai do total a receber e aparece em "Já pago"
    expect(stat("Já pago")).to_have_text("1 · −R$\xa0300,00")
    expect(stat("Total a receber")).to_have_text("R$\xa00,00")
    expect(pg.locator("#cpRes tr.tot")).to_contain_text("− R$\xa0300,00")
    doc = pg.evaluate("() => fetch('/api/banco/comp/2026-11').then(r => r.json())")["data"]
    assert doc["TST2B01"]["pa"] is True and doc["TST2B01"]["paby"] == "Coordenação" and doc["TST2B01"]["paat"]
    # filtro da coluna e retirar
    pg.select_option('#cpList select[data-cfs="pa"]', "Já pago")
    expect(pg.locator("#cpList tbody tr.cpp")).to_have_count(1)
    pg.check('#cpList input[data-selall]')
    pg.click("#cpBkPaNo")
    expect(pg.locator("#toast")).to_contain_text('"Já pago" retirado de 1')
    doc = pg.evaluate("() => fetch('/api/banco/comp/2026-11').then(r => r.json())")["data"]
    assert doc["TST2B01"]["pa"] is False
    expect(stat("Total a receber")).to_have_text("R$\xa0300,00")  # voltou para o total a receber
    assert not erros, erros
    ctx.close()


def test_coordenacao_corrige_local_e_desconto_da_instalacao(servidor_com_dados, navegador):
    """09/12 (Rafael): no card de comprovantes, a coordenação e o financeiro corrigem à mão o local da instalação do
    rastreador e o valor a descontar; o "a receber" muda na hora e a correção fica gravada. Dados inventados."""
    ctx, pg, erros = _pagina(navegador, 1600)
    pg.goto(servidor_com_dados + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    expect(pg).to_have_url(servidor_com_dados + "/escritorio")
    pg.wait_for_load_state("networkidle")
    pg.evaluate("""() => fetch('/api/banco/comp/2026-11', {method: 'PATCH', headers: {'Content-Type': 'application/json'},
                  body: JSON.stringify({TST2B01: {pg: 300}})})""")
    pg.reload()
    pg.click('#home [data-go="cp"]')
    stat = lambda nome: pg.locator("#cpStats .stat", has=pg.locator(f'span:text-is("{nome}")')).locator("b")  # noqa: E731
    ler = "() => fetch('/api/banco/comp/2026-11').then(r => r.json())"
    expect(stat("Total a receber")).to_have_text("R$\xa0300,00")  # no SGA, sem instalação: sem desconto
    local = pg.locator('#cpList select[data-il="TST2B01"]')
    expect(local.locator("option").first).to_have_text("Do SGA (Sem instalação)")
    expect(pg.locator('#cpList input[data-dv="TST2B01"]')).to_have_count(0)
    local.select_option("R")
    expect(pg.locator("#toast")).to_have_text("Local da instalação: Residência ✓")
    expect(stat("Desconto instalação do rastreador")).to_have_text("1 · −R$\xa0100,00")
    expect(stat("Total a receber")).to_have_text("R$\xa0200,00")
    linha = pg.locator("#cpList tr", has=pg.locator('input[data-sel="TST2B01"]'))
    expect(linha).to_contain_text("Corrigido · no SGA: Sem instalação · Coordenação")
    valor = pg.locator('#cpList input[data-dv="TST2B01"]')
    expect(valor).to_have_attribute("placeholder", "100,00")
    valor.click()
    valor.press_sequentially("35,50")
    expect(pg.locator("#toast")).to_have_text("Desconto da instalação salvo: R$\xa035,50 ✓")
    expect(stat("Total a receber")).to_have_text("R$\xa0264,50")
    doc = pg.evaluate(ler)["data"]["TST2B01"]
    assert doc["il"] == "R" and doc["dv"] == 35.5 and doc["ilby"] == "Coordenação" and doc["ilat"] and doc["pg"] == 300
    pg.select_option('#cpList select[data-cfs="inst"]', "Residência (corrigido)")
    expect(pg.locator("#cpList tbody tr")).to_have_count(1)
    pg.click("#cpClrF")
    # "Não será cobrada" continua valendo por cima da correção
    pg.check('#cpList input[data-nc="TST2B01"]')
    expect(stat("Total a receber")).to_have_text("R$\xa0300,00")
    pg.uncheck('#cpList input[data-nc="TST2B01"]')
    expect(stat("Total a receber")).to_have_text("R$\xa0264,50")
    # cada gravação termina (aviso e releitura do banco) antes da próxima: a releitura redesenha a lista e um clique
    # no meio dela caía num campo que já tinha sido trocado (falhou no GitHub em 09/12)
    expect(pg.locator("#toast")).to_have_text("Salvo ✓")
    pg.wait_for_load_state("networkidle")
    # sem instalação: não desconta, mesmo com valor guardado; voltar ao SGA desfaz o local
    pg.locator('#cpList select[data-il="TST2B01"]').select_option("S")
    expect(stat("Total a receber")).to_have_text("R$\xa0300,00")
    expect(pg.locator("#toast")).to_have_text("Local da instalação: Sem instalação ✓")
    pg.wait_for_load_state("networkidle")
    pg.locator('#cpList select[data-il="TST2B01"]').select_option("")
    expect(pg.locator("#toast")).to_have_text("Local da instalação: o do SGA ✓")
    assert pg.evaluate(ler)["data"]["TST2B01"]["il"] == ""
    assert not erros, erros
    ctx.close()


def test_lagos_desconta_50_por_padrao_e_a_correcao_a_mao_vale_tambem_em_novembro(tmp_path, navegador):
    """10/12 (Rafael): na Região dos Lagos o padrão é R$ 50 (base ou residência), também em novembro; se o financeiro
    precisar, a correção à mão do valor vale em qualquer mês, inclusive novembro. Dados inventados."""
    pacote = dict(PACOTE_ALL, meses_ad=["2026-11", "2026-12"],
                  series={"ALL|equipe": {"base": [3, 4, 4], "ad": [1, 1], "va": [0, 0]},
                          "LUA|equipe": {"base": [3, 4, 4], "ad": [1, 1], "va": [0, 0]}},
                  ades=[{"m": "2026-11", "t": "LUA", "esp": "Especialista Inventado", "n": f"Associado Lagos {i}",
                         "pl": pl, "dc": "10/11/2026", "inst": "R", "cid": "Rio das Ostras"}
                        for i, pl in ((1, "TST4D01"), (2, "TST4D02"))])

    def preparar(s):
        guardar(s, "all", pacote, "importacao")
    with _subir_servidor(tmp_path / "teste.db", preparar) as url:
        ctx, pg, erros = _pagina(navegador, 1600)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        pg.wait_for_load_state("networkidle")
        r = pg.evaluate("""() => fetch('/api/banco/comp/2026-11', {method: 'PUT',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({TST4D01: {pg: 300}, TST4D02: {pg: 300, dv: 80}})}).then(r => r.status)""")
        assert r == 200, r
        pg.reload()
        pg.click('#home [data-go="cp"]')
        pg.select_option("#cpMes", "2026-11")
        stat = lambda nome: pg.locator("#cpStats .stat", has=pg.locator(f'span:text-is("{nome}")')).locator("b")  # noqa: E731
        # TST4D01: residência na Região dos Lagos, sem correção = R$ 50; TST4D02: corrigido à mão para R$ 80
        expect(stat("Desconto instalação do rastreador")).to_have_text("2 · −R$\xa0130,00")
        expect(stat("Total a receber")).to_have_text("R$\xa0470,00")
        expect(pg.locator('#cpList input[data-dv="TST4D01"]')).to_have_attribute("placeholder", "50,00")
        expect(pg.locator('#cpList input[data-dv="TST4D02"]')).to_have_value("80,00")
        assert not erros, erros
        ctx.close()


def test_card_mostra_comprovantes_que_nao_acharam_a_adesao(tmp_path, navegador):
    """06/12: a gestão vê no card os comprovantes cuja placa não está nas adesões (dados inventados)."""
    def preparar(s):
        guardar(s, "all", PACOTE_ALL, "importacao")
        guardar(s, "comp_orfaos", [{"mes": "2026-11", "pl": "SEM0A00", "eq": "Lua", "esp": "Especialista Inventado",
                                    "vi": 50, "enviado": "2026-12-04T10:00:00Z", "url": "https://drive.google.com/x"}],
                "drive")
    with _subir_servidor(tmp_path / "teste.db", preparar) as url:
        ctx, pg, erros = _pagina(navegador, 390)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        pg.click('#home [data-go="cp"]')
        caixa = pg.locator("#cpOrfaos")
        expect(caixa).to_be_visible()
        expect(caixa.locator("h3")).to_have_text("Comprovantes que não acharam a adesão (1)")
        expect(caixa).to_contain_text("SEM0A00")
        expect(caixa.locator("a", has_text="Ver comprovante")).to_have_attribute("href", "https://drive.google.com/x")
        assert _sem_rolagem_lateral(pg)
        assert not erros, erros
        ctx.close()


# ---------------------------------------------------------------- Reativação: conferência dos prints com a lista do mês

def test_coordenacao_confere_print_com_a_lista_de_reativacao(tmp_path, navegador):
    """06/12: no card Reativação, a coordenação escolhe o associado da lista do mês e confirma; associado de outra
    equipe não conta. Dados inventados."""
    def preparar(s):
        guardar(s, "all", PACOTE_ALL, "importacao")
        guardar(s, "rtcfg", {"meses": [], "prazos": {}, "comp": True, "gas": GAS_INVENTADO}, "importacao")
        guardar(s, "esp:LIDER INVENTADO", {"id": None, "nome": "Lider Inventado", "sga": [], "eqs": ["LUA"]},
                "importacao")
        guardar(s, "rm:LIDER INVENTADO", [], "importacao")
        guardar(s, "rt_lista:2026-10", {"mes": "2026-10", "linhas": [
            {"n": "ASSOCIADO INVENTADO UM", "pl": "TST1A23", "vol": "", "coop": "LUA", "t": "LUA", "tel": "(21)9"},
            {"n": "ASSOCIADO INVENTADO DOIS", "pl": "TST2B34", "vol": "", "coop": "RECREIO", "t": "RECREIO",
             "tel": ""}]}, "painel")
        s.add(Documento(colecao="reativ", doc_id="drive-2026-10", dados=json.dumps({"p": {
            "dprint1": {"id": "print1", "drive": "print1", "url": "", "esp": "Lider Inventado", "mes": "2026-10",
                        "at": 1764000000000},
            "dprint2": {"id": "print2", "drive": "print2", "url": "", "esp": "Lider Inventado", "mes": "2026-10",
                        "at": 1764000000001}}})))
        s.commit()

    with _subir_servidor(tmp_path / "teste.db", preparar) as url:
        ctx, pg, erros = _pagina(navegador, 390)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        pg.click('#home [data-go="rt"]')
        itens = pg.locator("#rtList .rt-item")
        expect(itens).to_have_count(2)
        expect(pg.locator("#rtList [data-rtq]")).to_have_count(2)
        # outra equipe: não conta
        itens.nth(0).locator("[data-rtq]").fill("ASSOCIADO INVENTADO DOIS · TST2B34")
        itens.nth(0).locator("[data-rtok]").click()
        expect(pg.locator("#toast")).to_contain_text("Associado de outra equipe")
        # da equipe: confirma
        itens.nth(0).locator("[data-rtq]").fill("ASSOCIADO INVENTADO UM · TST1A23")
        itens.nth(0).locator("[data-rtok]").click()
        expect(pg.locator("#toast")).to_contain_text("Reativação confirmada")
        expect(pg.locator("#rtList .rt-item", has_text="Associado: ASSOCIADO INVENTADO UM")).to_have_count(1)
        doc = pg.evaluate("() => fetch('/api/banco/reativ/drive-2026-10').then(r => r.json())")["data"]["p"]
        conf = [r for r in doc.values() if r.get("res")]
        assert len(conf) == 1 and conf[0]["res"] == "Reativado" and conf[0]["pl"] == "TST1A23" and conf[0]["t"] == "LUA"
        assert conf[0]["conf"] == "Admin Teste"
        # desfazer volta para "Em análise"
        pg.locator("#rtList [data-rtdesf]").click()
        expect(pg.locator("#toast")).to_contain_text("Conferência desfeita")
        expect(pg.locator("#rtList [data-rtq]")).to_have_count(2)
        assert _sem_rolagem_lateral(pg)
        assert not erros, erros
        ctx.close()


def test_aviso_de_anexo_vira_vermelho_quando_o_comprovante_nao_chega(servidor_com_tokens, navegador):
    """06/12: o clique em Anexar só abre a página de envio. O aviso amarelo dizia "Anexado agora" mesmo quando o
    envio não foi concluído e o comprovante nunca chegou ao Drive (a coordenação não via nada)."""
    ctx, pg, erros, ao_google = _entrar_com_tokens(navegador, servidor_com_tokens, "especialista.tok@exemplo.com.br")
    pg.evaluate("localStorage.setItem('cpSent', JSON.stringify({'2026-11|TST2B01': Date.now() - 10 * 60e3}))")
    pg.click('#home [data-go="cp"]')
    expect(pg.locator("#cpList .pill.mid")).to_contain_text("se o envio foi concluído, aparece aqui em até 1 hora")
    expect(pg.locator("#cpList a[data-cpsent]")).to_have_text("Anexar de novo")
    pg.evaluate("localStorage.setItem('cpSent', JSON.stringify({'2026-11|TST2B01': Date.now() - 3 * 36e5}))")
    pg.reload()
    pg.click('#home [data-go="cp"]')
    expect(pg.locator("#cpList .pill.bad")).to_contain_text("O comprovante não chegou")
    assert pg.locator("#cpList .pill.mid").count() == 0
    assert not ao_google and not erros, (ao_google, erros)
    ctx.close()


def test_admin_ve_a_pagina_como_o_especialista(servidor_com_tokens, navegador):
    """06/12 "ver como": no painel, Cadastros > Editar > Ver como abre os cards como o especialista vê."""
    ctx, pg, erros = _pagina(navegador)
    pg.goto(servidor_com_tokens + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    expect(pg).to_have_url(servidor_com_tokens + "/escritorio")
    pg.goto(servidor_com_tokens + "/#painel")
    linha = pg.locator("#cadTabela tr.pessoa", has_text="Especialista Inventado").first
    linha.locator('[data-acao="editar"]').click()
    editor = pg.locator(f'[data-editor="{linha.get_attribute("data-pessoa")}"]')
    editor.get_by_role("button", name="Ver como").click()

    expect(pg).to_have_url(servidor_com_tokens + "/escritorio")
    expect(pg.locator("#verComo")).to_contain_text("vendo a página como Especialista Inventado")
    expect(pg.locator("#hName")).to_have_text("Especialista Inventado")
    assert pg.locator('#home a[data-painel="1"]').count() == 0  # como ele vê: sem o card do painel
    pg.click('#home [data-go="cp"]')
    expect(pg.locator("#cpList tbody tr").first).to_be_visible()
    assert pg.locator("#cpList a[data-cpsent]").count() == 0  # sem anexar em nome dele

    pg.click("#verComoSair")
    expect(pg.locator("#adminView")).to_be_visible()
    assert pg.locator("#verComo").count() == 0
    assert not erros, erros
    ctx.close()


# ---------------------------------------------------------------- Portal Comercial dentro do escritório (20/12)

def test_portal_comercial_enviado_no_painel_abre_pelo_menu(tmp_path, navegador):
    """O administrador envia o .html do portal (inventado) e ele abre no card do menu, num quadro, com o Menu principal."""
    pagina = ("<!doctype html><html><head><meta charset='utf-8'><title>Portal</title></head><body>"
              "<h1 id='t'>Portal Inventado</h1><a id='fora' href='https://exemplo.com.br/video'>Video</a>"
              "<script>window.storage.set('nota', 'oi').then(() => window.storage.get('nota')).then(r => {"
              "document.getElementById('t').textContent += ' rodando ' + r.value; })</script>"
              "</body></html>").encode()
    with _subir_servidor(tmp_path / "teste.db", lambda s: None) as url:
        ctx, pg, erros = _pagina(navegador, 390)
        pg.goto(url + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
        expect(pg.locator('#home [data-go="pc"] h3')).to_have_text("Portal Comercial")
        pg.click('#home a[data-painel="1"]')
        pg.click('[data-adm="atu"]')
        pg.click("#boxPortal summary")
        expect(pg.locator("#portalSituacao")).to_contain_text("Nenhum arquivo enviado ainda")
        pg.set_input_files("#portalArquivos", files=[{"name": "Portal Comercial.html", "buffer": pagina,
                                                      "mimeType": "text/html"}])
        pg.click("#portalEnviar")
        expect(pg.locator("#portalResultado .ok-msg")).to_contain_text("Portal Comercial atualizado")
        expect(pg.locator("#portalSituacao")).to_contain_text("página do portal")
        assert _sem_rolagem_lateral(pg)
        pg.goto(url + "/escritorio")
        pg.click('#home [data-go="pc"]')
        expect(pg.locator("#coverTitle")).to_have_text("Portal Comercial")
        expect(pg.frame_locator("#pcFrame").locator("#t")).to_have_text("Portal Inventado rodando oi")
        # link para outro site abre em outra aba (o site recusaria abrir dentro do quadro)
        quadro = pg.frame_locator("#pcFrame")
        quadro.locator("#fora").dispatch_event("click")
        expect(quadro.locator("#fora")).to_have_attribute("target", "_blank")
        pg.click("#btnHome")
        expect(pg.locator("#pcView")).to_be_hidden()
        expect(pg.locator('#home [data-go="pc"]')).to_be_visible()
        assert not erros, erros
        ctx.close()
