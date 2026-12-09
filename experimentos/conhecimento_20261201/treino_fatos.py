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
