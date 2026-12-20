"""Portal Comercial dentro do Escritório do Especialista (card "Portal Comercial", 20/12).

O portal era um artefato separado no Claude; foi reconstruído como card do escritório (`app/static/portal/`).
Daqui em diante, as atualizações do portal são feitas nesses arquivos.
"""
from __future__ import annotations

import re
from pathlib import Path

from playwright.sync_api import expect

from .conftest import ADMIN
from .test_interface import _pagina, _sem_rolagem_lateral, navegador, servidor_com_dados  # noqa: F401 (fixtures)

PORTAL = Path(__file__).resolve().parent.parent / "app" / "static" / "portal"


def test_conteudo_do_portal_sem_nomes_da_equipe_e_com_todas_as_imagens():
    dados = (PORTAL / "dados.js").read_text(encoding="utf-8")
    # repositório público: as apresentações de negócios ficam só com a equipe, sem o nome do líder
    lideres = re.findall(r'\{ team: "[^"]+", leader: "([^"]*)"', dados)
    assert len(lideres) == 5 and all(n == "" for n in lideres)
    # imagens em arquivos (nada embutido em base64) e cada imagem citada numa aula existe
    for nome in ("dados.js", "portal.js", "portal.css"):
        assert "data:image" not in (PORTAL / nome).read_text(encoding="utf-8")
    chaves = set(re.findall(r'data-img=\\?"([a-z0-9_]+)', dados))
    assert chaves and all((PORTAL / "img" / f"evo_{c}.jpg").is_file() for c in chaves)
    assert (PORTAL / "img" / "logo.png").is_file() and (PORTAL / "img" / "hero.webp").is_file()


def test_portal_comercial_abre_como_card_do_escritorio(servidor_com_dados, navegador):  # noqa: F811
    ctx, pg, erros = _pagina(navegador)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=servidor_com_dados)
    pg.goto(servidor_com_dados + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    card = pg.locator('#home [data-go="pc"]')
    expect(card).to_contain_text("Portal Comercial")
    card.click()
    expect(pg.locator("#coverTitle")).to_have_text("Portal Comercial")
    portal = pg.locator("#pcHost")            # o Playwright enxerga dentro do shadow DOM
    expect(portal.locator(".home-title")).to_have_text("Portal Comercial")
    expect(portal.locator("nav#tabs .tab")).to_have_count(7)
    expect(portal.locator(".home-photo")).to_have_js_property("complete", True)
    assert portal.locator(".home-photo").evaluate("i => i.naturalWidth") > 0
    # o [Especialista] já vem com o primeiro nome de quem entrou
    expect(portal.locator("#f-especialista")).to_have_value("Admin")

    # Objeções: busca e "Copiar" com o nome do cliente no lugar de [Nome]
    portal.locator('.tab[data-tab="objections"]').click()
    portal.locator("#search-input").fill("mensalidade está cara")
    expect(portal.locator("main .card").first).to_be_visible()
    portal.locator("#fields-toggle-btn").click()
    portal.locator("#f-nome").fill("Cliente Inventado")
    alvo = portal.locator("main .card", has_text="[Nome]").first
    alvo.locator(".copy-btn").click()
    expect(alvo.locator(".copy-btn")).to_have_text("Copiado!")
    copiado = pg.evaluate("navigator.clipboard.readText()")
    assert "Cliente Inventado" in copiado and "[Nome]" not in copiado

    # Cobertura e Benefícios > Regulamento Bike: o regulamento completo abre dentro do portal
    portal.locator('.tab[data-tab="coverage"]').click()
    portal.locator(".cad-card", has_text="Regulamento Bike/Scooters").click()
    portal.locator('.doc-note a[href="#doc-bike"]').click()
    expect(portal.locator(".doc-reader-title")).to_contain_text("Regulamento Particular")
    portal.locator(".doc-reader-close").click()
    expect(portal.locator(".doc-reader")).to_have_count(0)

    # Curso Evolution: aula com imagem (arquivo em /static/portal/img) e "concluída" guardada no navegador
    portal.locator('.tab[data-tab="evolution"]').click()
    portal.locator(".cad-card.evo-card").first.click()
    aula = portal.locator(".evo-row:not(.evo-row-sub)").first
    aula.click()
    expect(portal.locator(".evo-lesson-title")).to_be_visible()
    portal.locator(".evo-done-btn").click()
    expect(portal.locator(".evo-done-btn")).to_have_text("✓ Aula concluída")

    # voltar ao menu e abrir de novo: o portal continua onde estava (não monta duas vezes)
    pg.click("#btnHome")
    pg.click('#home [data-go="pc"]')
    expect(portal.locator(".evo-done-btn")).to_have_text("✓ Aula concluída")
    assert pg.evaluate("document.querySelectorAll('script[src^=\"/static/portal/\"]').length") == 2
    assert _sem_rolagem_lateral(pg)
    assert not erros, erros
    ctx.close()


def test_portal_no_celular_sem_rolagem_lateral(servidor_com_dados, navegador):  # noqa: F811
    ctx, pg, erros = _pagina(navegador, largura=390)
    pg.goto(servidor_com_dados + f"/teste/entrar?email={ADMIN}&nome=Admin%20Teste")
    pg.click('#home [data-go="pc"]')
    portal = pg.locator("#pcHost")
    expect(portal.locator(".home-title")).to_have_text("Portal Comercial")
    assert _sem_rolagem_lateral(pg)
    portal.locator('.tab[data-tab="avisos"]').click()
    portal.locator(".cad-card").first.click()
    expect(portal.locator("main .card").first).to_be_visible()
    assert _sem_rolagem_lateral(pg)
    assert not erros, erros
    ctx.close()
