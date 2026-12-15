"""Piloto de fatos variados: o 300M aprende fatos do Wikidata escritos de vários jeitos.

Divide as entidades em três grupos fixos (pelo qid, sem sorteio a cada rodada):
  teste     — só biografias no treino; as perguntas sobre elas medem se ele aprendeu
  com_qa    — biografias e perguntas e respostas no treino (ensina a responder fatos)
  so_bio    — só biografias
Usa as funções do treino_piloto.py (mesmo formato, mesmo treino, mesmas réguas).
"""
import gzip
import hashlib
import json
import random
from pathlib import Path

import fatos_frases as F

AQUI = Path(__file__).resolve().parent
ENTIDADES = AQUI / "dados_wikidata" / "entidades_piloto.json.gz"
N_TESTE = 1500
FRACAO_QA = 0.4
SEED = 20261209


def ler_entidades(arq=ENTIDADES):
    return json.loads(gzip.open(arq).read().decode("utf-8"))


def grupo(qid):
    h = int(hashlib.sha256(("crivo-fatos:" + qid).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return h


def dividir(entidades):
    """teste: as N_TESTE entidades de menor hash; das outras, FRACAO_QA ganham perguntas no treino."""
    ordem = sorted(entidades, key=lambda e: grupo(e["qid"]))
    teste = ordem[:N_TESTE]
    resto = ordem[N_TESTE:]
    com_qa = [e for e in resto if grupo(e["qid"] + ":qa") < FRACAO_QA]
    so_bio = [e for e in resto if grupo(e["qid"] + ":qa") >= FRACAO_QA]
    return teste, com_qa, so_bio


def exemplos_bio(tok, entidades, k=F.VARIANTES):
    """[(ids, alvo)]: cada biografia é um documento, com perda em todos os tokens."""
    doc, fim = tok.esp["<documento>"], tok.esp["<fim>"]
    out = []
    for e in entidades:
        textos, _ = F.biografias(e, k)
        for t in textos:
            ids = [doc] + tok.codificar(t) + [fim]
            out.append((ids, [0] + [1] * (len(ids) - 1)))
    return out


def pares_qa(entidades, por_entidade=2, limite=30000):
    """Perguntas e respostas de treino (só do molde principal; o molde 'alt' nunca entra no treino).

    Até por_entidade perguntas de cada uma (sorteio fixo pelo qid), no máximo limite no total."""
    out = []
    for e in entidades:
        qs = F.perguntas(F.fatos_de(e))
        random.Random(e["qid"]).shuffle(qs)
        for _, _, q, r, _ in qs[:por_entidade]:
            out.append({"pergunta": q, "resposta": r})
    return out[:limite]


def casos_teste(teste, n_max=1200, seed=SEED):
    """Uma pergunta por fato das entidades de teste, no molde do treino e no molde alternativo."""
    casos = []
    for e in teste:
        for ch, certos, q, _, alt in F.perguntas(F.fatos_de(e)):
            casos.append({"qid": e["qid"], "classe": e["classe"], "chave": ch, "nome": e["nome"],
                          "pergunta": q, "alt": alt, "certos": certos, "declaracoes": e.get("declaracoes", 0)})
    random.Random(seed).shuffle(casos)
    return casos[:n_max]


def medir_fatos(responder, casos):
    """responder(lista de {pergunta}) → respostas. Mede no molde do treino e no alternativo."""
    out = {}
    for molde in ("pergunta", "alt"):
        cs = [c for c in casos if c[molde]]
        resp = responder([{"pergunta": c[molde]} for c in cs])
        linhas, por_classe = [], {}
        for c, r in zip(cs, resp):
            ok = F.acertou(r, c["certos"])
            linhas.append({"classe": c["classe"], "chave": c["chave"], "pergunta": c[molde], "certos": c["certos"],
                           "resposta": r, "certo": ok})
            pc = por_classe.setdefault(c["classe"], [0, 0])
            pc[0] += ok
            pc[1] += 1
        out[molde] = {"acerto": round(100 * sum(l["certo"] for l in linhas) / max(1, len(linhas)), 1),
                      "n": len(linhas), "por_classe": {k: f"{a}/{b}" for k, (a, b) in sorted(por_classe.items())},
                      "linhas": linhas}
    return out


def veredito(fatos_antes, fatos_depois, reguas_depois):
    """Critérios fixados antes de rodar (README.md, seção do piloto de fatos)."""
    a0, a1 = fatos_antes["pergunta"]["acerto"], fatos_depois["pergunta"]["acerto"]
    b0, b1 = fatos_antes["alt"]["acerto"], fatos_depois["alt"]["acerto"]
    f1 = reguas_depois["regua_frequentes_v1"]["passou"]
    c1 = reguas_depois["regua_compreensao_v1"]["passou"]
    crit = {"fatos_novos_ganha_25_pontos": a1 - a0 >= 25,
            "fatos_novos_pergunta_diferente_ganha_15_pontos": b1 - b0 >= 15,
            "frequentes_pelo_menos_48": f1 >= 48,
            "compreensao_pelo_menos_32": c1 >= 32}
    return {"criterios": crit, "vale": all(crit.values()), "fatos": [a0, a1], "fatos_alt": [b0, b1],
            "frequentes": f1, "compreensao": c1}


# ---------- tentativa 2 ----------
N_ENTIDADES_2 = 24000
REPETE_BIO_2 = 3          # cada biografia entra 3 vezes por época; com 2 épocas, cada fato é visto 36 vezes


def selecionar_2(entidades, n=N_ENTIDADES_2):
    """As n primeiras de cada classe na proporção do arquivo (o arquivo já vem do mais para o menos conhecido)."""
    total = len(entidades)
    por = {}
    for e in entidades:
        por.setdefault(e["classe"], []).append(e)
    out = []
    for c, es in por.items():
        out += es[:max(1, round(len(es) * n / total))]
    return out


def pares_qa_2(entidades, por_entidade=3, limite=45000):
    out = []
    for e in entidades:
        for q, r in F.perguntas_treino(e, por_entidade):
            out.append({"pergunta": q, "resposta": r})
    return out[:limite]


def pares_nao_sei(entidades, n=6000):
    nomes = F.nomes_inventados(entidades, n, "treino")
    r = random.Random(SEED)
    return [{"pergunta": r.choice(F.PERGUNTAS_PESSOA).format(n=x), "resposta": r.choice(F.NAO_SEI).format(n=x)} for x in nomes]


def casos_nao_sei(entidades, n=300):
    treino = set(F.nomes_inventados(entidades, 6000, "treino"))
    nomes = [x for x in F.nomes_inventados(entidades, n + 400, "teste") if x not in treino][:n]
    r = random.Random(SEED + 1)
    return [{"pergunta": r.choice(F.PERGUNTAS_PESSOA_TESTE).format(n=x)} for x in nomes]


def medir_nao_sei(responder, casos):
    resp = responder(casos)
    linhas = [{"pergunta": c["pergunta"], "resposta": x, "nao_sabe": F.disse_que_nao_sabe(x)} for c, x in zip(casos, resp)]
    return {"nao_sabe": round(100 * sum(l["nao_sabe"] for l in linhas) / max(1, len(linhas)), 1), "n": len(linhas), "linhas": linhas}


def veredito_2(fatos_antes, fatos_depois, nao_sei_depois, reguas_antes, reguas_depois):
    """Critérios da tentativa 2, fixados antes de rodar (README.md)."""
    a0, a1 = fatos_antes["pergunta"]["acerto"], fatos_depois["pergunta"]["acerto"]
    b0, b1 = fatos_antes["alt"]["acerto"], fatos_depois["alt"]["acerto"]
    f1 = reguas_depois["regua_frequentes_v1"]["passou"]
    c1 = reguas_depois["regua_compreensao_v1"]["passou"]
    ident = lambda R: int(R["regua_frequentes_v1"]["por_categoria"].get("identidade", "0/0").split("/")[0])
    crit = {"fatos_novos_pelo_menos_40": a1 >= 40,
            "pergunta_diferente_ganha_20_pontos": b1 - b0 >= 20,
            "nomes_inventados_diz_nao_sei_60": nao_sei_depois["nao_sabe"] >= 60,
            "frequentes_pelo_menos_48": f1 >= 48,
            "compreensao_pelo_menos_32": c1 >= 32,
            "identidade_nao_cai": ident(reguas_depois) >= ident(reguas_antes)}
    return {"criterios": crit, "vale": all(crit.values()), "fatos": [a0, a1], "fatos_alt": [b0, b1],
            "nao_sei": nao_sei_depois["nao_sabe"], "frequentes": f1, "compreensao": c1,
            "identidade": [ident(reguas_antes), ident(reguas_depois)]}


# ---------- piloto de explicações (15/12/2026): os famosos que faltaram ----------
# Até 15/12 o extrator só lia nomes em "pt"; desde 2024 o Wikidata guarda o nome de muita gente famosa só em "mul".
# entidades_famosos.json.gz tem as entidades que a seleção da tentativa 2 teria pego e que ficaram de fora por isso.
ENTIDADES_FAMOSOS = AQUI / "dados_wikidata" / "entidades_famosos.json.gz"
FAMOSOS_SEMPRE = {"Q937", "Q692", "Q762", "Q1035", "Q2831", "Q7186", "Q9682", "Q1203", "Q5879", "Q1067"}  # nunca no teste
FRACAO_TESTE_FAMOSOS = 0.15


def dividir_famosos(famosos):
    """(treino, teste): o teste só vê a biografia, nunca pergunta e resposta."""
    teste = [e for e in famosos if e["qid"] not in FAMOSOS_SEMPRE and grupo(e["qid"] + ":fam") < FRACAO_TESTE_FAMOSOS]
    ids = {e["qid"] for e in teste}
    return [e for e in famosos if e["qid"] not in ids], teste
