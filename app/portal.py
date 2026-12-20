"""Portal Comercial dentro do escritório (pedido do Rafael, 20/12).

O portal é a página que o Rafael mantém no Claude (artefato "Portal Comercial - Exodus Benefícios"). Ela tem nomes da
equipe, então não entra no repositório (público): o administrador baixa o arquivo do Claude e envia pelo painel
(Painel > Atualizações > "Portal Comercial"). Cada arquivo fica num pacote "portal:<nome>" (origem "painel", que a
importação do sistema atual não apaga). O .html vira sempre "index.html"; os outros (o PDF do regulamento, imagens)
ficam com o próprio nome, para os links da página continuarem funcionando em /portal/<nome>.
"""
from __future__ import annotations

import base64
import re

from sqlalchemy import delete
from sqlalchemy.orm import Session

from .dados import chaves, guardar, ler
from .db import Pacote, Pessoa
from .servicos import ErroRegra
from .tempo import agora

PREFIXO = "portal:"
INDICE = "index.html"
LIMITE_BYTES = 20 * 1024 * 1024  # o portal tem as imagens do curso dentro do HTML
NOME_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
TIPOS = {
    "html": "text/html; charset=utf-8", "htm": "text/html; charset=utf-8", "pdf": "application/pdf",
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif",
}  # SVG fica de fora: pode ter script dentro


def _nome_guardado(nome: str) -> str:
    nome = (nome or "").strip().rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    ext = nome.rsplit(".", 1)[-1].lower() if "." in nome else ""
    if ext not in TIPOS:
        raise ErroRegra(f'"{nome or "sem nome"}": envie o .html do portal (e, se quiser, PDF ou imagens).')
    if ext in ("html", "htm"):
        return INDICE
    nome = re.sub(r"\s+", "-", nome)
    if not NOME_VALIDO.match(nome):
        raise ErroRegra(f'"{nome}": use só letras, números, ponto, hífen e sublinhado no nome do arquivo.')
    return nome


def guardar_arquivos(db: Session, arquivos: list[dict], quem: Pessoa, substituir: bool = False) -> dict:
    """arquivos: [{nome, arquivo (base64)}]. substituir=True apaga antes os arquivos que não vieram agora."""
    if not arquivos:
        raise ErroRegra("Escolha o arquivo do portal.")
    prontos: dict[str, tuple[bytes, str]] = {}
    for a in arquivos:
        nome = _nome_guardado(str(a.get("nome") or ""))
        try:
            conteudo = base64.b64decode(str(a.get("arquivo") or ""), validate=True)
        except ValueError:
            raise ErroRegra(f'"{a.get("nome")}": arquivo inválido.') from None
        if not conteudo:
            raise ErroRegra(f'"{a.get("nome")}" está vazio.')
        if len(conteudo) > LIMITE_BYTES:
            raise ErroRegra(f'"{a.get("nome")}" passa de 20 MB.')
        if nome == INDICE:
            try:
                conteudo.decode("utf-8")
            except UnicodeDecodeError:
                raise ErroRegra("O .html do portal precisa estar em UTF-8 (o arquivo baixado do Claude já vem assim).") from None
        prontos[nome] = (conteudo, TIPOS[nome.rsplit(".", 1)[-1].lower()])
    if substituir:
        db.execute(delete(Pacote).where(Pacote.chave.like(PREFIXO + "%"),
                                        Pacote.chave.notin_([PREFIXO + n for n in prontos])))
    em = agora().isoformat()
    for nome, (conteudo, tipo) in prontos.items():
        guardar(db, PREFIXO + nome, {"tipo": tipo, "b64": base64.b64encode(conteudo).decode(), "bytes": len(conteudo),
                                     "em": em, "por": quem.nome}, "painel")
    db.commit()
    return {"ok": True, **situacao(db)}


def situacao(db: Session) -> dict:
    arquivos = []
    for chave in chaves(db, PREFIXO):
        d = ler(db, chave) or {}
        arquivos.append({"nome": chave[len(PREFIXO):], "bytes": d.get("bytes", 0), "em": d.get("em"), "por": d.get("por")})
    return {"arquivos": arquivos, "tem_portal": any(a["nome"] == INDICE for a in arquivos)}


# Colocado no começo da página do portal ao servir (o arquivo guardado não muda). No Claude, a página pode guardar
# anotações com window.storage; aqui ele passa a usar o localStorage do navegador da pessoa. Dentro do quadro do
# escritório, link para outro site (vídeos, Drive, manual) abre em outra aba, senão o site recusaria abrir no quadro.
AJUSTE = """<script>(function(){
if(!window.storage){var P='portal:',ls=window.localStorage;window.storage={
get:function(k){var v=ls.getItem(P+k);return Promise.resolve(v===null?null:{key:k,value:v});},
set:function(k,v){ls.setItem(P+k,String(v));return Promise.resolve({key:k,value:String(v)});},
delete:function(k){ls.removeItem(P+k);return Promise.resolve({key:k,deleted:true});},
list:function(p){var ks=[];for(var i=0;i<ls.length;i++){var k=ls.key(i);if(k.indexOf(P+(p||''))===0)ks.push(k.slice(P.length));}return Promise.resolve({keys:ks});}};}
document.addEventListener('click',function(e){var a=e.target&&e.target.closest&&e.target.closest('a[href]');
if(a&&/^https?:$/.test(a.protocol)&&a.origin!==location.origin&&!a.target){a.target='_blank';a.rel='noopener';}},true);
})();</script>"""


def com_ajuste(html: bytes) -> bytes:
    texto = html.decode("utf-8")
    m = re.search(r"<head[^>]*>", texto, re.IGNORECASE)
    pos = m.end() if m else 0
    return (texto[:pos] + AJUSTE + texto[pos:]).encode("utf-8")


def arquivo(db: Session, nome: str) -> tuple[bytes, str] | None:
    if nome != INDICE and not NOME_VALIDO.match(nome or ""):
        return None
    d = ler(db, PREFIXO + nome)
    if not isinstance(d, dict) or "b64" not in d:
        return None
    conteudo = base64.b64decode(d["b64"])
    return (com_ajuste(conteudo) if nome == INDICE else conteudo), d.get("tipo") or "application/octet-stream"
