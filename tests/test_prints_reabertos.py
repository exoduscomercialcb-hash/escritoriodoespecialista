"""Envio de prints de reativação sem prazo: 10/12 outubro reaberto; 30/12 nenhum mês trava mais (pedido do Rafael)."""
import json
import re

from app.dados import guardar


def _rtcfg(cliente):
    html = cliente.get("/escritorio").text
    return json.loads(re.search(r'<script id="rtcfg" type="application/json">(.*?)</script>', html, re.S).group(1))


def test_nenhum_mes_tem_prazo_e_o_resto_do_rtcfg_continua(admin, db):
    guardar(db, "rtcfg", {"meses": [], "prazos": {"2026-09": "2026-10-19T23:59:59-03:00",
                                                  "2026-10": "2026-10-31T23:59:59-03:00",
                                                  "2026-11": "2026-12-10T23:59:59-03:00"}, "comp": True}, "importacao")
    db.commit()
    cfg = _rtcfg(admin)
    assert cfg["prazos"] == {}
    assert cfg["comp"] is True


def test_sem_rtcfg_importado_o_padrao_tambem_vem_sem_prazo(admin):
    assert _rtcfg(admin)["prazos"] == {}
