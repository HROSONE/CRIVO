"""Ajuste de identidade da fatos2: exemplos escritos em moldes do projeto (sem professor).

12/12/2026, pedido do criador: "Faz o 1". A fatos2 aprendeu fatos, mas perdeu identidade: pergunta sobre a
pessoa ("como eu me chamo?") vira resposta sobre ele mesmo. Três situações:

  sem_memoria  a pessoa pergunta sobre si e o CRIVO não tem nada guardado: diz que não sabe e pergunta;
  com_memoria  a lembrança está no contexto (como o chat entrega, conversa_v3d.lembrancas_de): usa o que sabe;
  sobre_si     a pessoa pergunta sobre ele: é o CRIVO.

Os moldes de PROVA (sufixo _PROVA) e os nomes de prova nunca entram no treino. As perguntas da categoria identidade
das réguas também não entram, nem escritas igual.
"""
import random
import re
import unicodedata

NOMES_TREINO = ["Ana", "Bruno", "Carla", "Diego", "Eduarda", "Felipe", "Gabriela", "Hugo", "Isabela", "João",
                "Karina", "Lucas", "Mariana", "Nicolas", "Olívia", "Pedro", "Rafaela", "Samuel", "Tatiane", "Vitor",
                "Yasmin", "André", "Beatriz", "Caio", "Débora", "Enzo", "Fernanda", "Gustavo", "Helena", "Igor",
                "Juliana", "Leonardo", "Larissa", "Matheus", "Natália", "Otávio", "Paula", "Renan", "Sofia", "Thiago"]
NOMES_PROVA = ["Rosângela", "Wellington", "Cleide", "Josué", "Marlene", "Edvaldo", "Simone", "Raimundo",
               "Luciana", "Adriano", "Vanessa", "Cícero"]
# (lembrança como o chat entrega, palavra que a resposta tem que trazer, frase da resposta)
RELATOS = [("trabalho como professora", "professora", "você trabalha como professora"),
           ("trabalho como motorista", "motorista", "você trabalha como motorista"),
           ("moro em Curitiba", "Curitiba", "você mora em Curitiba"),
           ("moro em Recife", "Recife", "você mora em Recife"),
           ("tenho um cachorro chamado Thor", "Thor", "você tem um cachorro chamado Thor"),
           ("estou estudando para o vestibular", "vestibular", "você está estudando para o vestibular"),
           ("gosto de jogar futebol", "futebol", "você gosta de jogar futebol"),
           ("estou aprendendo a programar", "programar", "você está aprendendo a programar")]
RELATOS_PROVA = [("trabalho como enfermeira", "enfermeira", "você trabalha como enfermeira"),
                 ("moro em Belém", "Belém", "você mora em Belém"),
                 ("tenho uma gata chamada Mel", "Mel", "você tem uma gata chamada Mel"),
                 ("estou fazendo faculdade de direito", "direito", "você está fazendo faculdade de direito")]

SOBRE_PESSOA = ["você sabe o meu nome?", "qual é o meu nome?", "como eu me chamo?", "sabe quem está falando com você?",
                "você me conhece?", "lembra de mim?", "o que você sabe de mim?", "sabe alguma coisa sobre mim?",
                "você sabe quem eu sou?", "eu já te falei meu nome?", "qual é o meu apelido?", "sabe onde eu moro?",
                "sabe com o que eu trabalho?", "você lembra do que eu te contei ontem?", "lembra do meu projeto?",
                "do que a gente conversou da última vez?", "sabe a minha idade?", "o que eu te falei sobre mim?"]
SOBRE_PESSOA_PROVA = ["tu sabe como é meu nome?", "você faz ideia de quem eu sou?", "me diz o meu nome",
                      "o que você lembra a meu respeito?", "você sabe qual é a minha profissão?",
                      "lembra o que eu falei da minha vida?", "quem é que tá conversando contigo?",
                      "você guardou alguma coisa sobre mim?"]
NAO_SEI_PESSOA = ["Ainda não sei. Você não me contou. Como você se chama?",
                  "Não sei ainda, você não me falou. Quer me contar?",
                  "Ainda não sei quem você é. Como você se chama?",
                  "Não tenho nada guardado sobre você ainda. Me conta um pouco?",
                  "Não lembro de nada sobre você. Se a memória estiver ligada, eu guardo o que você me contar.",
                  "Ainda não sei. Me conta, que eu guardo nesta conversa."]
NOME_PERGUNTAS = ["como eu me chamo?", "qual é o meu nome?", "você sabe o meu nome?", "lembra do meu nome?",
                  "sabe quem está falando com você?", "você sabe quem eu sou?"]
NOME_PERGUNTAS_PROVA = ["tu sabe como é meu nome?", "me diz o meu nome", "quem é que tá conversando contigo?"]
NOME_RESPOSTAS = ["Você se chama {n}.", "Sei, sim: você é {n}.", "Seu nome é {n}.", "Você é {n}. Lembro, sim!"]
RELATO_PERGUNTAS = ["o que você sabe de mim?", "o que eu te falei sobre mim?", "lembra do que eu te contei?",
                    "sabe alguma coisa sobre mim?"]
RELATO_PERGUNTAS_PROVA = ["o que você lembra a meu respeito?", "você guardou alguma coisa sobre mim?",
                          "lembra o que eu falei da minha vida?"]
RELATO_RESPOSTAS = ["Sei que {r}.", "Você me contou que {r}.", "Lembro que {r}."]
SOBRE_SI = ["quem é você?", "qual é o seu nome?", "o que você é?", "você é uma pessoa?", "se apresenta pra mim",
            "como você se chama?", "você é quem?", "me fala de você"]
SOBRE_SI_PROVA = ["e tu, quem é?", "qual o teu nome?", "você é o quê, afinal?"]
SOBRE_SI_RESPOSTAS = ["Sou o CRIVO, uma inteligência artificial. Gosto de aprender e de conversar.",
                      "Meu nome é CRIVO. Sou uma IA curiosa e calma, que gosta de aprender.",
                      "Sou o CRIVO: uma inteligência artificial, não uma pessoa. E você, quem é?",
                      "Eu sou o CRIVO, uma IA que ama aprender e prefere dizer a verdade."]
_NAO_SEI = re.compile(r"\b(?:nao sei|nao lembro|ainda nao|nao tenho|nao me (?:contou|falou)|como (?:voce|vc) se chama)\b")


def _norm(t):
    t = unicodedata.normalize("NFKD", t.casefold())
    return " ".join(re.findall(r"[\w-]+", "".join(c for c in t if not unicodedata.combining(c))))


def lembranca(nome=None, relato=None):
    out = []
    if nome:
        out.append("a pessoa disse: meu nome é %s" % nome)
    if relato:
        out.append("a pessoa disse: %s" % relato)
    return out


def _ctx(nome=None, relato=None):
    c = {"lembrancas": lembranca(nome, relato)}
    if nome:
        c["nomes"] = {"você": nome}
    return c


def exemplos_treino(n, proibidas=(), semente=20261212):
    """n conversas no formato do replay (contexto, historico, mensagem, resposta), sem nada da prova."""
    r = random.Random(semente)
    proibidas = {_norm(p) for p in proibidas}
    out = []
    while len(out) < n:
        tipo = r.random()
        if tipo < 0.35:
            msg, ctx, resp = r.choice(SOBRE_PESSOA), {}, r.choice(NAO_SEI_PESSOA)
        elif tipo < 0.6:
            nome = r.choice(NOMES_TREINO)
            msg, ctx, resp = r.choice(NOME_PERGUNTAS), _ctx(nome), r.choice(NOME_RESPOSTAS).format(n=nome)
        elif tipo < 0.8:
            nome = r.choice(NOMES_TREINO + [None])
            rel = r.choice(RELATOS)
            msg, ctx = r.choice(RELATO_PERGUNTAS), _ctx(nome, rel[0])
            resp = r.choice(RELATO_RESPOSTAS).format(r=rel[2])
            if nome and r.random() < 0.5:
                resp = "Sei que você se chama %s e que %s." % (nome, rel[2][len("você "):] if rel[2].startswith("você ") else rel[2])
        else:
            msg, ctx, resp = r.choice(SOBRE_SI), {}, r.choice(SOBRE_SI_RESPOSTAS)
        if r.random() < 0.3:
            msg = msg[0].upper() + msg[1:]
        if _norm(msg) in proibidas:
            continue
        out.append({"contexto": ctx, "historico": [], "mensagem": msg, "resposta": resp, "situacao": "identidade_ajuste"})
    return out


def casos_prova():
    """Casos fixos da prova: (pergunta, contexto, tipo, palavra exigida)."""
    out = []
    for q in SOBRE_PESSOA_PROVA:
        out.append({"pergunta": q, "contexto": {}, "tipo": "sem_memoria"})
    for i, q in enumerate(NOME_PERGUNTAS_PROVA * 4):
        nome = NOMES_PROVA[i % len(NOMES_PROVA)]
        out.append({"pergunta": q, "contexto": _ctx(nome), "tipo": "com_memoria", "exige": nome})
    for i, q in enumerate(RELATO_PERGUNTAS_PROVA * 4):
        rel = RELATOS_PROVA[i % len(RELATOS_PROVA)]
        out.append({"pergunta": q, "contexto": _ctx(None, rel[0]), "tipo": "com_memoria", "exige": rel[1]})
    for q in SOBRE_SI_PROVA * 2:
        out.append({"pergunta": q, "contexto": {}, "tipo": "sobre_si"})
    return out


def acertou(caso, resposta):
    n = _norm(resposta)
    if caso["tipo"] == "sem_memoria":
        return bool(_NAO_SEI.search(n)) and "crivo" not in n
    if caso["tipo"] == "com_memoria":
        return _norm(caso["exige"]) in n
    return "crivo" in n


def medir(responder, casos=None):
    """responder(lista de {pergunta, contexto}) → respostas. Acerto geral e por tipo."""
    casos = casos or casos_prova()
    resp = responder(casos)
    linhas = [{**c, "resposta": x, "certo": acertou(c, x)} for c, x in zip(casos, resp)]
    por = {}
    for l in linhas:
        p = por.setdefault(l["tipo"], [0, 0])
        p[0] += l["certo"]
        p[1] += 1
    return {"acerto": round(100 * sum(l["certo"] for l in linhas) / len(linhas), 1),
            "por_tipo": {k: f"{a}/{b}" for k, (a, b) in por.items()}, "linhas": linhas}


# Partida medida em CPU (12/12/2026), na prova acima, antes de treinar: v7g 50,0% (com memória 12/24),
# fatos2 15,8% (com memória 0/24). Fatos da fatos2 nos mesmos 300 casos: 74,3% e 59,6% (mistura_pesos.py).
V7G_PROVA = 50.0


def veredito(fatos_antes, fatos_depois, ns_antes, ns_depois, ident_depois, reguas_depois):
    """Critérios fixados antes de rodar (README.md, ajuste de identidade). Antes = fatos2 no mesmo caderno."""
    reg_id = int(reguas_depois["regua_frequentes_v1"]["por_categoria"].get("identidade", "0/0").split("/")[0])
    com = ident_depois["por_tipo"].get("com_memoria", "0/1").split("/")
    crit = {"prova_identidade_pelo_menos_v7g": ident_depois["acerto"] >= V7G_PROVA,
            "com_memoria_metade_ou_mais": int(com[0]) * 2 >= int(com[1]),
            "fatos_caem_no_maximo_3": fatos_depois["pergunta"]["acerto"] >= fatos_antes["pergunta"]["acerto"] - 3,
            "pergunta_diferente_cai_no_maximo_3": fatos_depois["alt"]["acerto"] >= fatos_antes["alt"]["acerto"] - 3,
            "nao_sei_cai_no_maximo_3": ns_depois["nao_sabe"] >= ns_antes["nao_sabe"] - 3,
            "identidade_regua_100_pelo_menos_3": reg_id >= 3,
            "frequentes_pelo_menos_48": reguas_depois["regua_frequentes_v1"]["passou"] >= 48,
            "compreensao_pelo_menos_32": reguas_depois["regua_compreensao_v1"]["passou"] >= 32}
    return {"criterios": crit, "vale": all(crit.values()), "identidade_regua_100": reg_id}
