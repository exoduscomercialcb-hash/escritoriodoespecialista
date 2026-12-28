"""Especialista sem SGA (28/12): as adesões dele no Power CRM ficam no nome dele. Todos os dados são inventados."""
from __future__ import annotations

import copy

import app.busca.completa as bc
from app.busca.entrada import Saida
from app.busca.liderado import aplicar
from app.dados import guardar, ler

from .conftest import criar_pessoa, entrar
from .test_busca_completa import CFG, CLIENTES, _importado
from .test_busca_retorno import cotacoes_de_enchimento

AM = ["2026-08", "2026-09", "2026-10"]
LIDER = "Lider Inventado Recreio"
OUTRO = "Outro Especialista Inventado"
SEM = "Marcos Inventado Sem Sga"
LISTA = [{"nome": SEM, "eq": "RECREIO"}]


def z(n=3):
    return [0] * n


def pacote_geral():
    """Equipe RECREIO: em out/26, 1 adesão no nome do líder (afiliado = o especialista sem SGA), 1 no nome de outro
    especialista (vendedor responsável = o especialista sem SGA), 1 do líder sem nada no Power CRM; em ago/26, 1 antes
    da regra; e 1 de outra equipe com o mesmo nome no Power CRM."""
    ades = [
        {"m": "2026-10", "t": "RECREIO", "esp": LIDER, "pl": "ZZZ2B01", "ok": True},
        {"m": "2026-10", "t": "RECREIO", "esp": OUTRO, "pl": "ZZZ2B02", "ok": False},
        {"m": "2026-10", "t": "RECREIO", "esp": LIDER, "pl": "ZZZ2B03", "ok": True},
        {"m": "2026-08", "t": "RECREIO", "esp": LIDER, "pl": "ZZZ2B04", "ok": True},
        {"m": "2026-10", "t": "LUA", "esp": "Lider Inventado Lua", "pl": "ZZZ2B05", "ok": True},
    ]
    return {"meses_base": AM, "meses_ad": AM, "val_ate": 2,
            "leaders": {"RECREIO": LIDER, "LUA": "Lider Inventado Lua"}, "ades": ades,
            "series": {"RECREIO|equipe": {"base": z(), "ad": [1, 0, 3], "va": [1, 0, 2]},
                       "RECREIO|propria": {"base": z(), "ad": [1, 0, 2], "va": [1, 0, 2]},
                       "RECREIO|liderados": {"base": z(), "ad": [0, 0, 1], "va": z()},
                       "RECREIO|lid:OUTRO ESPECIALISTA INVENTADO": {"base": z(), "ad": [0, 0, 1], "va": z()}},
            "vesp": {"RECREIO": {"LIDER INVENTADO RECREIO": {"ad": [1, 0, 2], "va": [1, 0, 2], "rt": z(), "rv": z()},
                                 "OUTRO ESPECIALISTA INVENTADO": {"ad": [0, 0, 1], "va": z(), "rt": z(), "rv": z()}}}}


def cotacoes():
    base = {"cardStatus": 5, "isShelved": "N", "vehicleChassi": ""}
    return [dict(base, vehiclePlates="ZZZ2B01", nameAffiliate="MARCOS INVENTADO SGA", responsibleSalesman="Vendedor Qualquer"),
            dict(base, vehiclePlates="ZZZ-2B02", nameAffiliate="", responsibleSalesman="Marcos Inventado"),
            dict(base, vehiclePlates="ZZZ2B04", nameAffiliate="Marcos Inventado"),
            dict(base, vehiclePlates="ZZZ2B05", nameAffiliate="Marcos Inventado"),
            ] + cotacoes_de_enchimento(100)


def pacotes():
    g = pacote_geral()
    return {"all": g, "t:RECREIO": copy.deepcopy(g),
            "e:OUTRO ESPECIALISTA INVENTADO": {"meses_ad": AM, "val_ate": 2, "ades": [copy.deepcopy(g["ades"][1])],
                                               "series": {"ALL|equipe": {"base": z(), "ad": [0, 0, 1], "va": z()}}}}


def test_adesoes_do_power_crm_ficam_no_nome_do_especialista_sem_sga():
    p = pacotes()
    st = aplicar(p, cotacoes(), None, [], LISTA)
    for chave in ("all", "t:RECREIO"):
        o = p[chave]
        assert [(a["esp"], a.get("esp_sga")) for a in o["ades"][:4]] == [
            (SEM, LIDER), (SEM, OUTRO), (LIDER, None), (LIDER, None)]
        assert o["ades"][4]["esp"] != SEM  # outra equipe: a lista não vale
        s = o["series"]
        assert s["RECREIO|propria"]["ad"] == [1, 0, 1] and s["RECREIO|propria"]["va"] == [1, 0, 1]
        assert s["RECREIO|liderados"]["ad"] == [0, 0, 2] and s["RECREIO|liderados"]["va"] == [0, 0, 1]
        assert s["RECREIO|lid:OUTRO ESPECIALISTA INVENTADO"]["ad"] == [0, 0, 0]
        assert s["RECREIO|lid:MARCOS INVENTADO SEM SGA"]["ad"] == [0, 0, 2]
        assert s["RECREIO|lid:MARCOS INVENTADO SEM SGA"]["va"] == [0, 0, 1]
        assert [a + b for a, b in zip(s["RECREIO|propria"]["ad"], s["RECREIO|liderados"]["ad"])] == s["RECREIO|equipe"]["ad"]
        v = o["vesp"]["RECREIO"]
        assert v["LIDER INVENTADO RECREIO"]["ad"] == [1, 0, 1] and v["OUTRO ESPECIALISTA INVENTADO"]["ad"] == z()
        assert v["MARCOS INVENTADO SEM SGA"]["ad"] == [0, 0, 2]
    e = p["e:OUTRO ESPECIALISTA INVENTADO"]  # saiu também do pacote pessoal de quem estava no SGA
    assert e["ades"] == [] and e["series"]["ALL|equipe"]["ad"] == z()
    assert st["sem_sga"] == 2


def test_vale_sobre_a_regra_do_liderado_e_rodar_de_novo_nao_muda():
    p = pacotes()
    cot = cotacoes()
    cot[1] = dict(cot[1], nameAffiliate="Liderado Inventado Costa")  # afiliado = outro liderado; vendedor = sem SGA
    aplicar(p, cot, None, [], LISTA)
    a = p["all"]["ades"][1]
    assert (a["esp"], a["esp_sga"]) == (SEM, OUTRO)
    antes = copy.deepcopy(p)
    st = aplicar(p, cot, None, [], LISTA)
    assert p == antes and st["sem_sga"] == 0


def test_sem_power_crm_vale_o_que_a_busca_anterior_ja_tinha_passado():
    old = pacote_geral()
    aplicar({"all": old}, cotacoes(), None, [], LISTA)
    p = pacotes()
    st = aplicar(p, None, old, [], LISTA)
    assert [(a["esp"], a.get("esp_sga")) for a in p["all"]["ades"]][:3] == [(SEM, LIDER), (SEM, OUTRO), (LIDER, None)]
    assert p["t:RECREIO"]["series"]["RECREIO|lid:MARCOS INVENTADO SEM SGA"]["ad"] == [0, 0, 2]
    assert st["fonte"] == "busca_anterior"


def test_sem_lista_nada_muda_alem_da_regra_do_liderado():
    p = pacotes()
    st = aplicar(p, cotacoes(), None, [], [])
    assert "sem_sga" not in st and p["all"]["ades"][1]["esp"] == OUTRO


def test_a_busca_completa_usa_a_lista_do_painel(app, db):
    _importado(db)
    guardar(db, "sem_sga", LISTA, "painel")
    db.commit()
    r = bc.busca_completa(app.state.Sessao, CFG, rodar=lambda e: Saida(pacotes=pacotes(), cotacoes=cotacoes()),
                          clientes=CLIENTES)
    assert r["ok"] is True
    assert [a["esp"] for a in ler(db, "all")["ades"]][:3] == [SEM, SEM, LIDER]


def test_administrador_poe_e_tira_da_lista_no_painel(admin, novo_cliente, db):
    r = admin.post("/api/admin/sem-sga", json={"nome": "  Marcos   Inventado ", "equipe": "Recreio"})
    assert r.status_code == 200 and r.json() == {"lista": [{"nome": "Marcos Inventado", "eq": "RECREIO"}]}
    assert admin.get("/api/admin/sem-sga").json()["lista"] == [{"nome": "Marcos Inventado", "eq": "RECREIO"}]
    r = admin.post("/api/admin/sem-sga", json={"nome": "Marcos", "equipe": "Recreio"})
    assert r.status_code == 400 and "sobrenome" in r.json()["erro"]
    r = admin.post("/api/admin/sem-sga", json={"nome": "Marcos Inventado", "equipe": "Nenhuma"})
    assert r.status_code == 400
    r = admin.post("/api/admin/sem-sga", json={"nome": "Marcos Inventado", "equipe": "Recreio", "retirar": True})
    assert r.json() == {"lista": []}
    criar_pessoa(db, nome="Coordenacao Inventada", email="coord@exemplo.com.br", tipo="coordenacao")
    c = novo_cliente()
    entrar(c, "coord@exemplo.com.br")
    assert c.post("/api/admin/sem-sga", json={"nome": "Marcos Inventado", "equipe": "Recreio"}).status_code == 403
    assert c.get("/api/admin/sem-sga").status_code == 403
