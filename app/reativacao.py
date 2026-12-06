"""Lista de reativação do mês e reativações confirmadas pelos prints (06/12).

Regra (docs/MANUAL_SISTEMA_ATUAL.md e regras dos cards, seção 6): o líder envia o print da conversa com o associado em
atraso; a conferência é "nome do associado (print) × lista de reativação do mês × boleto do mês seguinte". Reativação =
associado em atraso que voltou a pagar depois da mensagem; não conta nova adesão, boleto pago antes da mensagem, veículo
cancelado ou retirado, nem associado de outra equipe. Validada quando paga o boleto seguinte (a busca confere no SGA,
app/busca/retorno.py, reat_confere). Soma só no bônus do líder.

No sistema atual, o Claude fazia a conferência na atualização completa e lançava em `all.reat`. Aqui:
1. o administrador envia no painel a lista do mês (a planilha "Recuperados" do SGA, .xls/.html ou .xlsx): pacote
   "rt_lista:<mês>" (dados pessoais: só no banco, só a gestão lê);
2. a coordenação confere cada print no card Reativação e escolhe o associado da lista: o registro do print ganha
   res = "Reativado", assoc, pl, tel e t (equipe);
3. a busca recebe essas reativações em `old["reat"]` (montar_entrada) e confere o boleto seguinte.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from sqlalchemy.orm import Session

from . import banco_pagina as bp
from .dados import N, guardar, ler
from .db import Pessoa
from .servicos import ErroRegra
from .tempo import agora

PLACA = re.compile(r"^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$")
MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
PREFIXO = "rt_lista:"
REATIVADO = "Reativado"


def _pl(s) -> str:
    return re.sub(r"[^A-Z0-9]", "", N(s))


class _Tabela(HTMLParser):
    def __init__(self):
        super().__init__()
        self.linhas: list[list[str]] = []
        self._linha: list[str] | None = None
        self._celula: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._linha = []
        elif tag in ("td", "th") and self._linha is not None:
            self._celula = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._celula is not None and self._linha is not None:
            self._linha.append(" ".join("".join(self._celula).split()))
            self._celula = None
        elif tag == "tr" and self._linha is not None:
            self.linhas.append(self._linha)
            self._linha = None

    def handle_data(self, data):
        if self._celula is not None:
            self._celula.append(data)


def _linhas_do_arquivo(conteudo: bytes) -> list[list[str]]:
    if conteudo[:2] == b"PK":  # .xlsx
        from .meta_batida import ler_xlsx  # aqui dentro: meta_batida importa comprovantes, que importa a busca
        abas = ler_xlsx(conteudo)
        return max(abas.values(), key=len) if abas else []
    texto = None
    for cod in ("utf-8", "latin-1"):
        try:
            texto = conteudo.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    if not texto or "<t" not in texto.lower():
        raise ErroRegra("O arquivo não é a planilha do SGA (.xls) nem uma planilha .xlsx.")
    p = _Tabela()
    p.feed(texto)
    return p.linhas


def ler_lista(conteudo: bytes, equipes: list[str]) -> list[dict]:
    """A planilha "Recuperados" do SGA: colunas Nome, Placa, Voluntário, Cooperativa e Telefone Celular.
    A cooperativa vira a chave da equipe do escritório (a mesma de `all.teams`)."""
    if len(conteudo) > 5 * 1024 * 1024:
        raise ErroRegra("A planilha é grande demais (máximo 5 MB).")
    linhas = _linhas_do_arquivo(conteudo)
    titulo = lambda t: re.sub(r"[^A-Z]", "", N(t))  # noqa: E731
    cab = None
    por_equipe = {N(t): t for t in equipes}
    saida, vistos = [], set()
    for linha in linhas:
        t = [titulo(x) for x in linha]
        if cab is None:
            if "PLACA" in t and ("NOME" in t or "ASSOCIADO" in t):
                cab = {x: i for i, x in enumerate(t) if x}
            continue
        val = lambda *nomes: next((linha[cab[n]] for n in nomes if n in cab and cab[n] < len(linha)), "")  # noqa: E731
        pl, nome = _pl(val("PLACA")), val("NOME", "ASSOCIADO")
        if not nome or ":" in nome or not (PLACA.match(pl) or 10 <= len(pl) <= 17) or pl in vistos:
            continue  # linha de total ou de título; sem placa (nem chassi) não dá para conferir o boleto
        vistos.add(pl)
        coop = val("COOPERATIVA", "EQUIPE")
        saida.append({"n": nome, "pl": pl, "vol": val("VOLUNTARIO"), "coop": coop,
                      "t": por_equipe.get(N(coop), N(coop)), "tel": val("TELEFONECELULAR", "TELEFONE", "CELULAR")})
    if cab is None:
        raise ErroRegra('A planilha não tem as colunas "Nome" e "Placa".')
    return saida


def guardar_lista(db: Session, mes: str, conteudo: bytes, quem: Pessoa) -> dict:
    if not MES.match(mes or ""):
        raise ErroRegra("Escolha o mês da lista.")
    geral = ler(db, "all") or {}
    linhas = ler_lista(conteudo, list(geral.get("teams") or []) if isinstance(geral, dict) else [])
    if not linhas:
        raise ErroRegra("A planilha não tem nenhum associado com nome e placa.")
    guardar(db, PREFIXO + mes, {"mes": mes, "linhas": linhas, "em": agora().isoformat(), "por": quem.nome}, "painel")
    db.commit()
    contagem: dict[str, int] = {}
    for l in linhas:
        contagem[l["t"]] = contagem.get(l["t"], 0) + 1
    return {"ok": True, "mes": mes, "linhas": len(linhas),
            "equipes": [{"t": t, "n": n} for t, n in sorted(contagem.items(), key=lambda x: (-x[1], x[0]))]}


def lista_do_mes(db: Session, mes: str) -> dict:
    if not MES.match(mes or ""):
        raise ErroRegra("Mês inválido.")
    return ler(db, PREFIXO + mes) or {"mes": mes, "linhas": []}


def meses_com_lista(db: Session) -> list[str]:
    from .dados import chaves
    return sorted((c[len(PREFIXO):] for c in chaves(db, PREFIXO)), reverse=True)


def confirmadas(db: Session) -> list[dict]:
    """As reativações confirmadas nos prints (res = Reativado, com placa), no formato de `all.reat`."""
    saida = {}
    for doc in bp.listar(db, "reativ", limite=100_000):
        p = (doc["data"] or {}).get("p") if isinstance(doc["data"], dict) else None
        for r in (p or {}).values():
            if not isinstance(r, dict) or r.get("res") != REATIVADO:
                continue
            pl, mes = _pl(r.get("pl")), str(r.get("mes") or "")
            if not pl or not MES.match(mes):
                continue
            esp = str(r.get("esp") or "")
            saida[(mes, pl)] = {"mes": mes, "pl": pl, "n": str(r.get("assoc") or ""), "tel": str(r.get("tel") or ""),
                                "t": str(r.get("t") or ""), "esp": esp, "esp_n": N(esp), "origem": "print"}
    return list(saida.values())


def juntar_no_reat(old: dict | None, novas: list[dict]) -> dict | None:
    """A entrada da busca: `old["reat"]` com as reativações confirmadas nos prints. A que já está na lista (mesmo mês
    e placa) fica como está (guarda a validação); a que veio de um print e foi desfeita sai."""
    if not isinstance(old, dict):
        return old
    chaves_novas = {(r["mes"], r["pl"]) for r in novas}
    atuais = [r for r in (old.get("reat") or []) if isinstance(r, dict)
              and not (r.get("origem") == "print" and (str(r.get("mes")), _pl(r.get("pl"))) not in chaves_novas)]
    existentes = {(str(r.get("mes")), _pl(r.get("pl"))) for r in atuais}
    return dict(old, reat=atuais + [dict(r) for r in novas if (r["mes"], r["pl"]) not in existentes])
