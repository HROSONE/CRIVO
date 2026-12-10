"""Fatos do Wikidata → biografias escritas de vários jeitos + perguntas e respostas.

Tudo por moldes escritos no projeto, sem modelo de terceiros. Cada fato aparece em
VARIANTES biografias, cada uma com outras frases e outra ordem (ver fatos_variados.py).
"""
import random
import re

VARIANTES = 6

# ---------- preposições com artigo ----------
PAISES_SEM_ARTIGO = set("""Portugal Angola Moçambique Cuba Israel Cabo Verde Timor-Leste Andorra Malta Mônaco Singapura
Macau Taiwan Omã Bangladesh Madagáscar Madagascar Luxemburgo Mianmar Chipre Liechtenstein Barbados Granada Jamaica
Trinidad e Tobago Santa Lúcia São Tomé e Príncipe Kiribati Tuvalu Nauru Samoa Tonga Vanuatu Fiji Palau
Djibuti Brunei Mônaco Belize Honduras Israel Hong Kong Gibraltar Seicheles""".replace(" ", "_").split())
PAISES_SEM_ARTIGO = {p.replace("_", " ") for p in PAISES_SEM_ARTIGO}
PLURAL_M = {"Estados Unidos", "Países Baixos", "Emirados Árabes Unidos", "Camarões"}
PLURAL_F = {"Filipinas", "Maldivas", "Bahamas", "Comores", "Ilhas Marshall", "Ilhas Salomão", "Seicheles"}
FEM_SEM_A = {"Irlanda do Norte", "Costa do Marfim", "Guiné-Bissau", "Guiné", "Guiné Equatorial", "Grécia",
             "Suíça", "Bélgica", "Áustria", "Hungria", "Polônia", "Polónia", "Dinamarca", "Holanda", "Inglaterra",
             "Escócia", "Coreia do Sul", "Coreia do Norte", "Nova Zelândia", "África do Sul", "Arábia Saudita",
             "Turquia", "Ucrânia", "Croácia", "Sérvia", "Bósnia e Herzegovina", "Macedônia do Norte", "Eslováquia",
             "Eslovênia", "Estônia", "Letônia", "Lituânia", "Finlândia", "Noruega", "Suécia", "Islândia",
             "República Checa", "Tchéquia", "Chéquia", "Romênia", "Bulgária", "Albânia", "Geórgia", "Armênia",
             "Jordânia", "Síria", "Líbia", "Tunísia", "Argélia", "Nigéria", "Etiópia", "Somália", "Tanzânia",
             "Zâmbia", "Namíbia", "Mauritânia", "Libéria", "Gâmbia", "Indonésia", "Malásia", "Mongólia", "Austrália",
             "Venezuela", "Colômbia", "Bolívia", "Argentina", "Nicarágua", "Guatemala", "Costa Rica",
             "República Dominicana", "Jamaica", "Alemanha", "França", "Itália", "Espanha", "Rússia", "China", "Índia",
             "Irlanda", "Escandinávia", "Europa", "Ásia", "África", "América do Sul", "América do Norte", "Oceania",
             "Antártida", "União Soviética", "Prússia", "Iugoslávia", "Checoslováquia", "Tchecoslováquia",
             "Áustria-Hungria", "Bahia", "Paraíba", "Babilônia", "Mesopotâmia", "Pérsia"}
ESTADOS_BR = {  # artigo de cada estado: "o", "a" ou ""
    "Acre": "o", "Alagoas": "", "Amapá": "o", "Amazonas": "o", "Bahia": "a", "Ceará": "o", "Distrito Federal": "o",
    "Espírito Santo": "o", "Goiás": "", "Maranhão": "o", "Mato Grosso": "", "Mato Grosso do Sul": "",
    "Minas Gerais": "", "Pará": "o", "Paraíba": "a", "Paraná": "o", "Pernambuco": "", "Piauí": "o",
    "Rio de Janeiro": "o", "Rio Grande do Norte": "o", "Rio Grande do Sul": "o", "Rondônia": "", "Roraima": "",
    "Santa Catarina": "", "São Paulo": "", "Sergipe": "", "Tocantins": "o"}
CIDADES_COM_O = {"Rio de Janeiro", "Recife", "Porto", "Cairo", "Crato", "Havre", "Rio Grande", "Funchal"}
PREFIXO_M = ("Rio ", "Monte ", "Lago ", "Oceano ", "Mar ", "Pico ", "Vale ", "Museu ", "Golfo ", "Estreito ",
             "Canal ", "Deserto ", "Planalto ", "Arquipélago ", "Palácio ", "Instituto ", "Teatro ")
PREFIXO_F = ("Serra ", "Ilha ", "Baía ", "Cordilheira ", "Floresta ", "Galeria ", "Lagoa ", "Península ",
             "Biblioteca ", "Cidade ", "Universidade ", "Igreja ", "Catedral ", "Basílica ", "Fundação ")


def artigo(nome, pais=False):
    if nome in ESTADOS_BR:
        return ESTADOS_BR[nome]
    if nome in CIDADES_COM_O:
        return "o"
    if nome.startswith(PREFIXO_M):
        return "o"
    if nome.startswith(PREFIXO_F):
        return "a"
    if not pais:
        return ""
    if nome in PAISES_SEM_ARTIGO:
        return ""
    if nome in PLURAL_M:
        return "os"
    if nome in PLURAL_F:
        return "as"
    if nome in FEM_SEM_A or nome.endswith("a") or nome.endswith("ia"):
        return "a"
    return "o"


def cap(t):
    return t[:1].upper() + t[1:]


def om(nome, pais=False):
    """O nome com artigo minúsculo: 'a Polônia', 'o Brasil', 'Portugal'."""
    a = artigo(nome, pais)
    return (a + " " if a else "") + nome


def de(nome, pais=False):
    return {"o": "do", "a": "da", "os": "dos", "as": "das", "": "de"}[artigo(nome, pais)] + " " + nome


def em(nome, pais=False):
    return {"o": "no", "a": "na", "os": "nos", "as": "nas", "": "em"}[artigo(nome, pais)] + " " + nome


def o(nome, pais=False):
    a = artigo(nome, pais)
    return (a.capitalize() + " " if a else "") + nome


# ---------- números ----------
def numero(v):
    try:
        x = float(v)
    except ValueError:
        return None
    return x


def populacao(v):
    x = numero(v)
    if not x or x < 50:
        return None
    if x >= 1e9:
        return f"cerca de {x / 1e9:.1f} bilhões de habitantes".replace(".", ",").replace(",0 ", " ")
    if x >= 1e6:
        return f"cerca de {x / 1e6:.1f} milhões de habitantes".replace(".", ",").replace(",0 ", " ")
    if x >= 1e4:
        return f"cerca de {round(x / 1e3)} mil habitantes"
    return f"cerca de {int(round(x, -2)) if x >= 1000 else int(round(x, -1))} habitantes"


def inteiro(v):
    x = numero(v)
    return None if x is None else f"{int(round(x)):,}".replace(",", ".")


# ---------- entidade → fatos legíveis ----------
def _vals(e, p, n=2, feminino=False):
    out = []
    for x in e["fatos"].get(p, [])[:n]:
        out.append(x.get("f") if feminino and x.get("f") else x["v"])
    return out


def _lista(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " e " + xs[-1]


def fatos_de(e):
    """[(chave, valores_certos, {frases}, (pergunta, resposta))] de uma entidade.

    valores_certos: o que precisa aparecer na resposta para contar como certa (basta um)."""
    c, n, F = e["classe"], e["nome"], e["fatos"]
    out = []

    def add(chave, certos, frases, pergunta, resposta, alt=""):
        """alt: a mesma pergunta escrita de outro jeito, que nunca aparece no treino (só no teste)."""
        certos = [x for x in certos if x]
        if certos and frases:
            out.append((chave, certos, frases, (pergunta, resposta), alt))

    if c == "pessoa":
        fem = bool(F.get("P21")) and F["P21"][0]["v"] == "f"
        morto = bool(F.get("P570"))
        foi, era = ("foi", "era") if morto else ("é", "é")
        a = "a" if fem else "o"
        ocup = _vals(e, "P106", 2, fem)
        if ocup:
            oc = _lista(ocup)
            add("ocupacao", ocup, [f"{n} {foi} {oc}.", f"{n} ficou conhecid{a} como {oc}.",
                                   f"A profissão de {n} {foi} {oc}.", f"{n} trabalhou como {oc}.",
                                   f"Como {oc}, {n} ficou conhecid{a}.", f"{n} atuou como {oc}."],
                f"O que {n} fazia?" if morto else f"O que {n} faz?", f"{n} {foi} {oc}.",
                f"Qual {foi} a principal atividade de {n}?")
        pais = _vals(e, "P27", 1)
        if pais:
            p = pais[0]
            add("pais", [p], [f"{n} tinha cidadania {de(p, True)}.", f"O país de {n} {foi} {om(p, True)}.",
                              f"{n} {era} cidadã {de(p, True)}." if fem else f"{n} {era} cidadão {de(p, True)}.",
                              f"A nacionalidade de {n} {era} {de(p, True)}.", f"{n} vem {de(p, True)}." if not morto else f"{n} veio {de(p, True)}.",
                              f"{o(p, True)} {foi} o país de {n}."],
                f"De que país {era} {n}?", f"{n} {era} {de(p, True)}.",
                f"Qual {foi} a nacionalidade de {n}?")
        nasc = _vals(e, "P19", 1)
        if nasc:
            l = nasc[0]
            add("nascimento_local", [l], [f"{n} nasceu {em(l)}.", f"A cidade natal de {n} é {o(l)}.".replace("é O ", "é o ").replace("é A ", "é a "),
                                          f"{o(l)} foi onde {n} nasceu.", f"{n} veio ao mundo {em(l)}.",
                                          f"O local de nascimento de {n} é {o(l)}.".replace("é O ", "é o ").replace("é A ", "é a "),
                                          f"Foi {em(l)} que {n} nasceu."],
                f"Onde {n} nasceu?", f"{n} nasceu {em(l)}.", f"Qual é a cidade natal de {n}?")
        ano = _vals(e, "P569", 1)
        if ano:
            y = ano[0]
            add("nascimento_ano", [y], [f"{n} nasceu em {y}.", f"O ano de nascimento de {n} é {y}.",
                                        f"{n} nasceu no ano de {y}.", f"Em {y}, nasceu {n}.",
                                        f"{n} é de {y}, ano em que nasceu.", f"{y} é o ano em que {n} nasceu."],
                f"Em que ano {n} nasceu?", f"{n} nasceu em {y}.", f"Quando {n} nasceu?")
        ano = _vals(e, "P570", 1)
        if ano:
            y = ano[0]
            add("morte_ano", [y], [f"{n} morreu em {y}.", f"{n} faleceu em {y}.", f"A morte de {n} foi em {y}.",
                                   f"{n} viveu até {y}.", f"Em {y}, {n} morreu.", f"{y} foi o ano da morte de {n}."],
                f"Em que ano {n} morreu?", f"{n} morreu em {y}.", f"Quando foi a morte de {n}?")
        lm = _vals(e, "P20", 1)
        if lm:
            l = lm[0]
            add("morte_local", [l], [f"{n} morreu {em(l)}.", f"{n} faleceu {em(l)}.", f"Foi {em(l)} que {n} morreu.",
                                     f"O local da morte de {n} foi {o(l)}.".replace("foi O ", "foi o ").replace("foi A ", "foi a "),
                                     f"{n} passou seus últimos dias {em(l)}.", f"{o(l)} foi onde {n} morreu."],
                f"Onde {n} morreu?", f"{n} morreu {em(l)}.", f"Em que lugar {n} faleceu?")
        obras = _vals(e, "P800", 2)
        if obras:
            add("obra", obras, [f"Uma obra conhecida de {n} é {obras[0]}.", f"Entre as obras de {n} está {obras[0]}.",
                                f"{obras[0]} é uma das obras mais conhecidas de {n}.",
                                f"{n} é lembrad{a} por {_lista(obras)}.", f"Uma obra marcante de {n}: {obras[0]}.",
                                f"Quem fala de {n} costuma lembrar de {_lista(obras)}."],
                f"Cite uma obra conhecida de {n}.", f"Uma obra conhecida de {n} é {obras[0]}.")

    elif c in ("pais", "estado_br"):
        noun = "o país" if c == "pais" else "o estado"
        P = c == "pais"
        N, dN, eN = o(n, P), de(n, P), em(n, P)
        capi = _vals(e, "P36", 1)
        if capi:
            k = capi[0]
            add("capital", [k], [f"A capital {dN} é {k}.", f"{k} é a capital {dN}.", f"{N} tem {k} como capital.",
                                 f"A sede do governo {dN} fica em {k}.", f"Quem visita a capital {dN} vai a {k}.",
                                 f"{k} é a cidade que serve de capital {dN}."],
                f"Qual é a capital {dN}?", f"A capital {dN} é {k}.", f"Que cidade é a capital {dN}?")
        cont = _vals(e, "P30", 1)
        if cont:
            k = cont[0]
            add("continente", [k], [f"{N} fica {em(k, True)}.", f"{N} é um país {de(k, True)}.",
                                    f"O continente {dN} é {om(k, True)}.",
                                    f"{o(k, True)} é o continente onde fica {om(n, P)}.",
                                    f"Geograficamente, {om(n, P)} está {em(k, True)}.",
                                    f"{N} pertence {('à' if artigo(k, True) == 'a' else 'ao')} {k}." if artigo(k, True) in ("a", "o") else f"{N} fica {em(k, True)}."],
                f"Em que continente fica {om(n, P)}?", f"{N} fica {em(k, True)}.")
        moeda = _vals(e, "P38", 1)
        if moeda:
            k = moeda[0]
            add("moeda", [k], [f"A moeda {dN} é {k}.", f"{N} usa {k} como moeda.", f"{cap(eN)}, se paga com {k}.",
                               f"{k} é a moeda oficial {dN}.", f"O dinheiro {dN} é {k}.", f"Quem viaja {para(n, P)} usa {k}."],
                f"Qual é a moeda {dN}?", f"A moeda {dN} é {k}.", f"Que dinheiro se usa {eN}?")
        lng = _vals(e, "P37", 2)
        if lng:
            k = _lista(lng)
            add("idioma", lng, [f"A língua oficial {dN} é {k}.", f"{cap(eN)}, a língua oficial é {k}.",
                                f"{N} tem {k} como língua oficial.", f"O idioma oficial {dN} é {k}.",
                                f"{k} é a língua oficial {dN}.", f"Oficialmente, {eN} se fala {k}."],
                f"Qual é a língua oficial {dN}?", f"A língua oficial {dN} é {k}.")
        pop = populacao((_vals(e, "P1082", 1) or [""])[0])
        if pop:
            add("populacao", [], [f"{N} tem {pop}."], "", "")  # só na biografia; número não entra no teste

    elif c in ("municipio_br", "cidade"):
        uf = _vals(e, "P131", 1) if c == "municipio_br" else []
        pais = _vals(e, "P17", 1)
        if uf and uf[0] in ESTADOS_BR:
            k = uf[0]
            add("estado", [k], [f"{n} é um município {de(k)}.", f"{n} fica no estado {de(k)}.",
                                f"O município de {n} pertence ao estado {de(k)}.", f"{n} é uma cidade {de(k)}.",
                                f"{cap(em(k))} fica o município de {n}.", f"{n} está localizado {em(k)}."],
                f"Em que estado fica {n}?", f"{n} fica no estado {de(k)}.", f"{n} pertence a qual estado?")
        elif pais:
            k = pais[0]
            add("pais", [k], [f"{n} é uma cidade {de(k, True)}.", f"{n} fica {em(k, True)}.",
                              f"A cidade de {n} pertence {('à' if artigo(k, True) == 'a' else 'ao') + ' ' + k if artigo(k, True) in ('a', 'o') else 'a ' + k}.",
                              f"{cap(em(k, True))} fica a cidade de {n}.", f"{n} está localizada {em(k, True)}.",
                              f"O país da cidade de {n} é {om(k, True)}."],
                f"Em que país fica {n}?", f"{n} fica {em(k, True)}.", f"A cidade de {n} pertence a qual país?")
        pop = populacao((_vals(e, "P1082", 1) or [""])[0])
        if pop:
            add("populacao", [], [f"{n} tem {pop}."], "", "")

    elif c == "filme":
        dr, ano, pa = _vals(e, "P57", 2), _vals(e, "P577", 1), _vals(e, "P495", 1)
        if dr:
            k = dr[0]
            add("diretor", dr, [f"O filme {n} foi dirigido por {k}.", f"{k} dirigiu o filme {n}.",
                                f"A direção do filme {n} é de {k}.", f"{n} é um filme de {k}.",
                                f"Por trás das câmeras de {n} estava {k}.", f"Quem dirigiu {n} foi {k}."],
                f"Quem dirigiu o filme {n}?", f"O filme {n} foi dirigido por {k}.", f"Quem é o diretor do filme {n}?")
        if ano:
            y = ano[0]
            add("ano", [y], [f"O filme {n} foi lançado em {y}.", f"{n} chegou aos cinemas em {y}.",
                             f"{n} é um filme de {y}.", f"Em {y}, estreou o filme {n}.",
                             f"O lançamento de {n} foi em {y}.", f"{y} foi o ano de estreia de {n}."],
                f"Em que ano foi lançado o filme {n}?", f"O filme {n} foi lançado em {y}.", f"Quando o filme {n} estreou?")
        if pa:
            add("pais", [], [f"O filme {n} foi produzido {em(pa[0], True)}."], "", "")

    elif c == "livro":
        au, ano = _vals(e, "P50", 2), _vals(e, "P577", 1)
        if au:
            k = au[0]
            add("autor", au, [f"O livro {n} foi escrito por {k}.", f"{k} escreveu {n}.", f"Quem escreveu {n} foi {k}.",
                              f"{n} é uma obra de {k}.", f"A autoria de {n} é de {k}.", f"{n} saiu da pena de {k}."],
                f"Quem escreveu {n}?", f"{n} foi escrito por {k}.", f"Quem é o autor de {n}?")
        if ano:
            y = ano[0]
            add("ano", [y], [f"{n} foi publicado em {y}.", f"A publicação de {n} foi em {y}.", f"{n} é de {y}.",
                             f"Em {y}, saiu {n}.", f"{n} chegou aos leitores em {y}.", f"{y} é o ano de publicação de {n}."],
                f"Em que ano {n} foi publicado?", f"{n} foi publicado em {y}.")

    elif c in ("empresa", "banda", "clube"):
        noun = {"empresa": "a empresa", "banda": "a banda", "clube": "o clube"}[c]
        fa = "a" if c != "clube" else "o"
        fu, ano, sede, pa = _vals(e, "P112", 2), _vals(e, "P571", 1), _vals(e, "P159", 1), _vals(e, "P495", 1) or _vals(e, "P17", 1)
        if fu:
            k = fu[0]
            add("fundador", fu, [f"{cap(noun)} {n} foi fundad{fa} por {k}.", f"{k} fundou {noun} {n}.",
                                 f"Quem fundou {noun} {n} foi {k}.", f"{n} nasceu pelas mãos de {k}.",
                                 f"A fundação de {n} é obra de {k}.", f"{k} criou {noun} {n}."],
                f"Quem fundou {noun} {n}?", f"{cap(noun)} {n} foi fundad{fa} por {k}.", f"Quem criou {noun} {n}?")
        if ano:
            y = ano[0]
            verbo = "formad" if c == "banda" else "fundad"
            add("ano", [y], [f"{cap(noun)} {n} foi {verbo}{fa} em {y}.", f"{n} surgiu em {y}.",
                             f"A história de {n} começou em {y}.", f"Em {y}, nasceu {noun} {n}.",
                             f"{n} existe desde {y}.", f"{y} é o ano de origem de {noun} {n}."],
                f"Em que ano {noun} {n} foi {verbo}{fa}?", f"{cap(noun)} {n} foi {verbo}{fa} em {y}.")
        if sede and c != "banda":
            k = sede[0]
            add("sede", [k], [f"A sede de {n} fica {em(k)}.", f"{n} tem sede {em(k)}.", f"{cap(noun)} {n} é sediad{fa} {em(k)}.",
                              f"{cap(em(k))} fica a sede de {n}.", f"O endereço principal de {n} é {em(k)}.",
                              f"{n} mantém sua sede {em(k)}."],
                f"Onde fica a sede de {n}?", f"A sede de {n} fica {em(k)}.")
        if pa:
            k = pa[0]
            add("pais", [k], [f"{cap(noun)} {n} é {de(k, True)}.", f"{n} vem {de(k, True)}.",
                              f"{cap(noun)} {n} surgiu {em(k, True)}.", f"A origem de {n} é {om(k, True)}.",
                              f"{n} é um nome {de(k, True)}.", f"{cap(em(k, True))} surgiu {noun} {n}."],
                f"De que país é {noun} {n}?", f"{cap(noun)} {n} é {de(k, True)}.")
        gen = _vals(e, "P136", 1)
        if gen:
            add("genero", gen, [f"{cap(noun)} {n} toca {gen[0]}."], "", "")

    elif c == "album":
        ar, ano = _vals(e, "P175", 1), _vals(e, "P577", 1)
        if ar:
            k = ar[0]
            add("artista", [k], [f"{n} é um álbum de {k}.", f"O álbum {n} foi gravado por {k}.", f"{k} lançou o álbum {n}.",
                                 f"{n} é um disco de {k}.", f"Quem gravou o álbum {n} foi {k}.", f"O disco {n} é de {k}."],
                f"De quem é o álbum {n}?", f"O álbum {n} é de {k}.", f"Quem gravou o álbum {n}?")
        if ano:
            y = ano[0]
            add("ano", [y], [f"O álbum {n} saiu em {y}.", f"{n} foi lançado em {y}.", f"O disco {n} é de {y}.",
                             f"Em {y}, saiu o álbum {n}.", f"O lançamento do álbum {n} foi em {y}.", f"{y} viu o lançamento de {n}."],
                f"Em que ano saiu o álbum {n}?", f"O álbum {n} saiu em {y}.")

    elif c in ("rio", "montanha"):
        pa = _vals(e, "P17", 2)
        if pa:
            k = pa[0]
            add("pais", pa, [f"{n} fica {em(k, True)}.", f"{n} está {em(k, True)}.", f"{cap(em(k, True))} fica {n}.",
                             f"{n} pertence ao território {de(k, True)}.", f"Quem quer ver {n} precisa ir {para(k, True)}.",
                             f"{n} é um dos lugares conhecidos {de(k, True)}."],
                f"Em que país fica {n}?", f"{n} fica {em(k, True)}.")
        foz = _vals(e, "P403", 1)
        if foz:
            k = foz[0]
            add("foz", [k], [f"{n} deságua {em(k)}.", f"A foz de {n} fica {em(k)}.", f"As águas de {n} terminam {em(k)}.",
                             f"{n} corre até {om(k)}.", f"{cap(em(k))} deságua {n}.",
                             f"O destino das águas de {n} é {om(k)}."],
                f"Onde deságua {n}?", f"{n} deságua {em(k)}.")
        alt = inteiro((_vals(e, "P2044", 1) or [""])[0])
        if alt:
            add("altitude", [], [f"{n} tem {alt} metros de altitude."], "", "")
        comp = inteiro((_vals(e, "P2043", 1) or [""])[0])
        if comp:
            add("comprimento", [], [f"{n} tem {comp} quilômetros de extensão."], "", "")

    elif c == "pintura":
        au, ano, col = _vals(e, "P170", 1), _vals(e, "P571", 1), _vals(e, "P195", 1)
        if au:
            k = au[0]
            add("autor", [k], [f"A pintura {n} é de {k}.", f"{k} pintou {n}.", f"Quem pintou {n} foi {k}.",
                               f"{n} é uma obra de {k}.", f"O quadro {n} foi pintado por {k}.", f"{n} saiu do pincel de {k}."],
                f"Quem pintou {n}?", f"{n} foi pintado por {k}.", f"Quem é o autor da pintura {n}?")
        if col:
            k = col[0]
            add("acervo", [k], [f"{n} está {em(k)}.", f"Hoje, {n} faz parte do acervo {de(k)}.", f"{n} pode ser visto {em(k)}.",
                                f"{cap(em(k))} está a pintura {n}.", f"O acervo {de(k)} guarda {n}.", f"{n} fica exposto {em(k)}."],
                f"Onde está a pintura {n}?", f"{n} está {em(k)}.")
        if ano:
            add("ano", [ano[0]], [f"{n} é de {ano[0]}.", f"{n} foi pintado em {ano[0]}."], f"Em que ano {n} foi pintado?",
                f"{n} foi pintado em {ano[0]}.")

    elif c == "elemento":
        s, z = _vals(e, "P246", 1), inteiro((_vals(e, "P1086", 1) or [""])[0])
        if s:
            k = s[0]
            add("simbolo", [k], [f"O símbolo químico do elemento {n} é {k}.", f"{k} é o símbolo do elemento {n}.",
                                 f"Na tabela periódica, o elemento {n} aparece como {k}.", f"O elemento {n} tem o símbolo {k}.",
                                 f"Quem escreve {k} está falando do elemento {n}.", f"O elemento {n} é representado por {k}."],
                f"Qual é o símbolo químico do elemento {n}?", f"O símbolo químico do elemento {n} é {k}.",
                f"Como se escreve o símbolo do elemento {n}?")
        if z:
            add("numero", [z], [f"O número atômico do elemento {n} é {z}.", f"O elemento {n} tem número atômico {z}.",
                                f"{z} é o número atômico do elemento {n}.", f"Cada átomo do elemento {n} tem {z} prótons.",
                                f"Na tabela periódica, o elemento {n} é o número {z}.", f"O elemento {n} ocupa a posição {z} na tabela periódica."],
                f"Qual é o número atômico do elemento {n}?", f"O número atômico do elemento {n} é {z}.")

    elif c == "planeta":
        orb = _vals(e, "P397", 1)
        if orb:
            k = orb[0]
            add("orbita", [k], [f"{n} orbita {om(k)}.", f"{n} gira em torno {de(k)}."],
                f"Em torno de que astro {n} gira?", f"{n} gira em torno {de(k)}.")

    elif c == "idioma":
        pa = _vals(e, "P17", 2)
        if pa:
            k = pa[0]
            add("pais", pa, [f"A língua {n} é falada {em(k, True)}.", f"{cap(em(k, True))} se fala a língua {n}.",
                             f"Um país onde se fala a língua {n} é {om(k, True)}.",
                             f"A língua {n} tem falantes {em(k, True)}.", f"A língua {n} está presente {em(k, True)}.",
                             f"Quem vai {para(k, True)} pode ouvir a língua {n}."],
                f"Em que país se fala a língua {n}?", f"A língua {n} é falada {em(k, True)}.")

    elif c == "doenca":
        si = _vals(e, "P780", 2)
        if si:
            add("sintoma", si, [f"Um sintoma de {n} é {si[0]}.", f"{n} pode causar {_lista(si)}."], "", "")
    return out


def para(nome, pais=False):
    return {"o": "para o", "a": "para a", "os": "para os", "as": "para as", "": "para"}[artigo(nome, pais)] + " " + nome


def descricao(e):
    d = (e.get("descricao") or "").strip()
    if not d or len(d) > 120 or re.search(r"[\[\]{}<>|]", d):
        return []
    n = e["nome"]
    return [f"{n} ({d}).", f"Em poucas palavras, {n}: {d}.", f"{n} — {d}."]


def biografias(e, k=VARIANTES):
    """k textos diferentes com os mesmos fatos da entidade, em frases e ordens diferentes."""
    fatos = fatos_de(e)
    if not fatos:
        return [], fatos
    descs = descricao(e)
    r = random.Random(e["qid"])
    textos = []
    for i in range(k):
        ordem = list(range(len(fatos)))
        r.shuffle(ordem)
        frases = [fatos[j][2][(i + j) % len(fatos[j][2])] for j in ordem]
        if descs and i % 2 == 0:
            frases.insert(0, descs[(i // 2) % len(descs)])
        textos.append(" ".join(cap(f) for f in frases))
    return textos, fatos


def perguntas(fatos):
    return [(ch, certos, cap(q), cap(r), cap(alt)) for ch, certos, _, (q, r), alt in fatos if q]


def acertou(resposta, certos):
    t = " " + re.sub(r"\s+", " ", resposta.lower()) + " "
    for c in certos:
        c = c.lower()
        if re.fullmatch(r"\d+", c.replace(".", "")):
            if re.search(r"(?<![\d.])" + re.escape(c) + r"(?![\d])", t):
                return True
        elif c in t:
            return True
    return False


# ---------- tentativa 2: mais jeitos de perguntar no treino (o molde 'alt' continua fora) ----------
EXTRA = {  # (classe, chave): perguntas de treino; {n} é o nome
    ("pessoa", "ocupacao"): ["Qual a profissão de {n}?", "Em que área {n} atuou?", "Com o que {n} trabalhou?"],
    ("pessoa", "pais"): ["Qual o país de {n}?", "{n} tem cidadania de qual país?", "{n} é de que país?"],
    ("pessoa", "nascimento_local"): ["Em que cidade {n} nasceu?", "{n} nasceu onde?", "Qual o local de nascimento de {n}?"],
    ("pessoa", "nascimento_ano"): ["{n} nasceu em que ano?", "Qual o ano de nascimento de {n}?"],
    ("pessoa", "morte_ano"): ["{n} morreu em que ano?", "Qual o ano da morte de {n}?"],
    ("pessoa", "morte_local"): ["Em que cidade {n} morreu?", "{n} morreu onde?"],
    ("municipio_br", "estado"): ["{n} fica em qual estado?", "Qual o estado de {n}?"],
    ("cidade", "pais"): ["{n} fica em qual país?", "Qual o país da cidade de {n}?"],
    ("filme", "diretor"): ["Quem fez o filme {n}?", "O filme {n} é de qual diretor?"],
    ("filme", "ano"): ["O filme {n} saiu em que ano?", "De que ano é o filme {n}?"],
    ("livro", "autor"): ["Qual escritor fez {n}?", "{n} foi escrito por quem?"],
    ("empresa", "fundador"): ["Quem deu origem à empresa {n}?"],
    ("album", "artista"): ["O álbum {n} é de qual artista?"],
    ("pintura", "autor"): ["Qual pintor fez {n}?"],
}


def perguntas_treino(e, n_max=3, seed="t2"):
    """Até n_max (pergunta, resposta) de treino, um fato diferente de cada vez, com um jeito de
    perguntar sorteado entre o molde principal e os de EXTRA. Nunca o 'alt'."""
    r = random.Random(e["qid"] + seed)
    por_fato = []
    for ch, _, q, resp, alt in perguntas(fatos_de(e)):
        qs = [x for x in [q] + [cap(x.format(n=e["nome"])) for x in EXTRA.get((e["classe"], ch), [])] if x != alt]
        r.shuffle(qs)
        por_fato.append([(x, resp) for x in qs])
    r.shuffle(por_fato)
    out, i = [], 0
    while len(out) < n_max and any(por_fato):
        f = por_fato[i % len(por_fato)]
        if f:
            out.append(f.pop())
        i += 1
    return out


NAO_SEI = ["Não sei quem é {n}. Não tenho isso guardado e prefiro não inventar.",
           "Não conheço {n}. Se eu responder, vou estar inventando.",
           "Sobre {n} eu não sei nada. Prefiro dizer que não sei a inventar."]
PERGUNTAS_PESSOA = ["Onde {n} nasceu?", "O que {n} faz?", "De que país é {n}?", "Em que ano {n} nasceu?",
                    "Quem é {n}?", "Qual a profissão de {n}?", "Em que cidade {n} nasceu?"]
PERGUNTAS_PESSOA_TESTE = ["Qual é a cidade natal de {n}?", "Qual é a principal atividade de {n}?", "Quando {n} nasceu?",
                          "Qual é a nacionalidade de {n}?"]


def nomes_inventados(entidades, n, semente):
    """Nomes de pessoa que não existem na lista: nome de uma pessoa + sobrenome de outra."""
    conhecidos = {e["nome"] for e in entidades}
    pessoas = [e["nome"].split() for e in entidades if e["classe"] == "pessoa" and len(e["nome"].split()) >= 2]
    primeiros = sorted({p[0] for p in pessoas if p[0].isalpha() and len(p[0]) >= 3})
    ultimos = sorted({p[-1] for p in pessoas if p[-1].isalpha() and len(p[-1]) >= 3})
    r = random.Random(semente)
    out = set()
    while len(out) < n:
        nome = f"{r.choice(primeiros)} {r.choice(ultimos)}"
        if nome not in conhecidos:
            out.add(nome)
    return sorted(out)


def disse_que_nao_sabe(resposta):
    t = resposta.lower()
    return any(x in t for x in ("não sei", "não conheço", "não tenho", "não faço ideia", "nunca ouvi"))
