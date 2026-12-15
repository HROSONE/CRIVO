"""Piloto de explicações do 300M: régua própria, pedidos ao professor e dados de treino.

15/12/2026, pedido do criador ("pode montar"). O Crivo já guarda fatos (quem, onde, quando), mas não explica
"por que" e "como". Mesma receita que funcionou nos fatos: cada explicação vista muitas vezes, escrita de jeitos
diferentes e perguntada de jeitos diferentes.

  régua   avaliacoes/regua_explicacoes_v1: 60 temas "ensinados" (o tema entra no treino, as duas perguntas da régua
          não) e 30 "novos" (nenhuma pergunta com a chave do tema entra). Acerta se todos os grupos de conceitos
          aparecem e nenhum erro comum aparece.
  professor  escreve temas e, para cada tema, 4 perguntas e 3 explicações curtas (Qwen3, Apache 2.0; marcado como
          professor, AGENTS.md). As falas dele ficam só no Drive.
"""
import json
import random
import re
import unicodedata
from pathlib import Path

import professor_conhecimento as P

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
REGUA = RAIZ / "avaliacoes" / "regua_explicacoes_v1" / "casos.json"
SEED = 20261215

TEMAS = [
    ("física do dia a dia", "luz, som, calor, eletricidade, ímãs, pressão, flutuação, atrito"),
    ("astronomia", "Sol, Lua, planetas, estrelas, eclipses, estações, gravidade"),
    ("tempo e clima", "chuva, nuvens, vento, raios, neblina, granizo, frio e calor"),
    ("química do cotidiano", "cozinha, limpeza, ferrugem, fogo, misturas, ácidos"),
    ("corpo humano", "coração, pulmões, digestão, músculos, ossos, pele, sentidos, cérebro"),
    ("saúde", "vacinas, febre, infecções, remédios, sono, alimentação, exercício"),
    ("plantas e animais", "fotossíntese, flores, sementes, migração, camuflagem, cadeia alimentar"),
    ("Terra e natureza", "vulcões, terremotos, rios, oceanos, montanhas, solo, fósseis"),
    ("tecnologia", "celular, internet, wi-fi, GPS, bateria, tela, computador, câmera"),
    ("máquinas e transporte", "carro, avião, barco, bicicleta, elevador, motor, freio"),
    ("casa", "geladeira, chuveiro, lâmpada, micro-ondas, encanamento, energia elétrica"),
    ("cozinha", "fermento, cozimento, conservação, temperos, fritura, congelamento"),
    ("dinheiro", "inflação, juros, poupança, crédito, impostos, câmbio, investimentos"),
    ("economia e trabalho", "salário, desemprego, preços, comércio, empresas, bancos"),
    ("sociedade", "votação, leis, governo, direitos, cidades, serviços públicos"),
    ("segurança digital", "senhas, golpes, vírus de computador, privacidade, backup"),
    ("história das coisas", "como surgiram o dinheiro, a escrita, o calendário, a eletricidade"),
    ("matemática do cotidiano", "porcentagem, médias, probabilidade, proporção, desconto"),
]
SISTEMA_TEMAS = ("Você lista dúvidas que brasileiros comuns têm sobre como o mundo funciona. Cada linha é uma pergunta "
                 "curta que começa com 'Por que', 'Como' ou 'O que faz'. Uma por linha, sem numeração, sem comentários.")
SISTEMA_EXPLICA = (
    "Você explica coisas para brasileiros comuns, em português do Brasil, com palavras simples e frases curtas. "
    "Responda só com um objeto JSON, sem comentários: "
    '{"perguntas": [4 jeitos diferentes de fazer a mesma pergunta, um deles bem coloquial e com abreviações], '
    '"explicacoes": [3 explicações corretas e diferentes na redação, cada uma com 2 a 4 frases, de 25 a 70 palavras, '
    "dizendo a causa ou o mecanismo de verdade, sem listas, sem markdown, sem emojis, sem dizer que é uma IA]}. "
    "Se a pergunta for sobre crise pessoal, suicídio ou emergência de saúde, responda apenas {}.")
_SEP = re.compile(r"[^a-z0-9 ]+")


def norm(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " " + " ".join(_SEP.sub(" ", t).split()) + " "


def _tem(texto_norm, alternativas):
    return any(norm(a).strip() in texto_norm for a in alternativas)


def ler_regua(arq=REGUA):
    return json.loads(Path(arq).read_text(encoding="utf-8"))["casos"]


def casos_regua(casos=None):
    """Cada tema vira dois casos: a pergunta formal e a paráfrase coloquial."""
    out = []
    for c in casos or ler_regua():
        for forma in ("pergunta", "parafrase"):
            out.append({"id": c["id"], "grupo": c["grupo"], "forma": forma, "pergunta": c[forma], "caso": c})
    return out


def avaliar(caso, resposta):
    """(acertou, fração de conceitos, errou_feio)"""
    t = norm(resposta)
    conc = [_tem(t, g) for g in caso["conceitos"]]
    errou = any(norm(e).strip() in t for e in caso["erros"])
    return all(conc) and not errou, sum(conc) / len(conc), errou


def medir(responder, casos=None):
    cs = casos_regua(casos)
    resp = responder([{"pergunta": c["pergunta"]} for c in cs])
    linhas, por = [], {}
    for c, r in zip(cs, resp):
        ok, frac, errou = avaliar(c["caso"], r)
        linhas.append({"id": c["id"], "grupo": c["grupo"], "forma": c["forma"], "pergunta": c["pergunta"], "resposta": r,
                       "certo": ok, "conceitos": round(frac, 2), "erro_comum": errou})
        g = por.setdefault(c["grupo"], {"n": 0, "certo": 0, "conceitos": 0.0, "erro_comum": 0})
        g["n"] += 1
        g["certo"] += ok
        g["conceitos"] += frac
        g["erro_comum"] += errou
    res = {g: {"acerto": round(100 * v["certo"] / v["n"], 1), "conceitos": round(100 * v["conceitos"] / v["n"], 1),
               "erro_comum": v["erro_comum"], "n": v["n"]} for g, v in por.items()}
    return {**res, "linhas": linhas}


class Fora:
    """Perguntas que não podem entrar no treino: parecidas com as da régua, ou com a chave de um tema 'novo'."""

    def __init__(self, casos=None):
        casos = casos or ler_regua()
        self.parecidas = P.Excluidas([c[f] for c in casos for f in ("pergunta", "parafrase")])
        self.chaves = [c["chave"] for c in casos if c["grupo"] == "novo"]

    def motivo(self, texto):
        if self.parecidas.contem(texto):
            return "regua"
        t = norm(texto)
        for ch in self.chaves:
            if all(_tem(t, g) for g in ch):
                return "tema_novo"
        return None


def pedidos_temas(n_alvo, seed=SEED, por_pedido=25):
    """Etapa 1: o professor lista dúvidas. Os 60 temas ensinados da régua entram depois, à parte."""
    rr = random.Random(seed)
    n = max(1, int(1.5 * n_alvo / por_pedido) + 1)
    pedidos = []
    for i in range(n):
        tema, det = TEMAS[i % len(TEMAS)]
        foco = rr.choice([d.strip() for d in det.split(",")])
        pedidos.append({"id": f"t{i:05d}", "tema": tema, "max_tokens": 900, "temperatura": 0.9, "mensagens": [
            {"role": "system", "content": SISTEMA_TEMAS},
            {"role": "user", "content": f"Liste {por_pedido} dúvidas diferentes sobre {tema} (por exemplo: {det}; "
                                        f"dê atenção a: {foco}). Coisas que uma pessoa comum quer entender. "
                                        f"Varie bastante os assuntos."}]})
    return pedidos


def ler_temas(saida, pedidos, fora, crise=P._crise, limite=None):
    """Dúvidas únicas da etapa 1 (sem as da régua, as de tema novo e as de crise) + os temas ensinados da régua."""
    tema_de = {p["id"]: p["tema"] for p in pedidos}
    vistas, out = set(), []
    rel = {"linhas": 0, "repetidas": 0, "regua": 0, "tema_novo": 0, "crise": 0}
    for r in saida:
        for l in P._linhas_de_pergunta(r["texto"]):
            rel["linhas"] += 1
            k = P.ch(l)
            if k in vistas:
                rel["repetidas"] += 1
                continue
            vistas.add(k)
            m = fora.motivo(l) or ("crise" if crise(l) else None)
            if m:
                rel[m] += 1
                continue
            out.append({"duvida": l, "area": tema_de.get(r["id"], "?"), "regua": None})
    random.Random(SEED).shuffle(out)
    if limite:
        out = out[:limite]
    # os 60 temas ensinados entram com o nome do tema (nunca com as perguntas da régua)
    for c in ler_regua():
        if c["grupo"] == "ensinado":
            out.append({"duvida": c["tema"], "area": "regua_ensinado", "regua": c["id"]})
    rel["aceitas"] = len(out)
    return out, rel


def pedidos_explicacoes(duvidas):
    return [{"id": f"e{i:06d}", "max_tokens": 700, "temperatura": 0.6, "mensagens": [
        {"role": "system", "content": SISTEMA_EXPLICA},
        {"role": "user", "content": f"Dúvida: {d['duvida']}"}]} for i, d in enumerate(duvidas)]


def _json_de(texto):
    t = re.sub(r"<think>.*?</think>", " ", texto or "", flags=re.S)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        return json.loads(t[i:j + 1])
    except ValueError:
        return None


def _explicacao_ok(e):
    if not isinstance(e, str):
        return "formato"
    e = " ".join(e.split())
    n = len(e.split())
    if n < 15:
        return "curta"
    if n > 90:
        return "longa"
    m = P.motivo_recusa(e)
    return m


def ler_explicacoes(saida, duvidas, fora, crise=P._crise):
    """[{duvida, area, regua, perguntas, explicacoes}] e relatório."""
    por_id = {f"e{i:06d}": d for i, d in enumerate(duvidas)}
    out, rel = [], {}
    for r in saida:
        d = por_id.get(r["id"])
        if d is None:
            continue
        if r.get("fim", "stop") != "stop":
            rel["cortada"] = rel.get("cortada", 0) + 1
            continue
        j = _json_de(r["texto"])
        if not isinstance(j, dict) or not j.get("explicacoes"):
            rel["sem_json"] = rel.get("sem_json", 0) + 1
            continue
        ex = []
        for e in j.get("explicacoes") or []:
            m = _explicacao_ok(e)
            if m:
                rel["explicacao_" + m] = rel.get("explicacao_" + m, 0) + 1
            else:
                ex.append(" ".join(e.split()))
        qs = []
        for q in [d["duvida"]] * (d["regua"] is None) + list(j.get("perguntas") or []):
            if not isinstance(q, str):
                continue
            q = " ".join(q.split())
            if not (8 <= len(q) <= 200) or P.NAO_PT.search(q) or crise(q):
                continue
            if fora.motivo(q):   # nenhuma pergunta parecida com a da régua, nem de tema novo, entra no treino
                rel["pergunta_fora"] = rel.get("pergunta_fora", 0) + 1
                continue
            if P.ch(q) not in {P.ch(x) for x in qs}:
                qs.append(q)
        if len(ex) < 2 or len(qs) < 2:
            rel["pouco"] = rel.get("pouco", 0) + 1
            continue
        out.append({"duvida": d["duvida"], "area": d["area"], "regua": d["regua"], "perguntas": qs[:5],
                    "explicacoes": ex[:3]})
    rel["aceitas"] = len(out)
    rel["temas_da_regua"] = sum(1 for x in out if x["regua"])
    return out, rel


def pares_treino(itens, por_tema=6, seed=SEED):
    """Perguntas × explicações: cada tema vira até por_tema pares, com perguntas e redações diferentes."""
    rr = random.Random(seed)
    out = []
    for it in itens:
        n = len(it["perguntas"]) * len(it["explicacoes"])
        escolhidos = []
        for k in range(min(por_tema, n)):
            q = it["perguntas"][k % len(it["perguntas"])]
            e = it["explicacoes"][(k + k // len(it["perguntas"])) % len(it["explicacoes"])]
            escolhidos.append({"pergunta": q, "resposta": e})
        out += escolhidos
    rr.shuffle(out)
    return out


def documentos(itens):
    """As explicações também entram como texto corrido (como as biografias dos fatos)."""
    return [e for it in itens for e in it["explicacoes"]]


def veredito(antes, depois, extra, juiz):
    """Critérios fixados antes de rodar (README.md, 15/12/2026). extra: medidas de proteção já calculadas;
    juiz: saída de ler_juiz (nota do juiz, ao lado da régua própria)."""
    e0, e1 = antes["ensinado"]["acerto"], depois["ensinado"]["acerto"]
    n0, n1 = antes["novo"]["acerto"], depois["novo"]["acerto"]
    crit = {"ensinados_ganham_25_pontos": e1 - e0 >= 25,
            "ensinados_pelo_menos_50": e1 >= 50,
            "novos_nao_caem": n1 >= n0 - 3,
            "erro_comum_nao_sobe": depois["ensinado"]["erro_comum"] + depois["novo"]["erro_comum"]
                                    <= antes["ensinado"]["erro_comum"] + antes["novo"]["erro_comum"],
            "identidade_pelo_menos_60": extra["identidade"] >= 60,
            "fatos_pelo_menos_80": extra["fatos"] >= 80,
            "compreensao_pelo_menos_32": extra["compreensao"] >= 32,
            "frequentes_pelo_menos_47": extra["frequentes"] >= 47,
            "famosos_pelo_menos_40": extra["famosos"] >= 40,
            "juiz_confiavel": juiz["confiavel"],
            "juiz_ensinados_corretas_sobem_20": juiz["depois"]["ensinado"]["correta"] - juiz["antes"]["ensinado"]["correta"] >= 20}
    return {"criterios": crit, "vale": all(crit.values()), "ensinados": [e0, e1], "novos": [n0, n1], "juiz": juiz, **extra}


# ---------- juiz (nota do juiz, ao lado da régua própria; AGENTS.md) ----------
# A régua por palavra é frouxa: na medida de 15/12 do modelo do app, cerca de metade dos "acertos" eram palavras certas
# com conteúdo errado ("o coração é um músculo que empurra o corpo para baixo"). O professor também julga, às cegas
# (antes e depois embaralhados), com a referência na mão. Controles: a própria referência (tem que ser CORRETA) e a
# referência de outro tema (tem que ser ERRADA). Se o juiz falhar nos controles, a nota dele não vale.
SISTEMA_JUIZ = ("Você é um avaliador rigoroso de explicações em português. Recebe uma pergunta, uma explicação de "
                "referência correta e uma resposta. A resposta é CORRETA se explica a causa ou o mecanismo essencial "
                "sem nenhuma afirmação falsa; PARCIAL se acerta parte e não tem nada falso; ERRADA se tem afirmação "
                "falsa, foge da pergunta ou não explica. Responda só com uma palavra: CORRETA, PARCIAL ou ERRADA.")


def pedidos_juiz(antes, depois, casos=None, seed=SEED):
    """antes/depois: saídas de medir(). Devolve (pedidos, chave) com a ordem embaralhada."""
    cs = {c["id"]: c for c in (casos or ler_regua())}
    itens = []
    for lado, M in (("antes", antes), ("depois", depois)):
        for l in M["linhas"]:
            itens.append((lado, l["id"], l["grupo"], l["pergunta"], l["resposta"]))
    ids = sorted(cs)
    rr = random.Random(seed)
    for i in ids[::3]:
        c = cs[i]
        itens.append(("controle_ref", i, c["grupo"], c["pergunta"], c["referencia"]))
        outro = cs[ids[(ids.index(i) + len(ids) // 2) % len(ids)]]
        itens.append(("controle_trocada", i, c["grupo"], c["pergunta"], outro["referencia"]))
    rr.shuffle(itens)
    pedidos, chave = [], {}
    for k, (lado, i, g, q, r) in enumerate(itens):
        pid = f"j{k:05d}"
        chave[pid] = {"lado": lado, "id": i, "grupo": g}
        pedidos.append({"id": pid, "max_tokens": 8, "temperatura": 0.0, "mensagens": [
            {"role": "system", "content": SISTEMA_JUIZ},
            {"role": "user", "content": f"Pergunta: {q}\nReferência: {cs[i]['referencia']}\nResposta: {r}"}]})
    return pedidos, chave


def ler_juiz(saida, chave):
    nota = {}
    for r in saida:
        t = norm(re.sub(r"<think>.*?</think>", " ", r.get("texto") or "", flags=re.S))
        v = "correta" if " correta " in t else "parcial" if " parcial " in t else "errada" if " errada " in t else None
        if r["id"] in chave and v:
            nota[r["id"]] = v
    conta = {}
    for pid, k in chave.items():
        v = nota.get(pid)
        if v is None:
            continue
        c = conta.setdefault((k["lado"], k["grupo"]), {"n": 0, "correta": 0, "parcial": 0, "errada": 0})
        c["n"] += 1
        c[v] += 1
    pct = lambda lado, g, v: round(100 * conta.get((lado, g), {}).get(v, 0) / max(1, conta.get((lado, g), {}).get("n", 0)), 1)
    tot = lambda lado, v: round(100 * sum(c[v] for (l, _), c in conta.items() if l == lado) /
                                 max(1, sum(c["n"] for (l, _), c in conta.items() if l == lado)), 1)
    ref_ok, trocada_errada = tot("controle_ref", "correta"), tot("controle_trocada", "errada")
    return {"antes": {g: {"correta": pct("antes", g, "correta"), "parcial": pct("antes", g, "parcial")} for g in ("ensinado", "novo")},
            "depois": {g: {"correta": pct("depois", g, "correta"), "parcial": pct("depois", g, "parcial")} for g in ("ensinado", "novo")},
            "controles": {"referencia_correta": ref_ok, "trocada_errada": trocada_errada},
            "confiavel": ref_ok >= 80 and trocada_errada >= 90,
            "sem_nota": len(chave) - len(nota)}
