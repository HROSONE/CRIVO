"""Leitura da conversa: o que a pessoa já disse responde a fala de agora.

Regras sobre as falas anteriores da pessoa, sem modelo. Cada leitura só responde quando acha na conversa
tudo de que precisa; senão devolve None e o chat segue como antes.

    lembrar      "meu cachorro se chama Thor" … "qual é o nome do meu cachorro?"
    corrigir     "é na terça" / "não, me enganei, é na quinta" … "que dia é minha consulta?"
    contas       "tenho 20 reais" / "comprei um lanche de 12" … "quanto sobrou?"; "quanto é 12 vezes 3?" … "e
                 dividido por 4?"; horários ("saí às 8" / "cheguei às 9 e meia"); idade ("nasceu em 2000")
    ordem        "a Maria é mais alta que a Joana" / "a Joana é mais alta que a Bia" … "quem é a mais baixa?"
    condição     "se chover eu não vou na praia" / "tá chovendo" … "eu vou na praia?"
    tom          "hoje meu gato morreu" … "não sei o que fazer"
    ambiguidade  "ele chegou?" sem ninguém na conversa: pergunta de quem se fala

E reescrever(): "quem escreveu esse livro?" depois de "tô lendo Dom Casmurro" vira "quem escreveu Dom
Casmurro?", para o resto do chat responder com o que sabe.
"""
import re
import unicodedata

IDENT = "leitura:"


def _plano(texto):
    """Minúsculas sem acento, com o mesmo comprimento (as posições valem no texto original)."""
    return "".join((unicodedata.normalize("NFD", ch)[0] if ch.strip() else ch) for ch in texto).lower()


def anteriores(bot):
    return [f for f, _ in (getattr(bot, "pares_conversa", None) or []) if isinstance(f, str)]


_FIM = r"(?=\s*(?:[,.;!?]|$|\s(?:mes|ano|semana|faz|desde|com|porque|mas|e eu|ontem|hoje)\b))"
_NUM = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
        "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12}
_NUM_RE = r"(\d+(?:[.,]\d+)?|" + "|".join(_NUM) + r")"


def _num(s):
    s = s.strip()
    return float(_NUM[s]) if s in _NUM else float(s.replace(",", "."))


def _fmt(x):
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return ("%.2f" % x).rstrip("0").replace(".", ",")


def _valor(orig, m, g=1):
    return orig[m.start(g):m.end(g)].strip(" ,.!?")


# --- lembrar e corrigir ---------------------------------------------------------------------------

PROFISSOES = ("professor", "professora", "enfermeiro", "enfermeira", "medico", "medica", "advogado", "advogada",
              "engenheiro", "engenheira", "motorista", "pedreiro", "vendedor", "vendedora", "programador",
              "programadora", "cozinheiro", "cozinheira", "garcom", "garconete", "policial", "dentista",
              "psicologo", "psicologa", "eletricista", "mecanico", "mecanica", "jornalista", "contador",
              "contadora", "arquiteto", "arquiteta", "estudante", "farmaceutico", "farmaceutica", "faxineira",
              "diarista", "pintor", "pintora", "costureira", "padeiro", "padeira", "bombeiro", "bombeira",
              "veterinario", "veterinaria", "fisioterapeuta", "nutricionista", "cabeleireiro", "cabeleireira",
              "designer", "analista", "tecnico", "tecnica", "secretaria", "recepcionista", "caixa", "gerente",
              "atendente", "auxiliar", "agricultor", "agricultora", "caminhoneiro", "uber", "motoboy")
ANIMAIS = ("cachorro", "cachorra", "cachorrinho", "cachorrinha", "gato", "gata", "gatinho", "gatinha", "cao",
           "peixe", "passaro", "papagaio", "calopsita", "coelho", "coelha", "hamster", "tartaruga", "cavalo",
           "egua", "porquinho")
EVENTOS = ("consulta", "prova", "reuniao", "entrevista", "voo", "festa", "colacao", "formatura", "casamento",
           "aula", "viagem", "cirurgia", "exame", "apresentacao", "audiencia", "vacina", "matricula", "jogo",
           "show", "palestra", "aniversario")
FEMININO_EVENTO = {"consulta", "prova", "reuniao", "entrevista", "festa", "colacao", "formatura", "aula",
                   "viagem", "cirurgia", "apresentacao", "audiencia", "vacina", "matricula", "palestra"}
DIAS = ("segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo", "amanha", "hoje")
MESES = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro")

_CORRECAO = re.compile(r"^(?:nao|ops|opa|ah|ai|oi|peraí|perai|desculpa)?[,.!\s]*(?:me enganei|errei|"
                       r"na verdade|quer dizer|corrigindo|nao e isso|digo)\b")

_SLOTS = [
    ("nome", re.compile(r"\b(?:meu nome e|me chamo|pode me chamar de|podem me chamar de|me chama de|"
                        r"prefiro que me chame de)\s+([a-z][\w'-]*)")),
    ("cidade", re.compile(r"\b(?:moro em|moro no|moro na|eu moro em|agora moro em|to morando em|estou morando em|"
                          r"me mudei (?:pra|para|pro)|mudei (?:pra|para|pro))\s+(.+?)" + _FIM)),
    ("profissao", re.compile(r"\b(?:trabalho como|trabalho de|minha profissao e|sou)\s+(?:um |uma )?((?:"
                             + "|".join(PROFISSOES) + r")(?: de [a-z]+)?)\b")),
    ("time", re.compile(r"\b(?:meu time e o|meu time e|torco (?:pro|pelo|para o|pra o|pra)|sou torcedor do|"
                        r"sou torcedora do)\s+([a-z][\w-]*(?: [a-z][\w-]*)?)" + _FIM)),
    ("aniversario", re.compile(r"\bmeu aniversario e (?:no )?(?:dia )?(.+?)" + _FIM)),
]
_FAV = re.compile(r"\b(?:minha|meu) (\w+) (?:favorit[oa]|preferid[oa]) e (?:o |a |os |as )?(.+?)" + _FIM)
_PET = re.compile(r"\b(?:meu|minha) (" + "|".join(ANIMAIS) + r") (?:se chama|chama|e o|e a|tem o nome de)\s+([a-z][\w-]*)")
_QTD = re.compile(r"\btenho " + _NUM_RE + r" (filhos|filhas|filho|filha|irmaos|irmas|irmao|irma|netos|netas|"
                  r"cachorros|gatos|sobrinhos)\b")
_EVENTO = re.compile(r"\b(?:minha|meu|a|o) (" + "|".join(EVENTOS) + r")\b(?: (?:vai ser|e|sera|vai ser|fica|esta marcad[oa]|"
                     r"marcad[oa]))+\s+(.+?)" + _FIM)
_VALOR_CORRIGIDO = re.compile(r"\b(?:e|vai ser|sera|para|pra|pro)\s+((?:n[ao]s? |em |as |a |dia |de )?.+?)" + _FIM)


def _limpa_valor(v):
    return re.sub(r"^(?:na|no|nas|nos|em|as|a|dia|de|o)\s+", "", v, flags=re.I).strip(" ,.!?")


def memoria_da_conversa(falas):
    """slot → (valor como a pessoa escreveu, fala de origem). A fala mais nova vale; uma correção
    ("não, me enganei, é na quinta") troca o último valor dito."""
    slots = {}
    ultimo = None
    for orig in falas:
        p = _plano(orig)
        achou = False
        for nome, rx in _SLOTS:
            for m in rx.finditer(p):
                v = _valor(orig, m)
                if nome == "nome" and _plano(v) in ("o", "a", "um", "uma", "crivo"):
                    continue
                slots[nome] = (v, orig)
                ultimo, achou = nome, True
        for m in _FAV.finditer(p):
            slots["fav:" + m.group(1)] = (_valor(orig, m, 2), orig)
            ultimo, achou = "fav:" + m.group(1), True
        for m in _PET.finditer(p):
            animal = m.group(1)
            slots["pet:" + animal] = (_valor(orig, m, 2), orig)
            slots["pet"] = (_valor(orig, m, 2), orig, animal)
            ultimo, achou = "pet:" + animal, True
        for m in _QTD.finditer(p):
            slots["qtd:" + m.group(2)] = (_fmt(_num(m.group(1))), orig)
            ultimo, achou = "qtd:" + m.group(2), True
        for m in _EVENTO.finditer(p):
            slots["evento:" + m.group(1)] = (_limpa_valor(_valor(orig, m, 2)), orig)
            ultimo, achou = "evento:" + m.group(1), True
        if not achou and ultimo and _CORRECAO.search(p):
            ms = list(_VALOR_CORRIGIDO.finditer(p))
            if ms:
                v = _limpa_valor(_valor(orig, ms[-1]))
                if v and len(v.split()) <= 4:
                    antigo = slots[ultimo]
                    slots[ultimo] = (v, orig) + tuple(antigo[2:])
    return slots


_ART = {"consulta": "Sua consulta", "prova": "Sua prova", "reuniao": "Sua reunião", "entrevista": "Sua entrevista",
        "voo": "Seu voo", "festa": "Sua festa", "colacao": "Sua colação", "formatura": "Sua formatura",
        "casamento": "Seu casamento", "aula": "Sua aula", "viagem": "Sua viagem", "cirurgia": "Sua cirurgia",
        "exame": "Seu exame", "apresentacao": "Sua apresentação", "audiencia": "Sua audiência",
        "vacina": "Sua vacina", "matricula": "Sua matrícula", "jogo": "Seu jogo", "show": "Seu show",
        "palestra": "Sua palestra", "aniversario": "Seu aniversário"}


def _frase_evento(evento, valor, pergunta_onde):
    sujeito = _ART.get(evento, "Seu " + evento)
    pv = _plano(valor)
    if re.match(r"^\d{1,2}(?:h|:\d\d| horas?)?(?:\s|$)", pv) and not pergunta_onde:
        return "%s é às %s." % (sujeito, valor)
    if pv.split()[0] in DIAS:
        return "%s é na %s." % (sujeito, valor) if pv.split()[0] not in ("amanha", "hoje", "sabado", "domingo") \
            else "%s é %s%s." % (sujeito, "no " if pv.split()[0] in ("sabado", "domingo") else "", valor)
    if pergunta_onde or valor[:1].isupper():
        return "%s vai ser em %s." % (sujeito, valor)
    return "%s é %s." % (sujeito, valor)


_APELIDO = re.compile(r"\b(?:me chamar de|me chama de|prefiro que me chame de)\b")
_P_NOME = re.compile(r"\b(?:como (?:e que )?(?:voce|vc|tu) (?:vai|vai me|deve|pode) (?:me )?chamar|qual (?:e )?(?:o )?meu nome|"
                     r"como (?:e que )?eu me chamo|(?:voce|vc) (?:sabe|lembra) (?:o )?meu nome|lembra (?:do )?meu nome)")
_P_CIDADE = re.compile(r"\b(?:onde (?:e que )?eu moro|em que cidade eu moro|qual (?:e )?(?:a )?minha cidade|"
                       r"onde (?:e que )?eu to morando|onde eu estou morando)")
_P_PROF = re.compile(r"\b(?:qual (?:e )?(?:a )?minha profissao|qual (?:e )?(?:o )?meu trabalho|com o que eu trabalho|"
                     r"no que eu trabalho|o que eu faco da vida|qual (?:e )?(?:o )?meu emprego|"
                     r"(?:voce|vc) lembra (?:da minha profissao|do meu trabalho))")
_P_TIME = re.compile(r"\b(?:(?:pra|para|por) qual time eu torco|qual (?:e )?(?:o )?meu time|que time eu torco|"
                     r"pra que time eu torco)")
_P_FAV = re.compile(r"\bqual (?:e )?(?:a |o )?(?:minha|meu) (\w+) (?:favorit|preferid)")
_P_COR_GOSTO = re.compile(r"\bque cor\b.*\b(?:eu )?(?:vou gostar|gosto|iria gostar|eu ia gostar|prefiro)")
_P_ANIV = re.compile(r"\b(?:quando|em que dia|que dia) (?:e|cai) (?:o )?meu aniversario")
_P_PET = re.compile(r"\b(?:qual (?:e )?o nome d[oa] (?:meu|minha) (\w+)|como (?:se chama|chama) (?:o |a )?(?:meu|minha) (\w+)|"
                    r"(?:voce|vc|tu) (?:lembra|sabe) o nome del[ea]|lembra o nome del[ea]|qual (?:e )?o nome del[ea])")
_P_QTD = re.compile(r"\bquant[oa]s (\w+) eu tenho")
_P_EVENTO = re.compile(r"\b(quando|que dia|em que dia|que horas|onde|qual dia|qual o dia|qual e o dia)\b.*?\b(?:minha|meu|a|o)\s+("
                       + "|".join(EVENTOS) + r")\b")


def _lembrar(falas, p):
    slots = memoria_da_conversa(falas)
    if not slots:
        return None
    if _P_NOME.search(p) and "nome" in slots and (re.search(r"\bchamar\b", p) or _APELIDO.search(_plano(slots["nome"][1]))):
        # Só o apelido ("pode me chamar de Rafa"): o nome dito por inteiro fica com a memória de nomes
        # (memoria_nomes.py), que já guarda "João da Silva" e a correção.
        v = slots["nome"][0]
        return "nome", "Vou te chamar de %s." % v, v
    if _P_CIDADE.search(p) and "cidade" in slots:
        v = slots["cidade"][0]
        return "cidade", "Você mora em %s." % v, v
    if _P_PROF.search(p) and "profissao" in slots:
        v = slots["profissao"][0]
        return "profissao", "Você trabalha como %s." % v, v.split()[0]
    if _P_TIME.search(p) and "time" in slots:
        v = slots["time"][0]
        return "time", "Você torce pro %s." % v, v
    m = _P_FAV.search(p)
    if m and "fav:" + m.group(1) in slots:
        v = slots["fav:" + m.group(1)][0]
        return "favorito", "Sua %s favorita é %s." % (m.group(1), v) if m.group(1).endswith("a") \
            else "Seu %s favorito é %s." % (m.group(1), v), v
    if _P_COR_GOSTO.search(p) and "fav:cor" in slots:
        v = slots["fav:cor"][0]
        return "favorito", "Acho que %s, já que %s é a sua cor favorita." % (v.lower(), v.lower()), v
    if _P_ANIV.search(p) and "aniversario" in slots:
        v = slots["aniversario"][0]
        return "aniversario", "Seu aniversário é dia %s." % _limpa_valor(v), _limpa_valor(v).split()[0]
    m = _P_PET.search(p)
    if m:
        animal = m.group(1) or m.group(2)
        # "Qual é o nome do meu gato?" fica com a memória de nomes (memoria_nomes.py); aqui, só "lembra o nome
        # dele?", sem o bicho na pergunta, logo depois de a pessoa contar.
        if not animal and "pet" in slots and slots["pet"][1] in falas[-3:]:
            v, _, animal = slots["pet"]
            return "pet", "O nome dele é %s." % v if not animal.endswith("a") else "O nome dela é %s." % v, v
    m = _P_QTD.search(p)
    if m:
        coisa = m.group(1)
        chaves = [k for k in slots if k.startswith("qtd:") and k[4:].rstrip("s") == coisa.rstrip("s")]
        if chaves:
            v = slots[chaves[0]][0]
            return "quantidade", "Você tem %s %s." % (v, coisa), v
    m = _P_EVENTO.search(p)
    if m and "evento:" + m.group(2) in slots:
        v = slots["evento:" + m.group(2)][0]
        return "evento", _frase_evento(m.group(2), v, m.group(1) == "onde"), _plano(v).split()[0] if False else v.split()[0]
    return None


# --- contas sobre o que foi dito ------------------------------------------------------------------

_OP = r"(vezes|x|\*|multiplicado por|mais|\+|menos|-|dividido por|dividido|sobre|/)"
_CONTA = re.compile(r"\bquanto (?:e|da|eh|fica|seria)\s+" + _NUM_RE + r"\s*" + _OP + r"\s*" + _NUM_RE)
_SEGUE = re.compile(r"^(?:e\s+)?(?:se (?:eu )?(?:dividir|multiplicar|somar|tirar) )?" + _OP + r"\s*" + _NUM_RE + r"\s*\??$")
_NOME_OP = {"vezes": "vezes", "x": "vezes", "*": "vezes", "multiplicado por": "vezes", "mais": "mais", "+": "mais",
            "menos": "menos", "-": "menos", "dividido por": "dividido por", "dividido": "dividido por",
            "sobre": "dividido por", "/": "dividido por"}


def _aplicar(a, op, b):
    op = _NOME_OP[op]
    if op == "vezes":
        return a * b
    if op == "mais":
        return a + b
    if op == "menos":
        return a - b
    return None if b == 0 else a / b


def _conta_seguida(falas, p):
    m = _SEGUE.match(p.strip())
    if not m or not falas:
        return None
    valor = None
    for orig in falas[-4:]:
        q = _plano(orig).strip()
        c = _CONTA.search(q)
        if c:
            valor = _aplicar(_num(c.group(1)), c.group(2), _num(c.group(3)))
            continue
        s = _SEGUE.match(q)
        if s and valor is not None:
            valor = _aplicar(valor, s.group(1), _num(s.group(2)))
            continue
        valor = None
    if valor is None:
        return None
    novo = _aplicar(valor, m.group(1), _num(m.group(2)))
    if novo is None:
        return "conta", "Não dá pra dividir por zero.", "zero"
    return "conta", "%s %s %s dá %s." % (_fmt(valor), _NOME_OP[m.group(1)], _fmt(_num(m.group(2))), _fmt(novo)), _fmt(novo)


_DINHEIRO = re.compile(r"\b(?:tenho|tinha|to com|estou com|tava com|estava com|fiquei com)\s+(?:r\$\s*)?" + _NUM_RE
                       + r"\s*(?:reais|real|conto|pila|r\$)")
_SAIDA = re.compile(r"\b(?:gastei|paguei|comprei|perdi|dei|emprestei|usei|torrei)\b[^0-9]*?(?:r\$\s*)?(\d+(?:[.,]\d+)?)")
_ENTRADA = re.compile(r"\b(?:ganhei|recebi|achei|me deram|me pagaram|depositaram)\b[^0-9]*?(?:r\$\s*)?(\d+(?:[.,]\d+)?)")
_P_SOBRA = re.compile(r"\bquanto (?:(?:que )?(?:me )?(?:sobrou|sobra|ficou|fica|resta|restou)|(?:eu )?tenho agora|ainda tenho|"
                      r"eu ainda tenho|me sobrou)")


def _saldo(falas, p):
    if not _P_SOBRA.search(p):
        return None
    inicio, mov, partes = None, 0.0, []
    for orig in falas:
        q = _plano(orig)
        m = _DINHEIRO.search(q)
        if m and inicio is None:
            inicio = _num(m.group(1))
            q = q[m.end():]
        if inicio is None:
            continue
        for s in _SAIDA.finditer(q):
            mov -= _num(s.group(1))
            partes.append(" menos %s" % _fmt(_num(s.group(1))))
        for e in _ENTRADA.finditer(q):
            mov += _num(e.group(1))
            partes.append(" mais %s" % _fmt(_num(e.group(1))))
    if inicio is None or not partes:
        return None
    total = inicio + mov
    if total < 0:
        return "saldo", "Pelas contas, faltaram %s reais: %s%s." % (_fmt(-total), _fmt(inicio), "".join(partes)), _fmt(-total)
    return "saldo", "Sobraram %s reais: %s%s dá %s." % (_fmt(total), _fmt(inicio), "".join(partes), _fmt(total)), _fmt(total)


_HORA = re.compile(r"\b(?:as|a|ao|pelas|umas)\s+(\d{1,2})(?:(?:h|:)(\d{2})|h| horas?)?(?:\s+e\s+(meia|quinze|\d{1,2})(?: minutos)?)?"
                   r"|\b(\d{1,2})(?:h|:)(\d{2})?\b|\b(meio[- ]dia)(?:\s+e\s+(meia))?")
_INICIO = re.compile(r"\b(?:sai|saio|entrei|comecei|comeca|comecou|acordei|peguei|liguei|embarquei|fui|cheguei la|inicio)\b")
_FIM_H = re.compile(r"\b(?:cheguei|acabou|terminou|terminei|sai de la|voltei|desembarquei|fechou|parei|desliguei)\b")
_P_DURACAO = re.compile(r"\bquanto tempo (?:eu )?(?:levei|demorei|durou|demorou|levou|gastei|fiquei|passou|foi|deu)\b")


def _minutos(m):
    if m.group(6):
        h, extra = 12, m.group(7)
        mi = 30 if extra else 0
    elif m.group(1):
        h = int(m.group(1))
        mi = int(m.group(2)) if m.group(2) else 0
        extra = m.group(3)
        if extra:
            mi = 30 if extra == "meia" else 15 if extra == "quinze" else int(extra)
    else:
        h, mi = int(m.group(4)), int(m.group(5) or 0)
    if h > 24 or mi > 59:
        return None
    return h * 60 + mi


def _duracao_txt(minutos):
    h, mi = divmod(minutos, 60)
    if h and mi == 30:
        return "%d hora%s e meia" % (h, "" if h == 1 else "s")
    if h and mi:
        return "%d hora%s e %d minutos" % (h, "" if h == 1 else "s", mi)
    if h:
        return "%d hora%s" % (h, "" if h == 1 else "s")
    return "%d minutos" % mi


def _duracao(falas, p):
    if not _P_DURACAO.search(p):
        return None
    ini = fim = None
    for orig in falas[-4:]:
        q = _plano(orig)
        horas = [x for x in (_minutos(m) for m in _HORA.finditer(q)) if x is not None]
        if not horas:
            continue
        if _FIM_H.search(q) and ini is not None:
            fim = horas[0]
        elif _INICIO.search(q) or ini is None:
            ini = horas[0]
            if len(horas) > 1:
                fim = horas[1]
    if ini is None or fim is None:
        return None
    d = fim - ini
    if d <= 0:
        d += 12 * 60 if d > -12 * 60 else 24 * 60
    if d <= 0 or d > 16 * 60:
        return None
    t = _duracao_txt(d)
    return "duracao", ("Foi %s." if d < 120 else "Foram %s.") % t, t


_NASCEU = re.compile(r"\b(?:(eu) nasci|(?:o |a |meu |minha )?(\w+) nasceu|(?:ele|ela) nasceu) em (\d{4})\b")
_P_IDADE = re.compile(r"\bquantos anos (?:(eu)|ele|ela|(?:o |a )?(\w+))?\s*(?:faz|faco|vai fazer|vou fazer|completa|completo|"
                      r"tem|tenho|tera|terei|fara|farei|vai ter|vou ter)\s+em\s+(\d{4})")


def _idade(falas, p):
    m = _P_IDADE.search(p)
    if not m:
        return None
    eu = bool(m.group(1))
    ano_alvo = int(m.group(3))
    nascido = None
    for orig in falas[-6:]:
        for n in _NASCEU.finditer(_plano(orig)):
            if bool(n.group(1)) == eu:
                nascido = (int(n.group(3)), n.group(2))
    if nascido is None or not (1800 < nascido[0] <= ano_alvo < 2200):
        return None
    anos = ano_alvo - nascido[0]
    sujeito = "Você faz" if eu else "Faz"
    return "idade", "%s %d anos em %d (%d menos %d)." % (sujeito, anos, ano_alvo, ano_alvo, nascido[0]), str(anos)


ANTONIMOS = {"alt": "baix", "velh": "nov", "rapid": "lent", "pesad": "lev", "grand": "pequen", "fort": "frac",
             "ric": "pobr", "car": "barat", "gord": "magr", "cedo": "tard", "long": "curt", "quent": "fri"}
ANTONIMOS.update({v: k for k, v in list(ANTONIMOS.items())})
_COMP = re.compile(r"\b(?:o |a )?([a-z]+) (?:e|eh|ta|esta|era|foi) (mais|menos) (\w+?)(?:a|o|e|as|os|es)? (?:que|do que) (?:o |a )?([a-z]+)\b")
_P_EXTREMO = re.compile(r"\bquem (?:e|eh|ta|esta|era|foi) (?:o |a )?(mais|menos) (\w+?)(?:a|o|e|as|os|es)?\b")
_MAIOR_MENOR = {"maior": ("grand", "mais"), "menor": ("grand", "menos"), "melhor": ("bo", "mais"), "pior": ("bo", "menos")}


def _ordem(falas, p):
    m = _P_EXTREMO.search(p)
    if not m:
        return None
    alvo_raiz, alvo_mais = m.group(2), m.group(1) == "mais"
    maior = {}   # a > b na raiz do adjetivo
    nomes_orig = {}
    raiz_base = None
    for orig in falas[-6:]:
        q = _plano(orig)
        for c in _COMP.finditer(q):
            a, sentido, raiz, b = c.group(1), c.group(2), c.group(3), c.group(4)
            if raiz_base is None:
                raiz_base = raiz
            if raiz != raiz_base and ANTONIMOS.get(raiz) != raiz_base:
                return None
            if raiz != raiz_base:
                sentido = "menos" if sentido == "mais" else "mais"
            if sentido == "menos":
                a, b = b, a
            maior.setdefault(a, set()).add(b)
            maior.setdefault(b, set())
            for nome in (a, b):
                i = q.find(nome)
                nomes_orig[nome] = orig[i:i + len(nome)]
    if raiz_base is None or len(maior) < 3:
        return None
    if alvo_raiz != raiz_base:
        if ANTONIMOS.get(alvo_raiz) != raiz_base:
            return None
        alvo_mais = not alvo_mais
    # ordem total: cada um com o número de pessoas abaixo dele
    def abaixo(x, visto=None):
        visto = visto or set()
        for y in maior.get(x, ()):
            if y not in visto:
                visto.add(y)
                abaixo(y, visto)
        return visto
    contagem = {x: len(abaixo(x)) for x in maior}
    if sorted(contagem.values()) != list(range(len(maior))):
        return None   # a ordem não fecha com o que foi dito
    ordem = sorted(maior, key=lambda x: -contagem[x])
    escolhido = ordem[0] if alvo_mais else ordem[-1]
    nome = nomes_orig.get(escolhido, escolhido.title())
    nome = nome[:1].upper() + nome[1:]
    lista = ", ".join(nomes_orig.get(x, x)[:1].upper() + nomes_orig.get(x, x)[1:] for x in ordem)
    return "ordem", "É %s. Pelo que você disse, a ordem fica: %s (do mais %s pro menos)." % (
        nome, lista, raiz_base + ("o" if raiz_base[-1] not in "aeiou" else "")), nome


_SE = re.compile(r"\bse (.+?),?\s+(?:eu |a gente |nos )?(nao )?(vou|vamos|vai|irei|iremos|fico|ficamos|saio|sairemos|"
                 r"compro|faco)\s+(.+?)\s*[.!]?$")
_P_VOU = re.compile(r"^(?:entao,?\s+)?(?:eu |a gente )?(vou|vamos|vai|irei|fico|saio|compro|faco)\s+(.+?)\s*\??$")
_NEG = re.compile(r"\b(?:nao|nem|nunca|parou de|deixou de)\b")


def _raizes(texto):
    return {w[:4] for w in re.findall(r"[a-z]{4,}", texto) if w not in ("vou", "nao", "esta", "tiver", "fazer", "fizer")}


def _condicao(falas, p):
    m = _P_VOU.match(p.strip())
    if not m or not falas:
        return None
    regra = fato = None
    for orig in falas[-5:]:
        q = _plano(orig).strip()
        r = _SE.search(q)
        if r:
            regra = r
            fato = None
            continue
        if regra is not None:
            fato = q
    if regra is None or fato is None:
        return None
    cond, neg, verbo, acao = regra.group(1), bool(regra.group(2)), regra.group(3), regra.group(4)
    if not (_raizes(acao) & _raizes(m.group(2))):
        return None
    raizes_cond = _raizes(cond) - {"fizer", "tive", "esti", "chov"} | ({"chov"} if "chov" in cond else set())
    if not (raizes_cond & _raizes(fato)):
        return None
    fato_negado = bool(_NEG.search(fato))
    if fato_negado:
        return ("condicao", "Pelo que você disse, não dá pra ter certeza: a sua regra só diz o que acontece se %s." % cond,
                "certeza")
    if neg:
        return "condicao", "Não. Você disse que, se %s, não ia %s, e isso está acontecendo." % (cond, acao), "Não"
    return "condicao", "Sim. Você disse que, se %s, ia %s, e isso está acontecendo." % (cond, acao), "Sim"


# --- tom e ambiguidade ----------------------------------------------------------------------------

_LUTO = re.compile(r"\b(?:morreu|faleceu|falecimento|perdi (?:meu|minha|o|a)|enterro|velorio|partiu|se foi)\b")
_CONQUISTA = re.compile(r"\b(?:passei|aprovad[oa]|fui aprovad|consegui|ganhei|fui contratad|me formei|fui chamad|"
                        r"entrei na|entrei no|fui selecionad|fui promovid)\b")
_ANSIEDADE = re.compile(r"\b(?:ansios[oa]|nervos[oa]|com medo|preocupad[oa]|apavorad[oa]|tenso|tensa)\b")
_REACAO = re.compile(r"^(?:e agora[,]? )?(?:nao sei o que fazer|nao sei mais o que fazer|to sem chao|estou sem chao|nem acredito|"
                     r"nao acredito|ainda to em choque|to em choque|estou em choque|que loucura|to perdid[oa]|"
                     r"e se (?:der|for|eu)\b.*|to tremendo|nao consigo parar de pensar nisso|caramba|meu deus|"
                     r"to muito mal|nao to bem)\s*[!?.]*$")


def _tom(falas, p):
    if not falas or not _REACAO.match(p.strip()):
        return None
    ultima = _plano(falas[-1])
    if _LUTO.search(ultima):
        return ("luto", "Sinto muito pela sua perda. Isso dói demais, e não precisa saber o que fazer agora: "
                        "um passo de cada vez. Se quiser, me conta como foi, eu tô aqui.", "Sinto muito")
    if _CONQUISTA.search(ultima) and not _NEG.search(ultima):
        return ("conquista", "Parabéns! É uma conquista e tanto, e foi merecida. Aproveita esse momento.", "Parabéns")
    if _ANSIEDADE.search(ultima) or re.search(r"\b(?:amanha|semana que vem)\b", ultima) and p.startswith("e se"):
        return ("ansiedade", "É normal ficar nervoso antes. Respira fundo: você se preparou e consegue. "
                             "E, se algo sair errado, dá pra recuperar depois.", "normal")
    return None


_PARENTE_NOME = re.compile(r"\b(?:meu|minha) (irmao|irma|amigo|amiga|primo|prima|filho|filha|pai|mae|avo|namorado|"
                           r"namorada|esposa|marido|tio|tia|colega|vizinho|vizinha|chefe|sobrinho|sobrinha|neto|neta)"
                           r"(?: ([A-Za-z][a-z]+))?")
_FEITO_BOM = re.compile(r"\b(?:passou|foi aprovad[oa]|conseguiu|ganhou|se formou|foi contratad[oa]|entrou na|entrou no|"
                        r"foi promovid[oa]|vai casar|casou|teve (?:um|uma) (?:bebe|filho|filha)|fez \d+ anos|"
                        r"vai fazer \d+ anos|faz aniversario|fez aniversario)\b")
_P_DIZER = re.compile(r"\bo que (?:eu )?(?:falo|digo|escrevo|mando|posso falar|posso dizer|posso escrever|devo falar|"
                      r"devo dizer|coloco)\b.*\b(?:pra|para|a|ao|no cartao)\b")
_FEM = {"irma", "amiga", "prima", "filha", "mae", "namorada", "esposa", "tia", "vizinha", "sobrinha", "neta", "avo"}


def _dizer_a_alguem(falas, p):
    if not falas or not _P_DIZER.search(p):
        return None
    for orig in reversed(falas[-3:]):
        q = _plano(orig)
        feito = _FEITO_BOM.search(q)
        pessoa = _PARENTE_NOME.search(q)
        if not (feito and pessoa):
            continue
        if pessoa.group(2) and pessoa.group(2).lower() in ("que", "vai", "fez", "passou", "foi", "conseguiu",
                                                           "ganhou", "se", "faz", "casou", "teve", "entrou"):
            nome = None
        else:
            nome = orig[pessoa.start(2):pessoa.end(2)] if pessoa.group(2) else None
        parente = orig[pessoa.start(1):pessoa.end(1)].lower()   # com acento: "avô" e "avó" sem acento são iguais
        feminino = pessoa.group(1) in _FEM and parente != "avô"
        quem = nome or ("sua " if feminino else "seu ") + {"irma": "irmã", "mae": "mãe", "avo": "avó" if feminino
                                                          else "avô"}.get(pessoa.group(1), pessoa.group(1))
        pra = ("pra " if feminino else "pro ") + quem
        pron = "ela" if feminino else "ele"
        if re.search(r"anos|aniversario", feito.group(0)):
            return ("dizer", "Dá os parabéns %s e deseja muita saúde e felicidade. Fala também o quanto %s é "
                             "importante pra você." % (pra, pron), "parabéns")
        return ("dizer", "Dá os parabéns %s! Diz que você ficou muito feliz por %s e que %s mereceu." %
                (pra, pron, pron), "parabéns")
    return None


_SEM_REFERENTE = re.compile(r"^(?:e ai,?\s+|e\s+)?(?:ele|ela|eles|elas)\s+(?:ja\s+)?(?:\w+)(?:\s+\w+){0,3}\s*\?$")
_SEM_OBJETO = re.compile(r"^(?:e\s+)?quanto (?:custa|tempo (?:demora|leva)|demora|e que custa|sai|fica|e)\s*\??$")
_DEU_CERTO = re.compile(r"^(?:e ai,?\s+)?(?:deu certo|funcionou|rolou|deu bom|conseguiu|foi tudo bem|e ai)\s*\?$")


def _ambiguo(falas, p):
    if falas:
        return None
    q = p.strip()
    if _SEM_REFERENTE.match(q):
        pron = re.search(r"\b(ele|ela|eles|elas)\b", q).group(1)
        return "ambiguo", "Não sei de quem você está falando. Quem é %s?" % pron, "quem"
    if _SEM_OBJETO.match(q):
        return "ambiguo", "De que você está falando? Me diz o que é que eu tento ajudar.", "que"
    if _DEU_CERTO.match(q):
        return "ambiguo", "O que deu certo? Me conta do que você está falando.", "que"
    return None


LEITURAS = (_conta_seguida, _saldo, _duracao, _idade, _ordem, _condicao, _lembrar, _tom, _dizer_a_alguem, _ambiguo)


def ler(falas, fala):
    """(tipo, resposta, trecho exigido) ou None."""
    if not isinstance(fala, str) or len(fala) > 200:
        return None
    p = _plano(fala).strip()
    for leitura in LEITURAS:
        try:
            r = leitura(falas, p)
        except (ValueError, KeyError, IndexError, AttributeError):
            r = None
        if r is not None:
            return r
    return None


# --- a pessoa: "me conhece?", "eu já falei meu nome" ----------------------------------------------

_ME_CONHECE = re.compile(r"^(?:e |mas )?(?:voce |vc )?(?:ja )?(?:me conhece|sabe quem (?:eu )?sou|lembra de mim|"
                         r"se lembra de mim|lembra quem (?:eu )?sou|"
                         r"o que (?:voce |vc )?(?:sabe|lembra|guardou) (?:de|sobre|a respeito de) mim)\s*\??$")
_FALEI_NOME = re.compile(r"\b(?:ja )?(?:te |lhe )?(?:falei|disse|contei|falei pra voce|disse pra voce) (?:o )?meu nome\b|"
                         r"\bmeu nome (?:eu )?(?:ja )?(?:te )?(?:falei|disse)\b")
_DIZ_O_NOME = re.compile(r"\b(?:meu nome (?:é|e)|me chamo|pode me chamar de)\s+[A-ZÀ-Ý]")


def _nome_da_pessoa(bot):
    try:
        nome = bot.conversacao.dialogo.dados.get("nome")
    except AttributeError:
        return None
    return nome.strip() if isinstance(nome, str) and 0 < len(nome.strip()) <= 40 else None


_FRASE_FATO = (("trabalho", "trabalha como %s"), ("idade", "tem %s"), ("origem", "é de %s"), ("time", "torce pelo %s"))


def _fatos_da_pessoa(bot):
    try:
        dados = bot.conversacao.dialogo.dados
    except AttributeError:
        return []
    return [frase % dados[c] for c, frase in _FRASE_FATO if isinstance(dados.get(c), str) and dados[c].strip()]


def _juntar(itens):
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def sobre_a_pessoa(bot, fala):
    """(tipo, resposta, exigido) para "me conhece?" e "eu já falei meu nome", com o nome guardado; ou None."""
    if not isinstance(fala, str):
        return None
    fio = getattr(bot, "fio", None)
    solto = getattr(fio, "nome_completado", None)
    if solto and fala == "Meu nome é %s" % solto:
        # Ela mandou só o nome depois de o CRIVO perguntar: fica guardado e ele cumprimenta.
        try:
            bot.conversacao.dialogo.dados["nome"] = solto
        except AttributeError:
            pass
        return "apresentou", "Prazer, %s! Vou lembrar do seu nome." % solto, solto
    if _DIZ_O_NOME.search(fala):
        return None
    p = _plano(fala).strip().rstrip("!.")
    nome = _nome_da_pessoa(bot)
    if _ME_CONHECE.match(p):
        fatos = _fatos_da_pessoa(bot)
        if nome and fatos:
            return "me_conhece", "Sei que você se chama %s, %s." % (nome, _juntar(fatos)), nome
        if fatos:
            return "me_conhece", "Sei que você %s. Como você se chama?" % _juntar(fatos), "Como você se chama"
        if nome:
            return "me_conhece", "Sei que você se chama %s. Me conta mais de você?" % nome, nome
        return "me_conhece", "Ainda não te conheço. Como você se chama?", "Como você se chama"
    if _FALEI_NOME.search(p):
        if nome:
            return "falei_nome", "Desculpa, %s. Seu nome eu guardei: %s." % (nome, nome), nome
        return "falei_nome", "Desculpa, não peguei. Qual é o seu nome?", "Qual é o seu nome"
    return None


_FATO_GUARDADO = {"profissao": "trabalho", "time": "time"}


def responder(bot, fala):
    """(ident, resposta) para o ambiente (ambiente.retomar), com o trecho exigido no fio; ou None."""
    r = sobre_a_pessoa(bot, fala) or ler(anteriores(bot), fala)
    if r is None:
        return None
    dados = getattr(getattr(getattr(bot, "conversacao", None), "dialogo", None), "dados", {}) or {}
    if r[0] in _FATO_GUARDADO and dados.get(_FATO_GUARDADO[r[0]]):
        return None  # a memória da pessoa responde (e vale entre conversas)
    tipo, resposta, exigido = r
    fio = getattr(bot, "fio", None)
    if fio is not None:
        fio.exigido = exigido
    return IDENT + tipo, resposta


# --- reescrever: o referente no lugar do pronome --------------------------------------------------

_DEMONSTRATIVO = re.compile(r"\b(?:esse|essa|este|esta|nesse|nessa|desse|dessa)\s+(livro|filme|serie|musica|jogo|banda|"
                            r"novela|desenho|anime|album|cancao|quadro|pintura|obra|cidade|lugar|pais)\b")
_TITULO = re.compile(r"(?:lendo|lido|assistindo|assisti|vendo|vi|ouvindo|ouvi|jogando|joguei|terminei|comecei|"
                     r"li|leio|assisto|ouco|visitei|fui (?:pra|para|a|ao|em))\s+(?:o |a |os |as )?"
                     r"((?:[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\w'-]*)(?:\s+(?:de |da |do |dos |das |e )?[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\w'-]*)*)")
_QUANTOS = re.compile(r"\b(?:(?:o |a )?(\w+(?: \w+)?) tem quant[oa]s (\w+)|quant[oa]s (\w+) (?:tem|existem|ha) (?:no |na |em |nos |nas )?(\w+(?: \w+)?))\b")
_E_EXTREMO = re.compile(r"^e (?:qual|quem) (?:e |eh )?(?:o |a )?(maior|menor|mais \w+|menos \w+)\s*\??$")


def _singular(w):
    for a, b in (("oes", "ao"), ("aes", "ao"), ("eis", "el"), ("ais", "al"), ("res", "r"), ("zes", "z"), ("s", "")):
        if w.endswith(a):
            return w[:-len(a)] + b
    return w


def reescrever(falas, fala):
    """A fala com o referente das falas anteriores no lugar de "esse livro", "lá" ou "e qual é o maior?";
    None se não há o que trocar."""
    if not isinstance(fala, str) or not falas or len(fala) > 200:
        return None
    p = _plano(fala)
    anterior = falas[-1]
    d = _DEMONSTRATIVO.search(p)
    if d:
        t = _TITULO.search(anterior)
        if t:
            return fala[:d.start()] + t.group(1) + fala[d.end():]
    e = _E_EXTREMO.match(p.strip())
    if e:
        q = _QUANTOS.search(_plano(anterior))
        if q:
            lugar = q.group(1) or q.group(4)
            coisas = q.group(2) or q.group(3)
            i = _plano(anterior).find(lugar)
            lugar_orig = anterior[i:i + len(lugar)]
            artigo = "da" if re.search(r"\ba " + re.escape(lugar), _plano(anterior)) else \
                "do" if re.search(r"\bo " + re.escape(lugar), _plano(anterior)) else "de"
            return "qual é o %s %s %s %s?" % (e.group(1), _singular(coisas), artigo, lugar_orig)
    return None
