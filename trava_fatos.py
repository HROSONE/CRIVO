"""Trava dos fatos aprendidos: o 300M da tentativa 2 só afirma fato que a lista confere.

10/12/2026, decisão do criador: "pode colocar ele no app e montar trava". A tentativa 2 do piloto de fatos
(experimentos/conhecimento_20261201/README.md) guardou fatos de verdade (73,5% de acerto em fatos que ele
só viu em biografias), mas não sabe quando não sabe: inventa sobre pessoa que não existe (12,7% de "não sei").
Treinar mais não resolve isso; esta trava fica fora do modelo:

- a pergunta fala de uma das 24 mil entidades do treino (artefatos/trava_fatos_pt, Wikidata CC0): o modelo
  responde, e a resposta só passa se trouxer um valor certo da lista (o fato perguntado, quando dá para saber
  qual é) e nenhum número ou nome que não esteja na lista ou na fala;
- não fala de nenhuma: o caminho de sempre, em que o modelo só passa se disser que não sabe.

Nenhum modelo de terceiros entra aqui: a lista vem do Wikidata, e a conferência é por regra.
"""
import gzip
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parent / "artefatos" / "trava_fatos_pt" / "entidades_aprendidas.json.gz"
MAX_PALAVRAS = 8
# Nome de uma palavra só que também é palavra comum não conta como entidade ("Terra", "Sol", "Ouro").
COMUNS = {"terra", "sol", "lua", "ouro", "prata", "ferro", "agua", "fogo", "amor", "vida", "rio", "mar", "deus",
          "sim", "nao"}
_PERGUNTA = re.compile(r"\?|^(?:quem|quando|onde|qual|quais|que|o que|em que|de que|como|quantos|quantas)\b")
_NAO_SEI = re.compile(r"\b(?:nao sei|nao conheco|nao tenho (?:essa |uma |a )?(?:informacao|resposta)|nao faco ideia|"
                      r"nunca ouvi)\b")


def normalizar(texto):
    t = unicodedata.normalize("NFKD", texto.casefold())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.findall(r"[\w-]+", t))


@lru_cache(maxsize=1)
def indice():
    """{nome normalizado: [entidade, ...]} das entidades aprendidas; {} sem o arquivo."""
    if not ARQUIVO.is_file():
        return {}
    dados = json.loads(gzip.open(ARQUIVO).read().decode("utf-8"))
    out = {}
    for e in dados["entidades"]:
        n = normalizar(e["n"])
        if len(n) < 3 or (" " not in n and n in COMUNS):
            continue
        out.setdefault(n, []).append(e)
    return out


def entidade(fala):
    """As entidades aprendidas que a pergunta cita (o nome mais longo), ou None se não é pergunta ou não cita."""
    n = normalizar(fala)
    if not n or not _PERGUNTA.search(fala.strip().casefold() + " ") and not _PERGUNTA.search(n):
        return None
    ind = indice()
    if not ind:
        return None
    palavras = n.split()
    sem_acento = unicodedata.normalize("NFKD", fala)
    originais = re.findall(r"[\w-]+", "".join(c for c in sem_acento if not unicodedata.combining(c)))
    for tam in range(min(MAX_PALAVRAS, len(palavras)), 0, -1):
        for i in range(len(palavras) - tam + 1):
            achadas = ind.get(" ".join(palavras[i:i + tam]))
            if tam == 1 and achadas:
                # Palavra comum ("como", "natal", "porto") só é nome escrita com maiúscula fora do começo da frase.
                nome = len(originais) == len(palavras) and i > 0 and originais[i][:1].isupper()
                achadas = [e for e in achadas if not e.get("m") or nome]
            if achadas:
                return _pessoa_pelo_sobrenome(" ".join(palavras[i:i + tam]), achadas, fala)
    return None


_SOBRENOMES = None


def _pessoa_pelo_sobrenome(chave, achadas, fala):
    """"Onde Santos Dumont nasceu?": o nome curto é a cidade mineira, mas nascer e morrer são de pessoa.
    Se nenhuma entidade achada tem o fato pedido e uma só pessoa aprendida termina com esse nome
    (duas palavras ou mais), vale a pessoa."""
    global _SOBRENOMES
    pedidas = [c for c in chaves_perguntadas(fala) if c.startswith(("nascimento", "morte"))]
    if not pedidas or len(chave.split()) < 2 or any(set(pedidas) & set(e.get("f", {})) for e in achadas):
        return achadas
    if _SOBRENOMES is None:
        _SOBRENOMES = {}
        for nome, ents in indice().items():
            partes = nome.split()
            for e in ents:
                if e.get("c") == "pessoa":
                    for k in range(1, len(partes) - 1):
                        _SOBRENOMES.setdefault(" ".join(partes[k:]), []).append(e)
    pessoas = {e["q"]: e for e in _SOBRENOMES.get(chave, [])}
    # "chave": o nome curto da pergunta, para a pergunta ao modelo levar o nome com que ele aprendeu.
    return [dict(next(iter(pessoas.values())), chave=chave)] if len(pessoas) == 1 else achadas


def com_nome_aprendido(fala, achadas):
    """"onde Santos Dumont nasceu?" → "onde Alberto Santos Dumont nasceu?": o modelo aprendeu o nome inteiro."""
    chave = achadas[0].get("chave") if achadas else None
    if not chave:
        return fala
    padrao = r"(?<![\w])" + r"[\W_]+".join(re.escape(p) for p in chave.split()) + r"(?![\w])"
    return re.sub(padrao, achadas[0]["n"], fala, count=1, flags=re.IGNORECASE)


def chaves_perguntadas(fala):
    """Os fatos que a pergunta pede, quando dá para saber; () quando qualquer fato serve."""
    n = normalizar(fala)
    nasc, morte = re.search(r"\bnasc\w*|\bnatal\b", n), re.search(r"\bmorr\w*|\bfalec\w*|\bmorte\b", n)
    quando = re.search(r"\b(?:quando|ano|data)\b", n)
    onde = re.search(r"\b(?:onde|cidade|lugar|local)\b", n)
    if nasc and quando:
        return ("nascimento_ano",)
    if nasc and onde or re.search(r"\bnatal\b", n):
        return ("nascimento_local",)
    if morte and quando:
        return ("morte_ano",)
    if morte and onde:
        return ("morte_local",)
    if re.search(r"\bcapital\b", n):
        return ("capital",)
    if re.search(r"\b(?:lancad\w*|estre\w*|publicad\w*|fundad\w*|criad\w*)\b", n) and quando:
        return ("ano", "lancamento", "fundacao", "publicacao")
    return ()


def fontes(achadas):
    """Os valores da lista, como texto, para a conferência de números e nomes do formato."""
    return " ".join(e["n"] + " " + " ".join(v for vs in e["f"].values() for v in vs) for e in achadas)


def _tem(resposta, valor):
    t = " " + normalizar(resposta) + " "
    v = normalizar(valor)
    if re.fullmatch(r"\d+", v):
        return re.search(r"(?<!\d)" + v + r"(?!\d)", t) is not None
    return bool(v) and (" " + v + " ") in t


def conferir(resposta, achadas, fala, aceita_nao_sei=True):
    """Falhas da trava (lista vazia: passa). Dizer que não sabe passa, se aceita_nao_sei."""
    if _NAO_SEI.search(normalizar(resposta)):
        return [] if aceita_nao_sei else ["trava:nao_sei_no_lugar_da_resposta"]
    pedidas = chaves_perguntadas(fala)
    for e in achadas:
        valores = [v for k, vs in e["f"].items() if not pedidas or any(k.startswith(p) for p in pedidas) for v in vs]
        if not valores and pedidas:
            continue   # a lista não tem o fato pedido desta entidade
        # O nome dele não conta como fato: "Alberto Santos Dumont nasceu em Guarujá" passava porque ele
        # nasceu na cidade de Santos Dumont (conversa exploratória de 15/12/2026). Sai a primeira menção.
        sem_nome = " " + normalizar(resposta) + " "
        for nome in (e["n"], e.get("chave") or ""):
            alvo = " " + normalizar(nome) + " "
            if nome and alvo in sem_nome:
                sem_nome = sem_nome.replace(alvo, " ", 1)
                break
        if any(_tem(sem_nome, v) for v in valores):
            return []
    if pedidas and not any(any(k.startswith(p) for p in pedidas) for e in achadas for k in e["f"]):
        return ["trava:fato_fora_da_lista"]
    return ["trava:nao_confere_com_a_lista"]
