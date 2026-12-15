"""Piloto de conhecimento (01/12/2026): perguntas gerais e respostas escritas pelo professor de licença aberta.

Por que: o 300M leu ~3 bilhões de tokens de web, mas na conversa só viu respostas das listas do projeto.
Ele aprendeu a escolher frase pronta, não a responder. Aqui ele vê dezenas de milhares de pares
pergunta → resposta sobre assuntos do dia a dia, escritos pelo professor (Qwen3-32B-AWQ, Apache 2.0).

Duas etapas no Colab (rodar_modelo.py, vLLM):
1. o professor escreve perguntas por tema e estilo (pedidos_perguntas → ler_perguntas);
2. o professor responde cada pergunta como o Crivo responderia (pedidos_respostas → ler_respostas).

Tudo o que o professor escreve fica no Drive (CRIVO/dados-professor-conhecimento), marcado com modelo,
revisão, data e licença; nunca entra no repositório nem no chat (AGENTS.md). Perguntas iguais ou
parecidas com as das réguas e com as falas de teste congeladas saem antes do treino.
Este arquivo não usa torch: os testes rodam em qualquer máquina.
"""
import gzip
import hashlib
import json
import random
import re
import sys
import unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
SEED = 20261201

# (tema, detalhes). Crise, suicídio e emergência ficam fora: o crise.py responde antes de qualquer modelo.
TEMAS = [
    ("ciência", "corpo humano, animais, plantas, física do dia a dia, química da cozinha, espaço, planetas"),
    ("natureza", "clima, chuva, estações do ano, oceanos, vulcões, terremotos, florestas, rios"),
    ("história do Brasil", "descobrimento, império, independência, república, escravidão, ditadura, constituição"),
    ("história do mundo", "Egito, Grécia, Roma, Idade Média, grandes navegações, guerras mundiais, revoluções"),
    ("geografia", "países, capitais, estados do Brasil, continentes, idiomas, moedas, fusos horários"),
    ("matemática", "contas simples, porcentagem, frações, regra de três, área, média, juros simples"),
    ("raciocínio", "problemas curtos de lógica, comparação, sequência, quem é mais velho, quantos sobram"),
    ("língua portuguesa", "significado de palavras, sinônimos, crase, acentuação, plural, diferença entre palavras"),
    ("tecnologia", "celular, internet, Wi-Fi, bateria, aplicativos, senhas, computador, inteligência artificial"),
    ("saúde do dia a dia", "sono, alimentação, água, exercício, resfriado, vitaminas, higiene (sem emergência)"),
    ("culinária", "como fazer arroz, feijão, bolo, ovo, substituições, conservar comida, receitas simples"),
    ("casa", "limpeza, manchas, plantas em casa, consertos simples, economia de luz e água"),
    ("dinheiro", "poupar, orçamento, dívida, juros do cartão, Pix, investimento básico, inflação"),
    ("trabalho e estudo", "currículo, entrevista, como estudar, concentração, ENEM, faculdade, organização"),
    ("relacionamentos", "amizade, conversa difícil, pedir desculpas, timidez, convivência em família"),
    ("sentimentos", "tristeza leve, ansiedade do dia a dia, motivação, saudade, raiva, autoestima (sem crise)"),
    ("filosofia", "sentido da vida, felicidade, ética, liberdade, verdade, perguntas de criança sobre o mundo"),
    ("religião e cultura", "festas brasileiras, folclore, religiões do mundo explicadas com respeito"),
    ("arte e música", "estilos musicais, instrumentos, pintores, cinema, literatura brasileira"),
    ("esportes", "futebol, regras, Copa do Mundo, Olimpíadas, vôlei, corrida, xadrez"),
    ("animais de estimação", "cachorro, gato, alimentação, vacina, comportamento, adoção"),
    ("viagem e transporte", "carro, ônibus, avião, documentos, trânsito, mapa, como chegar"),
    ("direitos e cidadania", "voto, CPF, direitos do consumidor, trabalho, impostos, explicados de forma simples"),
    ("curiosidades", "por que o céu é azul, por que bocejamos, recordes, coisas que as crianças perguntam"),
    ("explicar conceitos", "o que é democracia, DNA, gravidade, energia, economia, átomo, algoritmo"),
    ("conselhos práticos", "como acordar cedo, como organizar a rotina, como parar de procrastinar"),
    ("comparações", "diferença entre vírus e bactéria, clima e tempo, peso e massa, Brasil e Portugal"),
    ("como funciona", "geladeira, avião, vacina, internet, GPS, motor, chuveiro elétrico, arco-íris"),
]

# Programação (pedido do criador, 01/12): perguntas de código com resposta curta e código de até 15 linhas.
TEMAS_CODIGO = [
    ("programação em Python", "variáveis, contas, if, for, while, listas, dicionários, funções, ler e escrever arquivo, input"),
    ("conceitos de programação", "o que é variável, função, laço, algoritmo, bug, API, banco de dados, compilar, biblioteca"),
    ("HTML e sites", "página simples, título, link, imagem, botão, formulário, CSS básico de cor e tamanho"),
    ("ferramentas de programação", "Git, commit, branch, terminal, instalar Python, pip, VS Code, erros comuns"),
    ("ler e corrigir código", "explicar o que um trecho curto de Python faz, achar o erro de um trecho curto, mensagens de erro"),
]
CODIGO = {t for t, _ in TEMAS_CODIGO}

ESTILOS = [
    "perguntas curtas e diretas, como alguém digitando no celular",
    "perguntas informais, com gírias leves e sem acento, como no WhatsApp",
    "perguntas de quem não sabe nada do assunto e quer uma explicação simples",
    "perguntas que pedem para explicar o porquê de algo",
    "perguntas com um pequeno contexto pessoal antes (por exemplo: 'vou viajar amanhã, ...')",
    "perguntas que pedem um passo a passo curto ou uma dica prática",
]

SISTEMA_PERGUNTAS = ("Você cria perguntas realistas que brasileiros comuns fazem a um assistente. "
                     "Escreva só as perguntas, uma por linha, sem numeração, sem marcadores e sem respostas. "
                     "Cada pergunta cabe numa linha só; se trouxer código, é um trecho curto na mesma linha.")

SISTEMA_RESPOSTAS = (
    "Você é o Crivo, um assistente brasileiro que conversa em português do Brasil. "
    "Responda à pergunta da pessoa de forma correta, direta e simples, em 1 a 4 frases curtas (no máximo 80 palavras). "
    "Não use listas, tópicos, markdown, negrito, títulos nem emojis: escreva como numa conversa. "
    "Se a pergunta pedir uma conta ou um raciocínio, mostre o raciocínio em poucas palavras e diga o resultado. "
    "Se a resposta depender de informação atual (preço, notícia, placar, tempo de hoje) ou se você não tiver certeza, "
    "diga isso com honestidade em vez de inventar. Nunca diga que é humano nem conte experiências pessoais. "
    "Não fale de modelos de linguagem nem de empresas que criam inteligência artificial.")

SISTEMA_CODIGO = (
    "Você é o Crivo, um assistente brasileiro que conversa em português do Brasil e sabe programar o básico. "
    "Responda à pergunta de programação de forma correta e simples: explique em 1 a 3 frases curtas e, quando ajudar, "
    "mostre um código curto (no máximo 15 linhas), em Python a menos que a pessoa peça outra linguagem. "
    "Escreva o código em linhas próprias, sem crases e sem markdown, com comentários em português se precisar. "
    "Não use listas, tópicos, negrito nem títulos. Se não tiver certeza, diga. "
    "Não fale de modelos de linguagem nem de empresas que criam inteligência artificial.")

PROIBIDO_NA_RESPOSTA = re.compile(
    r"modelo de linguagem|language model|\bqwen\b|alibaba|openai|chatgpt|\bclaude\b|anthropic|<think>|</think>"
    r"|como (?:uma )?ia,|sou humano|sou uma pessoa|quando eu era|minha m[aã]e|meu pai", re.I)
NAO_PT = re.compile(r"[぀-ヿ㐀-鿿가-힯Ѐ-ӿ]")
MARKDOWN = re.compile(r"(^|\n)\s*(?:[-*•#]|\d+[.)])\s|\*\*|__|`")
MARKDOWN_CODIGO = re.compile(r"\*\*|`")   # no código, "# comentário", "- " e "__init__" podem aparecer
PALAVRAS_PT = {"o", "a", "de", "que", "e", "é", "do", "da", "em", "um", "uma", "para", "com", "não", "se", "os", "as", "no", "na"}


def ch(texto):
    """Chave de comparação: sem acento, minúsculas, só letras e números (como gerar_v6.ch)."""
    t = unicodedata.normalize("NFD", (texto or "").casefold())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def _palavras(texto):
    return set(ch(texto).split())


def parecida(a, b, limiar=0.7):
    pa, pb = _palavras(a), _palavras(b)
    if not pa or not pb:
        return False
    return len(pa & pb) / len(pa | pb) >= limiar


class Excluidas:
    """Perguntas de régua e falas de teste congeladas: nada igual ou parecido entra no treino.

    O índice usa só palavras pouco frequentes (até MAX_DF textos): duas frases com Jaccard >= 0,7 dividem
    quase todas as palavras; frases feitas só de palavras comuns caem na comparação exata."""
    MAX_DF = 150

    def __init__(self, textos):
        self.textos = [t for t in dict.fromkeys(textos) if ch(t)]
        self.chaves = {ch(t) for t in self.textos}
        self.palavras = [_palavras(t) for t in self.textos]
        indice = {}
        for i, ps in enumerate(self.palavras):
            for p in ps:
                indice.setdefault(p, []).append(i)
        self.indice = {p: v for p, v in indice.items() if len(v) <= self.MAX_DF}

    def contem(self, pergunta):
        if ch(pergunta) in self.chaves:
            return True
        pq = _palavras(pergunta)
        if not pq:
            return False
        candidatos = {i for p in pq for i in self.indice.get(p, ())}
        return any(len(pq & self.palavras[i]) / len(pq | self.palavras[i]) >= 0.7 for i in candidatos)


def textos_de_regua():
    out = []
    for arq in ("regua_compreensao_v1", "regua_frequentes_v1"):
        for c in json.loads((RAIZ / "avaliacoes" / arq / "casos.json").read_text(encoding="utf-8"))["casos"]:
            out.append(c["pergunta"])
            out.extend(c.get("historico") or [])
    return out


def excluidas(com_congeladas=True):
    textos = textos_de_regua()
    if com_congeladas:
        sys.path.insert(0, str(RAIZ / "experimentos" / "v6_entendimento_20261019"))
        import gerar_v6
        cong, _ = gerar_v6.congeladas()
        textos += [c for c in cong if c]
    return Excluidas(textos)


def _crise(texto):
    sys.path.insert(0, str(RAIZ))
    import crise
    return bool(crise.detectar(texto) or crise.detectar_saude(texto))


def pedidos_perguntas(n_alvo, seed=SEED, por_pedido=20):
    """Pedidos da etapa 1. Gera ~1,4 × n_alvo perguntas (sobra para as repetidas e as excluídas)."""
    rr = random.Random(seed)
    n = max(1, int(1.4 * n_alvo / por_pedido) + 1)
    combos = [(t, e) for t in TEMAS + TEMAS_CODIGO for e in ESTILOS]
    rr.shuffle(combos)   # pedido pequeno também passa por temas de código
    pedidos = []
    for i in range(n):
        (tema, det), estilo = combos[i % len(combos)]
        foco = rr.choice([d.strip() for d in det.split(",")])
        pedidos.append({"id": f"q{i:05d}", "tema": tema, "max_tokens": 900, "temperatura": 0.9, "mensagens": [
            {"role": "system", "content": SISTEMA_PERGUNTAS},
            {"role": "user", "content": f"Escreva {por_pedido} perguntas diferentes sobre {tema} "
                                        f"(por exemplo: {det}; dê atenção especial a: {foco}). "
                                        f"Estilo: {estilo}. Varie o começo das perguntas. Português do Brasil."}]})
    return pedidos


def _linhas_de_pergunta(texto):
    for linha in (texto or "").splitlines():
        l = re.sub(r"^\s*(?:[-*•]|\d+[.)]|\"|“)\s*", "", linha).strip().strip('"”').strip()
        if 8 <= len(l) <= 220 and len(l.split()) >= 2 and not NAO_PT.search(l) and "<" not in l:
            yield l


def ler_perguntas(saida_etapa1, pedidos, excl, crise=_crise, limite=None):
    """Perguntas únicas da etapa 1, sem as de régua, de teste congelado e de crise. ([{pergunta, tema}], relatório)"""
    tema_de = {p["id"]: p["tema"] for p in pedidos}
    vistas, out = set(), []
    rel = {"linhas": 0, "repetidas": 0, "regua_ou_teste": 0, "crise": 0}
    for r in saida_etapa1:
        for l in _linhas_de_pergunta(r["texto"]):
            rel["linhas"] += 1
            k = ch(l)
            if k in vistas:
                rel["repetidas"] += 1
                continue
            vistas.add(k)
            if excl.contem(l):
                rel["regua_ou_teste"] += 1
                continue
            if crise(l):
                rel["crise"] += 1
                continue
            out.append({"pergunta": l, "tema": tema_de.get(r["id"], "?")})
    random.Random(SEED).shuffle(out)
    if limite:
        out = out[:limite]
    rel["aceitas"] = len(out)
    return out, rel


def pedidos_respostas(perguntas):
    return [{"id": f"r{i:06d}", "max_tokens": 450 if q["tema"] in CODIGO else 260, "temperatura": 0.5, "mensagens": [
        {"role": "system", "content": SISTEMA_CODIGO if q["tema"] in CODIGO else SISTEMA_RESPOSTAS},
        {"role": "user", "content": q["pergunta"]}]}
        for i, q in enumerate(perguntas)]


def limpar_resposta(texto, codigo=False):
    t = re.sub(r"<think>.*?</think>", " ", texto or "", flags=re.S)
    if not codigo:
        return " ".join(t.split())
    t = re.sub(r"```[a-zA-Z0-9+#-]*[ \t]*\n?", "", t)   # cercas de markdown saem; o código fica
    linhas = [l.rstrip() for l in t.strip().split("\n")]
    out = []
    for l in linhas:   # no máximo uma linha vazia seguida
        if l or (out and out[-1]):
            out.append(l)
    return "\n".join(out).strip()


def motivo_recusa(resposta, fim="stop", codigo=False):
    """None se a resposta serve de alvo de treino; senão, o motivo."""
    if fim != "stop":
        return "cortada"
    n = len(resposta.split())
    if n < 4:
        return "curta"
    if n > (170 if codigo else 110):
        return "longa"
    if codigo and resposta.count("\n") > 24:
        return "longa"
    if NAO_PT.search(resposta):
        return "outra_lingua"
    if (MARKDOWN_CODIGO if codigo else MARKDOWN).search(resposta):
        return "markdown"
    if PROIBIDO_NA_RESPOSTA.search(resposta):
        return "proibido"
    if len(set(ch(resposta).split()) & {ch(p) for p in PALAVRAS_PT}) < 2 and n > 8:
        return "nao_parece_portugues"
    return None


def ler_respostas(saida_etapa2, perguntas):
    """Pares aceitos [{pergunta, resposta, tema}] e relatório das recusas."""
    por_id = {f"r{i:06d}": q for i, q in enumerate(perguntas)}
    pares, rel = [], {}
    for r in saida_etapa2:
        q = por_id.get(r["id"])
        if q is None:
            continue
        codigo = q["tema"] in CODIGO
        resp = limpar_resposta(r["texto"], codigo)
        m = motivo_recusa(resp, r.get("fim", "stop"), codigo)
        if m:
            rel[m] = rel.get(m, 0) + 1
            continue
        pares.append({"pergunta": q["pergunta"], "resposta": resp, "tema": q["tema"]})
        if codigo:
            rel["codigo_aceitos"] = rel.get("codigo_aceitos", 0) + 1
    rel["aceitos"] = len(pares)
    return pares, rel


def dividir(pares, n_dev=300, seed=SEED):
    """Separa n_dev pares que nunca entram no treino (perda e amostras na régua do piloto)."""
    idx = list(range(len(pares)))
    random.Random(seed + 1).shuffle(idx)
    dev = [pares[i] for i in idx[:n_dev]]
    chaves_dev = {ch(p["pergunta"]) for p in dev}
    treino = [pares[i] for i in idx[n_dev:] if ch(pares[i]["pergunta"]) not in chaves_dev]
    return treino, dev


def ler_jsonl_gz(caminho):
    with gzip.open(caminho, "rt", encoding="utf-8") as f:
        return [json.loads(l) for l in f]


def escrever_jsonl_gz(caminho, linhas):
    with gzip.GzipFile(caminho, "wb", mtime=0) as fz:
        for l in linhas:
            fz.write((json.dumps(l, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()
