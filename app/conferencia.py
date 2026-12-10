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


# ---------------------------------------------------------------- lote de prints antigos (10/12)
# Pedido do Rafael (10/12): o print só prova que o especialista ENVIOU ao associado a mensagem de inadimplência que o
# financeiro pediu; não se confere pagamento no print. Se o associado está na lista de reativação do mês (da equipe de
# quem enviou), vira "Reativado" e a busca confere o boleto seguinte (pago o 1º = reativado; o 2º = validada).
# Os prints de outubro enviados antes da virada (25/11) não passam pela fila: o Claude lê cada um e escreve na aba
# prints_lote; o servidor aplica e devolve o que aconteceu com cada linha em prints_lote_resultado.
ABA_PL, ABA_PLR = "prints_lote", "prints_lote_resultado"
TIT_PL = ["arquivo_id", "mes", "lider", "associado", "placa", "mensagem_enviada", "enviado_em"]
TIT_PLR = ["arquivo_id", "situacao", "associado_da_lista", "placa_da_lista", "aplicado_em"]
POR_PESSOA = ("", "Claude", "Claude (lote)")  # quem conferiu; outro nome = a gestão conferiu no card e vale


def _ms(valor) -> int | None:
    from .prints import _ms as ms  # aqui dentro: prints importa este módulo na leitura
    return ms(valor)


def _equipes_de(db: Session) -> dict[str, set[str]]:
    saida: dict[str, set[str]] = {}
    for c in chaves(db, "esp:"):
        e = ler(db, c) or {}
        eqs = {N(t) for t in (e.get("eqs") or []) if t}
        if eqs:
            saida.setdefault(c[4:], set()).update(eqs)
            saida.setdefault(N(e.get("nome")), set()).update(eqs)
    return saida


def _palavras(nome) -> list[str]:
    return [p for p in re.sub(r"[^A-Z ]", " ", N(nome)).split() if len(p) > 2]


def achar_na_lista(associado: str, placa: str, candidatos: list[dict]) -> dict | None:
    """Placa igual; senão o nome: igual, ou todas as palavras (2 ou mais) do nome do print no nome da lista, e um só
    candidato. Só o primeiro nome nunca basta."""
    pl = re.sub(r"[^A-Z0-9]", "", N(placa))
    if pl:
        achado = next((c for c in candidatos if c.get("pl") == pl), None)
        if achado:
            return achado
    nome = _palavras(associado)
    if len(nome) < 2:
        return None
    iguais = [c for c in candidatos if _palavras(c.get("n")) == nome]
    if len(iguais) == 1:
        return iguais[0]
    contem = [c for c in candidatos if set(nome) <= set(_palavras(c.get("n")))]
    return contem[0] if len(contem) == 1 else None


def aplicar_lote(Sessao, google: ClienteGoogle, planilha: str) -> dict:
    """Aplica a aba prints_lote: cada print com mensagem enviada e associado da lista do mês vira um registro
    "Reativado" em reativ/drive-<mês> (ou atualiza o registro que já tem esse arquivo, se a gestão não conferiu)."""
    linhas = google.valores(planilha, f"'{ABA_PL}'!A:{chr(64 + len(TIT_PL))}")
    n = {"reativados": 0, "fora": 0, "sem_mensagem": 0, "da_gestao": 0}
    if len(linhas) < 2:
        return n
    agora_iso = agora().isoformat()
    saida = [TIT_PLR]
    with Sessao() as db:
        listas = {c[len(PREFIXO):]: (ler(db, c) or {}).get("linhas") or [] for c in chaves(db, PREFIXO)}
        equipes = _equipes_de(db)
        docs = {d["id"]: (d["data"] if isinstance(d["data"], dict) else {})
                for d in bp.listar(db, "reativ", limite=100_000)}
        por_arquivo = {}
        for doc_id, dados in docs.items():
            for k, r in (dados.get("p") or {}).items():
                if isinstance(r, dict) and r.get("drive"):
                    por_arquivo.setdefault(str(r["drive"]), []).append((doc_id, k))
        mudaram = set()
        for linha in linhas[1:]:
            v = {t: (str(linha[i]).strip() if i < len(linha) else "") for i, t in enumerate(TIT_PL)}
            aid, mes = v["arquivo_id"], v["mes"]
            if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", aid) or not re.fullmatch(r"\d{4}-\d{2}", mes):
                continue
            if N(v["mensagem_enviada"]).lower() not in ("sim", "s"):
                n["sem_mensagem"] += 1
                saida.append([aid, "sem mensagem de inadimplência para o associado", "", "", agora_iso])
                continue
            eqs = equipes.get(N(v["lider"]), set())
            if not eqs:  # sem a equipe do líder, nunca a lista inteira (dados de outra equipe no registro dele)
                n["fora"] += 1
                saida.append([aid, "equipe do líder não encontrada no cadastro", "", "", agora_iso])
                continue
            candidatos = [c for c in listas.get(mes, []) if N(c.get("t")) in eqs]
            achado = achar_na_lista(v["associado"], v["placa"], candidatos)
            existentes = por_arquivo.get(aid, [])
            if any(str(docs[d]["p"][k].get("conf") or "") not in POR_PESSOA for d, k in existentes):
                n["da_gestao"] += 1
                saida.append([aid, "já conferido pela gestão no card (não mudou)", "", "", agora_iso])
                continue
            if achado is None:
                n["fora"] += 1
                saida.append([aid, "não está na lista do mês" if mes in listas else "mês sem lista de reativação",
                              "", "", agora_iso])
                continue
            campos = {"res": REATIVADO, "assoc": achado["n"], "pl": achado["pl"], "tel": achado.get("tel") or "",
                      "t": achado.get("t") or "", "conf": "Claude (lote)", "confat": agora_iso,
                      "nome_print": v["associado"][:120]}
            if not existentes:
                doc_id = "drive-" + mes
                dados = docs.setdefault(doc_id, {})
                if not isinstance(dados.get("p"), dict):
                    dados["p"] = {}
                dados["p"]["d" + aid] = {"id": aid, "drive": aid, "url": "/api/print/" + aid, "esp": v["lider"],
                                         "mes": mes, "at": _ms(v["enviado_em"]) or int(agora().timestamp() * 1000),
                                         "nota": ""}
                existentes = [(doc_id, "d" + aid)]
                por_arquivo[aid] = existentes
            for d, k in existentes:
                r = docs[d]["p"][k]
                if r.get("res") == REATIVADO and r.get("pl") == achado["pl"]:
                    continue  # já aplicado numa leitura anterior: não regrava
                docs[d]["p"][k] = dict(r, **campos)
                mudaram.add(d)
            n["reativados"] += 1
            saida.append([aid, "reativado", achado["n"], achado["pl"], agora_iso])
        for d in mudaram:
            bp._gravar(db, "reativ", d, docs[d], None)
        db.commit()
    google.escrever(planilha, ABA_PLR, saida)
    return n


def texto_lote(n: dict) -> str:
    return (f" Lote de prints: {n['reativados']} reativado(s), {n['fora']} fora da lista, "
            f"{n['sem_mensagem']} sem mensagem, {n['da_gestao']} já conferido(s) pela gestão.")
