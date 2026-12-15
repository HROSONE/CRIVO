"""Mistura de pesos sem treino: (1 − a)·v7g + a·fatos2, medida no texto cru do modelo, em CPU.

12/12/2026, pedido do criador: "Testa a mistura". As duas versões partem do mesmo v7g; a v7g é melhor em
identidade, a fatos2 em fatos. A pergunta: alguma mistura guarda os fatos sem perder a identidade?

As provas são as da tentativa 2, nos mesmos casos (treino_fatos.casos_teste e casos_nao_sei, com os primeiros
N_FATOS e N_NAO_SEI) e as duas réguas inteiras, com a mesma geração do piloto (gulosa, penalidade 1,15, sem repetir
trecho de 4 tokens), aqui com cache de atenção para caber em CPU.

Uso: python mistura_pesos.py v7g.npz fatos2.npz tokenizer.json saida.json [alfas...]
"""
import json
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as Fn

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path[:0] = [str(AQUI), str(RAIZ), str(RAIZ / "scripts"), str(RAIZ / "avaliacoes" / "regua_compreensao_v1")]
import quantizar_q8  # noqa: E402
import treino_fatos as TF  # noqa: E402
import treino_piloto as T  # noqa: E402

N_FATOS = 300
N_NAO_SEI = 150


class Gerador:
    """Geração em lote com cache de atenção; preenchimento à esquerda, posição de cada linha própria."""

    def __init__(self, pesos, cfg):
        self.p = {k: torch.from_numpy(v) for k, v in pesos.items()}
        self.c = cfg
        self.h = cfg["cabecas"]

    def _bloco(self, i, x, pos_mask, cache):
        p, h = self.p, self.h
        b, t, d = x.shape
        pre = f"blocos.{i}."
        y = Fn.layer_norm(x, (d,), p[pre + "norm1.weight"], p[pre + "norm1.bias"])
        q, k, v = Fn.linear(y, p[pre + "qkv.weight"]).chunk(3, dim=-1)
        q, k, v = [a.view(b, t, h, d // h).transpose(1, 2) for a in (q, k, v)]
        if i in cache:
            k = torch.cat([cache[i][0], k], dim=2)
            v = torch.cat([cache[i][1], v], dim=2)
        cache[i] = (k, v)
        a = Fn.scaled_dot_product_attention(q, k, v, attn_mask=pos_mask)
        x = x + Fn.linear(a.transpose(1, 2).reshape(b, t, d), p[pre + "projecao.weight"])
        y = Fn.layer_norm(x, (d,), p[pre + "norm2.weight"], p[pre + "norm2.bias"])
        y = Fn.linear(Fn.gelu(Fn.linear(y, p[pre + "mlp.0.weight"], p[pre + "mlp.0.bias"])),
                      p[pre + "mlp.2.weight"], p[pre + "mlp.2.bias"])
        return x + y

    def _passo(self, ids, pos, mascara, cache):
        p = self.p
        x = Fn.embedding(ids, p["embedding.weight"]) + Fn.embedding(pos, p["posicao.weight"])
        for i in range(self.c["camadas"]):
            x = self._bloco(i, x, mascara, cache)
        d = x.shape[-1]
        return Fn.linear(Fn.layer_norm(x[:, -1], (d,), p["norm.weight"], p["norm.bias"]), p["embedding.weight"])

    @torch.no_grad()
    def gerar(self, prompts, fim, proibidos, max_tokens, penalidade=1.15):
        b = len(prompts)
        L = max(len(s) for s in prompts)
        pad = [L - len(s) for s in prompts]
        ids = torch.tensor([[0] * pad[r] + prompts[r] for r in range(b)])
        pos = torch.tensor([[max(0, j - pad[r]) for j in range(L)] for r in range(b)])
        valido = torch.tensor([[j >= pad[r] for j in range(L)] for r in range(b)])
        causal = torch.ones(L, L, dtype=torch.bool).tril()
        mascara = (causal[None] & valido[:, None, :])[:, None]
        mascara |= ~valido[:, None, :, None]   # linha de preenchimento olha para tudo (é descartada)
        cache = {}
        lg = self._passo(ids, pos, mascara, cache)
        ultimo = pos[:, -1]
        gerados = [[] for _ in range(b)]
        vivo = [True] * b
        for _ in range(max_tokens):
            lg[:, proibidos] = -float("inf")
            novos = []
            for r in range(b):
                l, g = lg[r], gerados[r]
                if vivo[r] and g:
                    ja = torch.tensor(sorted(set(g)))
                    l[ja] = torch.where(l[ja] > 0, l[ja] / penalidade, l[ja] * penalidade)
                    if len(g) >= 3:
                        for k in range(len(g) - 3):
                            if g[k] == g[-3] and g[k + 1] == g[-2] and g[k + 2] == g[-1]:
                                l[g[k + 3]] = -float("inf")
                t = int(l.argmax())
                if vivo[r]:
                    if t == fim:
                        vivo[r] = False
                    else:
                        g.append(t)
                novos.append(t if vivo[r] else fim)
            if not any(vivo):
                break
            valido = torch.cat([valido, torch.ones(b, 1, dtype=torch.bool)], dim=1)
            ultimo = ultimo + 1
            lg = self._passo(torch.tensor(novos)[:, None], ultimo[:, None], valido[:, None, None, :], cache)
        return gerados


def responder_com(ger, fmt, tok, quem_e, ctx_len, lote=16):
    fim = tok.esp["<fim>"]
    proibidos = [v for k, v in tok.esp.items() if k != "<fim>"]

    def responder(casos, max_tokens=160):
        prompts = []
        for c in casos:
            ids, _ = fmt.montar(tok.codificar, tok.esp, {"quem": quem_e, **(c.get("contexto") or {})},
                                T.turnos_de(c.get("historico"), c["pergunta"], resposta_entre=T.RESPOSTA_SEGUINTE),
                                ctx_len - max_tokens, gerar=True)
            prompts.append(ids)
        ordem = sorted(range(len(casos)), key=lambda i: len(prompts[i]))   # lotes de tamanho parecido
        saida = [None] * len(casos)
        for b in range(0, len(ordem), lote):
            idx = ordem[b:b + lote]
            for i, g in zip(idx, ger.gerar([prompts[i] for i in idx], fim, proibidos, max_tokens)):
                saida[i] = tok.decodificar(g).strip()
        return saida
    return responder


def medir_reguas(responder):
    from rodar import conferir
    out = {}
    for nome in ("regua_compreensao_v1", "regua_frequentes_v1"):
        casos = json.loads((RAIZ / "avaliacoes" / nome / "casos.json").read_text(encoding="utf-8"))["casos"]
        resp = responder(casos)
        linhas, por_cat = [], {}
        for c, r in zip(casos, resp):
            ok, falhas = conferir(c, r)
            linhas.append({"id": c["id"], "cat": c["cat"], "pergunta": c["pergunta"], "resposta": r, "passou": ok})
            if ok is not None:
                pc = por_cat.setdefault(c["cat"], [0, 0])
                pc[0] += ok
                pc[1] += 1
        out[nome] = {"passou": sum(bool(l["passou"]) for l in linhas),
                     "por_categoria": {k: f"{a}/{n}" for k, (a, n) in sorted(por_cat.items())}, "linhas": linhas}
    return out


def main():
    v7g, fatos2, tok_arq, saida = sys.argv[1:5]
    alfas = [float(x) for x in sys.argv[5:]] or [0.0, 0.5, 0.7, 1.0]
    torch.set_num_threads(4)
    a_p, meta = quantizar_q8.carregar(v7g)
    b_p, _ = quantizar_q8.carregar(fatos2)
    cfg = meta["config"]
    fmt, tok, quem_e = T.formato(), T.Tok(tok_arq), T.quem()
    ent = TF.selecionar_2(TF.ler_entidades()["entidades"])
    teste, _, _ = TF.dividir(ent)
    casos = TF.casos_teste(teste)[:N_FATOS]
    casos_ns = TF.casos_nao_sei(ent)[:N_NAO_SEI]
    resultado = json.loads(Path(saida).read_text()) if Path(saida).is_file() else {}
    for a in alfas:
        chave = f"{a:.2f}"
        if chave in resultado:
            continue
        t0 = time.time()
        pesos = {k: (1 - a) * a_p[k] + a * b_p[k] for k in a_p}
        resp = responder_com(Gerador(pesos, cfg), fmt, tok, quem_e, cfg["contexto"])
        fatos = TF.medir_fatos(lambda cs: resp(cs, 48), casos)
        ns = TF.medir_nao_sei(lambda cs: resp(cs, 48), casos_ns)
        reg = medir_reguas(resp)
        resultado[chave] = {"fatos_pergunta": fatos["pergunta"]["acerto"], "fatos_alt": fatos["alt"]["acerto"],
                            "nao_sei": ns["nao_sabe"],
                            "regua_55": reg["regua_compreensao_v1"]["passou"],
                            "regua_100": reg["regua_frequentes_v1"]["passou"],
                            "identidade_100": reg["regua_frequentes_v1"]["por_categoria"].get("identidade"),
                            "identidade_55": reg["regua_compreensao_v1"]["por_categoria"].get("identidade"),
                            "categorias_55": reg["regua_compreensao_v1"]["por_categoria"],
                            "categorias_100": reg["regua_frequentes_v1"]["por_categoria"],
                            "minutos": round((time.time() - t0) / 60, 1),
                            "linhas": {"fatos": fatos, "nao_sei": ns["linhas"],
                                       "reguas": {k: v["linhas"] for k, v in reg.items()}}}
        Path(saida).write_text(json.dumps(resultado, ensure_ascii=False, indent=1))
        r = resultado[chave]
        print(f"a={chave}: fatos {r['fatos_pergunta']} / alt {r['fatos_alt']} | não sei {r['nao_sei']} | "
              f"réguas {r['regua_55']} + {r['regua_100']} | identidade {r['identidade_100']} | {r['minutos']} min",
              flush=True)


if __name__ == "__main__":
    main()
