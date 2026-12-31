"""Acesso do Marketing (31/12, pedido do Rafael): vê só o Portal Comercial, o CRM e os cards que forem liberados para
ele (CARDS_MARKETING em app/static/cards.js). Nenhum dado de associado nem da equipe. Nomes inventados."""
from __future__ import annotations

from app.dados import guardar

from .conftest import cpf_inventado, criar_pessoa, entrar, pre_cadastro


def _marketing(db, novo_cliente):
    guardar(db, "all", {"ades": [{"n": "Associado Inventado", "pl": "TST0M01"}]}, "importacao")
    guardar(db, "motivos", {"x": "Motivo Inventado"}, "importacao")
    db.commit()
    criar_pessoa(db, nome="Marketing Inventado", email="mkt@exemplo.com.br", tipo="marketing")
    c = novo_cliente()
    entrar(c, "mkt@exemplo.com.br")
    return c


def test_marketing_nao_recebe_dado_nenhum(db, novo_cliente):
    c = _marketing(db, novo_cliente)
    d = c.get("/api/dados").json()
    assert d["perfil"]["mkt"] is True and d["perfil"]["admin"] is False and d["perfil"]["fin"] is False
    assert d["pacote"] is None and d["specs"] == [] and d["comp_orfaos"] == []
    assert d["gas"] == {"comp": {}, "rt": {}} and d["motivos"] is None and d["rtcfg"] is None
    assert "TST0M01" not in str(d)
    pagina = c.get("/escritorio")
    assert pagina.status_code == 200 and "Motivo Inventado" not in pagina.text


def test_marketing_nao_le_nem_grava_as_marcacoes_e_prints(db, novo_cliente):
    c = _marketing(db, novo_cliente)
    for caminho in ("/api/banco/comp", "/api/banco/reativ", "/api/banco/enviados/doc1", "/api/reativacao/listas",
                    "/api/print/arquivo-inventado"):
        assert c.get(caminho).status_code == 403, caminho
    assert c.put("/api/banco/enviados/doc1", json={"a": 1}).status_code == 403
    assert c.patch("/api/banco/enviados/doc1", json={"a": 1}).status_code == 403
    assert c.delete("/api/banco/enviados/doc1", headers={"content-type": "application/json"}).status_code == 403
    assert c.post("/api/banco/enviados", json={"a": 1}).status_code == 403
    assert c.get("/api/admin/pessoas").status_code == 403


def test_marketing_abre_o_portal_comercial(db, novo_cliente):
    c = _marketing(db, novo_cliente)
    assert c.get("/portal/").status_code == 200


def test_coordenacao_cadastra_marketing(admin):
    tipos = {t["id"]: t["nome"] for t in admin.get("/api/admin/opcoes").json()["tipos"]}
    assert tipos["marketing"] == "Marketing"
    p = pre_cadastro(admin, nome="Marketing Inventado", tipo="marketing", cpf=cpf_inventado(7))
    assert p["tipo"] == "marketing"
    # pela planilha, a coluna "Tipo" aceita "Marketing"
    from app.cadastro import TIPO_POR_NOME
    assert TIPO_POR_NOME["marketing"] == "marketing"
