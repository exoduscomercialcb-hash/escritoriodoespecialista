"""Portal Comercial dentro do escritório (20/12): o administrador envia a página baixada do Claude pelo painel e quem
entrou no escritório abre em /portal/ (o card do menu mostra num quadro). Conteúdo inventado."""
from __future__ import annotations

import base64

from app.db import Pacote

from .conftest import criar_pessoa, entrar

PAGINA = "<!doctype html><html><head><title>Portal Inventado</title></head><body><h1>Portal Inventado</h1>" \
         "<a href=\"regulamento-inventado.pdf\">Regulamento</a><script>document.title += ' ok'</script></body></html>"
PDF = b"%PDF-1.4 inventado"


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def _enviar(c, *arquivos, substituir=False):
    return c.post("/api/admin/portal", json={"arquivos": [{"nome": n, "arquivo": _b64(b)} for n, b in arquivos],
                                             "substituir": substituir})


def test_sem_login_o_portal_volta_para_a_entrada(cliente):
    r = cliente.get("/portal/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert cliente.get("/portal/regulamento-inventado.pdf", follow_redirects=False).status_code == 303


def test_antes_do_envio_o_portal_avisa(admin):
    r = admin.get("/portal/")
    assert r.status_code == 200 and "ainda não foi colocado" in r.text
    assert admin.get("/portal/nada.pdf").status_code == 404


def test_admin_envia_e_o_especialista_abre(admin, novo_cliente, db):
    r = _enviar(admin, ("Portal Comercial - Exodus.html", PAGINA.encode()), ("regulamento-inventado.pdf", PDF))
    assert r.status_code == 200, r.text
    assert {a["nome"] for a in r.json()["arquivos"]} == {"index.html", "regulamento-inventado.pdf"}
    assert r.json()["tem_portal"] is True

    criar_pessoa(db, nome="Especialista Inventado", email="esp@exemplo.com.br", tipo="especialista", equipe="Lua")
    c = novo_cliente()
    entrar(c, "esp@exemplo.com.br")
    assert c.get("/portal", follow_redirects=False).headers["location"] == "/portal/"
    r = c.get("/portal/")
    assert r.status_code == 200 and "Portal Inventado" in r.text and r.headers["content-type"].startswith("text/html")
    # abre dentro do escritório (quadro do mesmo endereço) e roda o script da própria página; nada de fora
    assert r.headers["x-frame-options"] == "SAMEORIGIN"
    csp = r.headers["content-security-policy"]
    assert "frame-ancestors 'self'" in csp and "script-src 'self' 'unsafe-inline'" in csp and "connect-src 'self'" in csp
    pdf = c.get("/portal/regulamento-inventado.pdf")
    assert pdf.status_code == 200 and pdf.content == PDF and pdf.headers["content-type"] == "application/pdf"
    # o especialista não envia nem vê a lista de arquivos do painel
    assert _enviar(c, ("x.html", b"<p>outro</p>")).status_code == 403
    assert c.get("/api/admin/portal").status_code == 403
    # a abertura conta nos acessos
    assert "'portal'" in str(admin.get("/api/admin/acessos").json())


def test_enviar_de_novo_troca_a_pagina_e_mantem_o_pdf(admin):
    _enviar(admin, ("portal.html", PAGINA.encode()), ("regulamento-inventado.pdf", PDF))
    _enviar(admin, ("portal-v2.html", b"<p>Versao 2</p>"))
    assert "Versao 2" in admin.get("/portal/").text
    assert admin.get("/portal/regulamento-inventado.pdf").status_code == 200
    r = _enviar(admin, ("portal-v3.html", b"<p>Versao 3</p>"), substituir=True).json()
    assert [a["nome"] for a in r["arquivos"]] == ["index.html"]


def test_arquivos_recusados(admin):
    assert _enviar(admin).status_code == 400
    assert "envie o .html" in _enviar(admin, ("script.svg", b"<svg/>")).json()["erro"]
    assert _enviar(admin, ("../../etc.pdf", PDF)).status_code == 200  # só o nome do arquivo vale, sem pastas
    assert admin.get("/portal/etc.pdf").status_code == 200
    assert _enviar(admin, ("nome estranho$.pdf", PDF)).status_code == 400
    assert _enviar(admin, ("vazio.html", b"")).status_code == 400
    assert _enviar(admin, ("latin.html", "<p>ção</p>".encode("latin-1"))).status_code == 400
    r = admin.post("/api/admin/portal", json={"arquivos": [{"nome": "a.html", "arquivo": "não é base64"}]})
    assert r.status_code == 400


def test_portal_fica_com_origem_painel(admin, db):
    """A importação do sistema atual apaga só os pacotes de origem importacao/busca: o portal continua."""
    _enviar(admin, ("portal.html", PAGINA.encode()))
    assert db.get(Pacote, "portal:index.html").origem == "painel"
