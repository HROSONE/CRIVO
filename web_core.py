"""Adaptador HTTP sem estado para conversar com o CRIVO original.

Nenhum serviço de IA, chave, banco de dados ou pacote externo é necessário.
O navegador manda apenas perguntas anteriores (limitadas) para reconstruir
o contexto curto. A resposta do servidor não armazena conversas.
"""
from crivo import Crivo
import logging
import os
import time

LIMITE_MENSAGEM = 1200
LIMITE_HISTORICO = 20
LIMITE_HISTORICO_CARACTERES = 24000


def mensagem_valida(texto):
    from analise_conteudo import pedido, LIMITE_CONTEUDO
    if not isinstance(texto, str) or not texto.strip() or "\x00" in texto:
        return False
    p = pedido(texto)
    limite = LIMITE_CONTEUDO if p is not None and p.fonte is not None else LIMITE_MENSAGEM
    return len(texto.strip()) <= limite


class PedidoInvalido(ValueError):
    """Entrada inválida: o endpoint pode responder HTTP 400."""


TONS = ("pos", "neg", "saude", "luto", "neutro")


def _texto_curto(valor, limite):
    return isinstance(valor, str) and 0 < len(valor.strip()) <= limite and "\x00" not in valor


from conversa_cotidiana import CAMPOS_FATOS  # noqa: E402


def _validar_memoria(memoria):
    """Memória entre conversas, guardada SÓ no navegador de quem optou por
    ela e reenviada a cada pedido. O servidor valida, usa e devolve a versão
    atualizada; não guarda nada."""
    if not isinstance(memoria, dict) or set(memoria) - {"nome", "nomes", "relatos", "temas", "objetivos", "preferencias", "restricoes", "fatos"}:
        raise PedidoInvalido("Memória inválida.")
    limpa = {}
    if "nome" in memoria:
        if not _texto_curto(memoria["nome"], 40):
            raise PedidoInvalido("Memória inválida.")
        limpa["nome"] = memoria["nome"].strip()
    nomes = memoria.get("nomes", {})
    if (not isinstance(nomes, dict) or len(nomes) > 10
            or not all(_texto_curto(k, 40) and _texto_curto(v, 40) for k, v in nomes.items())):
        raise PedidoInvalido("Memória inválida.")
    limpa["nomes"] = dict(nomes)
    relatos = memoria.get("relatos", [])
    if (not isinstance(relatos, list) or len(relatos) > 8
            or not all(_texto_curto(r, 300) for r in relatos)):
        raise PedidoInvalido("Memória inválida.")
    limpa["relatos"] = list(relatos)
    temas = memoria.get("temas", [])
    if (not isinstance(temas, list) or len(temas) > 6 or not all(
            isinstance(t, list) and len(t) == 3 and _texto_curto(t[0], 40) and t[1] in TONS
            and isinstance(t[2], str) and len(t[2]) <= 60 for t in temas)):
        raise PedidoInvalido("Memória inválida.")
    limpa["temas"] = [list(t) for t in temas]
    fatos = memoria.get("fatos", {})
    if (not isinstance(fatos, dict) or set(fatos) - set(CAMPOS_FATOS)
            or not all(_texto_curto(v, 60) for v in fatos.values())):
        raise PedidoInvalido("Memória inválida.")
    if fatos:
        limpa["fatos"] = {k: v.strip() for k, v in fatos.items()}
    # Objetivos, preferências e restrições declarados pelo usuário.
    for campo in ("objetivos", "preferencias", "restricoes"):
        if campo not in memoria:
            continue
        itens = memoria[campo]
        if (not isinstance(itens, list) or len(itens) > 6
                or not all(_texto_curto(i, 200) for i in itens)):
            raise PedidoInvalido("Memória inválida.")
        limpa[campo] = list(itens)
    return limpa


VOZES_NO_HISTORICO = 4


def responder_web(payload, usar_dialogo_contextual=False, modelo_linguagem=None, gerador_programacao=None,
                  usar_geracao=True, checkpoint_dialogo_candidato=None, voz_17m=False):
    """Valida o contrato JSON e devolve um resultado serializável.

    Em ambientes serverless os processos podem reiniciar entre mensagens;
    por isso reconstruímos o estado conversacional a partir de mensagens
    anteriores, sem confiar em IDs enviados pelo cliente.
    """
    if not isinstance(payload, dict):
        raise PedidoInvalido("Envie um objeto JSON.")
    if set(payload) - {"message", "history", "memory"}:
        raise PedidoInvalido("Campos não reconhecidos no pedido.")
    memoria = _validar_memoria(payload["memory"]) if "memory" in payload else None
    mensagem = payload.get("message")
    historico = payload.get("history", [])
    if not mensagem_valida(mensagem):
        raise PedidoInvalido("Envie até 1200 caracteres por pergunta ou até 12000 para conteúdo com pedido explícito de análise/resumo/correção.")
    if (not isinstance(historico, list) or len(historico) > LIMITE_HISTORICO
            or any(not mensagem_valida(p) for p in historico)
            or sum(len(p) for p in historico) > LIMITE_HISTORICO_CARACTERES):
        raise PedidoInvalido("Histórico inválido ou muito longo.")

    perfil = os.environ.get("CRIVO_PROFILE_REQUESTS", "").strip().lower() in {"1", "true", "yes", "on"}
    t_inicio = time.perf_counter() if perfil else 0.0
    bot = Crivo(usar_dialogo_contextual=usar_dialogo_contextual, modelo_linguagem=modelo_linguagem,
                gerador_programacao=gerador_programacao, usar_geracao=usar_geracao,
                checkpoint_dialogo_candidato=checkpoint_dialogo_candidato)
    t_motor = time.perf_counter() if perfil else 0.0
    if memoria:
        bot.carregar_memoria(memoria)
    def ligar_vozes():
        # Voz do 17M (realizador_17m.py) e voz da conversa: o 46M v7c, ou a v4 F (conversa_v3d.py;
        # ligadas por decisão do criador; o v7c passou na régua própria nas duas rodadas).
        import realizador_17m
        import conversa_v3d
        if not realizador_17m.desligado_no_site():
            bot.realizador = realizador_17m.numpy_do_site()
        if not conversa_v3d.desligado_no_site():
            bot.conversa_v3d = conversa_v3d.numpy_do_site()

    # Os turnos antigos são refeitos com o texto de sempre, sem gastar geração; os últimos
    # VOZES_NO_HISTORICO, com as vozes, para o modelo ler a conversa como a pessoa viu (o contexto
    # dela, 256 tokens, cabe poucos turnos).
    com_voz = max(0, len(historico) - VOZES_NO_HISTORICO)
    import time
    import conversa_v3d
    bot.prazo_pedido = time.monotonic() + conversa_v3d.PRAZO_PEDIDO   # a função do site tem 20 s
    t_memoria = time.perf_counter() if perfil else 0.0
    bot.motor_codigo.reconstruindo = True
    bot.refazendo_historico = True
    try:
        for i, anterior in enumerate(historico):
            if voz_17m and i == com_voz:
                ligar_vozes()
            bot.responder(anterior)
    finally:
        bot.motor_codigo.reconstruindo = False
        bot.refazendo_historico = False
    t_historico = time.perf_counter() if perfil else 0.0
    sinais_antes = bot.total_sinais
    if voz_17m:
        ligar_vozes()
    identificador, resposta = bot.responder(mensagem)
    t_resposta = time.perf_counter() if perfil else 0.0
    novos_sinais = bot.total_sinais - sinais_antes
    from ecossistema import descrever, mecanismo_do_turno
    mecanismo = mecanismo_do_turno(bot, mensagem, identificador)
    if perfil:
        logging.getLogger("crivo.performance").info(
            "responder_web total=%.3fs construtor=%.3fs memoria=%.3fs historico=%.3fs "
            "resposta=%.3fs historico_turnos=%d mensagem_chars=%d",
            time.perf_counter() - t_inicio, t_motor - t_inicio,
            t_memoria - t_motor, t_historico - t_memoria,
            t_resposta - t_historico, len(historico), len(mensagem))
    provas_efetivas = {
        "logica:fatos",
        "logica:tipo_de", "logica:parte_de", "logica:orbita",
        "logica:tem_caracteristica", "logica:negacao_comprovada",
        "logica:hipotese", "logica:comum", "logica:ligacao",
        "logica:caracteristicas",
        "logica:consulta", "logica:conjuncao", "logica:conjuncao_falsa",
        "logica:consulta_impossivel",
    }
    # Proveniência criada pelo motor durante o replay, jamais pelo cliente.
    origem = (bot.ultimo_turno or {}).get("prova_origem", "")
    ids_editoriais = {e["id"] for e in bot.base}
    prova_editorial = (identificador in ids_editoriais or origem in ids_editoriais)
    provas_plano = (bot.contexto_textual.provas if bot.contexto_textual is not None else ())
    prova_planejada = any((i in provas_efetivas or i in ids_editoriais and "Relações verificadas:" in t)
                         and t in resposta for i,t in provas_plano)
    extra = {"memory": bot.exportar_memoria()} if memoria is not None else {}
    extra["generation"] = bot.ultima_geracao
    voz = getattr(bot, "ultimo_realizador", None)
    if voz is not None:
        # Voz experimental do 17M (realizador_17m.py): aparece quando ela esteve ligada no turno.
        extra["experimental_voice"] = {"used": bool(voz.get("usada")), "reason": voz.get("motivo"),
                                       "act": (voz.get("quadro") or {}).get("ato")}
    conversa = getattr(bot, "ultima_conversa_v3d", None)
    if conversa is not None:
        extra["conversation_voice"] = {"used": bool(conversa.get("usada")), "reason": conversa.get("motivo"),
                                       "verified": bool(conversa.get("conferida")),
                                       "model": conversa.get("modelo", "fase5_v4_F"),
                                       "approved": bool(conversa.get("aprovada")),   # régua própria (conversa_v3d.DECISAO_FASE6)
                                       "engine": conversa.get("motor")}   # "c" (motor_nativo, no app) ou "numpy"
    verbete = getattr(bot, "ultima_enciclopedia", None)
    if verbete is not None:
        extra["encyclopedia"] = dict(verbete)   # resposta tirada da Wikipédia (enciclopedia.py)
    extra['dialogue_generation'] = bot.dialogo_conversa.trace
    if identificador == 'conversa:memoria_sessao':
        extra['session_memory'] = bot.memoria_sessao.ultimo
    if bot.ultima_analise_conteudo is not None:
        extra["content_analysis"] = bot.ultima_analise_conteudo
    if bot.ultima_correcao_texto is not None:
        extra["text_correction"] = bot.ultima_correcao_texto
    if bot.historico and bot.historico[-1].get("pergunta") == mensagem:
        interpretacao = bot.historico[-1].get("interpretacao_pergunta")
        if interpretacao is not None:
            extra["question_analysis"] = interpretacao
        for campo, publico in (("raciocinio_ativo", "reasoning"),
                               ("raciocinio_conversa", "conversational_reasoning"),
                               ("argumentos_conversa", "conversational_arguments"),
                               ("exploracao_conhecimento", "knowledge_exploration"),
                               ("reinterpretacao", "neural_understanding"),
                               ("leitura", "card_reading"),
                               ("voz", "voice")):
            if (bot.historico[-1].get(campo) is not None and
                    (campo != 'raciocinio_conversa' or identificador == 'conversa:raciocinio') and
                    (campo != 'argumentos_conversa' or identificador == 'conversa:argumentos')):
                extra[publico] = bot.historico[-1][campo]
        rota = bot.historico[-1].get('natural_routing')
        if rota is not None:
            extra['natural_routing'] = rota
    if bot.estado_interno is not None:
        extra["internal_state"] = bot.estado_interno.para_dict()
    papel = descrever(mecanismo)
    if papel is not None:
        extra["ecosystem"] = papel
    if novos_sinais:
        # O retorno da pessoa nesta fala, para a espécie que ela confirmou,
        # rejeitou ou contestou.
        extra["ecosystem_feedback"] = bot.sinais[-novos_sinais:]
    return {
        **extra,
        **({"code_analysis": bot.motor_codigo.ultimo} if bot.motor_codigo.ultimo is not None else {}),
        "id": identificador,
        "response": resposta,
        "mechanism": mecanismo,
        "neural_active": bot.rede is not None,
        "plan": bot.planejador.ultimo,
        "experimental_dialogue": usar_dialogo_contextual or bool(modelo_linguagem),
        "experimental_programming": bool(gerador_programacao),
        "programming_active": True,
        "programming_effects_model": bot.motor_codigo.status()["modelo_efeitos"],
        # Uma resposta "não encontrei relação" NÃO é uma prova lógica.
        "has_proof": (identificador in provas_efetivas or origem in provas_efetivas or
                      prova_editorial and "Relações verificadas:" in resposta or prova_planejada),
    }
