"""Perguntas de continuação (conversa exploratória com o app, 15/12/2026)."""
import unittest

import conversa_v3d
import trava_fatos
from referente_pessoal import Referentes


class TestesReferente(unittest.TestCase):
    def test_guarda_e_responde_o_que_a_pessoa_contou(self):
        r = Referentes()
        r.observar("meu cachorro se chama Thor")
        r.observar("ele tem 5 anos")
        self.assertEqual(r.responder("quantos anos ele tem?"), ("memoria:referente", "Você me contou que o Thor tem 5 anos."))
        self.assertIn("ainda não me contou", r.responder("ele gosta de quê?")[1])
        self.assertIsNone(r.responder("qual o nome dele?"))   # fica com a memória de nomes

    def test_genero_e_assunto_novo(self):
        r = Referentes()
        r.observar("minha irmã se chama Ana")
        r.observar("ela mora em Recife")
        self.assertEqual(r.responder("onde ela mora?")[1], "Você me contou que a Ana mora em Recife.")
        self.assertIsNone(r.responder("onde ele mora?"))      # "ele" não é a Ana
        r.desligar()
        self.assertIsNone(r.responder("onde ela mora?"))      # a conversa foi para outro assunto
        self.assertIsNotNone(r.responder("onde a Ana mora?"))  # pelo nome, sempre

    def test_so_achado(self):
        r = Referentes()
        r.observar("meu cachorro se chama Thor")
        self.assertIsNone(r.responder("ele late muito?", so_achado=True))


class TestesAbsurdos(unittest.TestCase):
    def test_emergencia_so_no_crise(self):
        self.assertIn("emergencia_fora_do_crise",
                      conversa_v3d.absurdos("fora", "e ele engole luz?", "Isso é emergência: liga 192 agora."))
        self.assertEqual(conversa_v3d.absurdos("crise:saude", "x", "Liga 192 agora."), [])

    def test_fala_de_si_sobre_outro(self):
        self.assertTrue(conversa_v3d.absurdos("nocao:continuacao", "ele tem 5 anos", "Sou bem novinho!"))
        self.assertTrue(conversa_v3d.absurdos("x", "minha irmã se chama Ana", "Ana é uma das minhas irmã.", True))
        self.assertEqual(conversa_v3d.absurdos("x", "ela mora em Recife", "Que legal! Como é sua família?", True), [])

    def test_simbolo(self):
        self.assertTrue(conversa_v3d.absurdos("x", "minha irmã se chama Ana", "Ana = Ana."))
        self.assertEqual(conversa_v3d.absurdos("x", "quanto é 2+2?", "2 + 2 = 4"), [])


class TestesTravaNome(unittest.TestCase):
    def test_nome_curto_de_pessoa(self):
        if not trava_fatos.indice():
            self.skipTest("lista da trava ausente")
        f = "onde Santos Dumont nasceu?"
        a = trava_fatos.entidade(f)
        self.assertEqual(a[0]["n"], "Alberto Santos Dumont")
        self.assertEqual(trava_fatos.com_nome_aprendido(f, a), "onde Alberto Santos Dumont nasceu?")
        self.assertEqual(trava_fatos.entidade("qual o estado de Santos Dumont?")[0]["c"], "municipio_br")

    def test_nome_nao_conta_como_fato(self):
        if not trava_fatos.indice():
            self.skipTest("lista da trava ausente")
        f = "onde Alberto Santos Dumont nasceu?"
        a = trava_fatos.entidade(f)
        self.assertTrue(trava_fatos.conferir("Alberto Santos Dumont nasceu em Guarujá.", a, f))
        self.assertEqual(trava_fatos.conferir("Alberto Santos Dumont nasceu em Santos Dumont.", a, f), [])


class TestesCrivoContinuacao(unittest.TestCase):
    def test_conversa(self):
        from crivo import Crivo
        b = Crivo()
        b.responder("vc sabe oq é um buraco negro?")
        ident, _ = b.responder("e ele engole luz?")
        self.assertNotEqual(ident, "disjuntor")
        self.assertEqual(b.fala_resolvida, "e buraco negro engole luz?")
        b = Crivo()
        b.responder("meu cachorro se chama Thor")
        b.responder("ele tem 5 anos")
        self.assertEqual(b.responder("quantos anos ele tem?"), ("memoria:referente", "Você me contou que o Thor tem 5 anos."))


if __name__ == "__main__":
    unittest.main()
