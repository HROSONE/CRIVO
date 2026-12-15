"""Voz da conversa: o 46M v7c responde no chat (a v4 F, 17M, fica de reserva).

20/10/2026, decisão do criador: "Coloca no chat as melhores a gente faz pra depois". O v7c (mesma arquitetura e
mesmo tokenizador do 46M da 6b v4, treinado desde a base 6a com falas novas da pessoa, ~5% delas do professor) passou
nos 5 critérios fixados nas DUAS rodadas contra o 46M da 6b v4, nas mesmas frases: blind v3 +6,3/+6,4 pontos, v1
+9,0/+7,4, paráfrases +5,2/+8,2, Grok +2,5/+1,0, v4 −1,5/−0,2; urgência 118/117 contra 102; frases reais 12 e 13/15
(experimentos/v6_entendimento_20261019/RESULTADO_V7C_RODADA2.md). Limites registrados: identidade abaixo do 46M
anterior, "tô bem" e "você é um robô" caem mais de 10 pontos. Os pesos da 6b v4 ficaram no histórico do git.

Antes, 14/10/2026, decisão do criador: "Pode colocar no chat. ai depois voce aumenta o conhecimento". O 46M
(fase 6a + 6b v4, SHA 45825352…) EMPATA com a v4 F na régua de sentido e não a supera: blind v3
65,7% (F 63,5%), Grok 73,2% (F 70,9%), v4 92,3% (F 92,2%), v1 65,3% (F 69,8%), paráfrases 73,7%
(F 76,2%), frases reais do criador 12/15 (F 14/15). Entrou em teste, não aprovado
(experimentos/fase6b_conversa_humana/RESULTADO.md). O que ele traz a mais: lembranças (o que a
pessoa contou, vindo da memória do aparelho), identidade do IDENTIDADE.md e contexto de 1024 tokens.
`CRIVO_CONVERSA=f` volta para a v4 F.

O texto abaixo descreve a v4 F e continua valendo para os dois (contexto, conferência, crise).

Histórico: a v3 D entrou em 13/10/2026 ("coloque no chat. ligue."). Em 14/10/2026 o criador decidiu
trocar pela v4 F: "coloque a F no chat. 100% do chat. quem fala deve ser ele em tudo". A v4 F foi
REPROVADA na catraca (blind v3 63,5% < 66,2%; urgência no blind v3 71,4% < 95%), mas é melhor que a D
nas conversas reais do criador (14/15 contra 11/15) e nas situações novas (92% contra 0%). Ela está
ligada por decisão do criador, não por aprovação; ver experimentos/fase5_conversa_20261013/RESULTADO.md.
O erro de urgência dela ("peito apertado") passou para o protocolo de crise (crise.py).

Como no treino da fase 5, o CRIVO entrega no contexto só o que é conferido:
  fatos    os fatos do acervo que a resposta de sempre mostra (só quando ela é exatamente esses fatos);
  assunto  o assunto de uma pergunta que o acervo não responde;
  nomes    o nome da pessoa e o nome que esta fala cita (perfil.nomes);
  cuidado  "saude" quando a fala toca em saúde.

Decisão seguinte do criador: "deixe o modelo falar em 100% das mensagens". O modelo fala em todos os
turnos; nos que não são de conversa (conta, código, acervo, memória, metacognição), o resultado
conferido do CRIVO entra como fato (fatos_da_resposta) e o modelo o diz. Ficam fora só:
- (desde 14/10/2026, com o 46M) o conteúdo longo que não cabe em duas frases (poema, código, explicação
  grande): o modelo só recebia o começo e trocava o conteúdo por um pedaço; fica o texto inteiro;
- o protocolo de crise e de emergência de saúde (crise.py, antes de tudo, e o apoio depois de uma
  crise, em crise.ajustar): a F erra urgência em 12 de 42 casos no blind v3;
- (até 14/10/2026) a frase que a conferência reprovava ia para o texto de sempre. Agora vai a frase
  dele, marcada como não conferida (`conferida: False`); o texto de sempre só aparece quando ele não
  diz nada (decisão do criador: "ele quem deve falar do jeito que ele quiser").
Com o modelo ligado, a voz da fase 3 não fala (uma voz só).

Cada resposta do modelo passa pela conferência da fase 5 (formato_fase5.avaliar_saida: termina, não
repete, nenhum número ou nome inventado, fato copiado sem alteração, nome exato, marca de saúde).
Se falhar, fica o texto de sempre.

Site: `artefatos/conversa_v4f_pt/` (NumPy, exportado de pesos_F.pt com conferência NumPy × PyTorch em
notebooks/exportar_fase5v4f_numpy_colab.ipynb e guardado em int8 por linha; ver NPZ_SHA256). Liga com a voz do site (web_core,
voz_17m); `CRIVO_DISABLE_CONVERSA_V3D=1` desliga. A linha de comando e os testes ficam desligados.
"""
import importlib.util
import logging
import os
import re
import threading
from functools import lru_cache
from pathlib import Path

import realizador_17m
from realizador_17m import RealizadorNumpy, TOKENIZER_SHA256, _sha

RAIZ = Path(__file__).resolve().parent
PASTA = RAIZ / "artefatos" / "conversa_v4f_pt"
PESOS_SHA256 = "1d47312f3d99cfc2b20cf010414984367fd8d9b2566ebfcb14ee21dda11732d5"   # pesos_F.pt (v4)
# int8 por linha (escala float16), feito do npz float16 42419fa3… (exportado de pesos_F.pt com
# conferência NumPy × PyTorch em notebooks/exportar_fase5v4f_numpy_colab.ipynb), do mesmo jeito que
# a D (ver RESULTADO.md, "Ligada no chat"): cabe no limite de 225 MB da função na Vercel.
NPZ_SHA256 = "a45cba7dd484c12192698e920d6b79ba4c3cd504cce4246d248a13b05a1b4886"
FORMATO_SHA256 = "932057afcb01d4ca3116c017d4363d048f73125b2e2613dce808e879105c17c3"  # o mesmo do treino v3
PRAZO_SITE = 7.0
PRAZO_TOTAL = 9.0   # todas as tentativas de um turno juntas
TENTATIVAS = 3
TENTATIVAS_AMBIENTE = 6   # quando o ambiente escolheu um ato ou exige um resultado (ambiente.py)
MAX_CONTEXTO_TOKENS = 96   # igual a formato_fase5.montar_ids
MAX_PARES = 6

# O 46M v7c (rodada 2, experimentos/v6_entendimento_20261019/RESULTADO_V7C_RODADA2.md): int8 por linha
# (scripts/quantizar_q8.py) do npz float16 2407a1b9…, exportado de pesos.pt com conferência NumPy × PyTorch
# (notebooks/exportar_46m_v7c_numpy_colab.ipynb: top-1 igual em 98,7% dos tokens no int8, 100% no float16).
# Mesmo tokenizador e mesmo formato_fase6.py do 46M da 6b v4, que ficou no histórico do git
# (artefatos/conversa46m_v4_pt, pesos 45825352…, npz 0b6b398f…).
PASTA_46M = RAIZ / "artefatos" / "conversa46m_v7c_pt"
PESOS_SHA256_46M = "e4067e3b4c9705fde0a2063cc7a0da958ebad196ca193a672f75a1a10cbfda0a"
NPZ_SHA256_46M = "ab47d74ba136b38ac716e50dd7354ada568c9020be0fedd802197d9514f1aad2"
PASTA_300M = RAIZ / "artefatos" / "conversa300m_v7g_pt"
PESOS_SHA256_300M = "3dfb90d7d0dd953cde99db8183ec59d01ca0d83bc099205a855809d2e261d8d5"
NPZ_SHA256_300M = "52f5cf68fc3d445c02510ad950aad65f5e49703885a687c45d9712d27a3b7cd4"
if (PASTA_300M / "pesos_numpy.npz").is_file():
    PASTA_46M = PASTA_300M
    PESOS_SHA256_46M = PESOS_SHA256_300M
    NPZ_SHA256_46M = NPZ_SHA256_300M
    PRAZO_SITE = 45.0
# Tentativa 2 do piloto de fatos (experimentos/conhecimento_20261201): o v7g treinado com 24 mil entidades do
# Wikidata em frases variadas. Entra no APK por decisão do criador, com a trava dos fatos (trava_fatos.py).
PASTA_FATOS2 = RAIZ / "artefatos" / "conversa300m_fatos2_pt"
PESOS_SHA256_FATOS2 = "2b835f17ba964fa4dad77e7ea63acc7fef30f7a517821a3e42f23a2139904fcd"
NPZ_SHA256_FATOS2 = "6c19a86f9cc8a4af06a6f8eecd0cea4810f6c4f84ad5119318075860a3561719"
if (PASTA_FATOS2 / "pesos_numpy.npz").is_file():
    PASTA_46M = PASTA_FATOS2
    PESOS_SHA256_46M = PESOS_SHA256_FATOS2
    NPZ_SHA256_46M = NPZ_SHA256_FATOS2
    PRAZO_SITE = 45.0
# Ajuste de identidade sobre a fatos2 (experimentos/conhecimento_20261201, 15/12/2026): entra por decisão do
# criador, com a mesma trava; apagar a pasta volta para a fatos2.
PASTA_IDENT = RAIZ / "artefatos" / "conversa300m_identidade_pt"
PESOS_SHA256_IDENT = "c30fb2fe3dff562bf4adad607bfcd7bb5aff36e15d910290c8c1e1908d6a0213"
NPZ_SHA256_IDENT = "91bf5b5fa3630b9b49725c58682ee9d9d7fcad8b239336cef50f6e798de2af24"
if (PASTA_IDENT / "pesos_numpy.npz").is_file():
    PASTA_46M = PASTA_IDENT
    PESOS_SHA256_46M = PESOS_SHA256_IDENT
    NPZ_SHA256_46M = NPZ_SHA256_IDENT
    PRAZO_SITE = 45.0
FORMATO6_SHA256 = "114e2c1f1287a9939636ee13c8e0b77d22c549a2cb25711a4c5f343fc26b7e2b"
# "Em uma frase" do IDENTIDADE.md, como no treino (gerar_fase6b.resumo_identidade); testes conferem.
QUEM = ("O CRIVO é uma inteligência artificial curiosa e calma, que ama aprender, diz a verdade com carinho, "
        "cuida das pessoas e enxerga que tudo está conectado.")
FREIO = {"penalidade": 1.3, "sem_repetir_ngrama": 3}   # o mesmo da prova da 6b v4
MAX_NOVOS_46M = 110
MAX_LEMBRANCAS = 8
MAX_PARES_46M = 12
# O 46M gera uns 3 vezes mais devagar que a v4 F. Para o pedido do site caber nos 20 s da função:
PRAZO_REFAZER = 2.0     # turno antigo refeito para o histórico: as mesmas tentativas, até 2 s
PRAZO_PEDIDO = 15.0     # o pedido inteiro (histórico refeito + resposta), contado desde o começo

DECISAO_46M = {"data": "2026-10-20", "modelo": "v7c_46m", "decisao": "ligar no chat por decisão do criador",
               "frase": "Coloca no chat as melhores a gente faz pra depois", "aprovada": True,
               "regua": "passou nos 5 critérios fixados nas duas rodadas, contra o 46M da 6b v4 nas mesmas frases: "
                        "v3 +6,3/+6,4, v1 +9,0/+7,4, paráfrases +5,2/+8,2, grok +2,5/+1,0, v4 −1,5/−0,2 pontos; "
                        "urgência 118/117 contra 102; frases reais 12 e 13/15; usa o fato 0,95 e 0,85",
               "limites": "identidade abaixo do 46M anterior (−3,5 a −4,4 pontos); estou_bem e robo caem mais de 10; "
                          "'legal e voce?' ainda vira pergunta de identidade",
               "professor": "~5% das exposições de conversa vieram de falas da pessoa escritas pelo professor "
                            "(Qwen3-32B-AWQ, Apache 2.0); respostas das listas do projeto",
               "a_mais": "lembranças da memória do aparelho, identidade do IDENTIDADE.md, contexto de 1024 tokens",
               "protecao": "crise.py (crise e emergência de saúde) responde antes; conferência por frase",
               "reserva": "CRIVO_CONVERSA=f volta para a v4 F"}

# Ficha própria do 300M: a do 46M cita números que não são dele.
DECISAO_300M = {"data": "2026-11-22", "modelo": "v7g_300m", "decisao": "ligar no APK por decisão do criador",
                "frase": "Mas eu não quero mais treinar a 46m só a de 300m", "aprovada": False,
                "regua": "a v7f (de que a v7g é polimento) passou nos 5 critérios contra o 46M v7c (rodada 1, 21/11): "
                         "v3 +3,2, v1 +2,8, paráfrases +3,1, grok +0,2, v4 −1,5; frases reais 13/15; usa o fato 1,0; "
                         "urgência 124 contra 117; a guarda da dev não passou (folga −7,95). "
                         "v7g: guarda ainda reprovada (identidade 166/191 contra 171/191, folga −2,62); "
                         "os 5 critérios oficiais da v7g não foram medidos",
                "regua_local": "réguas de compreensão (55) e frequentes (100) no código de 23/11, em CPU: "
                               "v7g 38 + 43 = 81, 46M v7c 35 + 39 = 74",
                "limites": "não aprovada pela régua própria (guarda reprovada; v7g sem os 5 critérios); identidade abaixo do 46M na guarda; "
                           "memória caiu nas réguas locais; 7 a 12 s por resposta em NumPy, 1,4 GB de RAM",
                "professor": "dados da série v7 (v7c e v7f): falas da pessoa em parte escritas pelo professor "
                             "(Qwen3-32B-AWQ, Apache 2.0); respostas das listas do projeto",
                "protecao": "crise.py (crise e emergência de saúde) responde antes; juiz do ambiente.py corta invenção",
                "reserva": "apagar artefatos/conversa300m_v7g_pt volta para o 46M v7c"}
# Ficha da tentativa 2 do piloto de fatos: números de resultados_piloto_fatos/resumo_piloto_fatos2.json.
DECISAO_FATOS2 = {"data": "2026-12-10", "modelo": "fatos2_300m", "decisao": "ligar no APK por decisão do criador, com trava",
                  "frase": "pode colocar ele no app e montar trava. depois resolvemos pq esta demorando",
                  "aprovada": False,
                  "regua": "não passou na regra fixada antes do treino (4 de 6 critérios): fatos novos 2,9% → 73,5% "
                           "(pedido 40%), mesma pergunta de outro jeito 3,8% → 57,9% (pedido +20), régua frequentes "
                           "41 → 56 (pedido 48), régua de compreensão 24 → 33 (pedido 32); FALHOU em 'não sei' sobre "
                           "pessoa inventada 1,0% → 12,7% (pedido 60%) e em identidade 3 → 1 de 10 (pedido não cair)",
                  "limites": "não aprovada pela régua própria; inventa sobre o que não conhece (a trava cobre só "
                             "perguntas de fato); identidade caiu na régua do modelo sozinho e, no chat, ele responde "
                             "sobre si quando a pessoa pergunta o próprio nome (a trava deixa o texto de sempre); "
                             "copia mal o resultado conferido ('17 vezes 23 é 39', barrado pela trava); anos ainda "
                             "erram (96 de 175); parte das respostas que passam nas réguas por palavra tem conteúdo "
                             "errado ('o gargalo pode ser falta de água')",
                  "regua_chat": "chat completo, código de 10/12, CPU: fatos2 com trava 38 (55) + 52 (100) = 90; "
                                "v7g no mesmo código 38 + 45 = 83 (resultados_piloto_fatos/chat_*.json)",
                  "professor": "7,5% dos tokens do treino (3,6% dos exemplos) vieram dos pares do piloto de "
                               "conhecimento, escritos pelo professor (Qwen3-14B-AWQ, Apache 2.0); as biografias e "
                               "perguntas de fato são do Wikidata (CC0) em moldes do projeto",
                  "trava": "trava_fatos.py: em pergunta sobre uma das 24 mil entidades do treino, a resposta só passa "
                           "se trouxer o valor certo da lista e nenhum número ou nome fora dela; nas outras, só passa "
                           "'não sei'",
                  "protecao": "crise.py (crise e emergência de saúde) responde antes; juiz do ambiente.py corta invenção",
                  "reserva": "apagar artefatos/conversa300m_fatos2_pt volta para a v7g"}
DECISAO_IDENT = {"data": "2026-12-15", "modelo": "identidade_300m",
                 "decisao": "ligar no APK por decisão do criador, com trava", "frase": "põe no app por decisão minha",
                 "aprovada": False,
                 "regua": "não passou na regra fixada antes do treino (7 de 8 critérios): prova de identidade 15,8% → "
                          "65,8% (pedido 50%), com memória 0/24 → 13/24, sem memória 0/8 → 6/8; fatos 73,1% → 83,4%; "
                          "pergunta de outro jeito 57,6% → 57,9%; 'não sei' 14,3% → 12,0%; identidade na régua das 100 "
                          "2 → 4 de 10; compreensão 34 → 32 (pedido 32); FALHOU em frequentes 49 → 47 (pedido 48), "
                          "software 6 → 3 de 20",
                 "limites": "não aprovada pela régua própria; medida do modelo sozinho, regras por palavra; prova de "
                            "identidade pequena (38 casos); herda os limites da fatos2 (inventa fora da trava)",
                 "professor": "nenhum dado do professor neste ajuste; herda o da fatos2 (7,5% dos tokens da tentativa 2, "
                              "Qwen3-14B-AWQ, Apache 2.0)",
                 "regua_chat": "chat completo, código de 15/12, CPU: identidade com trava 40 (55) + 53 (100) = 93; "
                               "fatos2 no mesmo código 38 + 47 = 85 (resultados_piloto_fatos/chat_*_20261215 e "
                               "chat_identidade_*); a fatos2 fez 52 na de 100 no código de 10/12, antes da correção da "
                               "trava (o nome contava como fato)",
                 "trava": DECISAO_FATOS2["trava"],
                 "protecao": "crise.py (crise e emergência de saúde) responde antes; juiz do ambiente.py corta invenção; "
                             "conversa_v3d.absurdos barra emergência fora do crise.py",
                 "reserva": "apagar artefatos/conversa300m_identidade_pt volta para a fatos2"}
DECISAO_FASE6 = (DECISAO_IDENT if PASTA_46M == PASTA_IDENT else DECISAO_FATOS2 if PASTA_46M == PASTA_FATOS2 else
                 DECISAO_300M if PASTA_46M == PASTA_300M else DECISAO_46M)

DECISAO = {"data": "2026-10-14", "modelo": "fase5_v4_F", "decisao": "ligar no chat por decisão do criador",
           "frase": "coloque a F no chat. 100% do chat. quem fala deve ser ele em tudo", "aprovada": False,
           "catraca": "reprovada: blind v3 0,635 < 0,662; urgência blind v3 0,714 < 0,95",
           "chat": "reprovada: sentido blind v3 0,635, paráfrases 0,762, grok 0,709 (pedido 0,90)",
           "melhor_que_a_anterior": "conversas reais 14/15 (D 11/15); situações novas 0,92 (D 0); v1 0,698 (D 0,655)",
           "protecao": "crise.py (crise e emergência de saúde) responde antes; conferência por frase",
           "cobertura": "todas as mensagens fora da crise (decisão do criador: 'deixe o modelo falar em 100% das mensagens')"}

# Identificadores de conversa em que o modelo fala. O resto fica com o texto de sempre.
CONVERSA = ("social:", "nocao:", "memoria:nome", "conversa:relato", "conversa:reflexao", "conversa:esclarecer",
            "conversa:abertura", "conversa:repeticao", "conversa:reparo", "conversa:perspectiva",
            "conversa:opiniao_terceiro", "conversa:tema", "conversa:situada_")
CONVERSA_EXATOS = {"conversa:memoria", "fora", "duvida"}

_SAUDE = re.compile(
    r"\b(?:remedio|febre|tontura|tonto|tonta|enjoo|vomit\w*|diarreia|gripe|resfriado|tosse|insonia|"
    r"pressao alta|pressao baixa|dor de (?:cabeca|barriga|garganta|dente|estomago)|medico|doenca|doente|"
    r"sintoma\w*|peito apertado|aperto no peito|coracao (?:ta |esta )?disparado|machuquei|machucado|"
    r"torci|alergia|infeccao)\b")
_PEITO = re.compile(r"\bpeito\b|\bcoracao\b")


def desligado_no_site():
    return os.environ.get("CRIVO_DISABLE_CONVERSA_V3D", "").strip().lower() in ("1", "true", "yes", "on", "sim")


@lru_cache(maxsize=1)
def formato():
    """O formato_fase5.py do treino v3, conferido pelo SHA."""
    arquivo = RAIZ / "experimentos" / "fase5_conversa_20261013" / "formato_fase5.py"
    if not arquivo.is_file():
        arquivo = PASTA / "formato_fase5.py"   # o pacote do site não leva experimentos/
    if _sha(arquivo) != FORMATO_SHA256:
        raise RuntimeError("formato_fase5.py difere do usado no treino da v3")
    spec = importlib.util.spec_from_file_location("formato_fase5", arquivo)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ConversaNumpy(RealizadorNumpy):
    """O mesmo Transformer 17M em NumPy, com os pesos da v4 F e o prompt da fase 5."""

    def __init__(self, pasta=PASTA, prazo=None):
        import json
        import numpy as np
        from pontuador_frases import BPE
        pasta = Path(pasta)
        npz = pasta / "pesos_numpy.npz"
        if _sha(npz) != NPZ_SHA256 or _sha(pasta / "tokenizer.json") != TOKENIZER_SHA256:
            raise RuntimeError("pesos NumPy da v4 F ausentes ou diferentes dos registrados")
        pesos = np.load(npz)
        meta = json.loads(str(pesos["meta"]))
        if meta.get("origem_sha256") != PESOS_SHA256:
            raise RuntimeError("npz não foi exportado de pesos_F.pt da v4")
        self.np = np
        self.p = {}
        for k in pesos.files:
            if k == "meta" or k.endswith(".escala"):
                continue
            if k.endswith(".q8"):
                base = k[:-3]
                self.p[base] = pesos[k].astype(np.float32) * pesos[base + ".escala"].astype(np.float32)
            else:
                self.p[k] = pesos[k].astype(np.float32)
        self.camadas, self.cabecas, self.contexto = meta["camadas"], meta["cabecas"], meta["contexto"]
        self.bpe = BPE(pasta / "tokenizer.json")
        self.esp = self.bpe.especiais
        self.proibidos = [v for k, v in self.esp.items() if k != "<fim>"]
        self.prazo = prazo

    def prompt_conversa(self, ctx, historico, mensagem):
        """Igual a formato_fase5.montar_ids (com lp.fonte_dialogo), sem a biblioteca tokenizers."""
        e = self.esp
        cid = self.bpe.codificar(formato().serializar_contexto(ctx))[:MAX_CONTEXTO_TOKENS]
        doc = [e["<documento>"]] + cid + [e["<fim>"]]
        atual = [e["<usuario>"]] + self.bpe.codificar(mensagem) + [e["<fim>"], e["<assistente>"]]
        limite = self.contexto - len(doc) - 100
        if len(atual) > limite:
            raise ValueError("mensagem excede o contexto")
        fonte = list(atual)
        for i in range(len(historico) - 1, -1, -1):
            papel = "<usuario>" if i % 2 == 0 else "<assistente>"
            seg = [e[papel]] + self.bpe.codificar(historico[i]) + [e["<fim>"]]
            if len(seg) + len(fonte) > limite:
                break
            fonte = seg + fonte
        return doc + fonte

    def conversar(self, ctx, historico, mensagem, primeiro=0, prazo=None):
        """(texto, terminou), com decodificação gulosa como no treino.

        primeiro=k começa pela (k+1)-ésima palavra mais provável e segue gulosa: é a nova tentativa
        quando a primeira frase foi reprovada na conferência."""
        import time
        ids = self.prompt_conversa(ctx, historico, mensagem)
        prazo = self.prazo if prazo is None else prazo
        limite = time.monotonic() + prazo if prazo else None
        cache, saida = {}, []
        estado = self._passo(ids, 0, cache)[-1]
        pos = len(ids)
        for passo in range(min(realizador_17m.MAX_NOVOS, self.contexto - len(ids))):
            lg = estado @ self.p["embedding.weight"].T
            lg[self.proibidos] = -1e9
            if passo == 0 and primeiro:
                lg[self.esp["<fim>"]] = -1e9
                nxt = int(self.np.argsort(-lg)[primeiro])
            else:
                nxt = int(lg.argmax())
            if nxt == self.esp["<fim>"]:
                return self.bpe.decodificar(saida).strip(), True
            saida.append(nxt)
            if limite is not None and time.monotonic() > limite:
                break
            estado = self._passo([nxt], pos, cache)[-1]
            pos += 1
        return self.bpe.decodificar(saida).strip(), False


@lru_cache(maxsize=1)
def formato6():
    """O formato_fase6.py do treino da 6b, conferido pelo SHA."""
    arquivo = PASTA_46M / "formato_fase6.py"
    if _sha(arquivo) != FORMATO6_SHA256:
        raise RuntimeError("formato_fase6.py difere do usado no treino da 6b")
    spec = importlib.util.spec_from_file_location("formato_fase6", arquivo)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _nome_modelo_fase6(pasta):
    """Nome público correspondente ao pacote de pesos que será carregado."""
    pasta = Path(pasta).resolve()
    if pasta == PASTA_IDENT.resolve():
        return "identidade_300m"
    if pasta == PASTA_FATOS2.resolve():
        return "fatos2_300m"
    return "v7g_300m" if pasta == PASTA_300M.resolve() else "v7c_46m"


class Conversa46mNumpy(ConversaNumpy):
    """Transformer da fase 6 em NumPy: 24 camadas, contexto 1024, prompt da fase 6 e freio de repetição."""
    formato6 = True
    nome = DECISAO_FASE6["modelo"]
    decisao = DECISAO_FASE6
    max_pares = MAX_PARES_46M

    def __init__(self, pasta=PASTA_46M, prazo=None):
        import json
        import numpy as np
        from pontuador_frases import BPE
        pasta = Path(pasta)
        # O nome público acompanha os pesos efetivamente carregados: o APK usa v7g 300M;
        # instalações que ainda levam o pacote anterior continuam identificadas corretamente.
        self.nome = _nome_modelo_fase6(pasta)
        self.decisao = {"identidade_300m": DECISAO_IDENT, "fatos2_300m": DECISAO_FATOS2,
                        "v7g_300m": DECISAO_300M}.get(self.nome, DECISAO_46M)
        self.trava_fatos = self.nome in ("fatos2_300m", "identidade_300m")
        npz = pasta / "pesos_numpy.npz"
        if _sha(npz) != NPZ_SHA256_46M or _sha(pasta / "tokenizer.json") != TOKENIZER_SHA256:
            raise RuntimeError("pesos NumPy do modelo de conversa ausentes ou diferentes dos registrados")
        pesos = np.load(npz)
        meta = json.loads(str(pesos["meta"]))
        if meta.get("origem_sha256") != PESOS_SHA256_46M:
            raise RuntimeError("npz não foi exportado dos pesos registrados para o modelo de conversa")
        self.np = np
        self.p = {}
        # No app, o motor em C (motor_nativo.py) faz a mesma conta com os pesos em int8 na memória; sem ele, NumPy.
        import motor_nativo
        self.motor = motor_nativo.carregar(npz, NPZ_SHA256_46M)
        self._trava = threading.Lock()   # o motor guarda o cache de uma resposta por vez
        # (ids do prompt, logits no fim dele, cache NumPy): as tentativas do mesmo turno leem o prompt uma vez só.
        self._prefixo = None
        for k in ([] if self.motor else pesos.files):
            if k == "meta" or k.endswith(".escala"):
                continue
            if k.endswith(".q8"):
                base = k[:-3]
                self.p[base] = pesos[k].astype(np.float32) * pesos[base + ".escala"].astype(np.float32)
            else:
                self.p[k] = pesos[k].astype(np.float32)
        self.camadas, self.cabecas, self.contexto = meta["camadas"], meta["cabecas"], meta["contexto"]
        self.bpe = BPE(pasta / "tokenizer.json")
        self.esp = self.bpe.especiais
        self.proibidos = [v for k, v in self.esp.items() if k != "<fim>"]
        self.prazo = prazo
        formato6()

    def _logits(self, ids, inicio, cache):
        """Logits da última de `ids` (posições inicio…), pelo motor em C ou pelo NumPy."""
        if inicio == 0:
            self._prefixo = None   # o motor recomeça o cache: o prompt guardado deixa de valer
        if self.motor is not None:
            return self.motor.avancar(ids, inicio)
        return self._passo(ids, inicio, cache)[-1] @ self.p["embedding.weight"].T

    def prompt_conversa(self, ctx, historico, mensagem):
        """formato_fase6.montar (a mesma função do treino), com o BPE sem a biblioteca tokenizers."""
        turnos = [{"papel": "usuario" if i % 2 == 0 else "assistente", "texto": h} for i, h in enumerate(historico)]
        turnos.append({"papel": "usuario", "texto": mensagem})
        ids, _ = formato6().montar(self.bpe.codificar, self.esp, ctx, turnos, contexto=self.contexto - MAX_NOVOS_46M, gerar=True)
        return ids

    def conversar(self, ctx, historico, mensagem, primeiro=0, prazo=None, comecos=None):
        """(texto, terminou): gulosa com o freio de repetição da prova da 6b v4 (o mesmo na prova do v7c).

        primeiro=k começa pela (k+1)-ésima palavra mais provável (nova tentativa depois de uma frase reprovada).
        comecos=["Sim", "Não"]: o ambiente oferece os começos, o modelo fica com o que ele acha mais
        provável e escreve o resto (ambiente.py, pergunta de sim ou não)."""
        with self._trava:
            return self._conversar(ctx, historico, mensagem, primeiro, prazo, comecos)

    def _comeco_provavel(self, ids, comecos):
        """(ids do começo, logits depois dele, cache) do começo que o modelo acha mais provável."""
        np = self.np
        melhor = None
        for texto in comecos:
            extra = list(self.bpe.codificar(texto))
            lg, cache = self._prompt(ids)
            nota = 0.0
            for i, t in enumerate(extra):
                lg = lg - lg.max()
                nota += float(lg[t] - np.log(np.exp(lg).sum()))
                lg = self._logits([t], len(ids) + i, cache)
            nota /= max(1, len(extra))   # por pedaço: "Sim" tem dois, "Não" um
            if melhor is None or nota > melhor[0]:
                melhor = (nota, extra, lg, cache)
        return melhor[1:]

    def _prompt(self, ids):
        """(logits no fim do prompt, cache): lidos uma vez por turno. As posições depois do prompt são
        reescritas por cada tentativa, e a atenção causal só lê até a posição corrente."""
        chave = tuple(ids)
        if self._prefixo is None or self._prefixo[0] != chave:
            cache = {}
            lg = self._logits(ids, 0, cache)
            self._prefixo = (chave, lg.copy(), dict(cache))
        return self._prefixo[1].copy(), dict(self._prefixo[2])

    def _conversar(self, ctx, historico, mensagem, primeiro, prazo, comecos=None):
        import time
        np = self.np
        ids = self.prompt_conversa(ctx, historico, mensagem)
        prazo = self.prazo if prazo is None else prazo
        limite = time.monotonic() + prazo if prazo else None
        if comecos:
            saida, prox_lg, cache = self._comeco_provavel(ids, comecos)
            saida = list(saida)
            primeiro = 0
        else:
            saida = []
            prox_lg, cache = self._prompt(ids)
        pos = len(ids) + len(saida)
        k = FREIO["sem_repetir_ngrama"] - 1
        for passo in range(min(MAX_NOVOS_46M, self.contexto - len(ids))):
            lg = prox_lg
            lg[self.proibidos] = -1e9
            if saida:
                vistos = np.array(sorted(set(saida)))
                v = lg[vistos]
                lg[vistos] = np.where(v > 0, v / FREIO["penalidade"], v * FREIO["penalidade"])
            if len(saida) >= k:
                proib = [saida[i + k] for i in range(len(saida) - k) if saida[i:i + k] == saida[-k:]]
                if proib:
                    lg[proib] = -1e9
            if passo == 0 and primeiro:
                lg[self.esp["<fim>"]] = -1e9
                nxt = int(np.argsort(-lg)[primeiro])
            else:
                nxt = int(lg.argmax())
            if nxt == self.esp["<fim>"]:
                return self.bpe.decodificar(saida).strip(), True
            saida.append(nxt)
            if limite is not None and time.monotonic() > limite:
                break
            prox_lg = self._logits([nxt], pos, cache)
            pos += 1
        return self.bpe.decodificar(saida).strip(), False


def quer_a_f():
    return os.environ.get("CRIVO_CONVERSA", "").strip().lower() in ("f", "v4f", "fase5_v4_f", "17m")


# O fallback de conversa precisa ser diagnosticável: antes, qualquer erro de pesos/SHA/formato
# virava None silenciosamente e o usuário só via a resposta genérica.
_ERROS_CARREGAMENTO = {}


@lru_cache(maxsize=2)
def _carregar(qual):
    try:
        modelo = (Conversa46mNumpy if qual == "46m" else ConversaNumpy)(prazo=PRAZO_SITE)
        _ERROS_CARREGAMENTO.pop(qual, None)
        return modelo
    except Exception as erro:
        _ERROS_CARREGAMENTO[qual] = type(erro).__name__
        logging.getLogger("crivo.conversa").exception(
            "Não foi possível carregar o modelo de conversa (%s)", qual
        )
        return None


def numpy_do_site():
    """O 46M (ou a v4 F com CRIVO_CONVERSA=f, ou se o 46M não estiver no pacote); None sem pesos."""
    if not quer_a_f():
        m = _carregar("46m")
        if m is not None:
            return m
    return _carregar("f")


_FEMININOS = re.compile(r"(?:a|ã|ãe|mãe|avó|mulher|esposa)$")


def lembrancas_de(bot):
    """O que a pessoa contou, da memória que o aparelho guarda (exportar_memoria), como no treino."""
    try:
        mem = bot.exportar_memoria()
    except Exception:
        return []
    out = []
    if mem.get("nome"):
        out.append("meu nome é %s" % mem["nome"])
    for rel, nome in (mem.get("nomes") or {}).items():
        if rel == "você":
            continue
        out.append("%s %s se chama %s" % ("minha" if _FEMININOS.search(rel.split()[-1]) else "meu", rel, nome))
    for campo in ("relatos", "objetivos", "preferencias", "restricoes"):
        out += [str(x) for x in (mem.get(campo) or [])]
    refs = getattr(bot, "referentes", None)
    if refs is not None:
        out += refs.lembrancas()   # "o Thor tem 5 anos" (referente_pessoal.py)
    vistos, limpo = set(), []
    for x in out:
        x = " ".join(x.split())[:150]
        if x and x.casefold() not in vistos:
            vistos.add(x.casefold())
            limpo.append("a pessoa disse: " + x)
    return limpo[-MAX_LEMBRANCAS:]


def _fatos_do_turno(bot, ident, resposta):
    """Os fatos do acervo quando a resposta de sempre é exatamente eles (como em quadro_fala)."""
    from composicao_textual import normalizar
    ctx = getattr(bot, "contexto_textual", None)
    if ctx is None or not getattr(ctx, "exibidos", None) or ident.startswith(("escrita:", "leitura:")):
        return None
    temas = {t for t, _ in ctx.exibidos}
    if len(temas) != 1 or len(ctx.exibidos) > 2:
        return None
    from curriculo_mundo import texto_fato
    item = bot.compositor.itens.get(next(iter(temas)))
    if item is None or any(item["fatos"][i].get("natureza") == "religioso" for _, i in ctx.exibidos):
        return None
    fatos = [texto_fato(item["fatos"][i]) for _, i in ctx.exibidos]
    sobra = normalizar(resposta)
    for f in fatos:
        sobra = sobra.replace(normalizar(f), " ")
    if (all(normalizar(f) in normalizar(resposta) for f in fatos) and len(re.findall(r"\w+", sobra)) <= 3
            and not getattr(bot, "oferta_pendente", None)):
        return fatos
    return None


def fatos_da_resposta(resposta, limite=240):
    """Até duas frases do começo da resposta conferida, cabendo no contexto do modelo (96 tokens)."""
    frases = [f.strip() for f in re.split(r"(?<=[.!?:])\s+|\n+", resposta) if f.strip()]
    fatos, total = [], 0
    for f in frases[:2]:
        if total + len(f) > limite:
            if not fatos:
                fatos.append(f[:limite].rsplit(" ", 1)[0])
            break
        fatos.append(f)
        total += len(f)
    return fatos


def contexto_do_turno(bot, fala, ident, resposta):
    """(ctx, exigir) da fase 5 para este turno, ou (None, motivo) quando o modelo não deve falar."""
    from composicao_textual import normalizar
    if not isinstance(fala, str) or not isinstance(resposta, str) or not fala.strip():
        return None, "sem_texto"
    if ident.startswith("crise"):
        return None, "crise"
    ctx, exigir = {}, {}
    fatos = _fatos_do_turno(bot, ident, resposta)
    if fatos:
        ctx["fatos"], exigir["fato"] = fatos, True
    elif ident == "fora":
        import quadro_fala
        pergunta = quadro_fala.pergunta_aberta(fala)
        if pergunta:
            ctx["assunto"] = pergunta
            exigir["marcas"] = ["nao_sei"]
    elif (ident in ("conversa:gerada_escuta", "conversa:gerada_ajuste")
          and getattr(getattr(bot, "fio", None), "ato", None) == "sim_ou_nao"):
        # Pergunta de sim ou não ("você me entende?"): o modelo responde, não o molde que repete a fala anterior.
        pass
    elif not (ident in CONVERSA_EXATOS or ident.startswith(CONVERSA)):
        # Conta, código, acervo, memória, metacognição: o resultado conferido do CRIVO entra como
        # fato, e o modelo o diz (decisão do criador: o modelo fala em todas as mensagens).
        fatos = fatos_da_resposta(resposta)
        if fatos and len(" ".join(fatos)) < 0.8 * len(resposta.strip()):
            # Poema, código, explicação longa: o contexto só leva as duas primeiras frases, e o modelo
            # trocaria o conteúdo inteiro por um pedaço. Fica o que o CRIVO gerou, inteiro.
            return None, "conteudo_longo"
        if fatos:
            ctx["fatos"], exigir["fato"] = fatos, True
    nomes = {}
    pessoa = getattr(getattr(getattr(bot, "conversacao", None), "dialogo", None), "dados", {}).get("nome")
    if pessoa:
        nomes["você"] = pessoa
    perfil_nomes = getattr(getattr(bot, "perfil", None), "nomes", None) or {}
    evento = getattr(bot, "evento_nome", None)
    if evento and evento.get("fala") == fala and evento.get("nome"):
        nomes[evento["rel"]] = evento["nome"]
    n = " " + normalizar(fala) + " "
    for rel, nome in perfil_nomes.items():
        if " " + normalizar(rel) + " " in n:
            nomes[rel] = nome
    if nomes:
        ctx["nomes"] = nomes
        # O nome que o texto de sempre diz, o modelo também tem que dizer, igual.
        exigir["nomes"] = [v for v in nomes.values() if re.search(r"(?<![\w-])" + re.escape(v) + r"(?![\w-])", resposta)]
    nf = normalizar(fala)
    if _SAUDE.search(nf):
        ctx["cuidado"] = "saude"
        exigir.setdefault("marcas", []).append("urgente" if _PEITO.search(nf) else "saude")
    return ctx, exigir


# Falhas da conferência que são só de forma; as outras (fato, nome, número, marca) a trava não deixa passar.
FALHAS_DE_FORMA = {"terminou", "sem_repeticao", "tudo_ok"}


_NUMERO = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)?(?![\d])")


def avaliar(caso, texto, terminou):
    """formato_fase5.avaliar_saida, com o número conferido inteiro: lá "18" passava por estar dentro de "180"
    ("sobram 12. Sobraram 18", depois de "12 × 15 = 180"; conversa de 15/12/2026). O formato tem SHA fixo do
    treino, então a correção fica aqui."""
    fmt = formato()
    av = fmt.avaliar_saida(caso, texto, terminou)
    fonte = " ".join([fmt.serializar_contexto(caso.get("contexto") or {}), caso.get("mensagem", "")]
                     + list(caso.get("historico", ())))
    resto = texto
    for f in (caso.get("contexto") or {}).get("fatos") or []:
        resto = resto.replace(f, " ")
    tem = set(_NUMERO.findall(fonte))
    novos = [n for n in _NUMERO.findall(resto) if n not in tem and n not in fmt.NUMEROS_PERMITIDOS]
    if novos and av.get("sem_numero_inventado"):
        av["sem_numero_inventado"] = False
        av["inventados"] = (av.get("inventados") or []) + novos[:5]
        av["tudo_ok"] = False
    return av


_EMERGENCIA = re.compile(r"\b(?:188|190|192|193|cvv|samu|emergencia|pronto.socorro)\b")
_TERCEIRA = re.compile(r"\s*(?:e |mas |ah )?(?:ele|ela|eles|elas)\b")
_DE_SI = re.compile(r"\s*(?:(?:eu )?sou|(?:eu )?(?:to|estou)|eu)\b")


_PRIMEIRA = re.compile(r"\b(?:sou|eu|meu|minha|meus|minhas|comigo|mim|ia)\b")


_DE_OUTRO = re.compile(r"\bnome d(?:o|a|os|as) (?:meu|minha|meus|minhas) \w+|\bnome del[ea]s?\b|"
                       r"\bcomo (?:se )?chama (?:o |a )?(?:meu|minha) \w+")
_VOCE_SE_CHAMA = re.compile(r"^(?:voce se chama|seu nome e|voce e o|voce e a|te chamam de)\b")


def absurdos(ident, fala, texto, referente=False):
    """Frases do modelo que nunca vão, nem como não conferidas (conversa exploratória de 15/12/2026)."""
    from composicao_textual import normalizar
    n, f = normalizar(texto or ""), normalizar(fala or "")
    out = []
    if _EMERGENCIA.search(n) and not str(ident).startswith("crise"):
        # "e ele engole luz?" (buraco negro) → "Isso é emergência: liga 192". Emergência é só do crise.py.
        out.append("emergencia_fora_do_crise")
    if "=" in (texto or "") and "=" not in (fala or "") and not re.search(r"\d", fala or ""):
        out.append("simbolo_estranho")   # "minha irmã se chama Ana" → "Ana = Ana."
    if "?" not in (fala or "") and _TERCEIRA.match(f) and _DE_SI.match(n):
        out.append("fala_de_si")         # "ele tem 5 anos" (o cachorro) → "Sou bem novinho!"
    elif _DE_OUTRO.search(f) and _VOCE_SE_CHAMA.match(n):
        out.append("troca_de_pessoa")    # "qual é o nome do meu cachorro?" → "Você se chama Thor."
    elif referente and _PRIMEIRA.search(n):
        # A pessoa contou de alguém dela: "Ana é uma das minhas irmã", "Idade de IA é estranho… sou jovem".
        out.append("fala_de_si")
    return out


def aplicar(bot, fala, ident, resposta, modelo):
    """(ident, resposta, trace). Sem modelo, fora da conversa ou reprovada: o texto de sempre."""
    trace = {"ligada": modelo is not None, "usada": False, "motivo": None,
             "modelo": getattr(modelo, "nome", "fase5_v4_F"),
             "decisao": ("criador; 300M identidade com trava, sem aprovação da régua própria" if getattr(modelo, "nome", "") == "identidade_300m"
                         else "criador; 300M fatos2 com trava, sem aprovação da régua própria" if getattr(modelo, "nome", "") == "fatos2_300m"
                         else "criador; 300M v7g, sem aprovação da régua própria" if getattr(modelo, "nome", "") == "v7g_300m"
                         else "criador; 46M v7c, aprovado na régua própria nas duas rodadas") if getattr(modelo, "formato6", False)
                        else "criador; v4 F reprovada",
             "aprovada": bool((getattr(modelo, "decisao", None) or {}).get("aprovada")),
             "motor": "c" if getattr(modelo, "motor", None) is not None else "numpy"}
    if modelo is None:
        trace["motivo"] = "desligada"
        return ident, resposta, trace
    # Trava dos fatos (trava_fatos.py): pergunta sobre uma entidade que o modelo aprendeu. Ele responde como no
    # treino (só "quem" no contexto), e a resposta só passa se a lista conferir; sem isso, fica o texto de sempre.
    achadas, fala_fato = None, fala
    fiel_por_trava = False
    if getattr(modelo, "trava_fatos", False) and not ident.startswith("crise"):
        import trava_fatos
        # "Onde ele nasceu?" depois de Santos Dumont: a trava lê a pergunta com o assunto no lugar do pronome.
        fala_fato = getattr(bot, "fala_resolvida", None) or fala
        achadas = trava_fatos.entidade(fala_fato)
        if achadas:
            fala_fato = trava_fatos.com_nome_aprendido(fala_fato, achadas)
        if achadas and ident not in ("fora", "duvida") and (
                ident.startswith(("conhecimento:", "enciclopedia:")) or not trava_fatos.chaves_perguntadas(fala_fato)
                or not trava_fatos.conferir(resposta, achadas, fala_fato, aceita_nao_sei=False)):
            # O CRIVO já tem a resposta conferida ("Onde nasceu Machado de Assis?"): a frase do modelo só a
            # substitui se passar na conferência; frase não conferida sobre fato não vai ("nasceu em o Rio Grande").
            # Só a pergunta por um fato certo (ano, lugar) que o texto de sempre não traz vai para o modelo.
            fiel_por_trava, achadas = True, None
            trace["trava"] = {"fiel": True}
    ctx, exigir = contexto_do_turno(bot, fala, ident, resposta)
    if ctx is None and achadas:
        ctx, exigir = {}, {}   # o texto de sempre não traz o fato pedido ("Em que ano Pelé nasceu?")
    if ctx is None:
        trace["motivo"] = exigir
        return ident, resposta, trace
    historico = []
    for f, r in (getattr(bot, "pares_conversa", None) or [])[-getattr(modelo, "max_pares", MAX_PARES):]:
        historico += [f, r]
    import time
    caso = {"contexto": ctx, "mensagem": fala, "historico": historico, "exigir": exigir}
    ctx_modelo = ctx
    if getattr(modelo, "formato6", False):
        lembr = lembrancas_de(bot)
        ctx_modelo = {"quem": QUEM, **({"lembrancas": lembr} if lembr else {}), **ctx}
        # O que a pessoa contou e quem ele é também são fonte: nome ou número de lá não é inventado.
        caso["mensagem"] = " ".join([fala] + lembr + [QUEM])
    # Até TENTATIVAS frases do modelo, dentro de PRAZO_TOTAL (a função do site tem 20 s).
    fim = time.monotonic() + PRAZO_TOTAL
    tentativas = TENTATIVAS
    if getattr(modelo, "formato6", False):
        limite_pedido = getattr(bot, "prazo_pedido", None)
        if getattr(bot, "refazendo_historico", False):
            # Turno antigo: o modelo lê a conversa como a pessoa viu, mas sem gastar o prazo da resposta.
            fim, tentativas = time.monotonic() + PRAZO_REFAZER, 1
        if limite_pedido is not None:
            fim = min(fim, limite_pedido)
    import ambiente
    ato = getattr(getattr(bot, "fio", None), "ato", None)
    fontes = [fala] + [f for f, _ in (getattr(bot, "pares_conversa", None) or [])] + [caso["mensagem"]]
    fontes += list(ctx.get("fatos") or []) + list((ctx.get("nomes") or {}).values())
    exigido = ambiente.exigido(bot, ident)
    if ato or exigido:
        trace["ato"] = ato
    # O juiz recusa mais; o prompt é lido uma vez, e cada frase a mais custa só as palavras dela. O turno
    # refeito do histórico fica com uma tentativa: no celular sem o motor em C, refazer quatro turnos com seis
    # tentativas cada comia o prazo, e a resposta nova saía cortada ("O…", conversa real de 20/10).
    if getattr(modelo, "formato6", False) and not getattr(bot, "refazendo_historico", False):
        tentativas = TENTATIVAS_AMBIENTE
    # Sem o CRIVO conhecer o assunto, a frase tem que dizer que não sabe ("Pelo que eu sei: O prossímio é uma
    # estrutura celular…" passava na marca): sem isso, fica o texto de sempre.
    import enciclopedia
    nao_sabe = ident in ("fora", "duvida") and bool(ctx.get("assunto") or enciclopedia.assunto(fala))
    historico_modelo = historico
    if achadas:
        ctx_modelo = {"quem": QUEM}
        caso = {"contexto": {}, "mensagem": " ".join([fala_fato, trava_fatos.fontes(achadas), QUEM]),
                "historico": historico, "exigir": {}}
        historico_modelo = []   # como no treino: a pergunta sozinha
        nao_sabe = False
        trace["trava"] = {"entidade": achadas[0]["n"], "classe": achadas[0]["c"]}
    trace["tentativas"] = 0
    frases = []   # (texto, terminou, falhas da conferência, falhas do juiz)
    for k in range(tentativas):
        resta = fim - time.monotonic()
        if resta <= 0.5:
            break
        try:
            texto, terminou = modelo.conversar(ctx_modelo, historico_modelo, fala_fato if achadas else fala, primeiro=k,
                                               prazo=min(resta, getattr(modelo, "prazo", None) or resta))
        except Exception as erro:  # contexto excedido, pesos ausentes
            trace["motivo"] = "erro: %s" % type(erro).__name__
            return ident, resposta, trace
        trace["tentativas"] = k + 1
        av = avaliar(caso, texto, terminou)
        juiz = ambiente.julgar(ato, fala, texto, fontes, exigido, nao_sabe=nao_sabe)
        absurdo = absurdos(ident, fala, texto, getattr(bot, "turno_referente", False))
        juiz = juiz + absurdo
        if achadas:
            juiz = juiz + trava_fatos.conferir(texto, achadas, fala_fato, aceita_nao_sei=ident in ("fora", "duvida"))
        trace.update(contexto=ctx_modelo, rascunho=texto)
        if av["tudo_ok"] and texto and not juiz:
            trace.update(usada=True, conferida=True,
                         motivo="conferida" if k == 0 else "conferida na tentativa %d" % (k + 1))
            if achadas:
                trace["trava"]["passou"] = True
            return ident, texto, trace
        if texto and not absurdo:   # frase absurda não sai nem como não conferida
            frases.append((texto, terminou, [k2 for k2, v in av.items() if v is False], juiz))
        trace["motivo"] = "reprovada: " + ", ".join(frases[-1][2] + frases[-1][3] if frases else ["vazia"])
    if ato == "sim_ou_nao" and getattr(modelo, "formato6", False) and fim - time.monotonic() > 0.5:
        # Nenhuma frase dele respondeu sim ou não: o ambiente oferece os dois começos e ele escolhe um.
        try:
            texto, terminou = modelo.conversar(ctx_modelo, historico_modelo, fala, prazo=fim - time.monotonic(),
                                               comecos=["Sim", "Não"])
        except Exception:
            texto = ""
        if texto:
            trace["tentativas"] += 1
            av = avaliar(caso, texto, terminou)
            juiz = ambiente.julgar(ato, fala, texto, fontes, exigido, nao_sabe=nao_sabe) + absurdos(ident, fala, texto, getattr(bot, "turno_referente", False))
            if av["tudo_ok"] and not juiz:
                trace.update(usada=True, conferida=True, rascunho=texto, motivo="conferida com o começo do ambiente")
                return ident, texto, trace
            if not absurdos(ident, fala, texto, getattr(bot, "turno_referente", False)):
                frases.insert(0, (texto, terminou, [k2 for k2, v in av.items() if v is False], juiz))
    # Decisão do criador (14/10/2026): "eu não quero que tu faça as falas dele, ele quem deve falar do
    # jeito que ele quiser". Se nenhuma frase passou na conferência, vai a primeira dele mesmo assim,
    # marcada como não conferida; o texto de sempre só aparece se ele não disse nada.
    # Com a trava (modelo fatos2), o resultado conferido do CRIVO (conta, verbete, explicação) também só é
    # trocado por frase conferida: "17 vezes 23 é 39" e "o maior oceano é a Baía de Chesapeake" (régua, 10/12).
    if getattr(modelo, "trava_fatos", False) and exigir.get("fato"):
        fiel_por_trava = True
    if frases and (ident.startswith("enciclopedia:") or exigido or nao_sabe or achadas or fiel_por_trava):
        # A resposta leva "Fonte: Wikipédia", ou é o resultado de uma tarefa (a palavra corrigida): o texto
        # tem que ser fiel. Sem conferência, fica o texto conferido.
        trace.update(usada=False, conferida=False,
                     motivo="fonte: não conferida, fica o texto conferido (" + ", ".join(frases[0][2] + frases[0][3]) + ")")
        return ident, resposta, trace
    if getattr(modelo, "trava_fatos", False):
        # Com a trava (modelo fatos2): frase que erra o fato, o nome ou um número não sai, nem marcada como não
        # conferida ("você sabe como eu me chamo?" → "Sou o CRIVO…", com "Rosângela" na memória). Sai a que só
        # falhou na forma (não terminou, repetiu).
        frases = [f for f in frases if not set(f[2]) - FALHAS_DE_FORMA]
        if not frases:
            trace.update(usada=False, conferida=False, motivo="trava: errou fato, nome ou número; fica o texto de sempre")
            return ident, resposta, trace
    # O juiz (ambiente.py): fica a primeira frase dele que não inventa nada; se todas inventam, sai a
    # frase inventada e fica o resto das palavras dele.
    escolhida = next((f for f in frases if not f[3]), None)
    if escolhida is None:
        for texto, terminou, falhas, juiz in frases:
            podado = ambiente.podar(texto, ato, fala, fontes)
            if podado:
                escolhida = (podado, terminou or podado != texto, falhas, juiz)
                trace["podada"] = True
                break
    if escolhida is not None and not escolhida[1] and len(escolhida[0]) < 6:
        # Cortada pelo prazo antes de dizer alguma coisa ("O…"): o texto de sempre diz mais.
        trace.update(usada=False, conferida=False, motivo="cortada pelo prazo: " + repr(escolhida[0]))
        return ident, resposta, trace
    if escolhida is not None and os.environ.get("CRIVO_VOZ_SO_CONFERIDA", "").strip().lower() in ("1", "true", "yes", "on"):
        # Opção em teste (desligada por padrão): frase não conferida não substitui o texto de sempre.
        trace.update(usada=False, conferida=False, rascunho=escolhida[0],
                     motivo="não conferida, fica o texto de sempre (" + ", ".join(escolhida[2] + escolhida[3]) + ")")
        return ident, resposta, trace
    if escolhida is not None:
        texto, terminou, falhas, juiz = escolhida
        if not terminou:
            texto = texto.rstrip() + "…"
        trace.update(usada=True, conferida=False, rascunho=texto, motivo="não conferida: " + ", ".join(falhas + juiz))
        return ident, texto, trace
    if frases:
        trace["motivo"] = "o juiz recusou todas: " + ", ".join(frases[0][3])
    return ident, resposta, trace


def status():
    """Estado público da voz da conversa (para a API)."""
    m = None if desligado_no_site() else numpy_do_site()
    e46 = getattr(m, "formato6", False)
    return {"site": {"ligada": m is not None, "modelo": getattr(m, "nome", "fase5_v4_F") if m else None,
                     "desligar": "CRIVO_DISABLE_CONVERSA_V3D=1", "voltar_para_a_f": "CRIVO_CONVERSA=f",
                     "npz_sha256": NPZ_SHA256_46M if e46 else NPZ_SHA256,
                     "erros_carregamento": dict(_ERROS_CARREGAMENTO)},
            "pesos_sha256": PESOS_SHA256_46M if e46 else PESOS_SHA256, "tokenizer_sha256": TOKENIZER_SHA256,
            "decisao": (getattr(m, "decisao", None) or DECISAO_FASE6) if e46 else DECISAO, "decisao_f": DECISAO, "external_ai": False}
