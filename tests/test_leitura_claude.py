"""Leitura do valor dos comprovantes pelo Claude (03/12). Claude e Drive simulados: nada sai da máquina; dados inventados."""
from __future__ import annotations

import json
from types import SimpleNamespace

import httpx2
import pytest

import app.comprovantes as cp
import app.leitura_claude as lc
from app import banco_pagina as bp
from app.dados import ler

from .test_comprovantes import CFG, PASTAS, _pacotes, arq, desc

PNG = b"\x89PNG\r\n\x1a\nimagem-inventada"


class DriveComArquivos:
    """O Drive simulado dos testes de comprovantes, que também entrega o conteúdo dos arquivos."""

    def __init__(self, arquivos, tipo="image/png", erro_no_download=False):
        self.arquivos, self.tipo, self.erro = arquivos, tipo, erro_no_download
        self.baixados: list[str] = []

    def __call__(self, pedido: httpx2.Request) -> httpx2.Response:
        if pedido.url.host == "oauth2.googleapis.com":
            return httpx2.Response(200, json={"access_token": "acesso-inventado", "expires_in": 3600})
        if pedido.url.params.get("alt") == "media":
            self.baixados.append(pedido.url.path.rsplit("/", 1)[1])
            if self.erro:
                return httpx2.Response(500)
            return httpx2.Response(200, content=PNG, headers={"Content-Type": self.tipo})
        if "fullText contains 'placa'" in pedido.url.params.get("q", ""):
            return httpx2.Response(200, json={"files": self.arquivos})
        return httpx2.Response(200, json={"files": PASTAS})

    def cliente(self):
        return httpx2.Client(transport=httpx2.MockTransport(self))


class ClaudeFalso:
    """Responde como a API: um bloco de texto com o JSON da saída estruturada."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos: list[dict] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **pedido):
        self.pedidos.append(pedido)
        r = self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]
        if isinstance(r, Exception):
            raise r
        if r == "recusa":
            return SimpleNamespace(stop_reason="refusal", content=[])
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(r))])


def lido(valor, legivel=True, tipo="pix"):
    return {"legivel": legivel, "valor": valor, "data": "10/11/2026", "id_transacao": "E000INVENTADO", "tipo": tipo}


def test_regra_da_conferencia():
    assert lc.conferencia(lido(150.0), 150.0)["conferido"] is True
    doc = lc.conferencia(lido(155.5), 150.0)
    assert doc["conferido"] is False and doc["lido"] == 155.5  # vale o do comprovante; o card mostra "divergente"
    assert lc.conferencia(lido(99.9), None)["conferido"] is True  # sem valor informado
    assert lc.conferencia(lido(0, legivel=False), 150.0) is None
    assert lc.conferencia(lido(150.0, tipo="nao_e_comprovante"), 150.0) is None


def test_leitura_de_hora_em_hora_le_o_valor_e_deixa_o_card_azul(app, db):
    _pacotes(db)
    arquivos = [arq(1, desc(valor="150,00")),
                arq(3, desc(placa="", chassi="CHASSIINVENTADO01", valor="120,00",
                            enviado="2026-11-11T09:00:00.000Z"), criado="2026-11-11T09:00:00.000Z")]
    drive = DriveComArquivos(arquivos)
    claude = ClaudeFalso(lido(125.0), lido(150.0))  # o mais novo (o do chassi) é lido primeiro
    r = cp.atualizar_comprovantes(app.state.Sessao, CFG, http=drive.cliente(), claude=claude)
    assert r["ok"] is True, r
    assert "Valor lido pelo Claude: 2 comprovante(s) (1 com valor diferente do informado)" in r["mensagem"]
    # o pedido: imagem + instrução, saída estruturada, modelo atual, sem dado do registro no texto
    p = claude.pedidos[1]
    assert p["model"] == "claude-opus-5-5" and p["output_config"]["format"]["type"] == "json_schema"
    assert p["messages"][0]["content"][0]["type"] == "image" and p["fallbacks"] == "default"
    assert "Associado Inventado" not in json.dumps(p["messages"][0]["content"][1])
    db.expire_all()
    conf = {d["id"]: d["data"] for d in bp.listar(db, "compconf")}
    assert conf["2026-11-ABC1D23-2026-11-10T12:00:00.000Z"]["conferido"] is True
    assert conf["2026-11-CHASSIINVENTADO01-2026-11-11T09:00:00.000Z"] == {
        "lido": 125.0, "conferido": False, "data": "10/11/2026", "id": "E000INVENTADO", "por": "claude",
        "em": conf["2026-11-CHASSIINVENTADO01-2026-11-11T09:00:00.000Z"]["em"]}
    placa, chassi, _set = ler(db, "all")["ades"]
    assert placa["cp"]["vc"] is True and placa["cp"]["v"] == 150.0       # azul
    assert chassi["cp"]["vc"] is False and chassi["cp"]["v"] == 125.0    # divergente: vale o lido
    # a próxima leitura não manda de novo os mesmos arquivos
    r = cp.atualizar_comprovantes(app.state.Sessao, CFG, http=drive.cliente(), claude=claude)
    assert len(claude.pedidos) == 2 and "Valor lido pelo Claude: 0 comprovante(s)" in r["mensagem"]


def test_ilegivel_recusa_tipo_e_erro(app, db):
    _pacotes(db)
    arquivos = [arq(n, desc(placa=f"ABC1D{n:02d}", enviado=f"2026-11-1{n}T12:00:00.000Z")) for n in range(1, 4)]
    claude = ClaudeFalso(lido(0, legivel=False), "recusa", lc.LeituraErro("a API do Claude não respondeu (Timeout)"))
    r = cp.atualizar_comprovantes(app.state.Sessao, CFG, http=DriveComArquivos(arquivos).cliente(), claude=claude)
    assert "0 comprovante(s)" in r["mensagem"] and "2 ilegível(is)" in r["mensagem"] and "1 com erro" in r["mensagem"]
    db.expire_all()
    assert bp.listar(db, "compconf") == []
    tentados = ler(db, lc.REGISTRO)
    assert sorted(t["resultado"] for t in tentados.values()) == ["erro", "ilegivel", "ilegivel"]
    # na próxima: só o que deu erro vai de novo (ilegível fica para a coordenação)
    claude2 = ClaudeFalso(lido(150.0))
    cp.atualizar_comprovantes(app.state.Sessao, CFG, http=DriveComArquivos(arquivos).cliente(), claude=claude2)
    assert len(claude2.pedidos) == 1
    # tipo de arquivo que o Claude não lê (ex.: HEIC do iPhone): nem chama a API
    claude3 = ClaudeFalso(lido(150.0))
    novo = [arq(9, desc(placa="ABC1D09", enviado="2026-11-19T12:00:00.000Z"))]
    cp.atualizar_comprovantes(app.state.Sessao, CFG, http=DriveComArquivos(novo, tipo="image/heic").cliente(),
                              claude=claude3)
    assert claude3.pedidos == [] and ler(db, lc.REGISTRO)["arquivo-inventado-09"]["resultado"] == "ilegivel"


def test_chave_recusada_para_a_rodada_e_avisa(app, db, monkeypatch):
    _pacotes(db)
    arquivos = [arq(n, desc(placa=f"ABC1D{n:02d}", enviado=f"2026-11-1{n}T12:00:00.000Z")) for n in range(1, 4)]
    claude = ClaudeFalso(lc.ChaveRecusada("a API do Claude recusou a chave (código 401): confira ANTHROPIC_API_KEY "
                                          "no Render"))
    r = cp.atualizar_comprovantes(app.state.Sessao, CFG, http=DriveComArquivos(arquivos).cliente(), claude=claude)
    assert r["ok"] is True and "Atenção: a API do Claude recusou a chave" in r["mensagem"]
    assert len(claude.pedidos) == 1 and ler(db, lc.REGISTRO) is None  # nada contado como tentativa


def test_limite_por_rodada_e_mais_novos_primeiro(app, db, monkeypatch):
    _pacotes(db)
    monkeypatch.setattr(lc, "LIMITE_POR_RODADA", 2)
    arquivos = [arq(n, desc(placa=f"ABC1D{n:02d}", enviado=f"2026-11-1{n}T12:00:00.000Z")) for n in range(1, 6)]
    drive = DriveComArquivos(arquivos)
    r = cp.atualizar_comprovantes(app.state.Sessao, CFG, http=drive.cliente(), claude=ClaudeFalso(lido(150.0)))
    assert drive.baixados == ["arquivo-inventado-05", "arquivo-inventado-04"] and "3 na fila" in r["mensagem"]


def test_erros_da_api_viram_mensagem_sem_dados():
    import anthropic
    pedido = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")

    class Falha:
        def __init__(self, erro):
            self.beta = SimpleNamespace(messages=SimpleNamespace(create=lambda **k: (_ for _ in ()).throw(erro)))

    erro401 = anthropic.AuthenticationError("x", response=httpx2.Response(401, request=pedido), body=None)
    with pytest.raises(lc.ChaveRecusada):
        lc.ler_comprovante(Falha(erro401), PNG, "image/png")
    erro529 = anthropic.InternalServerError("dados", response=httpx2.Response(529, request=pedido), body=None)
    with pytest.raises(lc.LeituraErro, match="código 529") as e:
        lc.ler_comprovante(Falha(erro529), PNG, "image/png")
    assert "dados" not in str(e.value)
    assert lc.ler_comprovante(Falha(erro529), b"x" * (6 * 1024 * 1024), "image/png") is None  # imagem grande demais
    assert lc._bloco(b"%PDF-1.4", "application/pdf")["type"] == "document"


def test_sem_chave_o_passo_do_claude_nem_roda(app, db, monkeypatch):
    _pacotes(db)
    monkeypatch.setattr(lc, "ler_valores", lambda *a, **k: pytest.fail("não devia chamar o Claude"))
    r = cp.atualizar_comprovantes(app.state.Sessao, CFG, http=DriveComArquivos([arq(1, desc())]).cliente())
    assert r["ok"] is True and "Claude" not in r["mensagem"]
