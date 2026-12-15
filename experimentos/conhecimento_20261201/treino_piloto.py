"""Piloto de conhecimento: o 300M v7g (o do app) treina com os pares do professor e é medido antes e depois.

Funções chamadas pelo caderno notebooks/piloto_conhecimento_300m_colab.ipynb (A100).
- carregar_v7g: os pesos do app (release pesos-300m-v7g, int8 por linha) voltam para float32 no PyTorch;
- exemplos: pares do professor + conversa da v7f (replay, para não esquecer quem ele é);
- treinar: perda só nas falas do assistente, AdamW, cosseno;
- responder: geração gulosa com freio de repetição, em lote;
- medir_reguas: as duas réguas do projeto (55 e 100 perguntas) com as regras de rodar.py, no texto cru do modelo;
- exportar_npz_q8: o formato que o conversa_v3d carrega.
"""
import gzip
import hashlib
import importlib.util
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
for p in (RAIZ, RAIZ / "scripts", RAIZ / "avaliacoes" / "regua_compreensao_v1"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import linguagem_profunda as lp  # noqa: E402
import quantizar_q8  # noqa: E402

RELEASE = "https://github.com/HROSONE/CRIVO/releases/download/pesos-300m-v7g/"
NPZ_SHA256_V7G = "52f5cf68fc3d445c02510ad950aad65f5e49703885a687c45d9712d27a3b7cd4"
FORMATO6_SHA256 = "114e2c1f1287a9939636ee13c8e0b77d22c549a2cb25711a4c5f343fc26b7e2b"
RESPOSTA_SEGUINTE = "Entendi."   # fala neutra do assistente entre as falas da pessoa no histórico das réguas
SEED = 20261201


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def formato():
    arq = RAIZ / "experimentos" / "fase6b_conversa_humana" / "formato_fase6.py"
    assert sha256(arq) == FORMATO6_SHA256, "formato_fase6.py diferente do registrado"
    spec = importlib.util.spec_from_file_location("formato_fase6", arq)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def quem():
    sys.path.insert(0, str(RAIZ / "experimentos" / "fase6b_conversa_humana"))
    import gerar_fase6b
    return gerar_fase6b.resumo_identidade()


def baixar_v7g(destino):
    import urllib.request
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    for f in ("pesos_numpy.npz", "tokenizer.json"):
        if not (destino / f).is_file():
            urllib.request.urlretrieve(RELEASE + f, destino / f)
    if sha256(destino / "pesos_numpy.npz") != NPZ_SHA256_V7G:
        raise SystemExit("ERRO: pesos_numpy.npz da release não é o da v7g do app")
    return destino


def carregar_v7g(pasta, dispositivo):
    """O 300M do app em float32: int8 × escala por linha (a mesma conta do conversa_v3d)."""
    pesos, meta = quantizar_q8.carregar(Path(pasta) / "pesos_numpy.npz")
    cfg = dict(meta["config"], dropout=0.0)
    modelo = lp.LinguagemProfunda(lp.Configuracao(**cfg))
    estado = modelo.state_dict()
    faltam = set(estado) - set(pesos)
    sobram = set(pesos) - set(estado)
    if faltam or sobram:
        raise SystemExit(f"ERRO: nomes dos pesos não batem (faltam {sorted(faltam)[:3]}, sobram {sorted(sobram)[:3]})")
    modelo.load_state_dict({k: torch.from_numpy(v) for k, v in pesos.items()})
    return modelo.to(dispositivo), cfg, meta


class Tok:
    def __init__(self, arquivo):
        from tokenizers import Tokenizer
        self.t = Tokenizer.from_file(str(arquivo))
        self.esp = {s: self.t.token_to_id(s) for s in ("<pad>", "<documento>", "<usuario>", "<assistente>", "<fim>")}
        assert all(v is not None for v in self.esp.values()), self.esp

    def codificar(self, texto):
        return self.t.encode(texto, add_special_tokens=False).ids

    def decodificar(self, ids):
        return self.t.decode(ids)


def turnos_de(historico, mensagem, resposta=None, resposta_entre=None):
    """historico alternado (pessoa, Crivo, ...) ou só falas da pessoa (resposta_entre preenche as do Crivo)."""
    t = []
    for i, h in enumerate(historico or []):
        if resposta_entre is None:
            t.append({"papel": "usuario" if i % 2 == 0 else "assistente", "texto": h})
        else:
            t += [{"papel": "usuario", "texto": h}, {"papel": "assistente", "texto": resposta_entre}]
    t.append({"papel": "usuario", "texto": mensagem})
    if resposta is not None:
        t.append({"papel": "assistente", "texto": resposta})
    return t


def exemplos(fmt, tok, quem_e, pares, replay, ctx_len):
    """[(ids, alvo)] dos pares do professor e das conversas de replay (formato da fase 6)."""
    out, perdidos = [], 0
    for p in pares:
        try:
            out.append(fmt.montar(tok.codificar, tok.esp, {"quem": quem_e}, turnos_de([], p["pergunta"], p["resposta"]), ctx_len))
        except ValueError:
            perdidos += 1
    n_prof = len(out)
    for c in replay:
        try:
            out.append(fmt.montar(tok.codificar, tok.esp, {"quem": quem_e, **(c.get("contexto") or {})},
                                  turnos_de(c["historico"], c["mensagem"], c["resposta"]), ctx_len))
        except ValueError:
            perdidos += 1
    return out, n_prof, perdidos


def empacotar(exemplos_, ctx_len, fim, rng):
    """Sequências de ctx_len+1 tokens com várias conversas; o resto é <fim> sem perda."""
    L = ctx_len + 1
    seqs, alvos, cur_i, cur_a, n = [], [], [], [], 0

    def fechar():
        ids, alvo = np.concatenate(cur_i), np.concatenate(cur_a)
        s = np.full(L, fim, np.int64)
        a = np.zeros(L, bool)
        s[:len(ids)], a[:len(alvo)] = ids, alvo
        seqs.append(s)
        alvos.append(a)
    for i in rng.permutation(len(exemplos_)):
        ids, alvo = exemplos_[i]
        ids, alvo = np.asarray(ids[:L], np.int64), np.asarray(alvo[:L], bool)
        if n + len(ids) > L and cur_i:
            fechar()
            cur_i, cur_a, n = [], [], 0
        cur_i.append(ids)
        cur_a.append(alvo)
        n += len(ids)
    if cur_i:
        fechar()
    return np.stack(seqs), np.stack(alvos)


def _perda(modelo, x, a, dtype):
    with torch.autocast(device_type="cuda", dtype=dtype):
        logits, _ = modelo(x[:, :-1])
    alvo = x[:, 1:].clone()
    alvo[~a[:, 1:]] = -100
    return F.cross_entropy(logits.float().reshape(-1, logits.shape[-1]), alvo.reshape(-1), ignore_index=-100, reduction="sum"), \
        int((alvo != -100).sum())


@torch.no_grad()
def perda_media(modelo, exemplos_, ctx_len, fim, dispositivo, dtype, lote=16):
    modelo.eval()
    s, a = empacotar(exemplos_, ctx_len, fim, np.random.default_rng(0))
    soma, n = 0.0, 0
    for i in range(0, len(s), lote):
        x = torch.from_numpy(s[i:i + lote]).to(dispositivo)
        m = torch.from_numpy(a[i:i + lote]).to(dispositivo)
        p, k = _perda(modelo, x, m, dtype)
        soma, n = soma + float(p), n + k
    return soma / max(n, 1)


def treinar(modelo, exemplos_, ctx_len, fim, dispositivo, dtype, epocas=3, lote=32, micro=8, lr=5e-5, lr_min=5e-6,
            aquecimento=30, log=print, max_minutos=None, checkpoint=None, a_cada=75):
    """checkpoint: arquivo (no Drive) onde o modelo é salvo a cada `a_cada` passos. Se a sessão do Colab cair,
    rodar de novo continua do último salvo (o otimizador recomeça, com 10 passos de aquecimento)."""
    rng = np.random.default_rng(SEED)
    blocos = [empacotar(exemplos_, ctx_len, fim, rng) for _ in range(epocas)]
    seqs = np.concatenate([b[0] for b in blocos])
    alvos = np.concatenate([b[1] for b in blocos])
    passos = len(seqs) // lote
    params = list(modelo.parameters())
    otim = torch.optim.AdamW([{"params": [p for p in params if p.dim() >= 2], "weight_decay": 0.1},
                              {"params": [p for p in params if p.dim() < 2], "weight_decay": 0.0}],
                             lr=lr, betas=(0.9, 0.95), fused=torch.cuda.is_available())
    taxa = lambda p: lr * (p + 1) / aquecimento if p < aquecimento else \
        lr_min + 0.5 * (lr - lr_min) * (1 + math.cos(math.pi * (p - aquecimento) / max(1, passos - aquecimento)))
    log(f"treino: {len(exemplos_)} exemplos, {len(seqs)} sequências em {epocas} épocas, {passos} passos de {lote}")
    t0, hist = time.time(), []
    marca = [int(len(seqs)), int(seqs[:4].sum()), int(seqs[-4:].sum())]   # os mesmos dados, na mesma ordem
    inicio, reaquecer = 0, None
    if checkpoint is not None and os.path.isfile(checkpoint):
        salvo = torch.load(checkpoint, map_location="cpu")
        if salvo.get("marca") == marca:
            modelo.load_state_dict(salvo["modelo"])
            inicio, hist, reaquecer = salvo["passo"], list(salvo["hist"]), salvo["passo"]
            log(f"  continuando do passo {inicio} (salvo antes da sessão cair)")
        else:
            log("  checkpoint de outros dados: ignorado")
    modelo.train()
    passo = inicio - 1
    for passo in range(inicio, passos):
        for g in otim.param_groups:
            g["lr"] = taxa(passo) * (min(1.0, (passo - reaquecer + 1) / 10) if reaquecer is not None else 1.0)
        otim.zero_grad(set_to_none=True)
        tot, ntok = 0.0, 0
        fatias = [(i, min(i + micro, (passo + 1) * lote)) for i in range(passo * lote, (passo + 1) * lote, micro)]
        nt = int(alvos[passo * lote:(passo + 1) * lote, 1:].sum())
        for i, j in fatias:
            x = torch.from_numpy(seqs[i:j]).to(dispositivo)
            m = torch.from_numpy(alvos[i:j]).to(dispositivo)
            p, k = _perda(modelo, x, m, dtype)
            (p / max(nt, 1)).backward()
            tot, ntok = tot + float(p), ntok + k
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        otim.step()
        hist.append(tot / max(ntok, 1))
        if passo % 25 == 0 or passo == passos - 1:
            log(f"  passo {passo + 1}/{passos} | perda {np.mean(hist[-25:]):.3f} | lr {taxa(passo):.1e} | "
                f"{(time.time() - t0) / 60:.1f} min")
        if checkpoint is not None and (passo + 1) % a_cada == 0 and passo + 1 < passos:
            tmp = str(checkpoint) + ".tmp"
            torch.save({"marca": marca, "passo": passo + 1, "hist": hist,
                        "modelo": {k: v.detach().cpu() for k, v in modelo.state_dict().items()}}, tmp)
            os.replace(tmp, checkpoint)
            log(f"  salvo no passo {passo + 1}")
        if max_minutos and (time.time() - t0) / 60 > max_minutos:
            log(f"  parou no limite de {max_minutos} minutos")
            break
    modelo.eval()
    return {"passos": passo + 1, "passos_previstos": passos, "perda_final": float(np.mean(hist[-25:])),
            "minutos": round((time.time() - t0) / 60, 1)}


@torch.no_grad()
def responder(modelo, fmt, tok, quem_e, casos, ctx_len, dispositivo, dtype, max_tokens=160, lote=32, penalidade=1.15):
    """Texto cru do modelo para cada caso {pergunta, historico}: guloso, com freio de repetição."""
    modelo.eval()
    fim = tok.esp["<fim>"]
    proibidos = [v for k, v in tok.esp.items() if k != "<fim>"]
    saidas = [None] * len(casos)
    for b in range(0, len(casos), lote):
        grupo = casos[b:b + lote]
        prompts = []
        for c in grupo:
            # "contexto" (lembranças da prova de identidade); os casos das réguas e de fatos não têm.
            ids, _ = fmt.montar(tok.codificar, tok.esp, {"quem": quem_e, **(c.get("contexto") or {})},
                                turnos_de(c.get("historico"), c["pergunta"], resposta_entre=RESPOSTA_SEGUINTE),
                                ctx_len - max_tokens, gerar=True)
            prompts.append(ids)
        gerados = [[] for _ in grupo]
        vivos = list(range(len(grupo)))
        for _ in range(max_tokens):
            if not vivos:
                break
            seqs = [prompts[i] + gerados[i] for i in vivos]
            T = max(len(s) for s in seqs)
            x = torch.full((len(seqs), T), fim, dtype=torch.long, device=dispositivo)
            for r, s in enumerate(seqs):
                x[r, :len(s)] = torch.tensor(s, device=dispositivo)
            with torch.autocast(device_type="cuda", dtype=dtype):
                logits, _ = modelo(x)
            pos = torch.tensor([len(s) - 1 for s in seqs], device=dispositivo)
            lg = logits[torch.arange(len(seqs), device=dispositivo), pos].float()
            lg[:, proibidos] = -float("inf")
            novos_vivos = []
            for r, i in enumerate(vivos):
                l, g = lg[r], gerados[i]
                if g:
                    ja = torch.tensor(sorted(set(g)), device=dispositivo)
                    l[ja] = torch.where(l[ja] > 0, l[ja] / penalidade, l[ja] * penalidade)
                    if len(g) >= 3:   # nenhum trecho de 4 tokens se repete (3 quebrava o recuo do código)
                        for k in range(len(g) - 3):
                            if g[k] == g[-3] and g[k + 1] == g[-2] and g[k + 2] == g[-1]:
                                l[g[k + 3]] = -float("inf")
                t = int(l.argmax())
                if t == fim:
                    continue
                g.append(t)
                novos_vivos.append(i)
            vivos = novos_vivos
        for r, g in enumerate(gerados):
            saidas[b + r] = tok.decodificar(g).strip()
    return saidas


def medir_reguas(modelo, fmt, tok, quem_e, ctx_len, dispositivo, dtype):
    """As duas réguas do projeto, com as regras de rodar.py, no texto cru do modelo (sem o resto do chat)."""
    from rodar import conferir
    out = {}
    for nome in ("regua_compreensao_v1", "regua_frequentes_v1"):
        casos = json.loads((RAIZ / "avaliacoes" / nome / "casos.json").read_text(encoding="utf-8"))["casos"]
        resp = responder(modelo, fmt, tok, quem_e, casos, ctx_len, dispositivo, dtype)
        linhas, por_cat = [], {}
        for c, r in zip(casos, resp):
            ok, falhas = conferir(c, r)
            linhas.append({"id": c["id"], "cat": c["cat"], "pergunta": c["pergunta"], "resposta": r, "passou": ok, "falhas": falhas})
            if ok is not None:
                pc = por_cat.setdefault(c["cat"], [0, 0])
                pc[0] += ok
                pc[1] += 1
        com = [l for l in linhas if l["passou"] is not None]
        out[nome] = {"passou": sum(l["passou"] for l in com), "com_regra": len(com),
                     "por_categoria": {k: f"{a}/{b}" for k, (a, b) in sorted(por_cat.items())}, "linhas": linhas}
    return out


def veredito(antes, depois, perda_dev_antes, perda_dev_depois):
    """Critérios fixados antes de rodar (README.md). Texto cru contra texto cru, mesma régua."""
    f0, f1 = antes["regua_frequentes_v1"]["passou"], depois["regua_frequentes_v1"]["passou"]
    c0, c1 = antes["regua_compreensao_v1"]["passou"], depois["regua_compreensao_v1"]["passou"]
    crit = {"frequentes_ganha_15": f1 - f0 >= 15,
            "compreensao_nao_cai_mais_de_2": c1 - c0 >= -2,
            "perda_nas_perguntas_novas_cai": perda_dev_depois < perda_dev_antes}
    return {"criterios": crit, "vale_o_treino_completo": all(crit.values()),
            "frequentes": [f0, f1], "compreensao": [c0, c1], "perda_dev": [round(perda_dev_antes, 3), round(perda_dev_depois, 3)]}


def exportar_npz_q8(modelo, cfg, destino, nome, origem_sha256, extra=None):
    """float16 → int8 por linha (scripts/quantizar_q8.py), com o meta que o conversa_v3d lê."""
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    meta = {**{k: cfg[k] for k in ("vocabulario", "dimensao", "camadas", "cabecas", "contexto")}, "dropout": 0.0,
            "config": dict(cfg, dropout=0.0), "origem_sha256": origem_sha256, "modelo": nome, **(extra or {})}
    f16 = destino / "pesos_float16.npz"
    np.savez(f16, meta=np.array(json.dumps(meta)),
             **{k: v.detach().float().cpu().numpy().astype(np.float16) for k, v in modelo.state_dict().items()})
    quantizar_q8.quantizar(f16, destino / "pesos_numpy.npz")
    f16.unlink()
    return sha256(destino / "pesos_numpy.npz")


def ler_replay(n, seed=SEED):
    """n conversas de treino da v7f (respostas das listas do projeto), para ele não esquecer quem é."""
    d = json.loads(gzip.open(RAIZ / "experimentos" / "v6_entendimento_20261019" / "dados_v7f.json.gz").read().decode("utf-8"))
    t = list(d["treino"])
    random.Random(seed).shuffle(t)
    return t[:n]
