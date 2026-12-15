"""De quem a pessoa está falando: o fio das perguntas de continuação sobre alguém da vida dela.

Conversa real de 15/12/2026: "meu cachorro se chama Thor", "ele tem 5 anos", "quantos anos ele tem?".
A última pergunta caía na ficha do solstício (a palavra "anos"), porque cada pergunta era lida sozinha.
Aqui o CRIVO guarda o que a pessoa contou sobre o último ser que ela apresentou ("Thor tem 5 anos") e,
enquanto a conversa segue nele, responde ao "ele/ela" com o que foi contado ou diz que isso ela ainda
não contou. Não inventa nada: só repete as palavras da própria pessoa.
"""
import re
import unicodedata

_APRESENTA = re.compile(
    r"\b(meu|minha)\s+([a-zà-ú]+(?:\s+[a-zà-ú]+)?)\s+(?:se\s+chama|chama|é\s+o|é\s+a|eh\s+o|eh\s+a)\s+"
    r"([A-ZÀ-Ú][\wà-ú]+(?:\s+[A-ZÀ-Ú][\wà-ú]+)?)")
_FATO = re.compile(r"^\s*(?:e\s+|mas\s+|ah\s+)?(ele|ela)\s+(.+?)\s*[.!]*\s*$", re.IGNORECASE)
_PERGUNTA = re.compile(r"(?<![\w])(ele|ela|dele|dela|nele|nela)(?![\w])", re.IGNORECASE)
_VAZIAS = {"o", "a", "os", "as", "um", "uma", "de", "do", "da", "e", "que", "ele", "ela", "dele", "dela",
           "nele", "nela", "qual", "quais", "quem", "onde", "quando", "como", "quanto", "quantos", "quantas",
           "por", "porque", "pq", "é", "e", "eh", "voce", "vc", "sabe", "lembra", "se", "me", "mesmo",
           "ja", "já", "eu", "te", "falei", "contei", "disse", "em", "no", "na", "pra", "para", "com"}


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def _palavras(t):
    return [w for w in re.findall(r"[\wà-ú]+", _sem_acento(t)) if w not in _VAZIAS]


class Referentes:
    LIMITE_FATOS = 12

    def __init__(self):
        self.atual = None    # {"nome", "tipo", "genero", "fatos": [predicado]}
        self.ativo = False   # a conversa ainda está nele (um assunto novo desliga)

    def observar(self, texto):
        """Afirmações da pessoa: apresenta alguém ou conta algo dele ("ele tem 5 anos").
        True quando a fala era sobre essa pessoa ou bicho."""
        if not isinstance(texto, str) or "?" in texto:
            return False
        m = _APRESENTA.search(texto)
        if m:
            nome = m.group(3)
            if self.atual is None or self.atual["nome"] != nome:
                self.atual = {"nome": nome, "tipo": m.group(2).lower(),
                              "genero": "f" if m.group(1).lower() == "minha" else "m", "fatos": []}
            self.ativo = True
            return True
        f = _FATO.match(texto)
        if f and self.atual is not None and self.ativo and self._mesmo_genero(f.group(1)):
            predicado = f.group(2).strip()
            if 1 <= len(predicado.split()) <= 15 and predicado not in self.atual["fatos"]:
                self.atual["fatos"] = (self.atual["fatos"] + [predicado])[-self.LIMITE_FATOS:]
            return True
        return False

    def desligar(self):
        self.ativo = False

    def _mesmo_genero(self, pronome):
        return ("f" if _sem_acento(pronome).endswith("a") else "m") == self.atual["genero"]

    def _artigo(self):
        return "a" if self.atual["genero"] == "f" else "o"

    def responder(self, texto, so_achado=False):
        """(ident, resposta) para uma pergunta sobre ele/ela enquanto a conversa está nele; senão None."""
        if not isinstance(texto, str) or "?" not in texto or self.atual is None:
            return None
        nome = self.atual["nome"]
        cita_nome = re.search(r"(?<![\w])%s(?![\w])" % re.escape(nome), texto, re.IGNORECASE)
        pron = _PERGUNTA.search(texto)
        if not cita_nome and not (self.ativo and pron and self._mesmo_genero(pron.group(1)[-3:])):
            return None
        n = _sem_acento(texto)
        # "Qual o nome do meu cachorro?" e "como ele se chama?" ficam com a memória de nomes.
        if re.search(r"\b(?:nome|chama)\b", n):
            return None
        pedidas = set(_palavras(texto)) - set(_palavras(nome)) - set(_palavras(self.atual["tipo"]))
        if re.search(r"\bquant[oa]s?\s+anos\b|\bidade\b", n):
            pedidas = {"anos"}
        if not pedidas:
            return None
        art = self._artigo()
        melhor, nota = None, 0
        for fato in self.atual["fatos"]:
            comuns = len(pedidas & set(_palavras(fato)))
            if comuns > nota:
                melhor, nota = fato, comuns
        if so_achado and melhor is None:
            return None
        self.ativo = True
        if melhor is not None:
            return "memoria:referente", "Você me contou que %s %s %s." % (art, nome, melhor)
        if so_achado:
            return None
        return ("memoria:referente",
                "Isso você ainda não me contou sobre %s %s. Se quiser, me conta que eu guardo." % (art, nome))

    def lembrancas(self):
        """O que a pessoa contou dele, para a voz da conversa ler ("o Thor tem 5 anos")."""
        if self.atual is None:
            return []
        art = self._artigo()
        return ["%s %s %s" % (art, self.atual["nome"], f) for f in self.atual["fatos"]]
