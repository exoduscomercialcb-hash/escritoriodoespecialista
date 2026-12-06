"""06/12 "ver como": o administrador abre a página dos cards como um liderado a vê, para conferir os acessos dele.

Só para olhar: nada é gravado em nome do liderado, os links de anexar comprovante e enviar print não vêm, e a olhada
não conta como acesso do liderado. O painel continua sendo do administrador. Nomes e e-mails inventados.
"""
from app.dados import guardar
from app.db import Acesso

from .conftest import criar_pessoa, entrar


def _lider(db):
    guardar(db, "tokens_gas", {"comp": {"Lua": "tok-comp-inventado"}, "rt": {}}, "teste")
    db.commit()
    return criar_pessoa(db, nome="Lider Inventado", email="lider@exemplo.com.br", tipo="lider", equipe="Lua")


def test_admin_ve_a_pagina_como_o_liderado_e_sai(admin, db):
    lider = _lider(db)
    assert admin.get("/api/dados").json()["perfil"]["admin"] is True

    r = admin.post("/api/admin/ver-como", json={"pessoa_id": lider.id})
    assert r.status_code == 200 and r.json()["ir"] == "/escritorio"

    d = admin.get("/api/dados").json()
    assert d["perfil"]["tipo"] == "lider" and d["perfil"]["admin"] is False and d["painel"] is False
    assert d["perfil"]["nome"] == "Lider Inventado" and d["perfil"]["equipes"] == ["Lua"]
    assert d["vendo_como"]["nome"] == "Lider Inventado"
    assert d["gas"] == {"comp": {}, "rt": {}}  # sem os links de anexar: o administrador não anexa em nome dele

    # o menu e o painel continuam sendo do administrador, com o aviso de quem ele está vendo
    eu = admin.get("/api/eu").json()
    assert eu["painel"] is True and eu["pessoa"]["tipo"] == "admin" and eu["vendo_como"]["id"] == lider.id
    assert admin.get("/api/admin/opcoes").status_code == 200

    assert admin.post("/api/admin/ver-como/sair", json={}).status_code == 200
    d = admin.get("/api/dados").json()
    assert d["perfil"]["admin"] is True and "vendo_como" not in d
    assert "vendo_como" not in admin.get("/api/eu").json()


def test_ver_como_e_so_para_olhar(admin, db):
    lider = _lider(db)
    admin.post("/api/admin/ver-como", json={"pessoa_id": lider.id})
    for metodo, url in (("post", "/api/banco/enviados"), ("put", "/api/banco/comp/2026-11"),
                        ("patch", "/api/banco/comp/2026-11"), ("delete", "/api/banco/comp/2026-11")):
        r = admin.request(metodo.upper(), url, json={"X": {"pg": 1}})
        assert r.status_code == 403 and "só para olhar" in r.json()["erro"], (metodo, r.text)
    assert admin.get("/api/banco/comp").status_code == 200  # ler continua valendo (como o liderado lê)

    # a olhada do administrador não entra no relatório de acessos do liderado
    assert admin.post("/api/acesso", json={"aba": "cards"}).status_code == 200
    db.expire_all()
    assert db.query(Acesso).filter(Acesso.pessoa_id == lider.id).count() == 0


def test_so_quem_abre_o_painel_usa_e_so_com_pessoa_ativa(admin, novo_cliente, db):
    lider = _lider(db)
    bloqueado = criar_pessoa(db, nome="Bloqueado Inventado", email="bloq@exemplo.com.br", situacao="bloqueado")
    assert admin.post("/api/admin/ver-como", json={"pessoa_id": bloqueado.id}).status_code == 400
    assert admin.post("/api/admin/ver-como", json={"pessoa_id": 999999}).status_code == 400

    c = novo_cliente()
    entrar(c, "lider@exemplo.com.br")
    assert c.post("/api/admin/ver-como", json={"pessoa_id": lider.id}).status_code == 403

    # se o liderado for bloqueado no meio, o "ver como" acaba sozinho e o administrador volta a ver o dele
    admin.post("/api/admin/ver-como", json={"pessoa_id": lider.id})
    lider.situacao = "bloqueado"
    db.commit()
    d = admin.get("/api/dados").json()
    assert d["perfil"]["admin"] is True and "vendo_como" not in d
