"""Conferência automática dos prints de reativação pelo Claude (06/12). Claude e Drive simulados; dados inventados."""
from __future__ import annotations

import json

import app.conferir_prints as cpr
from app import banco_pagina as bp
from app.dados import guardar, ler
from app.fontes.google import ClienteGoogle
from app.reativacao import confirmadas

from .test_google import CHAVE
from .test_leitura_claude import ClaudeFalso
from .test_prints import CFG, DriveFalso, _preparar

LISTA = [{"n": "ASSOCIADO INVENTADO UM", "pl": "TST1A23", "t": "Lua", "tel": "(21)9"},
         {"n": "ASSOCIADO INVENTADO DOIS", "pl": "TST2B34", "t": "Lua", "tel": ""},
         {"n": "ASSOCIADO OUTRA EQUIPE", "pl": "TST9Z99", "t": "Elite", "tel": ""}]


def _print(n, **campos):
    return dict({"id": f"print{n}", "drive": f"arquivo-print-{n:02d}", "url": "", "esp": "Lider Inventado",
                 "mes": "2026-10", "at": 1764000000000 + n}, **campos)


def _montar(db, prints):
    _preparar(db)  # esp: com as equipes (Lider Inventado é da Lua)
    guardar(db, "rt_lista:2026-10", {"mes": "2026-10", "linhas": LISTA}, "painel")
    bp._gravar(db, "reativ", "drive-2026-10", {"p": {f"d{n}": p for n, p in prints.items()}}, None)
    db.commit()


def _google():
    return ClienteGoogle(CHAVE, http=DriveFalso().cliente())


def resp(placa, certeza="alta", nome="Associado Inventado"):
    return {"placa": placa, "nome_no_print": nome, "data_mensagem": "20/10/2026", "certeza": certeza}


def test_claude_confere_os_prints_com_a_lista_da_equipe(app, db):
    _montar(db, {1: _print(1), 2: _print(2), 3: _print(3), 4: _print(4, mes="2026-09"), 5: _print(5, res="Reativado")})
    claude = ClaudeFalso(resp("TST2B34", "media"), resp("NENHUM"), resp("TST1A23"))  # do mais novo para o mais velho
    n = cpr.conferir_prints(app.state.Sessao, _google(), claude)
    assert (n["reativados"], n["fora"], n["sugeridos"], n["pendentes"]) == (1, 1, 1, 3)  # setembro não tem lista
    # só os associados da equipe de quem enviou vão para o Claude (associado de outra equipe não conta)
    texto = claude.pedidos[0]["messages"][0]["content"][1]["text"]
    assert "TST1A23" in texto and "TST2B34" in texto and "OUTRA EQUIPE" not in texto
    assert claude.pedidos[0]["output_config"]["format"]["schema"]["properties"]["placa"]["enum"] == [
        "TST1A23", "TST2B34", "NENHUM"]
    db.expire_all()
    p = bp.ler(db, "reativ", "drive-2026-10")["p"]
    assert p["d1"]["res"] == "Reativado" and p["d1"]["pl"] == "TST1A23" and p["d1"]["conf"] == "Claude"
    assert p["d1"]["t"] == "Lua" and p["d1"]["dmsg"] == "20/10/2026"
    assert p["d2"]["res"] == "Não está na lista"
    assert "res" not in p["d3"] and p["d3"]["sug"] == {"n": "ASSOCIADO INVENTADO DOIS", "pl": "TST2B34"}
    assert "res" not in p["d4"]
    # a confirmada já entra na lista da busca
    assert [(r["pl"], r["origem"]) for r in confirmadas(db)] == [("TST1A23", "print")]
    # a próxima rodada não manda de novo
    claude2 = ClaudeFalso(resp("TST1A23"))
    assert cpr.conferir_prints(app.state.Sessao, _google(), claude2)["pendentes"] == 0 and claude2.pedidos == []


def test_coordenacao_conferiu_antes_o_claude_nao_sobrescreve(app, db, monkeypatch):
    _montar(db, {1: _print(1)})
    real = cpr.perguntar

    def perguntar_e_coordenacao_confere(*a, **k):
        with app.state.Sessao() as s:  # a coordenação confere enquanto o Claude responde
            doc = bp.ler(s, "reativ", "drive-2026-10")
            doc["p"]["d1"]["res"] = "Não conta"
            bp._gravar(s, "reativ", "drive-2026-10", doc, None)
        return real(*a, **k)
    monkeypatch.setattr(cpr, "perguntar", perguntar_e_coordenacao_confere)
    cpr.conferir_prints(app.state.Sessao, _google(), ClaudeFalso(resp("TST1A23")))
    db.expire_all()
    assert bp.ler(db, "reativ", "drive-2026-10")["p"]["d1"]["res"] == "Não conta"


def test_chave_recusada_e_erro_de_api(app, db):
    from app.leitura_claude import ChaveRecusada, LeituraErro
    _montar(db, {1: _print(1), 2: _print(2)})
    n = cpr.conferir_prints(app.state.Sessao, _google(), ClaudeFalso(ChaveRecusada("a API do Claude recusou a chave")))
    assert n["chave"] and ler(db, cpr.REGISTRO) is None
    n = cpr.conferir_prints(app.state.Sessao, _google(), ClaudeFalso(LeituraErro("a API do Claude não respondeu")))
    assert n["erros"] == 2
    n = cpr.conferir_prints(app.state.Sessao, _google(), ClaudeFalso(resp("TST1A23"), resp("NENHUM")))
    assert n["reativados"] + n["fora"] == 2  # erro tenta de novo na próxima leitura


def test_leitura_dos_prints_chama_a_conferencia(app, db):
    import app.prints as pr
    _preparar(db)
    guardar(db, "rt_lista:2026-11", {"mes": "2026-11", "linhas": LISTA}, "painel")
    db.commit()
    claude = ClaudeFalso(resp("NENHUM"))
    r = pr.atualizar_prints(app.state.Sessao, CFG, http=DriveFalso().cliente(), claude=claude)
    assert r["ok"] is True and "Conferência pelo Claude:" in r["mensagem"]
    sem = pr.atualizar_prints(app.state.Sessao, CFG, http=DriveFalso().cliente())
    assert "Claude" not in sem["mensagem"]  # sem ANTHROPIC_API_KEY o passo nem roda
    assert json.dumps(r).count("ASSOCIADO") == 0  # a mensagem não leva dados de associados
