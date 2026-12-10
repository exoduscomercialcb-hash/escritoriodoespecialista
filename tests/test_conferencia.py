"""Conferência pelo Claude da conversa, pela planilha ponte (fila e resultado). Google simulado; dados inventados."""
from __future__ import annotations

import json

import httpx2

import app.comprovantes as cp
import app.conferencia as cf
from app import banco_pagina as bp
from app.dados import guardar, ler
from app.fontes.google import ClienteGoogle

from .test_comprovantes import CFG as CFG_COMP, PASTAS, _pacotes, arq, desc
from .test_google import CHAVE
from .test_prints import _preparar


class PlanilhaFalsa:
    """valores/escrever como o ClienteGoogle, guardando as abas na memória."""

    def __init__(self, **abas):
        self.abas = {k: [list(l) for l in v] for k, v in abas.items()}

    def valores(self, planilha, intervalo):
        return self.abas.get(intervalo.split("!")[0].strip("'"), [])

    def escrever(self, planilha, aba, linhas):
        self.abas[aba] = linhas


def test_regra_do_comprovante():
    r = lambda **k: dict({"valor_lido": "150,00", "conferido": "sim"}, **k)  # noqa: E731
    assert cf.conferencia_do_comprovante(r(), 150.0)["conferido"] is True
    assert cf.conferencia_do_comprovante(r(valor_lido="R$ 1.155,50", conferido="divergente"), 150)["lido"] == 1155.5
    assert cf.conferencia_do_comprovante(r(valor_lido="1155,50"), 150)["conferido"] is False  # o servidor recalcula
    assert cf.conferencia_do_comprovante(r(conferido="ilegível"), 150) is None
    assert cf.conferencia_do_comprovante(r(conferido="nao_e_comprovante"), 150) is None


def test_comprovantes_fila_e_resultado(app, db):
    itens = [{"mes": "2026-11", "pl": "ABC1D23", "vi": 150.0, "url": "https://drive.google.com/file/d/arquivo-um-01/view",
              "enviado": "2026-12-01T10:00:00Z", "eq": "Lua", "esp": "Especialista Inventado"},
             {"mes": "2026-11", "pl": "XYZ9K88", "vi": 99.0, "url": "https://drive.google.com/file/d/arquivo-dois-02/view",
              "enviado": "2026-12-02T10:00:00Z"},
             {"mes": "2026-09", "pl": "OLD1A11", "vi": 50.0, "url": "https://drive.google.com/file/d/arquivo-velho-3/view",
              "enviado": "2026-09-02T10:00:00Z"}]
    g = PlanilhaFalsa()
    n = cf.sincronizar_comprovantes(app.state.Sessao, g, "planilha", itens, "2026-10")
    assert n == {"aplicados": 0, "ilegiveis": 0, "fila": 2}
    assert g.abas[cf.ABA_CF][0] == cf.TIT_CF and [l[0] for l in g.abas[cf.ABA_CF][1:]] == ["arquivo-dois-02",
                                                                                         "arquivo-um-01"]
    # o Claude conferiu o primeiro (valor igual) e achou o segundo ilegível
    g.abas[cf.ABA_CR] = [cf.TIT_CR, ["arquivo-um-01", "150,00", "sim", "01/12/2026", "E000INVENTADO", "", "x"],
                         ["arquivo-dois-02", "", "ilegivel", "", "", "foto cortada", "x"]]
    n = cf.sincronizar_comprovantes(app.state.Sessao, g, "planilha", itens, "2026-10")
    assert n == {"aplicados": 1, "ilegiveis": 1, "fila": 0}
    db.expire_all()
    doc = bp.ler(db, "compconf", "2026-11-ABC1D23-2026-12-01T10:00:00Z")
    assert doc["lido"] == 150.0 and doc["conferido"] is True and doc["por"] == "claude"
    assert bp.ler(db, "compconf", "2026-11-XYZ9K88-2026-12-02T10:00:00Z") is None  # ilegível: fica amarelo


def test_leitura_de_hora_em_hora_usa_a_planilha_e_deixa_azul(app, db):
    _pacotes(db)
    arquivos = [arq(1, desc(valor="150,00"))]
    escritas, abas = [], {cf.ABA_CR: [cf.TIT_CR, ["arquivo-inventado-01", "150,00", "sim", "", "", "", ""]]}

    def responder(pedido: httpx2.Request) -> httpx2.Response:
        if pedido.url.host == "oauth2.googleapis.com":
            return httpx2.Response(200, json={"access_token": "t", "expires_in": 3600})
        if pedido.url.host == "sheets.googleapis.com":
            caminho = pedido.url.path
            if pedido.method == "GET":
                aba = caminho.split("/values/")[1].split("!")[0].strip("'")
                return httpx2.Response(200, json={"values": abas.get(aba, [])})
            escritas.append((pedido.method, caminho.split("/values/")[1], json.loads(pedido.content or b"{}")))
            return httpx2.Response(200, json={})
        if "fullText contains 'placa'" in pedido.url.params.get("q", ""):
            return httpx2.Response(200, json={"files": arquivos})
        return httpx2.Response(200, json={"files": PASTAS})

    cfg = type(CFG_COMP)(**{**CFG_COMP.__dict__, "planilha_conferencia": "planilha-inventada"})
    r = cp.atualizar_comprovantes(app.state.Sessao, cfg, http=httpx2.Client(transport=httpx2.MockTransport(responder)))
    assert r["ok"] is True and "Conferência pelo Claude: 1 valor(es) aplicado(s)" in r["mensagem"]
    db.expire_all()
    placa = ler(db, "all")["ades"][0]
    assert placa["cp"]["vc"] is True and placa["cp"]["v"] == 150.0  # azul
    # a fila foi limpa e reescrita só com o título (nada pendente)
    assert [m for m, _c, _b in escritas] == ["POST", "PUT"]
    assert escritas[0][1] == "'comprovantes_fila':clear" and escritas[1][2] == {"values": [cf.TIT_CF]}


def test_prints_fila_e_resultado(app, db):
    _preparar(db)  # Lider Inventado é da equipe Lua
    guardar(db, "rt_lista:2026-10", {"mes": "2026-10", "linhas": [
        {"n": "ASSOCIADO INVENTADO UM", "pl": "TST1A23", "t": "Lua", "tel": "(21)9"},
        {"n": "ASSOCIADO INVENTADO DOIS", "pl": "TST2B34", "t": "Lua", "tel": ""},
        {"n": "ASSOCIADO OUTRA EQUIPE", "pl": "TST9Z99", "t": "Elite", "tel": ""}]}, "painel")

    def pr(n, **k):
        return dict({"id": f"p{n}", "drive": f"arquivo-print-{n:02d}", "url": "", "esp": "Lider Inventado",
                     "mes": "2026-10", "at": 1764000000000 + n}, **k)
    bp._gravar(db, "reativ", "drive-2026-10", {"p": {"d1": pr(1), "d2": pr(2), "d3": pr(3), "d4": pr(4, mes="2026-09"),
                                                     "d5": pr(5, res="Não conta")}}, None)
    db.commit()
    g = PlanilhaFalsa()
    n = cf.sincronizar_prints(app.state.Sessao, g, "planilha")
    fila = g.abas[cf.ABA_PF]
    assert n["fila"] == 3 and fila[0] == cf.TIT_PF and [l[0] for l in fila[1:]] == [
        "drive-2026-10|d3", "drive-2026-10|d2", "drive-2026-10|d1"]
    assert "TST1A23" in fila[1][6] and "OUTRA EQUIPE" not in fila[1][6]  # só a lista da equipe de quem enviou
    g.abas[cf.ABA_PR] = [cf.TIT_PR, ["drive-2026-10|d1", "TST1A23", "ASSOCIADO INVENTADO UM", "alta", "20/10/2026", "Um", ""],
                         ["drive-2026-10|d2", "NENHUM", "", "alta", "", "Fulano", ""],
                         ["drive-2026-10|d3", "TST2B34", "", "media", "", "Dois?", ""]]
    n = cf.sincronizar_prints(app.state.Sessao, g, "planilha")
    assert (n["reativados"], n["fora"], n["sugeridos"], n["fila"]) == (1, 1, 1, 0)
    db.expire_all()
    p = bp.ler(db, "reativ", "drive-2026-10")["p"]
    assert p["d1"]["res"] == "Reativado" and p["d1"]["pl"] == "TST1A23" and p["d1"]["conf"] == "Claude"
    assert p["d2"]["res"] == "Não está na lista"
    assert "res" not in p["d3"] and p["d3"]["sug"] == {"n": "ASSOCIADO INVENTADO DOIS", "pl": "TST2B34"}
    assert "res" not in p["d4"] and p["d5"]["res"] == "Não conta"
    # de novo: nada muda e nada volta para a fila
    assert cf.sincronizar_prints(app.state.Sessao, g, "planilha") == {"reativados": 0, "fora": 0, "sugeridos": 0,
                                                                      "fila": 0}


def test_lote_de_prints_antigos_conta_quem_enviou_a_mensagem(app, db):
    """10/12: print antigo com mensagem de inadimplência enviada + associado na lista da equipe = Reativado (sem
    conferir pagamento no print); o que a gestão conferiu no card não muda; aplicar de novo não regrava."""
    _preparar(db)  # Lider Inventado é da equipe Lua
    guardar(db, "rt_lista:2026-10", {"mes": "2026-10", "linhas": [
        {"n": "ASSOCIADO INVENTADO UM", "pl": "TST1A23", "t": "Lua", "tel": "(21)9"},
        {"n": "MARIA INVENTADA DA SILVA", "pl": "TST2B34", "t": "Lua", "tel": ""},
        {"n": "ASSOCIADO OUTRA EQUIPE", "pl": "TST9Z99", "t": "Elite", "tel": ""}]}, "painel")
    bp._gravar(db, "reativ", "drive-2026-10", {"p": {
        "dArquivoDaGestao01": {"id": "ArquivoDaGestao01", "drive": "ArquivoDaGestao01", "esp": "Lider Inventado",
                               "mes": "2026-10", "res": "Não conta", "conf": "Coordenadora Inventada"}}}, None)
    db.commit()
    lote = [cf.TIT_PL,
            ["ArquivoPlaca00001", "2026-10", "Lider Inventado", "", "TST1A23", "sim", "31/10/2026 01:13"],
            ["ArquivoNome000002", "2026-10", "Lider Inventado", "Maria Inventada", "", "sim", ""],
            ["ArquivoSemMsg0003", "2026-10", "Lider Inventado", "Associado Inventado Um", "", "nao", ""],
            ["ArquivoOutraEq004", "2026-10", "Lider Inventado", "", "TST9Z99", "sim", ""],
            ["ArquivoSoNome0005", "2026-10", "Lider Inventado", "Maria", "", "sim", ""],
            ["ArquivoDaGestao01", "2026-10", "Lider Inventado", "", "TST1A23", "sim", ""],
            ["ArquivoSemEquipe6", "2026-10", "Lider Sem Cadastro", "", "TST9Z99", "sim", ""]]
    g = PlanilhaFalsa(**{cf.ABA_PL: lote})
    n = cf.aplicar_lote(app.state.Sessao, g, "planilha")
    assert n == {"reativados": 2, "fora": 3, "sem_mensagem": 1, "da_gestao": 1}
    res = {l[0]: l[1] for l in g.abas[cf.ABA_PLR][1:]}
    assert res["ArquivoPlaca00001"] == res["ArquivoNome000002"] == "reativado"
    assert res["ArquivoOutraEq004"] == res["ArquivoSoNome0005"] == "não está na lista do mês"
    db.expire_all()
    p = bp.ler(db, "reativ", "drive-2026-10")["p"]
    assert p["dArquivoPlaca00001"]["res"] == "Reativado" and p["dArquivoPlaca00001"]["pl"] == "TST1A23"
    assert p["dArquivoPlaca00001"]["at"] == 1793419980000 and p["dArquivoPlaca00001"]["conf"] == "Claude (lote)"
    assert p["dArquivoNome000002"]["pl"] == "TST2B34" and p["dArquivoNome000002"]["t"] == "Lua"
    assert p["dArquivoDaGestao01"]["res"] == "Não conta"
    assert "dArquivoSemMsg0003" not in p and "dArquivoOutraEq004" not in p and "dArquivoSemEquipe6" not in p
    assert res["ArquivoSemEquipe6"] == "equipe do líder não encontrada no cadastro"
    # a busca recebe as duas reativações
    from app.reativacao import confirmadas
    assert sorted(r["pl"] for r in confirmadas(db)) == ["TST1A23", "TST2B34"]
    # de novo: nada é regravado
    antes = bp.ler(db, "reativ", "drive-2026-10")
    cf.aplicar_lote(app.state.Sessao, g, "planilha")
    db.expire_all()
    assert bp.ler(db, "reativ", "drive-2026-10") == antes


def test_lote_sem_linhas_nao_escreve(app, db):
    g = PlanilhaFalsa()
    assert cf.aplicar_lote(app.state.Sessao, g, "planilha")["reativados"] == 0 and cf.ABA_PLR not in g.abas


def test_escrever_na_planilha_explica_a_permissao():
    import pytest
    from app.fontes.google import GoogleErro

    def responder(pedido):
        if pedido.url.host == "oauth2.googleapis.com":
            return httpx2.Response(200, json={"access_token": "t", "expires_in": 3600})
        return httpx2.Response(403, json={"error": {"status": "PERMISSION_DENIED"}})
    c = ClienteGoogle(CHAVE, http=httpx2.Client(transport=httpx2.MockTransport(responder)))
    with pytest.raises(GoogleErro, match="Compartilhe como editor"):
        c.escrever("planilha", "aba", [["x"]])
