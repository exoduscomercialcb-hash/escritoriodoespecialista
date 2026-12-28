"""Importação do sistema atual e o pacote de cada pessoa (/api/dados). Exportação inventada, sem dados reais."""
import copy

from .conftest import criar_pessoa, entrar

EXPORTACAO = {
    "gerado_em": "2026-11-08T05:52:00-03:00",
    "evo": {
        "all": {"meses_base": ["2026-05", "2026-11"], "series": {"ALL|equipe": {"base": [10, 12]}}, "visao": "geral"},
        "t": {"PÉ NO CHÃO": {"team": "PÉ NO CHÃO", "visao": "equipe pe no chao"}, "LUA": {"team": "LUA", "visao": "equipe lua"}},
        "e": {"Fulano Inventado": {"esp": "Fulano Inventado", "visao": "do fulano"},
              "Ciclana Inventada": {"esp": "Ciclana Inventada", "visao": "da ciclana"}},
    },
    "especialistas": [
        {"nome": "Fulano Inventado", "sga": ["FULANO DE TAL INVENTADO"], "eqs": ["LUA"],
         "rows": [{"n": "ASSOCIADO UM INVENTADO"}, {"n": "ASSOCIADO DOIS INVENTADO"}]},
        {"nome": "Ciclana Inventada", "sga": [], "eqs": ["PÉ NO CHÃO"], "rows": [{"n": "ASSOCIADO TRES INVENTADO"}]},
    ],
    "motivos": {"m": 1},
    "rtcfg": {"prazos": {}},
    "banco": {"comp": {"regras": {}}, "cancenv": {}},
}


def _importar(admin, exp=None):
    r = admin.post("/api/admin/importar-sistema-atual", json=exp or EXPORTACAO)
    assert r.status_code == 200, r.text
    return r.json()


def test_importar_e_resumo(admin, db):
    criar_pessoa(db, nome="Fulano de Tal Inventado", email="fulano@exemplo.com.br", tipo="especialista", equipe="Lua")
    criar_pessoa(db, nome="Sem Pacote Inventado", email="sem@exemplo.com.br", tipo="especialista", equipe="Elim")
    r = _importar(admin)
    assert (r["importado"], r["meses"], r["especialistas"], r["linhas_remarketing"]) == (True, ["2026-05", "2026-11"], 2, 3)
    assert r["equipes"] == ["LUA", "PE NO CHAO"]
    assert [x["nome"] for x in r["sem_ligacao"]] == ["Sem Pacote Inventado"]  # aparece no painel para corrigir o nome
    assert admin.get("/api/admin/importacao").json()["linhas_remarketing"] == 3
    # importar de novo substitui (não soma)
    menor = copy.deepcopy(EXPORTACAO)
    menor["especialistas"] = menor["especialistas"][:1]
    assert _importar(admin, menor)["linhas_remarketing"] == 2


def test_formato_errado_e_permissao(admin, novo_cliente, db):
    r = admin.post("/api/admin/importar-sistema-atual", json={"evo": {}})
    assert r.status_code == 400 and "evo.all" in r.json()["erro"]
    r = admin.post("/api/admin/importar-sistema-atual", content="não é json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    criar_pessoa(db, nome="Coordenacao Inventada", email="coord@exemplo.com.br", tipo="coordenacao")
    c = novo_cliente()
    entrar(c, "coord@exemplo.com.br")
    assert c.post("/api/admin/importar-sistema-atual", json=EXPORTACAO).status_code == 403


def test_cada_um_ve_o_seu_pacote(admin, novo_cliente, db):
    _importar(admin)
    pessoas = {
        "geral@exemplo.com.br": ("coordenacao", None, "Coordenacao Inventada"),
        "fin@exemplo.com.br": ("financeiro", None, "Financeiro Inventado"),
        "lider@exemplo.com.br": ("lider", "Pé no Chão", "Lider Inventado"),
        "fulano@exemplo.com.br": ("especialista", "Lua", "Fulano de Tal Inventado"),  # casa pelo nome do SGA
        "ciclana@exemplo.com.br": ("especialista", "Pé no Chão", "Ciclana Inventada"),  # casa pelo nome
        "outro@exemplo.com.br": ("especialista", "Lua", "Outro Inventado"),  # não casa
    }
    for email, (tipo, equipe, nome) in pessoas.items():
        criar_pessoa(db, nome=nome, email=email, tipo=tipo, equipe=equipe)
    vistos = {}
    for email in pessoas:
        c = novo_cliente()
        entrar(c, email)
        vistos[email] = c.get("/api/dados").json()

    geral = vistos["geral@exemplo.com.br"]
    assert geral["pacote"]["visao"] == "geral" and geral["perfil"]["admin"] is True
    assert sorted(len(s["rows"]) for s in geral["specs"]) == [1, 2] and geral["dados_de"] == "2026-11-08T05:52:00-03:00"
    fin = vistos["fin@exemplo.com.br"]
    assert fin["pacote"]["visao"] == "geral" and fin["perfil"]["fin"] is True and fin["specs"] == []
    lider = vistos["lider@exemplo.com.br"]
    assert lider["pacote"]["visao"] == "equipe pe no chao" and [s["nome"] for s in lider["specs"]] == ["Ciclana Inventada"]
    fulano = vistos["fulano@exemplo.com.br"]
    assert fulano["pacote"]["visao"] == "do fulano" and [len(s["rows"]) for s in fulano["specs"]] == [2]
    assert "da ciclana" not in str(fulano) and "ASSOCIADO TRES" not in str(fulano)  # só os dados dele
    assert vistos["ciclana@exemplo.com.br"]["pacote"]["visao"] == "da ciclana"
    outro = vistos["outro@exemplo.com.br"]
    assert outro["pacote"] is None and outro["specs"] == []


def test_dados_exigem_login(cliente):
    assert cliente.get("/api/dados").status_code == 401


def test_banco_de_marcacoes(admin, novo_cliente, db):
    criar_pessoa(db, nome="Especialista Inventado", email="esp@exemplo.com.br", tipo="especialista", equipe="Lua")
    criar_pessoa(db, nome="Financeiro Inventado", email="fin@exemplo.com.br", tipo="financeiro")
    esp, fin = novo_cliente(), novo_cliente()
    entrar(esp, "esp@exemplo.com.br")
    entrar(fin, "fin@exemplo.com.br")
    # "enviados": qualquer pessoa logada grava; atualizar documento que não existe devolve 404 (a página usa o set)
    assert esp.patch("/api/banco/enviados/abc123", json={"c1": 1}).status_code == 404
    assert esp.put("/api/banco/enviados/abc123", json={"c1": 1}).json() == {"ok": True}
    assert esp.patch("/api/banco/enviados/abc123", json={"c2": 2}).json() == {"ok": True}
    assert esp.get("/api/banco/enviados/abc123").json() == {"exists": True, "data": {"c1": 1, "c2": 2}}
    assert fin.get("/api/banco/enviados").json()["docs"] == [{"id": "abc123", "data": {"c1": 1, "c2": 2}}]
    # atualização junta objetos dentro de objetos (prints da reativação: {"p": {chave: print}})
    # reativ: quem não é da gestão só grava o próprio documento (reativ/<id do cadastro>); a gestão grava em todos
    assert esp.put("/api/banco/reativ/lider1", json={"p": {}}).status_code == 400
    assert esp.delete("/api/banco/reativ/lider1", headers={"content-type": "application/json"}).status_code == 400
    meu = str(esp.get("/api/eu").json()["pessoa"]["id"])
    assert esp.put(f"/api/banco/reativ/{meu}", json={"p": {}}).json() == {"ok": True}
    fin.put("/api/banco/reativ/lider1", json={"p": {"a": {"n": 1}}, "x": 1})
    fin.patch("/api/banco/reativ/lider1", json={"p": {"b": {"n": 2}}})
    assert admin.get("/api/banco/reativ/lider1").json()["data"] == {"p": {"a": {"n": 1}, "b": {"n": 2}}, "x": 1}
    # reativ: quem não é da gestão só recebe os prints que pode ver (nenhum destes tem esp; ver tests/test_prints.py)
    assert esp.get("/api/banco/reativ/lider1").json()["data"] == {"p": {}}
    # "comp" (baixas): só administrador, coordenação e financeiro gravam; todos leem
    r = esp.put("/api/banco/comp/2026-11", json={"ABC1D23": {"b": 1}})
    assert r.status_code == 400 and "coordenação e o financeiro" in r.json()["erro"]
    assert fin.put("/api/banco/comp/2026-11", json={"ABC1D23": {"b": 1}}).status_code == 200
    assert esp.get("/api/banco/comp/2026-11").json()["data"] == {"ABC1D23": {"b": 1}}
    # coleção desconhecida, identificador estranho, sem login, sem JSON
    assert esp.get("/api/banco/pessoas").status_code == 400
    assert esp.put("/api/banco/enviados/a b", json={}).status_code == 400
    assert novo_cliente().get("/api/banco/enviados").status_code == 401
    assert esp.put("/api/banco/enviados/x1", content="{}").status_code == 415
    novo = esp.post("/api/banco/cancenv", json={"k": 1}).json()["id"]
    assert esp.get(f"/api/banco/cancenv/{novo}").json()["data"] == {"k": 1}
    assert esp.delete(f"/api/banco/cancenv/{novo}", headers={"Content-Type": "application/json"}).json() == {"ok": True}
    assert esp.get(f"/api/banco/cancenv/{novo}").json()["exists"] is False


def test_importacao_traz_as_marcacoes(admin, db):
    exp = copy.deepcopy(EXPORTACAO)
    exp["banco"] = {"enviados": {"h1": {"c9": 5}}, "comp": {"regras": {"ABC": {"plt": True}}}, "outra": {"x": {}}}
    r = _importar(admin, exp)
    assert r["marcacoes"] == 2  # a coleção desconhecida é ignorada
    assert admin.get("/api/banco/comp/regras").json()["data"] == {"ABC": {"plt": True}}


# tokens dos links do Apps Script (25/11): inventados, 16 letras hexadecimais como os do sistema atual
TOK = {"pe": "a1a1a1a1a1a1a1a1", "lua": "b2b2b2b2b2b2b2b2", "exodus": "c3c3c3c3c3c3c3c3",
       "fulano": "d4d4d4d4d4d4d4d4", "ciclana": "e5e5e5e5e5e5e5e5", "vendedora": "f6f6f6f6f6f6f6f6"}


def _exportacao_com_tokens():
    exp = copy.deepcopy(EXPORTACAO)
    exp["evo"]["e"]["Ciclana Inventada"]["eq"] = "PÉ NO CHÃO"  # a equipe do pacote (a mesma do cptok do sistema atual)
    exp["evo"]["e"]["Vendedora Inventada"] = {"esp": "Vendedora Inventada", "eq": "EXODUS BENEFÍCIOS", "visao": "da vendedora"}
    exp["especialistas"].append({"nome": "Vendedora Inventada", "sga": [], "eqs": ["Exodus Benefícios"], "rows": []})
    exp["tokens_gas"] = {"comp": {"Pé no Chão": TOK["pe"], "LUA": TOK["lua"], "EXODUS BENEFÍCIOS": TOK["exodus"]},
                         "rt": {"Fulano Inventado": TOK["fulano"], "Ciclana Inventada": TOK["ciclana"],
                                "Vendedora Inventada": TOK["vendedora"]}}
    return exp


def test_cada_um_recebe_so_os_seus_tokens_do_apps_script(admin, novo_cliente, db):
    _importar(admin, _exportacao_com_tokens())
    pessoas = {
        "coord@exemplo.com.br": ("coordenacao", None, "Coordenacao Inventada"),
        "cad@exemplo.com.br": ("cadastro", None, "Cadastro Inventado"),
        "fin@exemplo.com.br": ("financeiro", None, "Financeiro Inventado"),
        "lider@exemplo.com.br": ("lider", "Pé no Chão", "Lider Inventado"),
        "fulano@exemplo.com.br": ("especialista", "Lua", "Fulano de Tal Inventado"),  # casa pelo nome do SGA
        "ciclana@exemplo.com.br": ("especialista", "Lua", "Ciclana Inventada"),  # equipe pelo pacote, não pelo cadastro
        "vend@exemplo.com.br": ("vendedora_interna", "Exodus Benefícios", "Vendedora Inventada"),
        "outro@exemplo.com.br": ("especialista", "Lua", "Outro Inventado"),  # não casa com ninguém
    }
    for email, (tipo, equipe, nome) in pessoas.items():
        criar_pessoa(db, nome=nome, email=email, tipo=tipo, equipe=equipe)
    vistos = {}
    for email in pessoas:
        c = novo_cliente()
        entrar(c, email)
        vistos[email.split("@")[0]] = c.get("/api/dados").json()

    todos_comp = {"PE NO CHAO": TOK["pe"], "LUA": TOK["lua"], "EXODUS BENEFICIOS": TOK["exodus"]}
    todos_rt = {"FULANO INVENTADO": TOK["fulano"], "CICLANA INVENTADA": TOK["ciclana"],
                "VENDEDORA INVENTADA": TOK["vendedora"]}
    esperado = {
        "coord": {"comp": todos_comp, "rt": todos_rt},
        "cad": {"comp": todos_comp, "rt": todos_rt},
        "fin": {"comp": todos_comp, "rt": {}},  # o financeiro não envia print
        "lider": {"comp": {"PE NO CHAO": TOK["pe"]}, "rt": {"CICLANA INVENTADA": TOK["ciclana"]}},
        "fulano": {"comp": {"LUA": TOK["lua"]}, "rt": {"FULANO INVENTADO": TOK["fulano"]}},
        "ciclana": {"comp": {"PE NO CHAO": TOK["pe"]}, "rt": {"CICLANA INVENTADA": TOK["ciclana"]}},
        "vend": {"comp": {"EXODUS BENEFICIOS": TOK["exodus"]}, "rt": {"VENDEDORA INVENTADA": TOK["vendedora"]}},
        "outro": {"comp": {}, "rt": {}},
    }
    for quem, gas in esperado.items():
        resposta = vistos[quem]
        assert resposta["gas"] == gas, quem
        assert "tokens_gas" not in str(resposta), quem  # o bloco do banco nunca sai como está
        meus = set(gas["comp"].values()) | set(gas["rt"].values())
        for t in set(TOK.values()) - meus:  # nenhum token de outra equipe ou de outro especialista em lugar nenhum
            assert t not in str(resposta), (quem, t)
    assert admin.get("/api/dados").json()["gas"] == {"comp": todos_comp, "rt": todos_rt}


def test_tokens_do_apps_script_recusa_chave_e_formato_errado(admin):
    _importar(admin, _exportacao_com_tokens())
    for errado in ({"comp": {"LUA": "q8Zf2Kx0yP1mN3bV5cX7zL9aS4dF6gH8jK0lQ2wE4rT="}},  # uma chave, não um token
                   {"comp": ["LUA"]}, {"chaves": {}}, "a1a1a1a1a1a1a1a1"):
        exp = copy.deepcopy(EXPORTACAO)
        exp["tokens_gas"] = errado
        r = admin.post("/api/admin/importar-sistema-atual", json=exp)
        assert r.status_code == 400 and "tokens_gas" in r.json()["erro"], errado
    # a recusa não apagou a importação anterior
    assert admin.get("/api/dados").json()["gas"]["comp"]["LUA"] == TOK["lua"]
    # importar de novo sem o bloco: os tokens antigos saem junto com o resto
    _importar(admin)
    assert admin.get("/api/dados").json()["gas"] == {"comp": {}, "rt": {}}


def test_ligar_cadastro_ao_especialista_quando_o_nome_nao_bate(admin, novo_cliente, db):
    """03/12: a vendedora interna está no sistema atual com o apelido do Power CRM ("Nalva"); o cadastro tem o nome
    completo. O administrador liga os dois no painel e ela passa a ver os dados dela (nomes inventados)."""
    exp = copy.deepcopy(EXPORTACAO)
    exp["evo"]["e"]["Nalvinha"] = {"esp": "Nalvinha", "vi": {"t": "VI"}, "visao": "da vendedora interna"}
    exp["especialistas"].append({"nome": "Nalvinha", "sga": [], "eqs": ["EXODUS BENEFÍCIOS"], "rows": []})
    p = criar_pessoa(db, nome="Joana Nalvinha Inventada Costa", email="joana@exemplo.com.br", tipo="especialista",
                     equipe="Exodus Benefícios")
    criar_pessoa(db, nome="Fulano de Tal Inventado", email="fulano@exemplo.com.br", tipo="especialista", equipe="Lua")
    r = _importar(admin, exp)
    assert [(x["nome"], x["sugestao"]) for x in r["sem_ligacao"]] == [("Joana Nalvinha Inventada Costa", "")]
    assert [x["chave"] for x in r["livres"]] == ["CICLANA INVENTADA", "NALVINHA"]  # o Fulano já está ligado pelo nome
    c = novo_cliente()
    entrar(c, "joana@exemplo.com.br")
    assert c.get("/api/dados").json()["pacote"] is None

    r = admin.post("/api/admin/ligar-especialista", json={"pessoa_id": p.id, "especialista": "Nalvinha"}).json()
    assert r["sem_ligacao"] == [] and r["ligados"] == [{"id": p.id, "nome": "Joana Nalvinha Inventada Costa",
                                                        "especialista": "Nalvinha"}]
    assert [x["chave"] for x in r["livres"]] == ["CICLANA INVENTADA"]
    d = c.get("/api/dados").json()
    assert d["pacote"]["visao"] == "da vendedora interna" and [s["nome"] for s in d["specs"]] == ["Nalvinha"]
    # a ligação continua depois de importar de novo
    _importar(admin, exp)
    assert c.get("/api/dados").json()["pacote"]["visao"] == "da vendedora interna"
    # o mesmo especialista não liga em dois cadastros; especialista que não existe; desligar
    outro = criar_pessoa(db, nome="Outra Inventada", email="outra@exemplo.com.br", tipo="especialista", equipe="Lua")
    r = admin.post("/api/admin/ligar-especialista", json={"pessoa_id": outro.id, "especialista": "NALVINHA"})
    assert r.status_code == 400 and "outro cadastro" in r.json()["erro"]
    r = admin.post("/api/admin/ligar-especialista", json={"pessoa_id": outro.id, "especialista": "Ninguem Inventado"})
    assert r.status_code == 400 and "não encontrado" in r.json()["erro"]
    r = admin.post("/api/admin/ligar-especialista", json={"pessoa_id": p.id, "especialista": ""}).json()
    assert r["ligados"] == [] and c.get("/api/dados").json()["pacote"] is None


def test_sugestao_do_especialista():
    from app.dados import _sugestao
    livres = ["CICLANA INVENTADA", "NALVA", "BELTRANO SOUZA"]
    assert _sugestao("Jucinalva Ferreira Inventada Costa", livres) == "NALVA"   # apelido contido no 1º nome
    assert _sugestao("Beltrano Inventado Souza", livres) == "BELTRANO SOUZA"   # 1º nome e sobrenome
    assert _sugestao("Pessoa Sem Par", livres) == ""


def test_so_o_administrador_liga(novo_cliente, db):
    criar_pessoa(db, nome="Coordenacao Inventada", email="coord@exemplo.com.br", tipo="coordenacao")
    c = novo_cliente()
    entrar(c, "coord@exemplo.com.br")
    assert c.post("/api/admin/ligar-especialista", json={"pessoa_id": 1, "especialista": ""}).status_code == 403


def test_comprovantes_sem_adesao_so_para_a_gestao(admin, novo_cliente, db):
    from app.dados import guardar
    guardar(db, "comp_orfaos", [{"mes": "2026-11", "pl": "SEM0A00", "esp": "Especialista Inventado"}], "drive")
    db.commit()
    _importar(admin)
    assert admin.get("/api/dados").json()["comp_orfaos"][0]["pl"] == "SEM0A00"
    criar_pessoa(db, nome="Fulano de Tal Inventado", email="fulano@exemplo.com.br", tipo="especialista", equipe="Lua")
    c = novo_cliente()
    entrar(c, "fulano@exemplo.com.br")
    assert c.get("/api/dados").json()["comp_orfaos"] == []


def test_placa_inadimplente_retirada_ou_ativa_sai_do_remarketing_estatico(admin, novo_cliente, db):
    """28/12: placa que está na Evolução da base como inadimplente, inativo, retirada ou ativo de novo não pode
    aparecer na lista do remarketing; cancelado recente (sem situação) continua. Placas inventadas."""
    exp = copy.deepcopy(EXPORTACAO)
    exp["especialistas"][0]["rows"] = [{"n": "UM INVENTADO", "pl": "TST1A01"}, {"n": "DOIS INVENTADO", "pl": "tst-1a02"},
                                       {"n": "TRES INVENTADO", "pl": "TST1A03"}, {"n": "QUATRO INVENTADO", "pl": "TST1A04"},
                                       {"n": "CINCO INVENTADO", "pl": "TST1A05"}, {"n": "SEIS INVENTADO"}]
    exp["evo"]["all"]["canc"] = [{"pl": "TST1A01", "st": "inad"}, {"pl": "TST-1A02", "st": "ret"},
                                 {"pl": "TST1A03", "st": "inad", "rs": {"tp": "reativado"}}, {"pl": "TST1A04"},
                                 {"pl": "TST1A06", "st": "inat"}, {"st": "inad"}]
    _importar(admin, exp)
    criar_pessoa(db, nome="Fulano de Tal Inventado", email="fulano@exemplo.com.br", tipo="especialista", equipe="Lua")
    c = novo_cliente()
    entrar(c, "fulano@exemplo.com.br")
    esperado = ["QUATRO INVENTADO", "CINCO INVENTADO", "SEIS INVENTADO"]
    assert [r["n"] for r in c.get("/api/dados").json()["specs"][0]["rows"]] == esperado
    geral = {s["nome"]: s for s in admin.get("/api/dados").json()["specs"]}
    assert [r["n"] for r in geral["Fulano Inventado"]["rows"]] == esperado
