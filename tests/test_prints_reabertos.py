"""10/12: o envio de prints de outubro foi reaberto (o prazo do rtcfg importado deixa de valer na página)."""
import json
import re

from app.dados import guardar


def _rtcfg(cliente):
    html = cliente.get("/escritorio").text
    return json.loads(re.search(r'<script id="rtcfg" type="application/json">(.*?)</script>', html, re.S).group(1))


def test_outubro_sem_prazo_e_os_outros_meses_continuam(admin, db):
    guardar(db, "rtcfg", {"meses": [], "prazos": {"2026-09": "2026-10-19T23:59:59-03:00",
                                                  "2026-10": "2026-10-31T23:59:59-03:00"}, "comp": True}, "importacao")
    db.commit()
    cfg = _rtcfg(admin)
    assert cfg["prazos"] == {"2026-09": "2026-10-19T23:59:59-03:00"}
    assert cfg["comp"] is True


def test_sem_rtcfg_importado_vale_o_padrao_sem_o_prazo_de_outubro(admin):
    cfg = _rtcfg(admin)
    assert "2026-10" not in cfg["prazos"] and "2026-09" in cfg["prazos"]
