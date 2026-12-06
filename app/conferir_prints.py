"""Conferência automática dos prints de reativação pelo Claude (06/12; no sistema atual o Claude fazia isso na
atualização completa, e conferir o sprint à mão não é viável).

A cada leitura dos prints (de hora em hora), até LIMITE_POR_RODADA prints "Em análise" de um mês que já tem a lista de
reativação (app/reativacao.py) vão ao Claude, com os associados da lista que são da equipe de quem enviou (regra:
associado de outra equipe não conta). O Claude responde, em JSON (saída estruturada), a placa do associado da conversa
(ou NENHUM), o nome que aparece no print, a data da mensagem e o grau de certeza:
- certeza alta e associado da lista: o print vira "Reativado" (conf = "Claude"); a busca confere o boleto seguinte;
- certeza alta ou média e nenhum associado da lista: "Não está na lista" (conf = "Claude");
- certeza média com associado: fica "Em análise" com a sugestão (sug) para a coordenação só confirmar;
- certeza baixa, imagem que não abre ou recusa: fica "Em análise", sem tentar de novo (registro "conferir_prints").
Tudo pode ser desfeito no card ("Desfazer conferência"). Erro de conexão ou da API: tenta de novo (até 3 vezes).
Só o print e os nomes e placas da equipe vão para a API; no banco fica só o resultado.
"""
from __future__ import annotations

import base64
import json
import logging

from sqlalchemy.orm import Session

from . import banco_pagina as bp
from .dados import N, chaves, guardar, ler
from .leitura_claude import MODELO, TIPOS_IMAGEM, TAMANHO_MAXIMO_IMAGEM, ChaveRecusada, LeituraErro
from .reativacao import PREFIXO, REATIVADO
from .tempo import agora

log = logging.getLogger("escritorio")

LIMITE_POR_RODADA = 30
MAX_TENTATIVAS_COM_ERRO = 3
REGISTRO = "conferir_prints"  # {chave do print: {em, resultado, tentativas}} - só o servidor lê
FORA_DA_LISTA = "Não está na lista"
NENHUM = "NENHUM"

INSTRUCAO = (
    "Você confere prints de reativação da Exodus Benefícios (proteção veicular). O print é uma conversa (normalmente de "
    "WhatsApp) de um especialista com um associado que estava com o boleto em atraso. Abaixo está a lista de associados "
    "da equipe que voltaram a pagar no mês (nome e placa). Descubra quem é o associado da conversa: pelo nome do contato "
    "no topo, pelo nome citado nas mensagens ou pela placa citada.\n"
    "- placa: a placa do associado da lista que é a pessoa da conversa, ou NENHUM se ninguém da lista aparece;\n"
    "- nome_no_print: o nome do contato ou do associado como aparece no print (\"\" se não aparecer);\n"
    "- data_mensagem: a data da mensagem do especialista no formato DD/MM/AAAA, ou \"\" se não aparecer;\n"
    "- certeza: alta (nome ou placa batem sem dúvida), media (parecido, mas pode ser outra pessoa) ou baixa "
    "(não dá para ler o print).\n"
    "Não invente: se o nome do print não bate com ninguém da lista, placa = NENHUM.\n\nLista:\n"
)


def _esquema(placas: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "placa": {"type": "string", "enum": [*placas, NENHUM]},
            "nome_no_print": {"type": "string"},
            "data_mensagem": {"type": "string"},
            "certeza": {"type": "string", "enum": ["alta", "media", "baixa"]},
        },
        "required": ["placa", "nome_no_print", "data_mensagem", "certeza"],
        "additionalProperties": False,
    }


def perguntar(cliente, conteudo: bytes, mime: str, candidatos: list[dict]) -> dict | None:
    """A resposta do Claude, ou None quando a imagem não pode ser lida (tipo, tamanho ou recusa)."""
    if mime not in TIPOS_IMAGEM or len(conteudo) > TAMANHO_MAXIMO_IMAGEM:
        return None
    import anthropic
    lista = "\n".join(f"- {c['n']} · placa {c['pl']}" for c in candidatos)
    imagem = {"type": "image", "source": {"type": "base64", "media_type": mime,
                                          "data": base64.standard_b64encode(conteudo).decode()}}
    try:
        r = cliente.beta.messages.create(
            model=MODELO, max_tokens=16000,
            output_config={"effort": "low", "format": {"type": "json_schema",
                                                       "schema": _esquema([c["pl"] for c in candidatos])}},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            messages=[{"role": "user", "content": [imagem, {"type": "text", "text": INSTRUCAO + lista}]}],
        )
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise ChaveRecusada(f"a API do Claude recusou a chave (código {e.status_code}): confira ANTHROPIC_API_KEY "
                            "no Render") from None
    except anthropic.APIStatusError as e:
        raise LeituraErro(f"a API do Claude respondeu com erro (código {e.status_code})") from None
    except anthropic.APIConnectionError as e:
        raise LeituraErro(f"a API do Claude não respondeu ({type(e).__name__})") from None
    if r.stop_reason == "refusal":
        return None
    texto = next((b.text for b in r.content if b.type == "text"), "")
    try:
        resposta = json.loads(texto)
    except ValueError:
        raise LeituraErro("a resposta do Claude não veio em JSON") from None
    return resposta if isinstance(resposta, dict) else None


def _equipe_do(db: Session, esp: str, cache: dict) -> str:
    if not cache:
        for c in chaves(db, "esp:"):
            e = ler(db, c) or {}
            eqs = e.get("eqs") or []
            if eqs:
                cache[c[4:]] = eqs[0]
                cache[N(e.get("nome"))] = eqs[0]
    return cache.get(N(esp), "")


def pendentes(db: Session) -> list[tuple[str, str, dict]]:
    """(documento, chave, print) dos prints "Em análise" com imagem no Drive e lista do mês; os mais novos primeiro."""
    com_lista = {c[len(PREFIXO):] for c in chaves(db, PREFIXO)}
    tentados = ler(db, REGISTRO) or {}
    saida = []
    for doc in bp.listar(db, "reativ", limite=100_000):
        p = (doc["data"] or {}).get("p") if isinstance(doc["data"], dict) else None
        for k, r in (p or {}).items():
            if not isinstance(r, dict) or r.get("res") or r.get("sug") or not r.get("drive"):
                continue
            if str(r.get("mes") or "") not in com_lista:
                continue
            t = tentados.get(f"{doc['id']}|{k}") or {}
            if t.get("resultado") and t["resultado"] != "erro":
                continue
            if int(t.get("tentativas") or 0) >= MAX_TENTATIVAS_COM_ERRO:
                continue
            saida.append((doc["id"], k, r))
    return sorted(saida, key=lambda x: x[2].get("at") or 0, reverse=True)


def _decidir(resposta: dict, candidatos: list[dict], equipe: str) -> dict:
    """Os campos que o print recebe (vazio = continua em análise sem sugestão)."""
    certeza, placa = resposta.get("certeza"), resposta.get("placa")
    base = {"conf": "Claude", "confat": agora().isoformat(), "nome_print": str(resposta.get("nome_no_print") or "")[:120],
            "dmsg": str(resposta.get("data_mensagem") or "")[:10]}
    achado = next((c for c in candidatos if c["pl"] == placa), None)
    if certeza == "alta" and achado:
        return dict(base, res=REATIVADO, assoc=achado["n"], pl=achado["pl"], tel=achado.get("tel") or "",
                    t=achado.get("t") or equipe)
    if certeza in ("alta", "media") and placa == NENHUM:
        return dict(base, res=FORA_DA_LISTA)
    if certeza == "media" and achado:
        return {"sug": {"n": achado["n"], "pl": achado["pl"]}, "nome_print": base["nome_print"], "dmsg": base["dmsg"]}
    return {}


def conferir_prints(Sessao, google, claude) -> dict:
    """Confere até LIMITE_POR_RODADA prints. Cada gravação é curta (a conexão do banco não fica presa no Claude)."""
    from .fontes.google import GoogleErro
    with Sessao() as db:
        fila = pendentes(db)
        listas = {c[len(PREFIXO):]: (ler(db, c) or {}).get("linhas") or [] for c in chaves(db, PREFIXO)}
        equipes: dict = {}
        tarefas = [(d, k, r, _equipe_do(db, r.get("esp") or "", equipes)) for d, k, r in fila[:LIMITE_POR_RODADA]]
    n = {"pendentes": len(fila), "reativados": 0, "fora": 0, "sugeridos": 0, "sem_resposta": 0, "erros": 0, "chave": ""}
    for doc_id, k, r, equipe in tarefas:
        lista = listas.get(str(r.get("mes"))) or []
        candidatos = [c for c in lista if not equipe or N(c.get("t")) == N(equipe)] or ([] if equipe else lista)
        resultado, campos = "erro", {}
        try:
            if not candidatos:
                campos, resultado = {"res": FORA_DA_LISTA, "conf": "Claude", "confat": agora().isoformat()}, "fora"
            else:
                conteudo, mime = google.baixar_com_tipo(r["drive"])
                resposta = perguntar(claude, conteudo, mime, candidatos)
                campos = _decidir(resposta, candidatos, equipe) if resposta else {}
                resultado = ("reativado" if campos.get("res") == REATIVADO else "fora" if campos.get("res")
                             else "sugerido" if campos.get("sug") else "sem_resposta")
        except ChaveRecusada as e:
            n["chave"] = str(e)
            break
        except (GoogleErro, LeituraErro) as e:
            log.info("Conferência do print pelo Claude: %s", e)
        with Sessao() as db:
            if campos:
                atual = bp.ler(db, "reativ", doc_id) or {}
                reg = ((atual.get("p") or {}).get(k)) if isinstance(atual, dict) else None
                if isinstance(reg, dict) and not reg.get("res"):  # a coordenação pode ter conferido nesse meio tempo
                    atual["p"][k] = dict(reg, **campos)
                    bp._gravar(db, "reativ", doc_id, atual, None)
            tentados = dict(ler(db, REGISTRO) or {})
            ant = tentados.get(f"{doc_id}|{k}") or {}
            tentados[f"{doc_id}|{k}"] = {"em": agora().isoformat(), "resultado": resultado,
                                        "tentativas": int(ant.get("tentativas") or 0) + 1}
            guardar(db, REGISTRO, tentados, "drive")
            db.commit()
        chave_n = {"reativado": "reativados", "fora": "fora", "sugerido": "sugeridos", "sem_resposta": "sem_resposta",
                   "erro": "erros"}[resultado]
        n[chave_n] += 1
    return n
