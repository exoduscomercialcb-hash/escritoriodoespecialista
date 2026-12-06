"""Lista de reativação do mês e reativações confirmadas pelos prints (06/12). Nomes, placas e telefones inventados."""
from __future__ import annotations

import base64

import app.busca.completa as bc
from app import banco_pagina as bp
from app.dados import guardar, ler
from app.reativacao import confirmadas, juntar_no_reat, ler_lista

from .conftest import criar_pessoa, entrar

EQUIPES = ["RECREIO", "LUA", "ÁGUIAS", "EXODUS BENEFÍCIOS"]
SGA_XLS = ("<table><tr><td colspan='5'><h4><strong>EXODUS BENEFICIOS</strong></h4></td></tr>"
           "<tr><th>Nome</th><th>Placa</th><th>Volunt\xe1rio</th><th>Cooperativa</th><th>Telefone Celular</th></tr>"
           "<tr><td>ASSOCIADO INVENTADO UM</td><td>TST1A23</td><td>VOLUNTARIO INVENTADO</td><td>LUA</td>"
           "<td>(21)99999-0001</td></tr>"
           "<tr><td>ASSOCIADO INVENTADO DOIS</td><td>tst-2b34</td><td>VOLUNTARIO INVENTADO</td><td>\xe1GUIAS</td>"
           "<td>(21)99999-0002</td></tr>"
           "<tr><td>ASSOCIADO INVENTADO TRES</td><td>TST3C45</td><td>CARTEIRA INVENTADA</td><td>EXODUS BENEFICIOS</td>"
           "<td></td></tr>"
           "<tr><td>Total:</td><td>3</td></tr><tr><td>Gerado em:</td><td>06/12/2026 10:00:00 por Inventado</td></tr>"
           "</table>").encode("latin-1")


def test_le_a_planilha_recuperados_do_sga():
    linhas = ler_lista(SGA_XLS, EQUIPES)
    assert [(l["pl"], l["t"]) for l in linhas] == [("TST1A23", "LUA"), ("TST2B34", "ÁGUIAS"),
                                                  ("TST3C45", "EXODUS BENEFÍCIOS")]
    assert linhas[0] == {"n": "ASSOCIADO INVENTADO UM", "pl": "TST1A23", "vol": "VOLUNTARIO INVENTADO", "coop": "LUA",
                         "t": "LUA", "tel": "(21)99999-0001"}


def test_envio_da_lista_e_leitura_so_pela_gestao(admin, novo_cliente, db):
    guardar(db, "all", {"teams": EQUIPES}, "importacao")
    db.commit()
    corpo = {"arquivo": base64.b64encode(SGA_XLS).decode(), "mes": "2026-10"}
    r = admin.post("/api/admin/reativacao/lista", json=corpo).json()
    assert r["linhas"] == 3 and {e["t"]: e["n"] for e in r["equipes"]} == {"LUA": 1, "ÁGUIAS": 1, "EXODUS BENEFÍCIOS": 1}
    assert admin.get("/api/reativacao/listas").json()["listas"]["2026-10"][1]["pl"] == "TST2B34"
    r = admin.post("/api/admin/reativacao/lista", json=dict(corpo, arquivo=base64.b64encode(b"nada").decode()))
    assert r.status_code == 400
    criar_pessoa(db, nome="Lider Inventado", email="lider@exemplo.com.br", tipo="lider", equipe="Lua")
    c = novo_cliente()
    entrar(c, "lider@exemplo.com.br")
    assert c.get("/api/reativacao/listas").status_code == 403  # dados pessoais: só a gestão
    assert c.post("/api/admin/reativacao/lista", json=corpo).status_code == 403


def _print(**campos):
    base = {"id": "d1", "drive": "d1", "url": "", "esp": "Lider Inventado", "mes": "2026-10", "at": 1}
    base.update(campos)
    return base


def test_confirmadas_entram_na_lista_que_a_busca_confere(db):
    bp._gravar(db, "reativ", "drive-2026-10", {"p": {
        "d1": _print(res="Reativado", assoc="ASSOCIADO INVENTADO UM", pl="TST1A23", tel="(21)99999-0001", t="LUA"),
        "d2": _print(id="d2", res="Não conta"),
        "d3": _print(id="d3")}}, None)
    novas = confirmadas(db)
    assert novas == [{"mes": "2026-10", "pl": "TST1A23", "n": "ASSOCIADO INVENTADO UM", "tel": "(21)99999-0001",
                      "t": "LUA", "esp": "Lider Inventado", "esp_n": "LIDER INVENTADO", "origem": "print"}]
    old = {"reat": [{"mes": "2026-10", "pl": "TST1A23", "val": True, "origem": "print"},   # já validada: fica como está
                    {"mes": "2026-09", "pl": "OLD9Z99", "val": True},                     # do sistema atual: fica
                    {"mes": "2026-10", "pl": "DESF1A1", "origem": "print"}]}             # conferência desfeita: sai
    assert juntar_no_reat(old, novas)["reat"] == old["reat"][:2]
    assert [r["pl"] for r in juntar_no_reat({"reat": []}, novas)["reat"]] == ["TST1A23"]
    assert juntar_no_reat(None, novas) is None


def test_busca_recebe_as_reativacoes_confirmadas(db):
    guardar(db, "all", {"meses_base": ["2026-10"], "reat": []}, "importacao")
    bp._gravar(db, "reativ", "drive-2026-10", {"p": {"d1": _print(res="Reativado", assoc="ASSOCIADO INVENTADO UM",
                                                                  pl="TST1A23", t="LUA")}}, None)
    db.commit()
    e = bc.montar_entrada(db, sga=None, powercrm=None, http_bi=None)
    assert [(r["mes"], r["pl"], r["t"]) for r in e.old["reat"]] == [("2026-10", "TST1A23", "LUA")]
    assert ler(db, "all")["reat"] == []  # o pacote em si não muda: a busca é quem grava
