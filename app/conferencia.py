"""Conferência dos comprovantes e dos prints pelo Claude da conversa do Rafael (06/12), como no sistema atual.

O Rafael pediu que a conferência seja feita pelo Claude "daqui", lendo os arquivos no Google Drive, e não por chave de
API no servidor. A ponte é a planilha "Escritório – conferência pelo Claude" (id em PLANILHA_CONFERENCIA, compartilhada
como editora com a conta de serviço):
- o servidor escreve, a cada leitura de hora em hora, a FILA: comprovantes sem valor conferido (aba comprovantes_fila)
  e prints "Em análise" com os associados da lista do mês que são da equipe de quem enviou (aba prints_fila);
- uma tarefa agendada do Claude lê a fila, abre cada arquivo no Drive e escreve o RESULTADO (abas
  comprovantes_resultado e prints_resultado);
- o servidor lê o resultado e aplica: compconf {lido, conferido} (o card fica azul, ou "divergente") e, no print,
  "Reativado" / "Não está na lista" / sugestão para a coordenação.
O que já está no resultado não volta para a fila. O que a coordenação conferiu no card nunca é sobrescrito.
"""
from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from . import banco_pagina as bp
from .dados import N, chaves, ler
from .fontes.google import ClienteGoogle, GoogleErro
from .reativacao import PREFIXO, REATIVADO
from .tempo import agora

log = logging.getLogger("escritorio")

FORA_DA_LISTA = "Não está na lista"
NENHUM = "NENHUM"
LIMITE_FILA = 300
ABA_CF, ABA_CR, ABA_PF, ABA_PR = "comprovantes_fila", "comprovantes_resultado", "prints_fila", "prints_resultado"
TIT_CF = ["arquivo_id", "mes", "placa_ou_chassi", "equipe", "especialista", "valor_informado", "enviado"]
TIT_CR = ["arquivo_id", "valor_lido", "conferido", "data_pagamento", "id_transacao", "observacao", "conferido_em"]
TIT_PF = ["chave", "arquivo_id", "mes", "enviado_por", "equipe", "enviado_em", "candidatos"]
TIT_PR = ["chave", "placa", "associado", "certeza", "data_mensagem", "nome_no_print", "conferido_em"]


def _id_do_arquivo(url: str) -> str:
    m = re.search(r"/d/([A-Za-z0-9_-]{10,})", str(url or "")) or re.search(r"[?&]id=([A-Za-z0-9_-]{10,})",
                                                                            str(url or ""))
    return m.group(1) if m else ""


def _valor(v) -> float | None:
    t = re.sub(r"[^\d,.-]", "", str(v or ""))
    if not t:
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


def _resultados(google: ClienteGoogle, planilha: str, aba: str, titulos: list[str]) -> dict[str, dict]:
    """{1ª coluna: linha como dicionário}; a última linha de cada chave vale."""
    linhas = google.valores(planilha, f"'{aba}'!A:{chr(64 + len(titulos))}")
    saida = {}
    for linha in linhas[1:]:
        if linha and str(linha[0]).strip():
            saida[str(linha[0]).strip()] = {t: (str(linha[i]).strip() if i < len(linha) else "")
                                            for i, t in enumerate(titulos)}
    return saida


def chave_compconf(c: dict) -> str:
    return f"{c.get('mes')}-{c.get('pl') or c.get('ch')}-{c.get('enviado')}"


def conferencia_do_comprovante(resultado: dict, informado) -> dict | None:
    """compconf a partir do que o Claude leu. conferido: "sim", "divergente", "ilegivel" ou "nao_e_comprovante".
    Ilegível ou não comprovante: None (fica amarelo para a coordenação lançar o valor)."""
    if re.sub(r"[^A-Z]", "", N(resultado.get("conferido"))) in ("ILEGIVEL", "NAOECOMPROVANTE"):
        return None
    valor = _valor(resultado.get("valor_lido"))
    if valor is None or valor <= 0:
        return None
    conferido = informado in (None, "") or abs(float(informado) - valor) < 0.01  # vale o lido (regra de 01/11)
    return {"lido": valor, "conferido": conferido, "data": resultado.get("data_pagamento", "")[:10],
            "id": resultado.get("id_transacao", "")[:120], "por": "claude", "em": agora().isoformat()}


# ---------------------------------------------------------------- comprovantes

def sincronizar_comprovantes(Sessao, google: ClienteGoogle, planilha: str, itens: list[dict], desde: str) -> dict:
    """Aplica o resultado (compconf) e reescreve a fila. `itens`: os comprovantes que vieram do Drive."""
    resultados = _resultados(google, planilha, ABA_CR, TIT_CR)
    n = {"aplicados": 0, "ilegiveis": 0, "fila": 0}
    with Sessao() as db:
        feitos = {d["id"] for d in bp.listar(db, "compconf", limite=1_000_000)}
        fila = []
        for c in itens:
            aid = _id_do_arquivo(c.get("url"))
            if not aid or str(c.get("mes") or "") < desde:
                continue
            k = chave_compconf(c)
            if aid in resultados:
                if k not in feitos:
                    doc = conferencia_do_comprovante(resultados[aid], c.get("vi"))
                    if doc is None:
                        n["ilegiveis"] += 1
                    else:
                        bp._gravar(db, "compconf", k, doc, None)
                        feitos.add(k)
                        n["aplicados"] += 1
                continue
            if k in feitos:
                continue
            fila.append([aid, c.get("mes") or "", c.get("pl") or c.get("ch") or "", c.get("eq") or "",
                         c.get("esp") or "", "" if c.get("vi") is None else c.get("vi"), c.get("enviado") or ""])
        db.commit()
    fila.sort(key=lambda x: str(x[6]), reverse=True)
    google.escrever(planilha, ABA_CF, [TIT_CF, *fila[:LIMITE_FILA]])
    n["fila"] = len(fila)
    return n


# ---------------------------------------------------------------- prints de reativação

def _equipes_por_nome(db: Session) -> dict[str, str]:
    saida = {}
    for c in chaves(db, "esp:"):
        e = ler(db, c) or {}
        if e.get("eqs"):
            saida[c[4:]] = e["eqs"][0]
            saida[N(e.get("nome"))] = e["eqs"][0]
    return saida


def _decidir(resultado: dict, candidatos: list[dict], equipe: str) -> dict:
    certeza, placa = N(resultado.get("certeza")).lower(), re.sub(r"[^A-Z0-9]", "", N(resultado.get("placa")))
    base = {"conf": "Claude", "confat": agora().isoformat(), "nome_print": resultado.get("nome_no_print", "")[:120],
            "dmsg": resultado.get("data_mensagem", "")[:10]}
    achado = next((c for c in candidatos if c["pl"] == placa), None)
    if certeza == "alta" and achado:
        return dict(base, res=REATIVADO, assoc=achado["n"], pl=achado["pl"], tel=achado.get("tel") or "",
                    t=achado.get("t") or equipe)
    if certeza in ("alta", "media") and placa == NENHUM:
        return dict(base, res=FORA_DA_LISTA)
    if certeza == "media" and achado:
        return {"sug": {"n": achado["n"], "pl": achado["pl"]}, "nome_print": base["nome_print"], "dmsg": base["dmsg"]}
    return {}


def sincronizar_prints(Sessao, google: ClienteGoogle, planilha: str) -> dict:
    """Aplica o resultado nos prints "Em análise" e reescreve a fila (só meses com lista de reativação)."""
    resultados = _resultados(google, planilha, ABA_PR, TIT_PR)
    n = {"reativados": 0, "fora": 0, "sugeridos": 0, "fila": 0}
    with Sessao() as db:
        listas = {c[len(PREFIXO):]: (ler(db, c) or {}).get("linhas") or [] for c in chaves(db, PREFIXO)}
        equipes = _equipes_por_nome(db)
        fila = []
        for doc in bp.listar(db, "reativ", limite=100_000):
            dados = doc["data"] if isinstance(doc["data"], dict) else {}
            mudou = False
            for k, r in (dados.get("p") or {}).items():
                if not isinstance(r, dict) or r.get("res") or not r.get("drive"):
                    continue
                mes = str(r.get("mes") or "")
                if mes not in listas:
                    continue
                equipe = equipes.get(N(r.get("esp")), "")
                candidatos = [c for c in listas[mes] if not equipe or N(c.get("t")) == N(equipe)]
                chave = f"{doc['id']}|{k}"
                if chave in resultados:
                    if r.get("sug"):
                        continue  # já aplicado como sugestão: a coordenação decide
                    campos = _decidir(resultados[chave], candidatos, equipe)
                elif not candidatos:
                    campos = {"res": FORA_DA_LISTA, "conf": "Claude", "confat": agora().isoformat()}
                else:
                    if not r.get("sug"):
                        fila.append([chave, r["drive"], mes, r.get("esp") or "", equipe,
                                     str(r.get("at") or ""), "; ".join(f"{c['n']} · {c['pl']}" for c in candidatos)])
                    continue
                if campos:
                    dados["p"][k] = dict(r, **campos)
                    mudou = True
                    n["reativados" if campos.get("res") == REATIVADO else "fora" if campos.get("res")
                      else "sugeridos"] += 1
            if mudou:
                bp._gravar(db, "reativ", doc["id"], dados, None)
        db.commit()
    fila.sort(key=lambda x: x[5], reverse=True)
    google.escrever(planilha, ABA_PF, [TIT_PF, *fila[:LIMITE_FILA]])
    n["fila"] = len(fila)
    return n


def texto(n: dict, tipo: str) -> str:
    if tipo == "comprovantes":
        return (f" Conferência pelo Claude: {n['aplicados']} valor(es) aplicado(s), {n['ilegiveis']} ilegível(is) "
                f"para a coordenação, {n['fila']} na fila.")
    return (f" Conferência pelo Claude: {n['reativados']} reativado(s), {n['fora']} fora da lista, "
            f"{n['sugeridos']} com sugestão para a coordenação, {n['fila']} na fila.")


def erro_texto(e: GoogleErro) -> str:
    return f" Planilha da conferência não atualizada ({e})."
