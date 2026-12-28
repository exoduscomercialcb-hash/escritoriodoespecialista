"""Rastreador não cobrado por meta batida (regra do Rafael, 01/12/2026; antes: Meta 21/10, 28/10, 30/10 e 06/11).

O Rafael envia no painel a planilha do mês com os veículos que contaram nos dias de meta batida (meta do dia / ranking
diário). Para cada veículo a lista do coordenador (documento comp/regras, o mesmo que a página e a busca já leem)
recebe {nc: true, obs: "Meta batida DD/MM", mes: "AAAA-MM"}: no card "Comprovante de adesões" a instalação do rastreador
aparece como "Não será cobrada", com a observação, e não entra no desconto.

Regra do sistema atual (31/10): só vale se a adesão for do mês da meta (data do contrato no SGA); contrato de outro mês
continua cobrado. Chave: placa; sem placa, o chassi; sem os dois, NOME:<nome normalizado>.

A planilha (.xlsx) é lida aqui mesmo, sem biblioteca: o arquivo é um zip com XML. Cada aba precisa de uma linha de
títulos com "Placa" e "Dia(s) da meta" (ou "1º dia de meta", como na planilha de dezembro, com a data em célula de data
do Excel); "Chassi", "Associado", "Data do contrato no SGA" (ou "Contrato no SGA") e "Pontos no rank 2" (os outros dias
de meta do veículo, ex.: "Contrato 04/12, Ativação 07/12") são usadas quando existirem.
Os dados pessoais ficam só no banco: nada da planilha vai para o registro do servidor.
"""
from __future__ import annotations

import io
import logging
import re
import zipfile
from datetime import date, timedelta
import xml.etree.ElementTree as ET

from sqlalchemy.orm import Session

from . import banco_pagina as bp
from .comprovantes import aplicar_nos_pacotes, pl_
from .dados import N, ler
from .db import Pessoa
from .servicos import ErroRegra

log = logging.getLogger("escritorio")

PLACA = re.compile(r"^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$")
DIA = re.compile(r"\b(\d{1,2})/(\d{1,2})\b")
MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
TAMANHO_MAXIMO = 5 * 1024 * 1024        # arquivo enviado
DESCOMPACTADO_MAXIMO = 40 * 1024 * 1024  # soma do XML lido de dentro do zip
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "rel": "http://schemas.openxmlformats.org/package/2006/relationships"}


# ---------------------------------------------------------------- leitura do .xlsx

def _xml(z: zipfile.ZipFile, nome: str, lidos: list[int]):
    info = z.getinfo(nome)
    lidos[0] += info.file_size
    if lidos[0] > DESCOMPACTADO_MAXIMO:
        raise ErroRegra("A planilha é grande demais.")
    return ET.fromstring(z.read(nome))


def _coluna(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def ler_xlsx(conteudo: bytes) -> dict[str, list[list[str]]]:
    """{nome da aba: linhas (listas de textos)}. Números inteiros viram texto sem ".0"."""
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ErroRegra("A planilha é grande demais (máximo 5 MB).")
    try:
        z = zipfile.ZipFile(io.BytesIO(conteudo))
        lidos = [0]
        compartilhados = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in _xml(z, "xl/sharedStrings.xml", lidos).findall("m:si", NS):
                compartilhados.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
        livro = _xml(z, "xl/workbook.xml", lidos)
        rels = {r.get("Id"): r.get("Target") for r in _xml(z, "xl/_rels/workbook.xml.rels", lidos)
                .findall("rel:Relationship", NS)}
        abas = {}
        for aba in livro.find("m:sheets", NS).findall("m:sheet", NS):
            alvo = rels.get(aba.get("{%s}id" % NS["r"])) or ""
            caminho = alvo.lstrip("/") if alvo.startswith("/") else "xl/" + alvo
            linhas = []
            for row in _xml(z, caminho, lidos).iter("{%s}row" % NS["m"]):
                valores: dict[int, str] = {}
                for c in row.findall("m:c", NS):
                    tipo, v = c.get("t"), c.find("m:v", NS)
                    if tipo == "s" and v is not None:
                        texto = compartilhados[int(v.text)]
                    elif tipo == "inlineStr":
                        texto = "".join(t.text or "" for t in c.iter("{%s}t" % NS["m"]))
                    else:
                        texto = v.text if v is not None and v.text else ""
                        if re.fullmatch(r"-?\d+\.0", texto):
                            texto = texto[:-2]
                    valores[_coluna(c.get("r") or "A")] = texto.strip()
                n = int(row.get("r") or len(linhas) + 1)  # linhas vazias não vêm no XML: mantém a numeração
                while len(linhas) < n - 1:
                    linhas.append([])
                linhas.append([valores.get(i, "") for i in range(max(valores) + 1)] if valores else [])
            abas[aba.get("name") or ""] = linhas
        return abas
    except (zipfile.BadZipFile, KeyError, ET.ParseError, AttributeError, ValueError, IndexError):
        raise ErroRegra("O arquivo não é uma planilha .xlsx válida.") from None


# ---------------------------------------------------------------- planilha -> itens

def _titulo(t: str) -> str:
    return re.sub(r"[^A-Z]", "", N(t))


def _data(texto: str) -> str:
    """Célula de data do Excel (número de dias desde 30/12/1899, ex.: "46360") vira "DD/MM/AAAA"; o resto fica igual."""
    if re.fullmatch(r"\d{5}(\.\d+)?", texto or ""):
        d = date(1899, 12, 30) + timedelta(days=int(float(texto)))
        return d.strftime("%d/%m/%Y")
    return texto or ""


def _e_dia(t: str) -> bool:
    """Título da coluna dos dias: "Dia(s) da meta", "Dia da meta" ou "1º dia de meta" (planilha de dezembro)."""
    return t.startswith("DIASDAMETA") or t == "DIADAMETA" or t.endswith("DIADEMETA")


def _dias_txt(dias: list[str]) -> str:
    return dias[0] if len(dias) == 1 else ", ".join(dias[:-1]) + " e " + dias[-1]


def itens_da_planilha(abas: dict[str, list[list[str]]], mes: str) -> tuple[list[dict], list[dict]]:
    """Itens {chave, ref, nome, dias, obs, contrato_outro_mes} e linhas ignoradas {aba, linha, ref, motivo}."""
    mm = mes[5:]
    itens: dict[str, dict] = {}
    ignoradas = []
    for nome_aba, linhas in abas.items():
        cab = None
        for i, linha in enumerate(linhas):
            t = [_titulo(x) for x in linha]
            if cab is None:
                if "PLACA" in t and any(_e_dia(x) for x in t):
                    cab = {x: j for j, x in enumerate(t) if x}
                    cab["DIA"] = next(j for j, x in enumerate(t) if _e_dia(x))
                    # "Pontos no rank 2" (Contrato 04/12, Ativação 07/12): os outros dias de meta do veículo
                    cab["PONTOS"] = next((j for j, x in enumerate(t) if x.startswith("PONTOS")), -1)
                continue
            val = lambda *nomes: next((linha[cab[n]] for n in nomes if n in cab and cab[n] < len(linha)), "")  # noqa: E731
            placa, chassi, nome = pl_(val("PLACA")), pl_(val("CHASSI")), val("ASSOCIADO", "NOME")
            dias_brutos = _data(val("DIA")) + " " + (val("PONTOS") if cab["PONTOS"] >= 0 else "")
            if not any(x.strip() for x in linha):
                continue
            ref = placa if PLACA.match(placa) else (chassi or nome or "(sem identificação)")
            dias = sorted({f"{int(d):02d}/{int(m):02d}" for d, m in DIA.findall(dias_brutos)},
                          key=lambda x: (x[3:], x[:2]))
            if not dias:
                if not placa and not chassi:
                    continue  # linha de total ou de observação
                ignoradas.append({"aba": nome_aba, "linha": i + 1, "ref": ref, "motivo": "sem dia de meta"})
                continue
            outros = [d for d in dias if d[3:] != mm]
            if outros:
                ignoradas.append({"aba": nome_aba, "linha": i + 1, "ref": ref,
                                  "motivo": "dia de meta fora do mês escolhido (" + _dias_txt(outros) + ")"})
                continue
            if PLACA.match(placa):
                chave = placa
            elif chassi:
                chave = chassi
            elif N(nome):
                chave = "NOME:" + N(nome)
            else:
                ignoradas.append({"aba": nome_aba, "linha": i + 1, "ref": ref, "motivo": "sem placa, chassi e nome"})
                continue
            contrato = _data(val("DATADOCONTRATONOSGA", "DATADOCONTRATO", "CONTRATONOSGA"))
            mc = re.search(r"\b\d{1,2}/(\d{1,2})/(\d{4})\b", contrato)
            outro_mes = bool(mc) and f"{mc.group(2)}-{int(mc.group(1)):02d}" != mes
            item = itens.get(chave)
            if item:  # o mesmo veículo em duas abas: junta os dias
                dias = sorted(set(item["dias"]) | set(dias), key=lambda x: (x[3:], x[:2]))
            itens[chave] = {"chave": chave, "ref": ref, "nome": nome, "dias": dias,
                            "obs": "Meta batida " + _dias_txt(dias),
                            "contrato_outro_mes": outro_mes or bool(item and item["contrato_outro_mes"])}
        if cab is None and linhas:
            log.info("Meta batida: aba sem os títulos Placa e Dia(s) da meta (ignorada)")
    return list(itens.values()), ignoradas


# ---------------------------------------------------------------- gravação em comp/regras

def aplicar_meta_batida(db: Session, conteudo: bytes, mes: str, quem: Pessoa, gravar: bool) -> dict:
    """Confere (gravar=False) ou grava a lista. Mantém o que a regra do veículo já tinha (plantão, validação manual)."""
    if not MES.match(mes or ""):
        raise ErroRegra("Escolha o mês da meta.")
    itens, ignoradas = itens_da_planilha(ler_xlsx(conteudo), mes)
    if not itens and not ignoradas:
        raise ErroRegra('A planilha não tem uma aba com as colunas "Placa" e "Dia(s) da meta".')
    regras = bp.ler(db, "comp", "regras") or {}
    novos = atualizados = iguais = 0
    conflitos = []
    for it in itens:
        atual = regras.get(it["chave"]) if isinstance(regras.get(it["chave"]), dict) else {}
        if atual.get("mes") and atual["mes"] != mes and set(atual) - {"nc", "obs", "mes"}:
            conflitos.append({"ref": it["ref"], "nome": it["nome"],
                              "motivo": "já tem outra regra para " + atual["mes"] + " (plantão ou validação)"})
            continue
        novo = dict(atual, nc=True, obs=it["obs"], mes=mes)
        if novo == atual:
            iguais += 1
        else:
            novos += not atual
            atualizados += bool(atual)
            regras[it["chave"]] = novo
    mudaram = 0
    if gravar and (novos or atualizados):
        bp._gravar(db, "comp", "regras", regras, quem)
        mudaram = aplicar_nos_pacotes(db, ler(db, "comp_registro") or [])
        db.commit()
        log.info("Meta batida %s: %d veículo(s) novo(s), %d atualizado(s) na lista do coordenador", mes, novos,
                 atualizados)
    outro_mes = [{"ref": it["ref"], "nome": it["nome"]} for it in itens if it["contrato_outro_mes"]]
    return {"ok": True, "gravado": bool(gravar), "mes": mes, "veiculos": len(itens), "novos": novos,
            "atualizados": atualizados, "iguais": iguais, "adesoes_mudaram": mudaram,
            "ignoradas": ignoradas, "conflitos": conflitos, "contrato_outro_mes": outro_mes,
            "exemplo": itens[0]["obs"] if itens else ""}
