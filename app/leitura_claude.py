"""Leitura do valor dos comprovantes de adesão pelo Claude (03/12: o Rafael escolheu o Claude, como no sistema atual).

No sistema atual, o Claude lia cada comprovante na atualização completa e gravava a coleção compconf
({lido, conferido}); a linha do card ficava azul. O sistema novo só lia a descrição do arquivo (amarelo).

Aqui, a cada leitura dos comprovantes (de hora em hora), até LIMITE_POR_RODADA arquivos ainda sem leitura são baixados
do Drive e enviados ao Claude, que devolve {legivel, valor, data, id_transacao, tipo} em JSON (saída estruturada).
- valor lido igual ao informado pelo especialista (ou sem valor informado): conferido = true (azul);
- valor diferente: conferido = false ("valor divergente"; vale o do comprovante, regra de 01/11);
- ilegível, tipo de arquivo que o Claude não lê, ou recusa: não grava nada e o arquivo fica na lista "ler_comprovantes"
  (pacote do servidor) para não ser enviado de novo; a coordenação lança o valor na coluna Pago.
Erro de conexão ou da API: tenta de novo na próxima leitura (até 3 vezes).

O comprovante tem dados pessoais: só o arquivo vai para a API, e só o resultado (valor, data, id) fica no banco.
Nada do conteúdo vai para o registro do servidor.
"""
from __future__ import annotations

import base64
import json
import logging
import re

from sqlalchemy.orm import Session

from . import banco_pagina as bp
from .dados import guardar, ler
from .tempo import agora

log = logging.getLogger("escritorio")

MODELO = "claude-opus-5-5"
LIMITE_POR_RODADA = 25        # arquivos por leitura de hora em hora (o que sobrar vai na próxima)
MAX_TENTATIVAS_COM_ERRO = 3   # erro de conexão/API: tenta de novo nas próximas leituras
TAMANHO_MAXIMO_IMAGEM = 5 * 1024 * 1024
TAMANHO_MAXIMO_PDF = 20 * 1024 * 1024
TIPOS_IMAGEM = {"image/jpeg", "image/png", "image/webp", "image/gif"}
REGISTRO = "ler_comprovantes"  # {id do arquivo no Drive: {em, resultado, tentativas}} - só o servidor lê

INSTRUCAO = (
    "Você confere comprovantes de pagamento da adesão de um associado da Exodus Benefícios (proteção veicular). "
    "O arquivo pode ser comprovante de Pix, boleto pago, print de pagamento no cartão de crédito ou recibo em papel da "
    "Exodus (dinheiro ou débito). Leia o arquivo e devolva:\n"
    "- legivel: true só se o valor pago aparece com clareza;\n"
    "- valor: o valor efetivamente pago, em reais, como número (ex.: 399.9); 0 se não for legível;\n"
    "- data: a data do pagamento no formato DD/MM/AAAA, ou \"\" se não aparecer;\n"
    "- id_transacao: o identificador da transação (ID/E2E do Pix, autenticação do boleto, NSU do cartão), ou \"\";\n"
    "- tipo: pix, boleto, cartao, recibo, outro, ou nao_e_comprovante (quando não é um comprovante de pagamento).\n"
    "Não invente nada: se houver dúvida sobre o valor, legivel = false."
)
ESQUEMA = {
    "type": "object",
    "properties": {
        "legivel": {"type": "boolean"},
        "valor": {"type": "number"},
        "data": {"type": "string"},
        "id_transacao": {"type": "string"},
        "tipo": {"type": "string", "enum": ["pix", "boleto", "cartao", "recibo", "outro", "nao_e_comprovante"]},
    },
    "required": ["legivel", "valor", "data", "id_transacao", "tipo"],
    "additionalProperties": False,
}


class LeituraErro(RuntimeError):
    """Erro de conexão ou da API (tenta de novo depois). O texto nunca tem dados do comprovante."""


class ChaveRecusada(LeituraErro):
    """A API recusou a chave: para a rodada inteira, sem contar tentativa para os arquivos."""


def cliente_claude(chave: str):
    import anthropic  # aqui dentro: só quem tem a chave carrega o SDK
    return anthropic.Anthropic(api_key=chave, max_retries=2, timeout=120.0)


def _bloco(conteudo: bytes, mime: str) -> dict | None:
    dados = base64.standard_b64encode(conteudo).decode()
    if mime in TIPOS_IMAGEM and len(conteudo) <= TAMANHO_MAXIMO_IMAGEM:
        return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": dados}}
    if mime == "application/pdf" and len(conteudo) <= TAMANHO_MAXIMO_PDF:
        return {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": dados}}
    return None


def ler_comprovante(cliente, conteudo: bytes, mime: str) -> dict | None:
    """O que o Claude leu no arquivo, ou None quando o arquivo não pode ser lido (tipo, tamanho ou recusa)."""
    bloco = _bloco(conteudo, mime)
    if bloco is None:
        return None
    import anthropic
    try:
        r = cliente.beta.messages.create(
            model=MODELO, max_tokens=16000,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": ESQUEMA}},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            messages=[{"role": "user", "content": [bloco, {"type": "text", "text": INSTRUCAO}]}],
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
        lido = json.loads(texto)
    except ValueError:
        raise LeituraErro("a resposta do Claude não veio em JSON") from None
    return lido if isinstance(lido, dict) else None


def _id_do_arquivo(url: str) -> str:
    m = re.search(r"/d/([A-Za-z0-9_-]{10,})", str(url or "")) or re.search(r"[?&]id=([A-Za-z0-9_-]{10,})",
                                                                            str(url or ""))
    return m.group(1) if m else ""


def _chave_compconf(c: dict) -> str:
    return f"{c.get('mes')}-{c.get('pl') or c.get('ch')}-{c.get('enviado')}"


def pendentes(db: Session, itens: list[dict], desde: str) -> list[dict]:
    """Comprovantes do Drive (do mês `desde` em diante) sem leitura na compconf e ainda não tentados; os mais novos
    primeiro."""
    feitos = {d["id"] for d in bp.listar(db, "compconf", limite=1_000_000)}
    tentados = ler(db, REGISTRO) or {}
    saida = []
    for c in itens:
        aid = _id_do_arquivo(c.get("url"))
        t = tentados.get(aid) or {}
        if not aid or str(c.get("mes") or "") < desde or _chave_compconf(c) in feitos:
            continue
        if t.get("resultado") and t["resultado"] != "erro":
            continue  # ilegível ou não suportado: fica para a coordenação
        if int(t.get("tentativas") or 0) >= MAX_TENTATIVAS_COM_ERRO:
            continue
        saida.append(c)
    return sorted(saida, key=lambda c: str(c.get("enviado") or ""), reverse=True)


def conferencia(lido: dict, informado) -> dict | None:
    """compconf a partir da leitura: {lido, conferido, ...}; None se não for legível."""
    if not lido.get("legivel") or lido.get("tipo") == "nao_e_comprovante":
        return None
    try:
        valor = round(float(lido.get("valor")), 2)
    except (TypeError, ValueError):
        return None
    if valor <= 0:
        return None
    conferido = informado in (None, "") or abs(float(informado) - valor) < 0.01
    return {"lido": valor, "conferido": conferido, "data": str(lido.get("data") or "")[:10],
            "id": str(lido.get("id_transacao") or "")[:120], "por": "claude", "em": agora().isoformat()}


def ler_valores(Sessao, google, claude, itens: list[dict], desde: str) -> dict:
    """Lê até LIMITE_POR_RODADA comprovantes pendentes e grava a compconf de cada um. Cada gravação é curta: a
    conexão do banco não fica presa enquanto o Drive e o Claude respondem."""
    from .fontes.google import GoogleErro
    with Sessao() as db:
        fila = pendentes(db, itens, desde)
    n = {"pendentes": len(fila), "lidos": 0, "divergentes": 0, "ilegiveis": 0, "erros": 0, "chave": ""}
    for c in fila[:LIMITE_POR_RODADA]:
        aid = _id_do_arquivo(c.get("url"))
        resultado, doc = "erro", None
        try:
            conteudo, mime = google.baixar_com_tipo(aid)
            lido = ler_comprovante(claude, conteudo, mime)
            doc = conferencia(lido, c.get("vi")) if lido is not None else None
            resultado = "lido" if doc else "ilegivel"
        except ChaveRecusada as e:
            n["chave"] = str(e)
            break
        except (GoogleErro, LeituraErro) as e:
            log.info("Leitura do comprovante pelo Claude: %s", e)
        with Sessao() as db:
            if doc is not None:
                bp._gravar(db, "compconf", _chave_compconf(c), doc, None)
            tentados = dict(ler(db, REGISTRO) or {})
            anterior = tentados.get(aid) or {}
            tentados[aid] = {"em": agora().isoformat(), "resultado": resultado,
                             "tentativas": int(anterior.get("tentativas") or 0) + 1}
            guardar(db, REGISTRO, tentados, "drive")
            db.commit()
        if resultado == "lido":
            n["lidos"] += 1
            n["divergentes"] += not doc["conferido"]
        elif resultado == "ilegivel":
            n["ilegiveis"] += 1
        else:
            n["erros"] += 1
    return n
