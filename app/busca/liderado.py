"""Adesão no nome do LÍDER no SGA, mas vendida por um LIDERADO (afiliado no Power CRM) -> conta para o liderado.

Regra do Rafael (09/11/2026), porta do `kit/liderado_pc.py` do sistema atual (regras intactas). Exemplo: um liderado da
equipe Elim fez 5 adesões em out/26; 2 foram cadastradas no SGA no nome do líder.

Roda depois do script adaptado (app/busca/retorno.py), sobre os pacotes que ele devolveu:
- muda `ades[].esp` para o liderado e guarda o nome do SGA em `esp_sga` (idempotente: adesão com `esp_sga` não muda de novo);
- acerta as séries `<equipe>|propria`, `<equipe>|liderados` e `<equipe>|lid:<NOME>` (ad e va) e o `vesp` da equipe, no
  pacote geral ("all") e no da equipe ("t:<EQUIPE>");
- o pacote do próprio liderado ("e:<NOME>") recebe as adesões movidas e a série "ALL|equipe";
- toda série fica com `base[]` (série sem base travou o painel dos líderes em 09/11).
O total da equipe não muda. Vale a partir de set/26.
Com menos de 100 cotações do Power CRM (16/11: erro 500 que devolveu 0 cotações), para sem gravar nada (ErroBusca), como o
script atual ("página não alterada"). O script adaptado já para antes, com a mesma conta; aqui fica a mesma trava.

De onde vem o liderado: das cotações do Power CRM que o script já leu (venda concretizada, não arquivada, `nameAffiliate`).
Se o Power CRM falhou nesta busca, vale o que a busca anterior já tinha movido (`esp_sga` no pacote "all" anterior), para a
regra não sumir dos líderes por uma falha do Power CRM.
"""
from __future__ import annotations

import re
from typing import Any

from ..dados import N
from .entrada import ErroBusca

DESDE = "2026-09"
PART = {"DE", "DA", "DO", "DOS", "DAS", "E", "DI", "DU"}
CAMPOS = ("ad", "va", "rt", "rv")


def pl_(s) -> str:
    return re.sub(r"[^A-Z0-9]", "", N(s))


def UK(s) -> str:
    return " ".join([w for w in N(s).split() if w not in PART][:2])


def tc(s) -> str:
    return " ".join(w.capitalize() if (w.lower() not in {"de", "da", "do", "dos", "das", "e"}) else w.lower()
                    for w in str(s or "").strip().split())


def zeros(n: int) -> list[int]:
    return [0] * n


def afiliados(cotacoes: list | None) -> dict[str, str]:
    """placa/chassi -> afiliado (liderado) das vendas concretizadas no Power CRM."""
    af: dict[str, str] = {}
    for q in cotacoes or []:
        if str(q.get("cardStatus")) != "5" or str(q.get("isShelved") or "N").upper() == "S":
            continue
        nome = re.sub(r"\s+SGA$", "", str(q.get("nameAffiliate") or "").strip(), flags=re.I)
        if not nome:
            continue
        for k in (pl_(q.get("vehiclePlates")), pl_(q.get("vehicleChassi"))):
            if k:
                af[k] = nome
    return af


def movidas_antes(old: dict | None) -> dict[tuple, str]:
    """(mês, placa ou chassi, nome no SGA) -> liderado, das adesões que a busca anterior já tinha movido."""
    r: dict[tuple, str] = {}
    for a in (old or {}).get("ades") or []:
        if a.get("esp_sga") and a.get("esp"):
            r[(a.get("m"), pl_(a.get("pl")) or pl_(a.get("ch")), N(a["esp_sga"]))] = a["esp"]
    return r


def _nome_lid(af: str, t: str, o: dict, especialistas: list[dict], associado: str = "") -> str | None:
    """Nome do liderado: o especialista da mesma equipe cujo 1º (e 2º, se houver) nome bate com o afiliado do Power CRM;
    sem especialista correspondente, o nome do Power CRM (o liderado sem acesso próprio continua separado).

    Regra do Rafael (27/11): o afiliado que é o PRÓPRIO associado (ele se indicou) não é liderado: a adesão fica com o
    líder (devolve None). A regra completa ("só é liderado o afiliado que tem consultor no cadastro de afiliados do
    Power CRM") espera saber em que campo o Power CRM manda esse consultor (ver campos_do_afiliado).
    """
    if associado and (N(af) == N(associado) or UK(af) == UK(associado)):
        return None
    w = [x for x in N(af).split() if x not in PART]
    cands = [N(s["nome"]) for s in especialistas if t in [N(e) for e in (s.get("eqs") or [])]]
    cands += [N(x) for s in especialistas if t in [N(e) for e in (s.get("eqs") or [])] for x in (s.get("sga") or [])]
    cands += list(((o.get("vesp") or {}).get(t) or {}).keys())
    for c in cands:
        cw = [x for x in c.split() if x not in PART]
        if cw and w and cw[0] == w[0] and (len(w) < 2 or w[1] in cw):
            return tc(c)
    return tc(af)


CAMPO_DO_AFILIADO = re.compile(r"affil|consult|indic|partner|parceir|leader|lider|seller|vendedor|responsib", re.I)


def campos_do_afiliado(cotacoes: list | None) -> dict[str, int]:
    """Só os NOMES dos campos das cotações (com afiliado) que podem dizer quem é o consultor do afiliado, e em quantas
    cotações vêm preenchidos. Nenhum valor sai daqui (dados pessoais). Serve para ligar a regra completa de 27/11."""
    cont: dict[str, int] = {}
    for q in cotacoes or []:
        if not isinstance(q, dict) or not str(q.get("nameAffiliate") or "").strip():
            continue
        for k, v in q.items():
            if CAMPO_DO_AFILIADO.search(k) and v not in (None, "", [], {}):
                cont[k] = cont.get(k, 0) + 1
    return dict(sorted(cont.items()))


def _tamanho_base(o: dict, am: list) -> int:
    return len(o.get("meses_base") or []) or max(
        [len(z.get("base") or []) for z in (o.get("series") or {}).values()] + [len(am) + 1])


def consertar_base(o: dict) -> int:
    """Toda série precisa de base[] (a página ordena os liderados pela base). Devolve quantas foram consertadas."""
    am = o.get("meses_ad") or []
    nb = _tamanho_base(o, am)
    n = 0
    for s in (o.get("series") or {}).values():
        if isinstance(s, dict) and not isinstance(s.get("base"), list):
            s["base"] = zeros(nb)
            n += 1
    return n


def _roda(o: dict, af: dict, antes: dict, especialistas: list[dict], movidas: list | None, st: dict) -> None:
    am = o.get("meses_ad") or []
    vi = o.get("val_ate", -1)
    va_ate = am[vi] if am else ""
    nb = _tamanho_base(o, am)
    ld = {t: UK(n) for t, n in (o.get("leaders") or {}).items()}
    for a in o.get("ades") or []:
        if (a.get("m") or "") < DESDE or a.get("esp_sga") or a.get("m") not in am:
            continue
        t = a.get("t") or ""
        if not t or ld.get(t) != UK(a.get("esp")):  # só adesão no nome do líder da própria equipe
            continue
        chave = pl_(a.get("pl")) or pl_(a.get("ch"))
        nome_af = af.get(pl_(a.get("pl"))) or af.get(pl_(a.get("ch")))
        if nome_af:
            if UK(nome_af) == UK(a.get("esp")) or N(nome_af).split()[0] == N(a.get("esp")).split()[0]:
                continue
            novo = _nome_lid(nome_af, t, o, especialistas, a.get("n") or "")
            if not novo:  # o afiliado é o próprio associado (ele se indicou): a adesão fica com o líder (27/11)
                st["associado_se_indicou"] = st.get("associado_se_indicou", 0) + 1
                continue
        else:
            novo = antes.get((a.get("m"), chave, N(a.get("esp"))))
            if not novo or not _nome_lid(novo, t, o, especialistas, a.get("n") or ""):
                continue
        i = am.index(a["m"])
        okv = 1 if (a.get("ok") and a["m"] <= va_ate) else 0
        ser = o.setdefault("series", {})
        for kk, d in ((t + "|propria", -1), (t + "|liderados", 1), (t + "|lid:" + N(novo), 1)):
            s = ser.get(kk)
            if s is None:
                if d < 0:
                    continue
                s = ser[kk] = dict({f: zeros(len(am)) for f in CAMPOS}, base=zeros(nb))
            s["ad"][i] = max(0, s["ad"][i] + d)
            s["va"][i] = max(0, s["va"][i] + d * okv)
        ve = o.setdefault("vesp", {}).setdefault(t, {})
        zl = ve.get(N(a["esp"]))
        if zl:
            zl["ad"][i] = max(0, zl["ad"][i] - 1)
            zl["va"][i] = max(0, zl["va"][i] - okv)
        zn = ve.setdefault(N(novo), {f: zeros(len(am)) for f in CAMPOS})
        zn["ad"][i] += 1
        zn["va"][i] += okv
        a["esp_sga"] = a["esp"]
        a["esp"] = novo
        st["movidas"] += 1
        if movidas is not None:
            movidas.append(dict(a))
    st["base_corrigida"] += consertar_base(o)


def aplicar(pacotes: dict[str, Any], cotacoes: list | None, old: dict | None, especialistas: list[dict],
            sem_sga: list | None = None) -> dict:
    """Aplica a regra nos pacotes (altera no lugar). Devolve um resumo só com números.

    sem_sga (28/12): a lista do painel "Especialistas sem SGA" ([{"nome", "eq"}]); ver aplicar_sem_sga."""
    especialistas = [e for e in especialistas or [] if isinstance(e, dict) and e.get("nome")]
    if cotacoes is not None and len(cotacoes) < 100:  # 16/11: erro 500 do Power CRM (None = Power CRM falhou: vale a busca anterior)
        raise ErroBusca("Power CRM não respondeu (só %d cotações) — nada foi publicado; tente mais tarde" % len(cotacoes))
    af = afiliados(cotacoes)
    antes = movidas_antes(old)
    st = {"movidas": 0, "base_corrigida": 0, "no_pacote_do_liderado": 0,
          "fonte": "power_crm" if cotacoes else "busca_anterior", "campos_do_afiliado": campos_do_afiliado(cotacoes)}
    mov: list[dict] = []
    if isinstance(pacotes.get("all"), dict):
        _roda(pacotes["all"], af, antes, especialistas, mov, st)
    for chave, o in pacotes.items():
        if chave.startswith("t:") and isinstance(o, dict):
            _roda(o, af, antes, especialistas, None, st)
    lista = sem_sga_valida(sem_sga)
    if lista:
        st["sem_sga"] = 0
        nomes = nomes_no_power(cotacoes)
        antes_s = movidas_sem_sga_antes(old, lista) if cotacoes is None else {}
        tirar: list[tuple] = []
        if isinstance(pacotes.get("all"), dict):
            _roda_sem_sga(pacotes["all"], nomes, antes_s, lista, mov, tirar, st)
        for chave, o in pacotes.items():
            if chave.startswith("t:") and isinstance(o, dict):
                _roda_sem_sga(o, nomes, antes_s, lista, None, tirar, None)
        _tirar_dos_pacotes_de_origem(pacotes, tirar)
    for sk in especialistas:  # liderado com acesso próprio: recebe as adesões movidas
        o = pacotes.get("e:" + N(sk["nome"]))
        if not isinstance(o, dict):
            continue
        sga = {N(x) for x in (sk.get("sga") or [])}
        meus = [a for a in mov if UK(a["esp"]) == UK(sk["nome"]) or N(a["esp"]) in sga]
        if meus:
            am = o.get("meses_ad") or []
            va_ate = am[o.get("val_ate", -1)] if am else ""
            tem = {(a.get("m"), pl_(a.get("pl")) or pl_(a.get("ch"))) for a in o.get("ades") or []}
            s = o.setdefault("series", {}).setdefault("ALL|equipe", {"base": [], "ad": zeros(len(am)), "va": zeros(len(am))})
            for a in meus:
                if (a["m"], pl_(a.get("pl")) or pl_(a.get("ch"))) in tem or a["m"] not in am:
                    continue
                o.setdefault("ades", []).append(a)
                j = am.index(a["m"])
                s["ad"][j] += 1
                if a.get("ok") and a["m"] <= va_ate:
                    s["va"][j] += 1
                st["no_pacote_do_liderado"] += 1
        st["base_corrigida"] += consertar_base(o)
    return st


# ---------------------------------------------------------------- especialistas sem SGA (28/12)
# Pedido do Rafael (28/12): o especialista que não tem cadastro de voluntário no SGA (ex.: um liderado da Recreio) vende
# pelo Power CRM e a adesão entra no SGA no nome de outra pessoa (o líder ou outro especialista). No comprovante de
# adesões ela tem que estar no nome dele. A lista vem do painel (pacote "sem_sga", nunca no código: nomes da equipe).
# Regra: adesão da equipe indicada, a partir de set/26, cuja cotação (venda concretizada) no Power CRM tem esse
# especialista como afiliado OU como vendedor responsável, passa para ele, qualquer que seja o nome no SGA. Vale também
# sobre a regra do liderado (afiliado). Sem Power CRM nesta busca, vale o que a busca anterior já tinha passado.

def sem_sga_valida(lista: list | None) -> list[dict]:
    r = []
    for x in lista or []:
        if isinstance(x, dict) and [w for w in N(x.get("nome")).split() if w not in PART] and N(x.get("eq")):
            r.append({"nome": tc(x["nome"]), "eq": N(x["eq"])})
    return r


def bate_nome(nome: str, outro: str) -> bool:
    """O 1º nome igual e, se a lista tem 2º nome, ele também aparece no nome do Power CRM."""
    w = [x for x in N(nome).split() if x not in PART]
    o = [x for x in N(re.sub(r"\s+SGA$", "", str(outro or "").strip(), flags=re.I)).split() if x not in PART]
    return bool(w and o and w[0] == o[0] and all(x in o for x in w[1:2]))


def nomes_no_power(cotacoes: list | None) -> dict[str, list[str]]:
    """placa/chassi -> nomes (afiliado e vendedor responsável) das vendas concretizadas no Power CRM."""
    r: dict[str, list[str]] = {}
    for q in cotacoes or []:
        if str(q.get("cardStatus")) != "5" or str(q.get("isShelved") or "N").upper() == "S":
            continue
        ns = [str(q.get(c) or "").strip() for c in ("nameAffiliate", "responsibleSalesman")]
        ns = [n for n in ns if n]
        if not ns:
            continue
        for k in (pl_(q.get("vehiclePlates")), pl_(q.get("vehicleChassi"))):
            if k:
                r.setdefault(k, []).extend(ns)
    return r


def movidas_sem_sga_antes(old: dict | None, lista: list[dict]) -> dict[tuple, str]:
    """(mês, placa ou chassi) -> especialista sem SGA, das adesões que a busca anterior já tinha passado."""
    r: dict[tuple, str] = {}
    for a in (old or {}).get("ades") or []:
        if a.get("esp_sga") and a.get("esp"):
            for x in lista:
                if N(a.get("t")) == x["eq"] and UK(a["esp"]) == UK(x["nome"]):
                    r[(a.get("m"), pl_(a.get("pl")) or pl_(a.get("ch")))] = x["nome"]
    return r


def _roda_sem_sga(o: dict, nomes: dict, antes: dict, lista: list[dict], movidas: list | None, tirar: list,
                  st: dict | None) -> None:
    am = o.get("meses_ad") or []
    vi = o.get("val_ate", -1)
    va_ate = am[vi] if am else ""
    nb = _tamanho_base(o, am)
    lideres = {t: UK(n) for t, n in (o.get("leaders") or {}).items()}
    for a in o.get("ades") or []:
        if (a.get("m") or "") < DESDE or a.get("m") not in am:
            continue
        t = N(a.get("t"))
        cand = [x for x in lista if x["eq"] == t]
        if not cand or not t:
            continue
        chave = pl_(a.get("pl")) or pl_(a.get("ch"))
        no_power = nomes.get(pl_(a.get("pl"))) or nomes.get(pl_(a.get("ch"))) or []
        novo = next((x["nome"] for x in cand for n in no_power if bate_nome(x["nome"], n)), None)
        if not novo and not nomes:
            novo = antes.get((a.get("m"), chave))
        if not novo or N(novo) == N(a.get("esp")):
            continue
        de = a.get("esp") or ""
        sga = a.get("esp_sga") or de
        if a.get("esp_sga"):
            veio_do_lider = False  # a regra do liderado já tinha passado do líder para outro liderado
        elif lideres.get(t) == UK(de):
            veio_do_lider = True
        elif UK(de) in set(lideres.values()):
            continue  # no nome do líder de outra equipe: fica como está
        else:
            veio_do_lider = False
        i = am.index(a["m"])
        okv = 1 if (a.get("ok") and a["m"] <= va_ate) else 0
        ser = o.setdefault("series", {})
        T = a.get("t") or t
        passos = ((T + "|propria", -1), (T + "|liderados", 1)) if veio_do_lider else ((T + "|lid:" + N(de), -1),)
        for kk, d in passos + ((T + "|lid:" + N(novo), 1),):
            s = ser.get(kk)
            if s is None:
                if d < 0:
                    continue
                s = ser[kk] = dict({f: zeros(len(am)) for f in CAMPOS}, base=zeros(nb))
            s["ad"][i] = max(0, s["ad"][i] + d)
            s["va"][i] = max(0, s["va"][i] + d * okv)
        ve = o.setdefault("vesp", {}).setdefault(T, {})
        zl = ve.get(N(de))
        if zl:
            zl["ad"][i] = max(0, zl["ad"][i] - 1)
            zl["va"][i] = max(0, zl["va"][i] - okv)
        zn = ve.setdefault(N(novo), {f: zeros(len(am)) for f in CAMPOS})
        zn["ad"][i] += 1
        zn["va"][i] += okv
        a["esp_sga"] = sga
        a["esp"] = novo
        if st is not None:
            st["sem_sga"] += 1
        if movidas is not None:
            if not veio_do_lider:
                tirar.append((a["m"], chave, N(de)))
            movidas[:] = [m for m in movidas if (m.get("m"), pl_(m.get("pl")) or pl_(m.get("ch"))) != (a["m"], chave)]
            movidas.append(dict(a))


def _tirar_dos_pacotes_de_origem(pacotes: dict, tirar: list[tuple]) -> None:
    """A adesão que saiu de um especialista (não líder) sai também do pacote pessoal dele."""
    if not tirar:
        return
    alvo = set(tirar)
    for chave, o in pacotes.items():
        if not chave.startswith("e:") or not isinstance(o, dict) or o.get("cart"):
            continue
        am = o.get("meses_ad") or []
        va_ate = am[o.get("val_ate", -1)] if am else ""
        fica = []
        for a in o.get("ades") or []:
            if (a.get("m"), pl_(a.get("pl")) or pl_(a.get("ch")), N(a.get("esp"))) in alvo and a.get("m") in am:
                s = ((o.get("series") or {}).get("ALL|equipe") or {})
                j = am.index(a["m"])
                for f, d in (("ad", 1), ("va", 1 if (a.get("ok") and a["m"] <= va_ate) else 0)):
                    if isinstance(s.get(f), list) and len(s[f]) > j:
                        s[f][j] = max(0, s[f][j] - d)
                continue
            fica.append(a)
        if "ades" in o:
            o["ades"] = fica
