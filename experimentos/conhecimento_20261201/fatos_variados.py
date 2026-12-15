"""O Crivo guarda um fato melhor se o vê escrito de vários jeitos?

Pessoas fictícias (o modelo não pode saber delas antes). Cada pessoa tem 4 fatos.
Metade das pessoas aparece também em perguntas e respostas (ensina o formato).
A outra metade aparece SÓ nas biografias: o teste é perguntar sobre ela.

  UMA:    a mesma biografia repetida R vezes, sempre com as mesmas palavras
  VARIAS: R biografias com os mesmos fatos, escritas de jeitos diferentes
Mesmo número de repetições e quase o mesmo número de tokens.

Inspirado em Allen-Zhu & Li, "Physics of Language Models 3.1" (2023).
Tudo gerado por modelo de frases deste script; nenhum modelo de terceiros.
"""
import json, math, random, sys, time
from pathlib import Path
import numpy as np, torch, torch.nn.functional as F

RAIZ = Path(__file__).resolve().parents[2]
for p in (RAIZ, RAIZ / "scripts"):
    sys.path.insert(0, str(p))
import linguagem_profunda as lp, quantizar_q8
from tokenizers import Tokenizer

torch.set_num_threads(4)
SEED = 7
MODELO = sys.argv[1] if len(sys.argv) > 1 else "conversa46m_v7c_pt"
CONDICAO = sys.argv[2] if len(sys.argv) > 2 else "VARIAS"
N, R, EPOCAS, LR = int(sys.argv[3]) if len(sys.argv) > 3 else 120, 6, 8, 2e-4
SAIDA = Path(__file__).parent / "resultados_fatos_variados" / f"fatos_{MODELO}_{CONDICAO}.json"

NOMES = "Abelardo Brasília Cleonice Dagoberto Edenilza Florisvaldo Gercina Hermógenes Iolanda Jurandir Laudelina Manoelito Nadir Oswaldina Petrônio Quitéria Rosalvo Sebastiana Tibúrcio Ubaldina Valdomiro Zulmira Anacleto Benedita Clodoaldo Deolinda Eustáquio Filomena Genésio Honorina Ireneu Joventina".split()
SOBRENOMES = "Arrudão Belchior Cavalcante Damasceno Esteves Furtado Guimarães Holanda Itaboraí Jacarandá Lacerda Magalhães Nogueira Ourique Pimentel Quaresma Rebouças Sampaio Toledo Uchoa Valadares Xavier Zanetti Bittencourt".split()
CIDADES = "Manaus Recife Curitiba Salvador Fortaleza Goiânia Belém Natal Maceió Teresina Cuiabá Florianópolis Vitória Aracaju Macapá Palmas Londrina Joinville Pelotas Uberlândia".split()
PROFISSOES = "padeiro dentista carpinteiro astrônomo enfermeiro pescador arquiteto veterinário eletricista jornalista farmacêutico agricultor bibliotecário piloto geólogo costureiro".split()
INSTRUMENTOS = "violão sanfona flauta piano bateria cavaquinho trompete violino saxofone pandeiro".split()
FRUTAS = "manga caju goiaba acerola jabuticaba maracujá pitanga graviola abacaxi cupuaçu".split()

rng = random.Random(SEED)
pares = rng.sample([(a, b) for a in NOMES for b in SOBRENOMES], N)
pessoas = [dict(nome=f"{a} {b}", cidade=rng.choice(CIDADES), prof=rng.choice(PROFISSOES),
                inst=rng.choice(INSTRUMENTOS), fruta=rng.choice(FRUTAS)) for a, b in pares]
treino_qa, teste = pessoas[: N // 2], pessoas[N // 2:]

FRASES = {  # vários jeitos de dizer cada fato; {n} nome, {p} pronome-sujeito
    "cidade": ["{n} nasceu em {cidade}.", "A cidade natal de {n} é {cidade}.", "{n} veio ao mundo em {cidade}.",
               "Foi em {cidade} que {n} nasceu.", "{n} é natural de {cidade}.", "{n} nasceu na cidade de {cidade}."],
    "prof": ["{n} trabalha como {prof}.", "A profissão de {n} é {prof}.", "{n} ganha a vida como {prof}.",
             "Hoje {n} é {prof}.", "{n} escolheu a carreira de {prof}.", "No trabalho, {n} atua como {prof}."],
    "inst": ["{n} toca {inst}.", "O instrumento de {n} é o {inst}.", "Nas horas vagas, {n} toca {inst}.",
             "{n} aprendeu a tocar {inst}.", "Quem ouve {n} tocar {inst} se encanta.", "{n} sabe tocar {inst}."],
    "fruta": ["A fruta favorita de {n} é {fruta}.", "{n} adora {fruta}.", "{n} prefere {fruta} a qualquer outra fruta.",
              "Se tiver {fruta}, {n} come na hora.", "{n} gosta mais de {fruta}.", "Para {n}, nenhuma fruta supera {fruta}."],
}
PERGUNTAS = {"cidade": ("Onde {n} nasceu?", "{n} nasceu em {cidade}."),
             "prof": ("Qual é a profissão de {n}?", "{n} trabalha como {prof}."),
             "inst": ("Que instrumento {n} toca?", "{n} toca {inst}."),
             "fruta": ("Qual é a fruta favorita de {n}?", "A fruta favorita de {n} é {fruta}.")}


def bio(p, k, variar):
    if not variar:
        return " ".join(FRASES[a][0].format(n=p["nome"], **p) for a in FRASES)
    r = random.Random(hash((p["nome"], k)) & 0xFFFF)
    atributos = list(FRASES)
    r.shuffle(atributos)
    return " ".join(FRASES[a][(k + i) % 6].format(n=p["nome"], **p) for i, a in enumerate(atributos))


tok = Tokenizer.from_file(str(RAIZ / "artefatos" / MODELO / "tokenizer.json"))
E = {s: tok.token_to_id(s) for s in ("<documento>", "<usuario>", "<assistente>", "<fim>", "<pad>")}
cod = lambda s: tok.encode(s, add_special_tokens=False).ids


def ex_bio(texto):
    ids = [E["<documento>"]] + cod(texto) + [E["<fim>"]]
    return ids, ids[1:] + [-100]


def ex_qa(p, a):
    q, r = PERGUNTAS[a]
    pre = [E["<usuario>"]] + cod(q.format(n=p["nome"])) + [E["<fim>"], E["<assistente>"]]
    resp = cod(" " + r.format(n=p["nome"], **p)) + [E["<fim>"]]
    ids = pre + resp
    alvos = [-100] * (len(pre) - 1) + resp + [-100]
    return ids, alvos


dados = [ex_bio(bio(p, k, CONDICAO == "VARIAS")) for p in pessoas for k in range(R)]
dados += [ex_qa(p, a) for p in treino_qa for a in PERGUNTAS] * 2
tokens = sum(len(d[0]) for d in dados)

pesos, meta = quantizar_q8.carregar(RAIZ / "artefatos" / MODELO / "pesos_numpy.npz")
cfg = meta.get("config") or {k: (float(meta[k]) if k == "dropout" else int(meta[k]))
                              for k in ("vocabulario", "dimensao", "camadas", "cabecas", "contexto", "dropout")}
modelo = lp.LinguagemProfunda(lp.Configuracao(**dict(cfg, dropout=0.0)))
modelo.load_state_dict({k: torch.from_numpy(v) for k, v in pesos.items()})


@torch.no_grad()
def responder(p, a):
    modelo.eval()
    q, _ = PERGUNTAS[a]
    ids = [E["<usuario>"]] + cod(q.format(n=p["nome"])) + [E["<fim>"], E["<assistente>"]]
    x = torch.tensor([ids])
    out = []
    for _ in range(24):
        nxt = int(modelo(x)[0][0, -1].argmax())
        if nxt == E["<fim>"]:
            break
        out.append(nxt)
        x = torch.cat([x, torch.tensor([[nxt]])], 1)
    return tok.decode(out)


def acerto(grupo):
    ok, ex = 0, []
    chave = {"cidade": "cidade", "prof": "prof", "inst": "inst", "fruta": "fruta"}
    for p in grupo:
        for a in PERGUNTAS:
            r = responder(p, a)
            # certo = tem a resposta certa e nenhuma das outras opções da mesma lista
            lista = {"cidade": CIDADES, "prof": PROFISSOES, "inst": INSTRUMENTOS, "fruta": FRUTAS}[a]
            achou = [v for v in lista if v.lower() in r.lower()]
            certo = achou == [p[chave[a]]]
            ok += certo
            if len(ex) < 4:
                ex.append((p["nome"], a, r, certo))
    return ok / (4 * len(grupo)), ex


# acaso: chutar sempre a opção mais comum
def acaso(grupo):
    s = 0
    for a, lista in (("cidade", CIDADES), ("prof", PROFISSOES), ("inst", INSTRUMENTOS), ("fruta", FRUTAS)):
        cont = {}
        for p in pessoas:
            cont[p[a]] = cont.get(p[a], 0) + 1
        mais = max(cont, key=cont.get)
        s += sum(p[a] == mais for p in grupo)
    return s / (4 * len(grupo))


opt = torch.optim.AdamW(modelo.parameters(), lr=LR, weight_decay=0.0)
LOTE = 16
passos = EPOCAS * math.ceil(len(dados) / LOTE)
sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / 20) * 0.5 * (1 + math.cos(math.pi * s / passos)))
print(f"{MODELO} {CONDICAO}: {N} pessoas, {len(dados)} exemplos, {tokens} tokens/época, {passos} passos", flush=True)
t0, passo = time.time(), 0
r_ep = random.Random(SEED)
for ep in range(EPOCAS):
    modelo.train()
    r_ep.shuffle(dados)
    soma = 0
    for i in range(0, len(dados), LOTE):
        lote = dados[i:i + LOTE]
        L = max(len(d[0]) for d in lote)
        x = torch.tensor([d[0] + [E["<pad>"]] * (L - len(d[0])) for d in lote])
        y = torch.tensor([d[1] + [-100] * (L - len(d[1])) for d in lote])
        _, perda = modelo(x, y)
        opt.zero_grad()
        perda.backward()
        torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0)
        opt.step(); sched.step(); passo += 1
        soma += perda.item()
    print(f"época {ep+1}/{EPOCAS} perda {soma / math.ceil(len(dados)/LOTE):.3f} ({time.time()-t0:.0f}s)", flush=True)

a_treino, ex_tr = acerto(treino_qa)
a_teste, ex_te = acerto(teste)
res = dict(modelo=MODELO, condicao=CONDICAO, pessoas=N, repeticoes=R, epocas=EPOCAS, tokens_epoca=tokens,
           acerto_pessoas_com_perguntas=a_treino, acerto_pessoas_so_biografia=a_teste,
           acaso=acaso(teste), exemplos_teste=ex_te, minutos=round((time.time() - t0) / 60, 1))
print(json.dumps(res, ensure_ascii=False, indent=1), flush=True)
SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1))
