"""Leitura da conversa (leitura_conversa.py): o que a pessoa já disse responde a fala de agora."""
import unittest

import leitura_conversa as L


def ler(hist, fala):
    r = L.ler(hist, fala)
    return r and r[1]


class TestLembrar(unittest.TestCase):
    def test_correcao_troca_o_valor(self):
        self.assertIn("quinta", ler(["a reunião é na terça", "ops, errei, é na quinta"], "quando é a reunião?"))

    def test_apelido_vale_mais_que_o_nome(self):
        self.assertIn("Gui", ler(["meu nome é Guilherme", "pode me chamar de Gui"], "como vc vai me chamar?"))

    def test_mudanca_de_cidade(self):
        r = ler(["moro em Manaus", "me mudei pra Fortaleza ano passado"], "onde eu moro?")
        self.assertIn("Fortaleza", r)
        self.assertNotIn("Manaus", r)

    def test_animal_fica_com_a_memoria_de_nomes(self):
        self.assertIsNone(L.ler(["minha gata se chama Luna"], "como se chama minha gata?"))
        self.assertIn("Luna", ler(["minha gata se chama Luna"], "você lembra o nome dela?"))

    def test_nome_inteiro_fica_com_a_memoria_de_nomes(self):
        self.assertIsNone(L.ler(["meu nome é Ana"], "qual é o meu nome?"))

    def test_sem_o_dado_nao_responde(self):
        self.assertIsNone(L.ler(["oi"], "qual é o meu nome?"))
        self.assertIsNone(L.ler([], "onde eu moro?"))


class TestContas(unittest.TestCase):
    def test_seguimento(self):
        self.assertIn("14", ler(["quanto é 10 mais 4?"], "e vezes 1?"))
        self.assertIn("5", ler(["quanto é 30 menos 20?"], "e dividido por 2?"))

    def test_saldo(self):
        self.assertIn("13", ler(["tinha 30 reais", "paguei 17 no almoço"], "quanto me sobrou?"))

    def test_duracao(self):
        self.assertIn("45 minutos", ler(["entrei na aula às 7:15", "a aula acabou às 8"], "quanto tempo durou?"))

    def test_idade(self):
        self.assertIn("40", ler(["meu pai nasceu em 1990"], "quantos anos ele faz em 2030?"))

    def test_ordem_com_antonimo(self):
        self.assertIn("Rui", ler(["o Ivo é mais rápido que o Rui", "o Leo é mais rápido que o Ivo"], "quem é o mais lento?"))

    def test_condicao(self):
        self.assertTrue(ler(["se nevar eu não saio de casa", "tá nevando"], "eu saio de casa?").startswith("Não"))
        self.assertIn("certeza", ler(["se nevar eu não saio de casa", "não tá nevando"], "eu saio de casa?"))


class TestDizer(unittest.TestCase):
    def test_avo_masculino_e_feminino(self):
        self.assertIn("pro seu avô", ler(["meu avô fez 80 anos"], "o que eu escrevo no cartão pra ele?"))
        self.assertIn("pra sua avó", ler(["minha avó fez 80 anos"], "o que eu escrevo no cartão pra ela?"))

    def test_nome(self):
        self.assertIn("pra Lia", ler(["minha irmã Lia passou na prova"], "o que eu digo pra ela?"))


class TestAbsurdo(unittest.TestCase):
    def test_troca_de_pessoa(self):
        import conversa_v3d
        self.assertIn("troca_de_pessoa", conversa_v3d.absurdos("memoria:nome", "qual é o nome do meu cachorro?",
                                                               "Você se chama Thor."))
        self.assertEqual(conversa_v3d.absurdos("memoria:nome", "qual é o nome do meu cachorro?",
                                               "Seu cachorro se chama Thor."), [])


class TestNaoDispara(unittest.TestCase):
    def test_falas_comuns(self):
        for fala in ("qual a capital da França?", "quanto é 2 mais 2?", "me conta uma piada", "quem é você?",
                     "o que é inflação?", "bom dia", "ele é legal", "quanto custa um iPhone?"):
            self.assertIsNone(L.ler([], fala), fala)

    def test_ambiguo_so_sem_conversa(self):
        self.assertIn("Quem", ler([], "ela já chegou?"))
        self.assertIsNone(L.ler(["minha mãe foi pro mercado"], "ela já chegou?"))


class TestReescrever(unittest.TestCase):
    def test_demonstrativo(self):
        self.assertEqual(L.reescrever(["tô assistindo Cidade de Deus"], "quem dirigiu esse filme?"),
                         "quem dirigiu Cidade de Deus?")

    def test_la_nao_vira_consulta(self):
        # "o que tem pra comer em Salvador?" caía no motor de consultas lógicas ("não consegui interpretar as condições").
        self.assertIsNone(L.reescrever(["fui pra Recife"], "o que tem pra fazer lá?"))

    def test_maior_depois_de_quantos(self):
        self.assertEqual(L.reescrever(["o Brasil tem quantos estados?"], "e qual é o maior?"),
                         "qual é o maior estado do Brasil?")

    def test_sem_referente(self):
        self.assertIsNone(L.reescrever(["oi"], "quem escreveu esse livro?"))


if __name__ == "__main__":
    unittest.main()


class TestPessoa(unittest.TestCase):
    """A conversa do criador no app: "Me conhece?" → "Henrique" → "Eu falei meu nome…"."""

    def setUp(self):
        from crivo import Crivo
        self.bot = Crivo()

    def falar(self, *falas):
        r = None
        for f in falas:
            r = self.bot.responder(f)
        return r

    def test_nome_solto_depois_do_pedido(self):
        ident, resp = self.falar("me conhece?", "Henrique")
        self.assertEqual(ident, "leitura:apresentou")
        self.assertIn("Henrique", resp)
        ident, resp = self.falar("me conhece?")
        self.assertIn("Henrique", resp)

    def test_nome_solto_um_turno_depois(self):
        ident, resp = self.falar("me conhece?", "O que?", "Henrique")
        self.assertEqual(ident, "leitura:apresentou")

    def test_falei_meu_nome(self):
        ident, resp = self.falar("Meu nome é Carla", "eu já te disse meu nome")
        self.assertEqual(ident, "leitura:falei_nome")
        self.assertIn("Carla", resp)
        ident, resp = self.falar("eu falei meu nome e você errou")
        self.assertIn("Carla", resp)

    def test_sem_nome_pergunta(self):
        ident, resp = self.falar("eu falei meu nome e você não guardou")
        self.assertIn("Qual é o seu nome", resp)

    def test_palavra_comum_nao_vira_nome(self):
        import ambiente
        f = ambiente.Fio()
        f.observar(self.bot, "me conhece?", "x", "Ainda não te conheço. Como você se chama?")
        for fala in ("Cansado", "bem", "Oi", "tô cansado"):
            self.assertEqual(ambiente.completar(f, fala), fala)
        self.assertEqual(ambiente.completar(f, "henrique"), "Meu nome é Henrique")

    def test_sem_pedido_nao_vira_nome(self):
        import ambiente
        f = ambiente.Fio()
        f.observar(self.bot, "oi", "x", "Oi! Como foi seu dia?")
        self.assertEqual(ambiente.completar(f, "Brasil"), "Brasil")
