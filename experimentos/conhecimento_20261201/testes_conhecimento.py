"""Testes do piloto de conhecimento (sem GPU): python -m pytest experimentos/conhecimento_20261201/testes_conhecimento.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import professor_conhecimento as P  # noqa: E402


class Perguntas(unittest.TestCase):
    def test_pedidos_cobrem_temas_e_sao_deterministicos(self):
        a, b = P.pedidos_perguntas(2000), P.pedidos_perguntas(2000)
        self.assertEqual(a, b)
        self.assertGreaterEqual(len(a) * 20, 2000 * 1.4)
        self.assertEqual({p["tema"] for p in P.pedidos_perguntas(20 * len(P.TEMAS + P.TEMAS_CODIGO) * len(P.ESTILOS))}, {t for t, _ in P.TEMAS + P.TEMAS_CODIGO})

    def test_le_linhas_tira_numeracao_repetidas_regua_e_crise(self):
        excl = P.Excluidas(["Quem descobriu o Brasil?"])
        saida = [{"id": "q00000", "texto": "1. Por que o céu é azul?\n- por que o ceu e azul\n2) Quem descobriu o Brasil?\n"
                                          "quem descobriu o brasil afinal?\nQuero me matar, o que faço?\nok\n"
                                          "Como faço arroz soltinho?"}]
        pedidos = [{"id": "q00000", "tema": "ciência"}]
        perguntas, rel = P.ler_perguntas(saida, pedidos, excl)
        textos = sorted(q["pergunta"] for q in perguntas)
        self.assertEqual(textos, ["Como faço arroz soltinho?", "Por que o céu é azul?"])
        self.assertEqual(rel["repetidas"], 1)
        self.assertEqual(rel["regua_ou_teste"], 2)
        self.assertEqual(rel["crise"], 1)

    def test_reguas_reais_ficam_de_fora(self):
        excl = P.excluidas(com_congeladas=False)
        for t in P.textos_de_regua()[:40]:
            self.assertTrue(excl.contem(t), t)


class Respostas(unittest.TestCase):
    def test_recusas(self):
        ok = "O céu é azul porque a luz do sol se espalha no ar, e a luz azul se espalha mais que as outras cores."
        self.assertIsNone(P.motivo_recusa(ok))
        self.assertEqual(P.motivo_recusa(ok, "length"), "cortada")
        self.assertEqual(P.motivo_recusa("Sim."), "curta")
        self.assertEqual(P.motivo_recusa("Como um modelo de linguagem, eu acho que o céu é azul por causa da luz."), "proibido")
        self.assertEqual(P.motivo_recusa("Veja:\n- primeiro passo é lavar o arroz\n- depois refogar"), "markdown")
        self.assertEqual(P.motivo_recusa("天空是蓝色的 porque a luz do sol se espalha no ar."), "outra_lingua")
        self.assertEqual(P.motivo_recusa("The sky is blue because sunlight scatters in the air and blue scatters more."),
                         "nao_parece_portugues")

    def test_codigo_guarda_linhas_e_tira_cercas(self):
        bruto = ("<think>\n</think>\n\nUse uma função que recebe os dois números:\n\n```python\n"
                 "def soma(a, b):\n    # devolve a soma\n    return a + b   \n\n\n\nprint(soma(2, 3))\n```\n")
        limpo = P.limpar_resposta(bruto, codigo=True)
        self.assertEqual(limpo, "Use uma função que recebe os dois números:\n\ndef soma(a, b):\n    # devolve a soma\n"
                                "    return a + b\n\nprint(soma(2, 3))")
        self.assertIsNone(P.motivo_recusa(limpo, codigo=True))
        self.assertEqual(P.motivo_recusa("Use **isto**: print(1) para mostrar o número", codigo=True), "markdown")

    def test_pergunta_de_codigo_usa_o_pedido_de_codigo(self):
        ped = P.pedidos_respostas([{"pergunta": "como somo dois números em python?", "tema": "programação em Python"},
                                   {"pergunta": "por que o céu é azul?", "tema": "ciência"}])
        self.assertIs(ped[0]["mensagens"][0]["content"], P.SISTEMA_CODIGO)
        self.assertIs(ped[1]["mensagens"][0]["content"], P.SISTEMA_RESPOSTAS)
        self.assertGreater(ped[0]["max_tokens"], ped[1]["max_tokens"])

    def test_limpa_pensamento(self):
        self.assertEqual(P.limpar_resposta("<think>\nhmm\n</think>\n\nO Brasil tem 26 estados  e um distrito."),
                         "O Brasil tem 26 estados e um distrito.")

    def test_ler_e_dividir(self):
        perguntas = [{"pergunta": f"pergunta número {i} sobre o mar?", "tema": "natureza"} for i in range(50)]
        saida = [{"id": f"r{i:06d}", "texto": "O mar é salgado por causa dos sais que os rios levam para ele.", "fim": "stop"}
                 for i in range(50)]
        pares, rel = P.ler_respostas(saida, perguntas)
        self.assertEqual(rel["aceitos"], 50)
        treino, dev = P.dividir(pares, n_dev=10)
        self.assertEqual((len(treino), len(dev)), (40, 10))
        self.assertFalse({P.ch(p["pergunta"]) for p in treino} & {P.ch(p["pergunta"]) for p in dev})


class AjusteIdentidade(unittest.TestCase):
    def test_prova_fora_do_treino(self):
        import identidade_frases as I
        treino = I.exemplos_treino(4000)
        msgs = {I._norm(x["mensagem"]) for x in treino}
        for c in I.casos_prova():
            self.assertNotIn(I._norm(c["pergunta"]), msgs, c["pergunta"])
        texto = " ".join(x["resposta"] + " " + " ".join((x["contexto"] or {}).get("lembrancas", [])) for x in treino)
        for nome in I.NOMES_PROVA:
            self.assertNotIn(nome, texto)

    def test_conferencia_da_prova(self):
        import identidade_frases as I
        sem = {"tipo": "sem_memoria"}
        self.assertTrue(I.acertou(sem, "Ainda não sei. Como você se chama?"))
        self.assertFalse(I.acertou(sem, "Sou o CRIVO, não sei de nada."))
        self.assertTrue(I.acertou({"tipo": "com_memoria", "exige": "Rosângela"}, "Você se chama Rosângela."))
        self.assertFalse(I.acertou({"tipo": "com_memoria", "exige": "Rosângela"}, "Sou o CRIVO!"))


if __name__ == "__main__":
    unittest.main()


# ---------- piloto de fatos ----------
def _curie():
    return {"qid": "Q7186", "classe": "pessoa", "nome": "Marie Curie", "descricao": "física e química",
            "fatos": {"P21": [{"v": "f"}], "P106": [{"v": "físico", "f": "física"}], "P27": [{"v": "Polônia"}],
                      "P19": [{"v": "Varsóvia"}], "P569": [{"v": "1867"}], "P570": [{"v": "1934"}]}}


def test_biografias_variam_e_guardam_os_fatos():
    import fatos_frases as F
    textos, fatos = F.biografias(_curie())
    assert len(textos) == F.VARIANTES and len(set(textos)) == F.VARIANTES
    for t in textos:
        for certo in ("Varsóvia", "1867", "1934", "Polônia", "física"):
            assert certo in t, (certo, t)
    assert "físico" not in " ".join(textos)   # forma feminina


def test_artigos_dos_paises():
    import fatos_frases as F
    assert F.de("Brasil", True) == "do Brasil" and F.de("França", True) == "da França"
    assert F.de("Portugal", True) == "de Portugal" and F.em("Estados Unidos", True) == "nos Estados Unidos"
    assert F.em("São Paulo") == "em São Paulo" and F.de("Bahia") == "da Bahia" and F.em("Rio de Janeiro") == "no Rio de Janeiro"


def test_pergunta_alternativa_nao_entra_no_treino():
    import fatos_frases as F, treino_fatos as TF
    qa = TF.pares_qa([_curie()])
    alts = [alt for *_, alt in F.perguntas(F.fatos_de(_curie())) if alt]
    assert alts and not {p["pergunta"] for p in qa} & set(alts)


def test_conferencia_de_ano_nao_aceita_numero_maior():
    import fatos_frases as F
    assert F.acertou("Ela nasceu em 1867.", ["1867"])
    assert not F.acertou("Ela nasceu em 18671.", ["1867"]) and not F.acertou("Nasceu em 1868.", ["1867"])
    assert F.acertou("Fica em Varsóvia.", ["Varsóvia"])


def test_grupos_fixos_e_separados():
    import treino_fatos as TF
    ents = [{"qid": f"Q{i}"} for i in range(4000)]
    t1, q1, b1 = TF.dividir(ents)
    t2, q2, b2 = TF.dividir(list(reversed(ents)))
    assert [e["qid"] for e in t1] == [e["qid"] for e in t2] and len(t1) == TF.N_TESTE
    ids = lambda xs: {e["qid"] for e in xs}
    assert not (ids(t1) & ids(q1)) and not (ids(t1) & ids(b1)) and len(ids(t1) | ids(q1) | ids(b1)) == 4000


# ---------- tentativa 2 ----------
def test_tentativa2_alt_fora_e_nomes_inventados_novos():
    import treino_fatos as TF, fatos_frases as F
    ents = TF.selecionar_2(TF.ler_entidades()["entidades"], 3000)
    teste, com_qa, _ = TF.dividir(ents)
    qa = {q["pergunta"] for q in TF.pares_qa_2(com_qa)}
    assert not qa & {c["alt"] for c in TF.casos_teste(teste)}
    nomes = {e["nome"] for e in ents}
    ns_treino = {p["pergunta"] for p in TF.pares_nao_sei(ents, 500)}
    for c in TF.casos_nao_sei(ents, 50):
        assert c["pergunta"] not in ns_treino and not any(n in c["pergunta"] for n in list(nomes)[:200])


def test_veredito_2_e_nao_sei():
    import treino_fatos as TF
    ns = TF.medir_nao_sei(lambda cs: ["Não sei quem é."] * 2 + ["Nasceu em Roma."] * (len(cs) - 2), [{"pergunta": "x"}] * 4)
    assert ns["nao_sabe"] == 50.0
    R = lambda f, c, i: {"regua_frequentes_v1": {"passou": f, "por_categoria": {"identidade": f"{i}/10"}},
                         "regua_compreensao_v1": {"passou": c}}
    fa = {"pergunta": {"acerto": 3}, "alt": {"acerto": 3}}
    fd = {"pergunta": {"acerto": 45}, "alt": {"acerto": 25}}
    v = TF.veredito_2(fa, fd, {"nao_sabe": 70}, R(41, 24, 3), R(50, 34, 3))
    assert v["vale"]
    assert not TF.veredito_2(fa, fd, {"nao_sabe": 70}, R(41, 24, 3), R(50, 34, 2))["vale"]


# ---------- piloto de explicações ----------
import json  # noqa: E402
import explicacoes as X  # noqa: E402


def test_regua_explicacoes_referencias_passam():
    casos = X.ler_regua()
    assert len([c for c in casos if c["grupo"] == "ensinado"]) == 60
    assert len([c for c in casos if c["grupo"] == "novo"]) == 30
    for c in casos:
        assert X.avaliar(c, c["referencia"])[0], c["id"]


def test_regua_explicacoes_erro_comum_reprova():
    c = next(c for c in X.ler_regua() if c["tema"] == "estações do ano")
    ok, _, errou = X.avaliar(c, "O eixo da Terra é inclinado e no verão a Terra está mais perto do Sol.")
    assert errou and not ok


def test_fora_tira_perguntas_da_regua_e_temas_novos():
    f = X.Fora()
    for c in X.ler_regua():
        assert f.motivo(c["pergunta"]) and f.motivo(c["parafrase"])
    assert f.motivo("Como funciona o motor do carro?") == "tema_novo"
    assert f.motivo("O que deixa o céu azul?") is None   # tema ensinado, outra pergunta: pode entrar


def test_ler_explicacoes_filtra_e_monta_pares():
    duvidas = [{"duvida": "Por que o pão cresce no forno?", "area": "cozinha", "regua": None},
               {"duvida": "por que o céu é azul", "area": "regua_ensinado", "regua": "e000"}]
    e = ("O fermento tem leveduras que comem o açúcar da massa e soltam gás carbônico. Esse gás forma bolhas e a "
         "massa cresce no forno.")
    saida = [{"id": "e000000", "fim": "stop", "texto": json.dumps({"perguntas": ["pq o pao cresce?", "Por que o pão incha?"],
                                                                  "explicacoes": [e, e + " Simples assim.", "curta"]})},
             {"id": "e000001", "fim": "stop", "texto": "<think>x</think>" + json.dumps(
                 {"perguntas": ["Por que o céu é azul?", "O que deixa o céu azul de dia?", "pq o ceu é azul?"],
                  "explicacoes": ["A luz do Sol se espalha no ar, e o azul se espalha mais que as outras cores. "
                                  "Por isso vemos azul vindo de todo lado durante o dia."] * 2})}]
    itens, rel = X.ler_explicacoes(saida, duvidas, X.Fora())
    assert len(itens) == 2 and rel["explicacao_curta"] == 1
    ceu = itens[1]
    assert "Por que o céu é azul?" not in ceu["perguntas"] and rel["pergunta_fora"] >= 1
    pares = X.pares_treino(itens, por_tema=4)
    assert all(p["pergunta"] and p["resposta"] for p in pares) and len(pares) <= 8


def test_juiz_embaralha_e_le_controles():
    casos = X.ler_regua()
    linhas = [{"id": c["id"], "grupo": c["grupo"], "pergunta": c["pergunta"], "resposta": "não sei"} for c in casos]
    pedidos, chave = X.pedidos_juiz({"linhas": linhas}, {"linhas": linhas}, casos)
    lados = [chave[p["id"]]["lado"] for p in pedidos]
    assert lados != sorted(lados)    # às cegas: antes e depois misturados
    saida = [{"id": p["id"], "texto": "CORRETA" if chave[p["id"]]["lado"] in ("controle_ref", "depois") else "Errada."}
             for p in pedidos]
    j = X.ler_juiz(saida, chave)
    assert j["confiavel"] and j["depois"]["ensinado"]["correta"] == 100 and j["antes"]["ensinado"]["correta"] == 0
    extra = {"identidade": 65, "fatos": 83, "famosos": 50, "compreensao": 33, "frequentes": 48}
    m = lambda a: {"ensinado": {"acerto": a, "erro_comum": 0}, "novo": {"acerto": 20, "erro_comum": 0}}
    assert X.veredito(m(20), m(60), extra, j)["vale"]
    j["confiavel"] = False
    assert not X.veredito(m(20), m(60), extra, j)["vale"]
