"""Rastreador não cobrado por meta batida: planilha do mês -> comp/regras (nomes, placas e chassis inventados)."""
from __future__ import annotations

import base64
import io
import json
import zipfile
from xml.sax.saxutils import escape

from app import banco_pagina as bp
from app.dados import guardar, ler
from app.meta_batida import itens_da_planilha, ler_xlsx

from .conftest import criar_pessoa, entrar

TITULOS = ["Associado", "Placa", "Chassi", "Veículo", "Especialista (crédito)", "Equipe", "Dia(s) da meta",
           "Como contou", "Situação no SGA hoje", "Data do contrato no SGA", "Observação"]
ATIVOS = [
    ["Associado Inventado Um", "TST1A23", "9BWINVENTADO00001", "Carro", "Especialista Inventado", "Lua", "10/11",
     "10/11: contrato", "ATIVO", "10/11/2026", ""],
    ["Associado Inventado Dois", "tst-2b34", "9BWINVENTADO00002", "Carro", "Especialista Inventado", "Lua",
     "12/11, 10/11", "", "ATIVO", "05/11/2026", ""],
    ["Associado Inventado Tres", "SEM PLACA (CHASSI/MOTO)", "lbinventado000003", "Scooter", "Especialista Inventado",
     "Lua", "16/11", "", "ATIVO", "16/11/2026", ""],
    ["Associado Inventado Quatro", "TST4D56", "", "Carro", "Especialista Inventado", "Lua", "06/11", "", "ATIVO",
     "28/10/2026", ""],  # contrato de outubro: continua cobrado
    ["Associado Inventado Cinco", "TST5E67", "", "Carro", "Especialista Inventado", "Lua", "", "", "ATIVO", "", ""],
    ["Associado Inventado Seis", "TST6F78", "", "Carro", "Especialista Inventado", "Lua", "03/12", "", "ATIVO", "", ""],
    ["Total (sem repetir veículo)", "", "", "", "", "", "", "", "", "", ""],
]
SO_CONTRATO = [
    ["Associado Inventado Sete", "SEM PLACA (CHASSI/SCOOTER)", "", "Scooter", "Especialista Inventado", "Lua",
     "23/11", "", "Não cadastrado no SGA", "", ""],
    ["Associado Inventado Oito", "TST8H90", "", "Carro", "Especialista Inventado", "Lua", "24/11", "", "PENDENTE",
     "", ""],
]


def _xlsx(abas: dict[str, list[list[str]]], compartilhados: bool = False) -> bytes:
    """Uma planilha .xlsx mínima. compartilhados=True guarda os textos em sharedStrings (como o Excel)."""
    textos: list[str] = []

    def celula(ref: str, v) -> str:
        if isinstance(v, int):  # número (data do Excel: dias desde 30/12/1899)
            return f'<c r="{ref}"><v>{v}</v></c>'
        if compartilhados:
            textos.append(v)
            return f'<c r="{ref}" t="s"><v>{len(textos) - 1}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        folhas, rels = [], []
        for n, (nome, linhas) in enumerate(abas.items(), 1):
            xml_linhas = "".join(
                f'<row r="{i}">' + "".join(celula(f"{chr(65 + j)}{i}", v) for j, v in enumerate(l) if v) + "</row>"
                for i, l in enumerate(linhas, 1))
            z.writestr(f"xl/worksheets/sheet{n}.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/'
                       f'spreadsheetml/2006/main"><sheetData>{xml_linhas}</sheetData></worksheet>')
            folhas.append(f'<sheet name="{escape(nome)}" sheetId="{n}" r:id="rId{n}"/>')
            rels.append(f'<Relationship Id="rId{n}" Target="worksheets/sheet{n}.xml" '
                        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/>')
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(folhas) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/'
                   '2006/relationships">' + "".join(rels) + "</Relationships>")
        if compartilhados:
            z.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/'
                       'main">' + "".join(f"<si><t>{escape(t)}</t></si>" for t in textos) + "</sst>")
    return buf.getvalue()


def _planilha(compartilhados=False) -> bytes:
    cab = [["Associados ativos — dias com meta batida em novembro"], [], [], TITULOS]
    return _xlsx({"Resumo": [["Dia", "Competição"], ["10/11", "Rank 2"]], "Ativos": cab + ATIVOS,
                  "Só contrato assinado": [["Só contrato assinado"], [], [], TITULOS] + SO_CONTRATO}, compartilhados)


def test_le_a_planilha_e_monta_as_chaves():
    for compartilhados in (False, True):
        abas = ler_xlsx(_planilha(compartilhados))
        assert list(abas) == ["Resumo", "Ativos", "Só contrato assinado"] and abas["Ativos"][3] == TITULOS
    itens, ignoradas = itens_da_planilha(ler_xlsx(_planilha()), "2026-11")
    por_chave = {i["chave"]: i for i in itens}
    assert set(por_chave) == {"TST1A23", "TST2B34", "LBINVENTADO000003", "TST4D56", "NOME:ASSOCIADO INVENTADO SETE",
                              "TST8H90"}
    assert por_chave["TST1A23"]["obs"] == "Meta batida 10/11"
    assert por_chave["TST2B34"]["obs"] == "Meta batida 10/11 e 12/11"   # placa com traço e minúscula; dias em ordem
    assert por_chave["TST4D56"]["contrato_outro_mes"] is True and por_chave["TST1A23"]["contrato_outro_mes"] is False
    assert [(i["ref"], i["motivo"]) for i in ignoradas] == [
        ("TST5E67", "sem dia de meta"), ("TST6F78", "dia de meta fora do mês escolhido (03/12)")]


def test_planilha_de_dezembro_com_1o_dia_de_meta_em_celula_de_data():
    """Formato da planilha de dezembro/2026: "1º dia de meta" e "Contrato no SGA" como datas do Excel e os outros dias
    de meta em "Pontos no rank 2". Antes era recusada ("não tem as colunas Placa e Dia(s) da meta")."""
    titulos = ["1º dia de meta", "Pontos no rank 2", "Especialista", "Equipe", "Associado", "Placa", "Chassi",
               "Cotação", "Situação no SGA", "Contrato no SGA", "Status", "Observação"]
    linhas = [titulos,
              [46360, "Contrato 04/12, Ativação 07/12", "Especialista Inventado", "Lua", "Associado Inventado Um",
               "TST1A23", "9BWINVENTADO00001", "", "Ativo", 46360, "Ativo", ""],
              [46364, "Contrato 08/12", "Especialista Inventado", "Lua", "Associado Inventado Dois", "TST2B34", "",
               "", "Ativo", 46343, "Ativo (contrato no SGA de outro mês)", ""],
              [46379, "Ativação 23/12", "Especialista Inventado", "Lua", "Associado Inventado Tres", "",
               "lbinventado000003", "", "Ativo", 46379, "Ativo", ""]]
    abas = {"Associados": linhas, "Resumo por dia": [["Dia", "Pontos"], [46360, 27]]}
    itens, ignoradas = itens_da_planilha(ler_xlsx(_xlsx(abas)), "2026-12")
    por_chave = {i["chave"]: i for i in itens}
    assert ignoradas == [] and set(por_chave) == {"TST1A23", "TST2B34", "LBINVENTADO000003"}
    assert por_chave["TST1A23"]["obs"] == "Meta batida 04/12 e 07/12"
    assert por_chave["LBINVENTADO000003"]["obs"] == "Meta batida 23/12"
    assert por_chave["TST2B34"]["contrato_outro_mes"] is True       # 46343 = 16/11/2026
    assert por_chave["TST1A23"]["contrato_outro_mes"] is False


def test_confere_e_depois_grava_na_lista_do_coordenador(admin, db):
    # o que a lista já tinha: plantão de outubro em outro veículo e uma regra antiga deste
    bp._gravar(db, "comp", "regras", {"TST1A23": {"plt": True, "nc": True, "obs": "Meta 06/11", "mes": "2026-11"},
                                      "OUTRO0A0": {"plt": True, "mes": "2026-10"},
                                      "TST8H90": {"val": True, "forma": "cartão de crédito", "mes": "2026-10"}}, None)
    ades = [{"m": "2026-11", "pl": "TST1A23", "n": "Associado Inventado Um", "dc": "10/11/2026"},
            {"m": "2026-11", "pl": "", "ch": "LBINVENTADO000003", "n": "Associado Inventado Tres", "dc": "16/11/2026"},
            {"m": "2026-10", "pl": "TST4D56", "n": "Associado Inventado Quatro", "dc": "28/10/2026"}]
    guardar(db, "all", {"ades": [dict(a) for a in ades]}, "busca")
    guardar(db, "comp_registro", [], "busca")
    db.commit()
    corpo = {"arquivo": base64.b64encode(_planilha()).decode(), "mes": "2026-11"}

    r = admin.post("/api/admin/meta-batida", json=corpo).json()
    assert (r["gravado"], r["veiculos"], r["novos"], r["atualizados"], r["iguais"]) == (False, 6, 4, 1, 0)
    assert [c["ref"] for c in r["conflitos"]] == ["TST8H90"]           # validação manual de outro mês: não mexe
    assert [c["ref"] for c in r["contrato_outro_mes"]] == ["TST4D56"]
    db.expire_all()
    assert set(bp.ler(db, "comp", "regras")) == {"TST1A23", "OUTRO0A0", "TST8H90"}  # conferir não grava

    r = admin.post("/api/admin/meta-batida", json=dict(corpo, gravar=True)).json()
    assert r["gravado"] is True and r["adesoes_mudaram"] == 2
    db.expire_all()
    regras = bp.ler(db, "comp", "regras")
    assert regras["TST1A23"] == {"plt": True, "nc": True, "obs": "Meta batida 10/11", "mes": "2026-11"}
    assert regras["LBINVENTADO000003"] == {"nc": True, "obs": "Meta batida 16/11", "mes": "2026-11"}
    assert regras["NOME:ASSOCIADO INVENTADO SETE"]["obs"] == "Meta batida 23/11"
    assert regras["TST8H90"] == {"val": True, "forma": "cartão de crédito", "mes": "2026-10"}
    assert regras["OUTRO0A0"] == {"plt": True, "mes": "2026-10"}
    # os cards já mostram "Não será cobrada" com a observação; o contrato de outubro continua cobrado
    mk = {a.get("pl") or a.get("ch"): a.get("mk") for a in ler(db, "all")["ades"]}
    assert mk == {"TST1A23": {"nc": True, "obs": "Meta batida 10/11"},
                  "LBINVENTADO000003": {"nc": True, "obs": "Meta batida 16/11"}, "TST4D56": None}

    r = admin.post("/api/admin/meta-batida", json=dict(corpo, gravar=True)).json()  # de novo: nada muda
    assert (r["novos"], r["atualizados"], r["iguais"]) == (0, 0, 5)


def test_so_o_administrador_e_arquivo_invalido(admin, novo_cliente, db):
    criar_pessoa(db, nome="Coordenacao Inventada", email="coord@exemplo.com.br", tipo="coordenacao")
    c = novo_cliente()
    entrar(c, "coord@exemplo.com.br")
    corpo = {"arquivo": base64.b64encode(_planilha()).decode(), "mes": "2026-11", "gravar": True}
    assert c.post("/api/admin/meta-batida", json=corpo).status_code == 403
    r = admin.post("/api/admin/meta-batida", json=dict(corpo, arquivo=base64.b64encode(b"nao e planilha").decode()))
    assert r.status_code == 400 and "planilha .xlsx" in r.json()["erro"]
    r = admin.post("/api/admin/meta-batida", json=dict(corpo, mes="novembro"))
    assert r.status_code == 400 and "mês" in r.json()["erro"]
    sem_colunas = base64.b64encode(_xlsx({"Aba": [["Nome", "Valor"], ["x", "1"]]})).decode()
    r = admin.post("/api/admin/meta-batida", json=dict(corpo, arquivo=sem_colunas))
    assert r.status_code == 400 and "Dia(s) da meta" in r.json()["erro"]
    assert bp.ler(db, "comp", "regras") is None
    assert "Associado Inventado" not in json.dumps(r.json())
