"""Peças usadas pelas rotas: banco, pessoa logada e proteções."""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .config import TIPOS_SEM_DADOS, Config
from .db import Pessoa
from .hosts import nome_do_host
from .servicos import pode_ver_painel


def config(request: Request) -> Config:
    return request.app.state.cfg


def banco(request: Request):
    db: Session = request.app.state.Sessao()
    try:
        yield db
    finally:
        db.close()


def pessoa_real(request: Request, db: Session = Depends(banco)) -> Pessoa | None:
    """Quem entrou de verdade. Confere no banco a cada pedido: quem for bloqueado sai na hora."""
    pid = request.session.get("pid")
    if not pid:
        return None
    p = db.get(Pessoa, pid)
    if p is None or p.situacao != "ativo":
        request.session.clear()
        return None
    return p


def pessoa_logada(request: Request, db: Session = Depends(banco),
                  real: Pessoa | None = Depends(pessoa_real)) -> Pessoa | None:
    """A pessoa de quem a página mostra os dados. No "ver como" (06/12) o administrador vê a página como um liderado:
    as rotas da página recebem o liderado, e request.state.vendo_como guarda o administrador. Só vale enquanto quem
    entrou pode abrir o painel e o liderado continua ativo; senão o "ver como" acaba sozinho."""
    request.state.vendo_como = None
    como = request.session.get("como")
    if real is None or not como:
        return real
    alvo = db.get(Pessoa, como)
    if not pode_ver_painel(real, config(request)) or alvo is None or alvo.situacao != "ativo" or alvo.id == real.id:
        request.session.pop("como", None)
        return real
    request.state.vendo_como = real
    return alvo


def exige_pessoa(p: Pessoa | None = Depends(pessoa_logada)) -> Pessoa:
    if p is None:
        raise HTTPException(401, "Entre com o Google para continuar.")
    return p


def exige_pessoa_com_dados(p: Pessoa = Depends(exige_pessoa)) -> Pessoa:
    """Rotas com dados de associados ou da equipe (marcações, prints, listas): o marketing (31/12) não entra."""
    if p.tipo in TIPOS_SEM_DADOS:
        raise HTTPException(403, "Este acesso não vê os dados dos associados.")
    return p


def exige_painel(request: Request, p: Pessoa | None = Depends(pessoa_real)) -> Pessoa:
    """O painel olha sempre quem entrou de verdade (no "ver como" o painel continua sendo do administrador)."""
    if p is None:
        raise HTTPException(401, "Entre com o Google para continuar.")
    if not pode_ver_painel(p, config(request)):
        raise HTTPException(403, "Só o administrador abre o painel.")
    return p


def so_leitura(request: Request, p: Pessoa = Depends(exige_pessoa)) -> None:
    """No "ver como" a página é só para olhar: nada é gravado em nome do liderado."""
    if getattr(request.state, "vendo_como", None) is not None:
        raise HTTPException(403, "Você está vendo a página como outra pessoa: só para olhar, nada é gravado.")


def vendo_como(request: Request) -> Pessoa | None:
    return getattr(request.state, "vendo_como", None)


def exige_json(request: Request) -> None:
    """Proteção contra envio de outro site: o pedido tem de ser JSON e vir do mesmo endereço."""
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(415, "Envie os dados em JSON.")
    origem = request.headers.get("origin")
    if origem and nome_do_host(urlsplit(origem).netloc) != nome_do_host(request.headers.get("host")):
        raise HTTPException(403, "Pedido de outro endereço recusado.")


def ip_do_cliente(request: Request) -> str | None:
    return request.client.host if request.client else None
