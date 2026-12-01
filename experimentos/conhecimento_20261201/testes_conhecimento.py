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


if __name__ == "__main__":
    unittest.main()
