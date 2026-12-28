"""API do painel do administrador: Cadastros, Links de cadastro e Acessos."""
from __future__ import annotations

import base64

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from .atualizacoes import painel as painel_de_atualizacoes
from .atualizacoes import retirar_pausa_do_sga, testar_drive, testar_powercrm, testar_sga
from .busca.completa import motivo_para_nao_rodar, rodar_em_segundo_plano
from .busca.conferir import conferir_veiculo
from .comprovantes import atualizar_comprovantes
from .prints import atualizar_prints
from . import portal
from .meta_batida import aplicar_meta_batida
from .reativacao import guardar_lista
from .cadastro import MODELO_PLANILHA, criar_pre_cadastro, importar_planilha, planilha_de_cadastros
from .config import EQUIPES, SITUACOES, TIPOS
from .dados import gravar_sem_sga, importar_sistema_atual, ligar_especialista, lista_sem_sga, resumo_da_importacao
from .db import Pessoa
from .dependencias import banco, config, exige_json, exige_painel
from .servicos import (atualizar_pessoa, data_do_filtro, excluir_pessoa, lideres, limpar_espacos, pessoa_para_json,
                       relatorio_acessos, so_numeros)

rotas_admin = APIRouter(prefix="/api/admin", dependencies=[Depends(exige_painel)])


class CorpoPessoa(BaseModel):
    nome: str | None = None
    tipo: str | None = None
    equipe: str | None = None
    lider_id: int | None = None
    situacao: str | None = None
    cpf: str | None = None
    whatsapp: str | None = None
    email: str | None = None


class CorpoPessoaNova(BaseModel):
    nome: str
    tipo: str
    cpf: str
    equipe: str | None = None
    lider_id: int | None = None
    whatsapp: str | None = None
    email: str | None = None


class CorpoPlanilha(BaseModel):
    texto: str


class CorpoListaReativacao(BaseModel):
    arquivo: str  # a planilha em base64
    mes: str      # AAAA-MM


class ArquivoPortal(BaseModel):
    nome: str
    arquivo: str  # base64


class CorpoPortal(BaseModel):
    arquivos: list[ArquivoPortal]
    substituir: bool = False  # apaga os arquivos do portal que não vieram agora


class CorpoVerComo(BaseModel):
    pessoa_id: int


class CorpoLigar(BaseModel):
    pessoa_id: int
    especialista: str = ""  # vazio desliga


class CorpoSemSGA(BaseModel):
    nome: str
    equipe: str
    retirar: bool = False


class CorpoMetaBatida(BaseModel):
    arquivo: str  # a planilha .xlsx em base64
    mes: str      # AAAA-MM
    gravar: bool = False


class CorpoConferir(BaseModel):
    busca: str
    data: str | None = None  # data do contrato (opcional): procura na listagem do dia se a ficha não vier


@rotas_admin.get("/opcoes")
def opcoes(db: Session = Depends(banco)):
    return {"tipos": [{"id": k, "nome": v} for k, v in TIPOS.items()], "equipes": list(EQUIPES),
            "situacoes": list(SITUACOES), "lideres": lideres(db)}


@rotas_admin.get("/pessoas")
def listar_pessoas(situacao: str | None = None, q: str | None = None, db: Session = Depends(banco)):
    consulta = select(Pessoa)
    if situacao in SITUACOES:
        consulta = consulta.where(Pessoa.situacao == situacao)
    elif situacao == "aguardando":  # cadastrado pela coordenação e ainda não entrou com o Google
        consulta = consulta.where(Pessoa.vinculado_em.is_(None), Pessoa.situacao != "bloqueado")
    elif situacao == "acessou":  # já entrou pelo menos uma vez com o Google (pedido do Rafael, 26/11)
        consulta = consulta.where(Pessoa.vinculado_em.is_not(None))
    ordem = case((Pessoa.situacao == "pendente", 0), (Pessoa.situacao == "ativo", 1), else_=2)
    pessoas = db.scalars(consulta.order_by(ordem, Pessoa.nome)).all()
    termo = limpar_espacos(q).lower()
    if termo:
        numeros = so_numeros(termo)
        pessoas = [p for p in pessoas
                   if termo in " ".join(filter(None, [p.nome, p.email, p.equipe,
                                                      TIPOS.get(p.tipo)])).lower()
                   or (len(numeros) >= 4 and numeros in (p.cpf or "") + " " + (p.whatsapp or ""))]
    return {"pessoas": [pessoa_para_json(p) for p in pessoas]}


@rotas_admin.post("/pessoas", dependencies=[Depends(exige_json)])
def nova_pessoa(corpo: CorpoPessoaNova, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """Cadastro feito pela coordenação. A pessoa só ganha acesso quando abrir o link do tipo dela."""
    p = criar_pre_cadastro(db, corpo.model_dump(), db.get(Pessoa, quem.id))
    return {"pessoa": pessoa_para_json(p)}


@rotas_admin.post("/importar", dependencies=[Depends(exige_json)])
def importar(corpo: CorpoPlanilha, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    return importar_planilha(db, corpo.texto, db.get(Pessoa, quem.id))


@rotas_admin.get("/cadastros.csv")
def baixar_cadastros(db: Session = Depends(banco)):
    """Todos os cadastros numa planilha (abre no Excel), com o telefone e o e-mail do primeiro acesso."""
    return Response(planilha_de_cadastros(db), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="cadastros-escritorio.csv"'})


@rotas_admin.get("/modelo-planilha.csv")
def modelo_planilha():
    return Response(MODELO_PLANILHA, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="modelo-cadastro-escritorio.csv"'})


@rotas_admin.patch("/pessoas/{pessoa_id}", dependencies=[Depends(exige_json)])
def editar_pessoa(pessoa_id: int, corpo: CorpoPessoa, request: Request, db: Session = Depends(banco),
                  quem: Pessoa = Depends(exige_painel)):
    alvo = db.get(Pessoa, pessoa_id)
    if alvo is None:
        raise HTTPException(404, "Cadastro não encontrado.")
    quem = db.get(Pessoa, quem.id)
    alvo = atualizar_pessoa(db, alvo, corpo.model_dump(exclude_unset=True), quem, config(request))
    return {"pessoa": pessoa_para_json(alvo)}


@rotas_admin.post("/pessoas/{pessoa_id}/excluir", dependencies=[Depends(exige_json)])
def excluir(pessoa_id: int, request: Request, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    alvo = db.get(Pessoa, pessoa_id)
    if alvo is None:
        raise HTTPException(404, "Cadastro não encontrado.")
    excluir_pessoa(db, alvo, db.get(Pessoa, quem.id), config(request))
    return {"ok": True}


@rotas_admin.get("/importacao")
def ver_importacao(db: Session = Depends(banco)):
    return resumo_da_importacao(db)


@rotas_admin.post("/importar-sistema-atual", dependencies=[Depends(exige_json)])
async def importar_do_sistema_atual(request: Request, db: Session = Depends(banco),
                                    quem: Pessoa = Depends(exige_painel)):
    """Recebe o arquivo exportacao_escritorio.json (gerado pelo Claude que tem o Kit) e guarda no banco."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador importa os dados do sistema atual.")
    try:
        exp = await request.json()
    except ValueError:
        raise HTTPException(400, "O arquivo não é um JSON válido.") from None
    return importar_sistema_atual(db, exp)


@rotas_admin.post("/reativacao/lista", dependencies=[Depends(exige_json)])
def lista_de_reativacao(corpo: CorpoListaReativacao, db: Session = Depends(banco),
                        quem: Pessoa = Depends(exige_painel)):
    """A lista de reativação do mês (planilha "Recuperados" do SGA). Só o administrador envia."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador envia a lista de reativação.")
    try:
        conteudo = base64.b64decode(corpo.arquivo, validate=True)
    except ValueError:
        raise HTTPException(400, "Arquivo inválido.") from None
    return guardar_lista(db, corpo.mes, conteudo, quem)


@rotas_admin.get("/portal")
def ver_portal(db: Session = Depends(banco)):
    """Arquivos do Portal Comercial guardados no escritório."""
    return portal.situacao(db)


@rotas_admin.post("/portal", dependencies=[Depends(exige_json)])
def enviar_portal(corpo: CorpoPortal, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """O Portal Comercial baixado do Claude (o .html e, se tiver, o PDF). Só o administrador envia."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador envia o Portal Comercial.")
    return portal.guardar_arquivos(db, [a.model_dump() for a in corpo.arquivos], quem, corpo.substituir)


@rotas_admin.post("/ligar-especialista", dependencies=[Depends(exige_json)])
def ligar(corpo: CorpoLigar, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """Liga o cadastro ao especialista do sistema atual quando o nome não bate (só o administrador)."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador liga cadastros aos dados.")
    return ligar_especialista(db, corpo.pessoa_id, corpo.especialista, quem)


@rotas_admin.get("/sem-sga")
def ver_sem_sga(db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """Especialistas sem SGA (28/12; só o administrador)."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador vê a lista de especialistas sem SGA.")
    return lista_sem_sga(db)


@rotas_admin.post("/sem-sga", dependencies=[Depends(exige_json)])
def mudar_sem_sga(corpo: CorpoSemSGA, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """Põe ou tira um especialista da lista: as adesões dele no Power CRM ficam no nome dele (só o administrador)."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador muda a lista de especialistas sem SGA.")
    return gravar_sem_sga(db, corpo.nome, corpo.equipe, corpo.retirar)


@rotas_admin.get("/atualizacoes")
def ver_atualizacoes(request: Request, db: Session = Depends(banco)):
    r = painel_de_atualizacoes(db)
    cfg = config(request)
    r["busca_automatica"] = cfg.busca_automatica
    r["comprovantes_automatico"] = bool(cfg.busca_automatica and cfg.google_service_account_json
                                        and cfg.drive_pasta_comprovantes)
    r["prints_automatico"] = bool(cfg.busca_automatica and cfg.google_service_account_json
                                  and cfg.drive_pasta_reativacao)
    return r


@rotas_admin.post("/atualizacoes/retirar-pausa", dependencies=[Depends(exige_json)])
def retirar_pausa(db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """Tira a pausa do SGA (só o administrador; ex.: alarme falso com o sistema atual funcionando)."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador tira a pausa do SGA.")
    return retirar_pausa_do_sga(db, quem.nome)


@rotas_admin.post("/atualizacoes/busca", dependencies=[Depends(exige_json)])
def rodar_busca_agora(request: Request, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """Busca completa fora do horário (só o administrador). Roda em segundo plano; o resultado vai para o histórico."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador roda a busca completa.")
    cfg = config(request)
    motivo = motivo_para_nao_rodar(db, cfg)
    if motivo is not None:
        return {"ok": False, "mensagem": motivo}
    rodar_em_segundo_plano(request.app.state.Sessao, cfg, tipo="manual", pessoa_id=quem.id)
    return {"ok": True, "mensagem": "Busca iniciada. Leva alguns minutos; o resultado aparece no histórico abaixo."}


@rotas_admin.post("/atualizacoes/comprovantes", dependencies=[Depends(exige_json)])
def ler_comprovantes_agora(request: Request, quem: Pessoa = Depends(exige_painel)):
    """Lê os comprovantes do Drive fora do horário (só o administrador). Só o Drive: leva poucos segundos."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador lê os comprovantes fora do horário.")
    return atualizar_comprovantes(request.app.state.Sessao, config(request), pessoa_id=quem.id)


@rotas_admin.post("/atualizacoes/prints", dependencies=[Depends(exige_json)])
def ler_prints_agora(request: Request, quem: Pessoa = Depends(exige_painel)):
    """Lê os prints de reativação do Drive fora do horário (só o administrador). Só o Drive."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador lê os prints fora do horário.")
    return atualizar_prints(request.app.state.Sessao, config(request), pessoa_id=quem.id)


@rotas_admin.post("/conferir-veiculo", dependencies=[Depends(exige_json)])
def conferir(corpo: CorpoConferir, request: Request, db: Session = Depends(banco),
             quem: Pessoa = Depends(exige_painel)):
    """Por que uma adesão não aparece no card de comprovantes (só o administrador; poucas chamadas ao SGA)."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador confere veículos no SGA.")
    return conferir_veiculo(db, config(request), corpo.busca, data=corpo.data, pessoa_id=quem.id,
                            http=getattr(request.app.state, "http_sga", None))  # http_sga: só nos testes


@rotas_admin.post("/meta-batida", dependencies=[Depends(exige_json)])
def meta_batida(corpo: CorpoMetaBatida, db: Session = Depends(banco), quem: Pessoa = Depends(exige_painel)):
    """Rastreador não cobrado nos veículos dos dias de meta batida (só o administrador). gravar=False só confere."""
    if quem.tipo != "admin":
        raise HTTPException(403, "Só o administrador libera o rastreador por meta batida.")
    try:
        conteudo = base64.b64decode(corpo.arquivo, validate=True)
    except ValueError:
        raise HTTPException(400, "Arquivo inválido.") from None
    return aplicar_meta_batida(db, conteudo, corpo.mes, quem, corpo.gravar)


@rotas_admin.post("/atualizacoes/testar", dependencies=[Depends(exige_json)])
def testar_conexoes(request: Request, db: Session = Depends(banco)):
    """Testa SGA (só o login), Power CRM (1 página) e Google (pastas e planilha). Respeita a trava do SGA."""
    cfg = config(request)
    return {"sga": testar_sga(db, cfg), "powercrm": testar_powercrm(db, cfg), "drive": testar_drive(db, cfg)}


@rotas_admin.get("/acessos")
def acessos(pessoa_id: int | None = None, equipe: str | None = None, de: str | None = None,
            ate: str | None = None, db: Session = Depends(banco)):
    return relatorio_acessos(db, pessoa_id=pessoa_id, equipe=equipe or None, de=data_do_filtro(de),
                             ate=data_do_filtro(ate))


# ---------------------------------------------------------------- "ver como" (06/12)

@rotas_admin.post("/ver-como", dependencies=[Depends(exige_json)])
def ver_como(corpo: CorpoVerComo, request: Request, db: Session = Depends(banco)):
    """O administrador abre a página dos cards como um liderado a vê (só para olhar: nada é gravado, sem os links de
    anexar). Fica até Sair do "ver como" ou sair do escritório."""
    alvo = db.get(Pessoa, corpo.pessoa_id)
    if alvo is None or alvo.situacao != "ativo":
        raise HTTPException(400, "Só dá para ver como uma pessoa com acesso ativo.")
    if alvo.id == request.session.get("pid"):
        raise HTTPException(400, "Essa é a sua própria conta.")
    request.session["como"] = alvo.id
    return {"ok": True, "nome": alvo.nome, "ir": "/escritorio"}


@rotas_admin.post("/ver-como/sair", dependencies=[Depends(exige_json)])
def sair_do_ver_como(request: Request):
    request.session.pop("como", None)
    return {"ok": True}
