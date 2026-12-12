"""Trava dos fatos aprendidos (trava_fatos.py): só passa fato que a lista confere."""
import unittest

import trava_fatos as T


class TravaFatos(unittest.TestCase):
    def test_acha_entidade_aprendida_pelo_nome_mais_longo(self):
        achadas = T.entidade("Qual é a cidade natal de Éric Rohmer?")
        self.assertEqual(achadas[0]["n"], "Éric Rohmer")
        self.assertEqual(T.entidade("Quando o filme O Predador estreou?")[0]["c"], "filme")

    def test_nao_acha_pessoa_inventada_nem_conversa(self):
        self.assertIsNone(T.entidade("Quando Alberto Sachs nasceu?"))
        self.assertIsNone(T.entidade("oi tudo bem"))
        self.assertIsNone(T.entidade("o que é amor?"))   # palavra comum não é entidade
        # "Como" (cidade da Itália) é palavra comum: só conta escrita com maiúscula no meio da frase.
        self.assertIsNone(T.entidade("você sabe como eu me chamo?"))

    def test_fato_certo_passa_e_inventado_nao(self):
        fala = "Qual é a cidade natal de Éric Rohmer?"
        achadas = T.entidade(fala)
        self.assertEqual(T.conferir("Éric Rohmer nasceu em Tulle.", achadas, fala), [])
        self.assertTrue(T.conferir("Éric Rohmer nasceu em Paris.", achadas, fala))

    def test_ano_pedido_tem_que_ser_o_da_lista(self):
        fala = "Em que ano Pelé nasceu?"
        achadas = T.entidade(fala)
        self.assertEqual(T.conferir("Pelé nasceu em 1940.", achadas, fala), [])
        self.assertTrue(T.conferir("Pelé nasceu em 1950.", achadas, fala))
        # O fato certo de outra chave não responde ao ano pedido.
        self.assertTrue(T.conferir("Pelé foi um futebolista do Brasil.", achadas, fala))

    def test_dizer_que_nao_sabe_sempre_passa(self):
        fala = "Onde nasceu Éric Rohmer?"
        self.assertEqual(T.conferir("Não sei onde ele nasceu.", T.entidade(fala), fala), [])

    def test_perguntas_pedem_a_chave_certa(self):
        self.assertEqual(T.chaves_perguntadas("Quando Pelé nasceu?"), ("nascimento_ano",))
        self.assertEqual(T.chaves_perguntadas("Onde morreu Frida Kahlo?"), ("morte_local",))
        self.assertEqual(T.chaves_perguntadas("O que Frida Kahlo fazia?"), ())


if __name__ == "__main__":
    unittest.main()
