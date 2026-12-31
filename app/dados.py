"""Dados das telas (os cards): importação do sistema atual e o pacote de cada pessoa.

O formato dos pacotes é o mesmo que a página atual já sabe desenhar (`E.data` e `specs[].rows` em
referencia/pagina_atual.html). Ver docs/PLANO_ETAPAS_2_E_3.md.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .banco_pagina import importar_colecoes
from .config import TIPOS_SEM_DADOS
from .db import Pacote, Pessoa
from .servicos import ErroRegra, lista_de_equipes
from .tempo import agora, formatar

PERFIS_GERAIS = {"admin", "coordenacao", "financeiro", "cadastro"}


def N(texto) -> str:
    """Igual ao script atual: sem acento, maiúsculas e espaços simples ("Pé no Chão" -> "PE NO CHAO")."""
    return " ".join(unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().upper().split())


# ---------------------------------------------------------------- guardar e ler

def guardar(db: Session, chave: str, dados, origem: str) -> None:
    db.merge(Pacote(chave=chave, dados=json.dumps(dados, ensure_ascii=False, separators=(",", ":")), origem=origem,
                    atualizado_em=agora()))


def ler(db: Session, chave: str):
    p = db.get(Pacote, chave)
    return json.loads(p.dados) if p is not None else None


def chaves(db: Session, prefixo: str) -> list[str]:
    return list(db.scalars(select(Pacote.chave).where(Pacote.chave.like(prefixo + "%")).order_by(Pacote.chave)))


# ---------------------------------------------------------------- importação do sistema atual

def importar_sistema_atual(db: Session, exp) -> dict:
    """Substitui tudo o que veio de importação anterior. Confere o formato antes de gravar."""
    if not isinstance(exp, dict) or not isinstance(exp.get("evo"), dict) or not isinstance(exp["evo"].get("all"), dict):
        raise ErroRegra("Arquivo fora do formato: falta o bloco evo.all (veja docs/PLANO_ETAPAS_2_E_3.md).")
    evo = exp["evo"]
    if not isinstance(evo["all"].get("meses_base"), list) or not evo["all"]["meses_base"]:
        raise ErroRegra("Arquivo fora do formato: evo.all.meses_base vazio.")
    especialistas = exp.get("especialistas") or []
    if not isinstance(especialistas, list) or not all(isinstance(x, dict) and x.get("nome") for x in especialistas):
        raise ErroRegra("Arquivo fora do formato: especialistas precisa ser uma lista com nome.")
    tokens_gas = _conferir_tokens_gas(exp.get("tokens_gas"))

    # a importação recomeça do zero: apaga também o que a busca automática gravou depois da importação anterior
    db.execute(delete(Pacote).where(Pacote.origem.in_(("importacao", "busca"))))
    guardar(db, "all", evo["all"], "importacao")
    for equipe, obj in (evo.get("t") or {}).items():
        guardar(db, "t:" + N(equipe), obj, "importacao")
    for nome, obj in (evo.get("e") or {}).items():
        guardar(db, "e:" + N(nome), obj, "importacao")
    linhas = 0
    for x in especialistas:
        nome = N(x["nome"])
        rows = x.get("rows") or []
        linhas += len(rows)
        # como o especialista está no spec_keys.json do Kit (sem a chave "k"): a busca automática usa id, ld e rot
        guardar(db, "esp:" + nome, {"id": x.get("id"), "nome": x["nome"], "sga": [N(s) for s in (x.get("sga") or [])],
                                    "eqs": x.get("eqs") or [], "carteira": x.get("carteira"), "rot": x.get("rot") or "",
                                    "ld": x.get("ld")}, "importacao")
        guardar(db, "rm:" + nome, rows, "importacao")
    # creditos_fixados e plt_cond (24/11): o creditos_fixados.json do Kit e a lista PLT_COND do script (app/busca/entrada.py)
    # notif_lideres (25/11): o notif_lideres.json do Kit (e-mails dos líderes e especialistas, para app/avisos.py).
    # Tem e-mails: fica só no banco e nunca vai para /api/dados (pacote_da_pessoa não o lê).
    for bloco in ("motivos", "rtcfg", "comp_registro", "creditos_fixados", "plt_cond", "notif_lideres"):
        if exp.get(bloco) is not None:
            guardar(db, bloco, exp[bloco], "importacao")
    # tokens_gas (25/11): tokens dos links do Apps Script (anexar comprovante e enviar print), já calculados pelo
    # sistema atual. Nunca as chaves. Cada pessoa recebe só os que pode usar (_tokens_gas); o bloco inteiro não sai.
    if tokens_gas is not None:
        guardar(db, "tokens_gas", tokens_gas, "importacao")
    marcacoes = importar_colecoes(db, exp.get("banco") or {})
    guardar(db, "importacao", {"gerado_em": exp.get("gerado_em"), "importado_em": agora().isoformat(),
                               "marcacoes": marcacoes}, "importacao")
    db.commit()
    return resumo_da_importacao(db)


TOKEN_GAS = re.compile(r"[0-9a-f]{16}")


def _conferir_tokens_gas(bloco):
    """{"comp": {equipe: token}, "rt": {especialista: token}}, com as chaves de equipe e nome normalizadas (N).

    O token tem 16 letras hexadecimais (sha256 de "rt-tok|" + chave). Qualquer outra coisa é recusada: é o jeito de
    não deixar entrar por engano a chave do sistema atual no lugar do token.
    """
    if bloco is None:
        return None
    erro = ErroRegra('Arquivo fora do formato: tokens_gas precisa ser {"comp": {equipe: token}, "rt": {especialista: '
                     'token}}, com tokens de 16 letras hexadecimais (nunca as chaves).')
    if not isinstance(bloco, dict) or set(bloco) - {"comp", "rt"}:
        raise erro
    saida = {}
    for tipo in ("comp", "rt"):
        lista = bloco.get(tipo) or {}
        if not isinstance(lista, dict) or not all(isinstance(t, str) and TOKEN_GAS.fullmatch(t)
                                                  for t in lista.values()):
            raise erro
        saida[tipo] = {N(k): t for k, t in lista.items() if N(k)}
    return saida


def resumo_da_importacao(db: Session) -> dict:
    info = ler(db, "importacao")
    if info is None:
        return {"importado": False}
    geral = ler(db, "all") or {}
    meses = geral.get("meses_base") or []
    esps, vinculos = _especialistas(db), ler(db, VINCULOS) or {}
    sem_ligacao, usados = [], set()
    pessoas = [p for p in db.scalars(select(Pessoa).where(Pessoa.situacao != "bloqueado").order_by(Pessoa.nome))
               if p.tipo not in PERFIS_GERAIS]
    for p in pessoas:
        nome = _especialista_da_pessoa(db, p, esps, vinculos)
        if nome:
            usados.add(nome)
        if _chave_do_pacote(db, p, nome) is None:
            sem_ligacao.append({"id": p.id, "nome": p.nome, "tipo": p.tipo})
    livres = sorted(set(esps) - usados)
    for item in sem_ligacao:
        item["sugestao"] = _sugestao(item["nome"], livres) if item["tipo"] != "lider" else ""
    return {
        "importado": True, "gerado_em": info.get("gerado_em"), "importado_em_txt": formatar(_data(info)),
        "meses": [meses[0], meses[-1]] if meses else [], "equipes": [c[2:] for c in chaves(db, "t:")],
        "especialistas": len(chaves(db, "esp:")), "linhas_remarketing": sum(len(ler(db, c) or []) for c in chaves(db, "rm:")),
        "marcacoes": info.get("marcacoes", 0),
        "sem_ligacao": sem_ligacao,
        "livres": [{"chave": n, "nome": esps[n].get("nome") or n} for n in livres],
        "ligados": [{"id": p.id, "nome": p.nome, "especialista": esps[vinculos[str(p.id)]].get("nome")
                     or vinculos[str(p.id)]} for p in pessoas if vinculos.get(str(p.id)) in esps],
    }


def _data(info: dict):
    try:
        return datetime.fromisoformat(info["importado_em"])
    except (KeyError, TypeError, ValueError):
        return None


# ---------------------------------------------------------------- o pacote de cada pessoa

VINCULOS = "vinculos"  # {id do cadastro: nome do especialista no sistema atual}, gravado pelo administrador no painel
SEM_SGA = "sem_sga"  # [{"nome", "eq"}]: especialistas sem SGA (28/12), gravado pelo administrador no painel


def lista_sem_sga(db: Session) -> dict:
    return {"lista": [{"nome": x.get("nome"), "eq": x.get("eq")} for x in (ler(db, SEM_SGA) or []) if isinstance(x, dict)]}


def gravar_sem_sga(db: Session, nome: str, equipe: str, retirar: bool = False) -> dict:
    """Põe (ou tira) um especialista na lista "sem SGA": na próxima busca, as adesões da equipe dele em que o Power CRM
    o tem como afiliado ou vendedor responsável passam para o nome dele (app/busca/liderado.py)."""
    from .config import EQUIPES
    nome = " ".join(str(nome or "").split())
    if len(N(nome).split()) < 2:
        raise ErroRegra("Informe o nome e o sobrenome, como estão no Power CRM.")
    eq = next((e for e in EQUIPES if N(e) == N(equipe)), None)
    if eq is None:
        raise ErroRegra("Equipe desconhecida.")
    lista = [x for x in (ler(db, SEM_SGA) or []) if isinstance(x, dict)
             and not (N(x.get("nome")) == N(nome) and N(x.get("eq")) == N(eq))]
    if not retirar:
        lista.append({"nome": nome, "eq": N(eq)})
    guardar(db, SEM_SGA, lista, "painel")
    db.commit()
    return lista_sem_sga(db)


def _especialistas(db: Session) -> dict[str, dict]:
    return {c[4:]: ler(db, c) or {} for c in chaves(db, "esp:")}


def _especialista_da_pessoa(db: Session, p: Pessoa, esps: dict[str, dict] | None = None,
                            vinculos: dict | None = None) -> str | None:
    """Acha o especialista do sistema atual: primeiro a ligação feita no painel (03/12: a vendedora interna está no
    sistema atual com o apelido do Power CRM, que não bate com o nome do cadastro); senão, pelo nome completo do
    cadastro (igual ao nome no SGA)."""
    esps = _especialistas(db) if esps is None else esps
    vinculos = (ler(db, VINCULOS) or {}) if vinculos is None else vinculos
    ligado = vinculos.get(str(p.id))
    if ligado and ligado in esps:
        return ligado
    alvo = N(p.nome)
    for nome, esp in esps.items():
        if alvo == nome or alvo in (esp.get("sga") or []):
            return nome
    return None


def _sugestao(nome_cadastro: str, livres: list[str]) -> str:
    """O especialista livre mais provável: um nome contido no outro (NALVA em JUCINALVA) ou o mesmo 1º nome."""
    palavras = N(nome_cadastro).split()
    if not palavras:
        return ""
    for livre in livres:
        lp = livre.split()
        if lp and (lp[0] == palavras[0] or lp[0] in palavras[0] or palavras[0] in lp[0]) and \
                (len(lp) == 1 or set(lp[1:]) & set(palavras[1:])):
            return livre
    return next((livre for livre in livres if livre.split() and livre.split()[0] == palavras[0]), "")


def ligar_especialista(db: Session, pessoa_id: int, especialista: str, quem: Pessoa) -> dict:
    """Liga (ou desliga, com especialista vazio) o cadastro ao especialista do sistema atual."""
    p = db.get(Pessoa, pessoa_id)
    if p is None:
        raise ErroRegra("Cadastro não encontrado.")
    vinculos = dict(ler(db, VINCULOS) or {})
    nome = N(especialista)
    if nome:
        if db.get(Pacote, "esp:" + nome) is None:
            raise ErroRegra("Especialista não encontrado nos dados do sistema atual.")
        dono = next((pid for pid, n in vinculos.items() if n == nome and pid != str(p.id)), None)
        if dono:
            raise ErroRegra("Esse especialista já está ligado a outro cadastro.")
        vinculos[str(p.id)] = nome
    else:
        vinculos.pop(str(p.id), None)
    guardar(db, VINCULOS, vinculos, "painel")
    db.commit()
    return resumo_da_importacao(db)


def _chave_do_pacote(db: Session, p: Pessoa, nome: str | None = None) -> str | None:
    if p.tipo in PERFIS_GERAIS:
        return "all"
    if p.tipo == "lider":
        for equipe in lista_de_equipes(p.equipe):
            if db.get(Pacote, "t:" + N(equipe)) is not None:
                return "t:" + N(equipe)
        return None
    nome = nome or _especialista_da_pessoa(db, p)
    return "e:" + nome if nome and db.get(Pacote, "e:" + nome) is not None else None


def _placa(pl) -> str:
    return re.sub(r"[^A-Z0-9]", "", N(pl))


def placas_fora_do_remarketing(db: Session) -> set[str]:
    """Placas que não podem estar na lista do remarketing (estático), pedido do Rafael de 28/12.

    São todas as da Evolução da base (Remarketing dinâmico, `all.canc`), qualquer que seja a situação: cancelado
    recente, inadimplente, inativo, retirada ou ativo de novo ("tudo que tiver no dinâmico sai", Rafael, 28/12).
    """
    canc = (ler(db, "all") or {}).get("canc") or []
    return {_placa(c.get("pl")) for c in canc if isinstance(c, dict) and _placa(c.get("pl"))}


def _lista(db: Session, nome: str, fora: set[str] | None = None) -> dict:
    esp = ler(db, "esp:" + nome) or {}
    rows = ler(db, "rm:" + nome) or []
    if fora:
        rows = [r for r in rows if _placa(r.get("pl")) not in fora]
    return {"nome": esp.get("nome") or nome, "equipes": esp.get("eqs") or [], "rows": rows}


def _tokens_gas(db: Session, p: Pessoa, equipes: set[str], especialistas: set[str]) -> dict:
    """Os tokens do Apps Script que esta pessoa pode usar (o pacote tokens_gas inteiro nunca sai).

    comp = anexar comprovante de adesão (token do líder da equipe); rt = enviar print de reativação (token do
    especialista). Administrador, coordenação e cadastro: todos; financeiro: só comp (não envia print); líder,
    especialista e vendedora interna: só das equipes (`equipes`) e dos especialistas (`especialistas`) dele.
    """
    tg = ler(db, "tokens_gas") or {}
    comp, rt = tg.get("comp") or {}, tg.get("rt") or {}
    if p.tipo in {"admin", "coordenacao", "cadastro"}:
        return {"comp": dict(comp), "rt": dict(rt)}
    if p.tipo == "financeiro":
        return {"comp": dict(comp), "rt": {}}
    return {"comp": {k: t for k, t in comp.items() if k in equipes},
            "rt": {k: t for k, t in rt.items() if k in especialistas}}


def pacote_da_pessoa(db: Session, p: Pessoa) -> dict:
    """O que a página precisa para desenhar os cards desta pessoa (cada um só vê o que é seu)."""
    if p.tipo in TIPOS_SEM_DADOS:  # marketing (31/12): só os cards da lista dele, sem dado nenhum
        return {"perfil": {"tipo": p.tipo, "admin": False, "fin": False, "cad": False, "mkt": True}, "pacote": None,
                "specs": [], "comp_orfaos": [], "motivos": None, "rtcfg": None, "gas": {"comp": {}, "rt": {}},
                "dados_de": None}
    chave = _chave_do_pacote(db, p)
    pacote = ler(db, chave) if chave else None
    perfil = {"tipo": p.tipo, "admin": p.tipo in {"admin", "coordenacao", "cadastro"}, "fin": p.tipo == "financeiro",
              "cad": p.tipo == "cadastro"}
    equipes: set[str] = set()
    if p.tipo in {"admin", "coordenacao", "cadastro"}:
        nomes = [c[3:] for c in chaves(db, "rm:")]
    elif p.tipo == "lider":
        equipes = {N(e) for e in lista_de_equipes(p.equipe)}
        nomes = [c[4:] for c in chaves(db, "esp:") if {N(e) for e in (ler(db, c) or {}).get("eqs") or []} & equipes]
    elif p.tipo == "financeiro":
        nomes = []
    else:
        nome = _especialista_da_pessoa(db, p)
        nomes = [nome] if nome else []
        if nome:  # a equipe do especialista, como o cptok do sistema atual: a do pacote dele (eq), senão a do cadastro
            esp = ler(db, "esp:" + nome) or {}
            eq = ((pacote or {}).get("eq") or next(iter(esp.get("eqs") or []), "")
                  or next(iter(lista_de_equipes(p.equipe)), ""))
            equipes = {N(eq)} if N(eq) else set()
    busca = ler(db, "busca") or {}
    info = ler(db, "importacao") or {}
    fora = placas_fora_do_remarketing(db) if nomes else set()
    orfaos = (ler(db, "comp_orfaos") or []) if p.tipo in {"admin", "coordenacao", "financeiro"} else []
    return {"perfil": perfil, "pacote": pacote, "specs": [_lista(db, n, fora) for n in nomes], "comp_orfaos": orfaos,
            "motivos": ler(db, "motivos"), "rtcfg": ler(db, "rtcfg"),
            "gas": _tokens_gas(db, p, equipes, set(nomes)),
            "dados_de": busca.get("feita_em") or info.get("gerado_em")}
