"""Extrai fatos do Wikidata (CC0) para o piloto de fatos variados.

Lê a cópia pública em parquet do Wikidata no Hugging Face (permutans/wikidata-*, CC0),
pedaço por pedaço, e guarda só os itens com artigo na Wikipédia em português e as
propriedades usadas por fatos_frases.py. Nenhum modelo de terceiros.

    python -I buscar_wikidata.py PASTA_TEMPORARIA SAIDA.json.gz
"""
import collections, gzip, json, os, subprocess, sys, time
from pathlib import Path
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

HF = "https://huggingface.co/datasets/permutans/"
PARTES = 86
CLASSES = {  # classe do projeto: itens de P31 que contam
    "pessoa": {"Q5"}, "pais": {"Q3624078", "Q6256"}, "municipio_br": {"Q3184121"}, "estado_br": {"Q485258"},
    "cidade": {"Q515", "Q1637706", "Q5119", "Q200250", "Q1549591"},
    "filme": {"Q11424", "Q24869", "Q202866"}, "livro": {"Q7725634", "Q8261", "Q47461344", "Q571"},
    "empresa": {"Q4830453", "Q891723", "Q6881511", "Q783794"}, "banda": {"Q215380", "Q5741069"},
    "album": {"Q482994", "Q208569"}, "clube": {"Q476028", "Q847017"}, "rio": {"Q4022"},
    "montanha": {"Q8502", "Q8072"}, "pintura": {"Q3305213"}, "elemento": {"Q11344"},
    "planeta": {"Q3504248", "Q30014", "Q634"}, "idioma": {"Q34770", "Q1288568", "Q33742"},
    "instrumento": {"Q34379"}, "doenca": {"Q12136", "Q18123741"},
}
PROPS = {"P31", "P21", "P106", "P27", "P19", "P20", "P569", "P570", "P800", "P36", "P30", "P38", "P37", "P1082",
         "P131", "P17", "P57", "P577", "P495", "P50", "P112", "P571", "P159", "P136", "P175", "P403", "P2043",
         "P2044", "P170", "P195", "P246", "P1086", "P397", "P780"}


def baixar(url, destino):
    for t in range(5):
        if subprocess.run(["curl", "-sSL", "--fail", "-o", str(destino), url]).returncode == 0:
            return destino
        time.sleep(10 * (t + 1))
    raise SystemExit(f"ERRO ao baixar {url}")


def valor(dv, tipo):
    if dv is None:
        return None
    if tipo == "wikibase-entityid":
        return dv["id"]
    if tipo == "time":
        t = dv["time"] or ""
        return t[1:5] if t[:1] == "+" and t[1:5].isdigit() else None
    if tipo == "quantity":
        return (dv["amount"] or "").lstrip("+") or None
    if tipo == "string":
        return dv["datavalue__string"]
    if tipo == "monolingualtext":
        return dv["text"] if dv["language"] == "pt" else None
    return None


def main(tmp, saida):
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    links = pq.read_table(baixar(HF + "wikidata-links/resolve/main/ptwiki/part-0-of-1.parquet", tmp / "links.parquet"))
    print("colunas links", links.column_names, flush=True)
    col_id = "id" if "id" in links.column_names else links.column_names[0]
    com_pt = set(links.column(col_id).to_pylist())
    print("itens com artigo em pt:", len(com_pt), flush=True)
    conj_pt, conj_props = pa.array(sorted(com_pt)), pa.array(sorted(PROPS))

    fatos = collections.defaultdict(lambda: collections.defaultdict(list))
    n_decl = collections.Counter()
    femininos = {}
    for i in range(PARTES):
        arq = baixar(HF + f"wikidata-claims/resolve/main/all/part-{i:02d}-of-{PARTES}.parquet", tmp / "parte.parquet")
        t = pq.read_table(arq, columns=["id", "property", "datavalue", "datavalue_type", "rank"])
        # P2521 (forma feminina) vale para qualquer item: as profissões quase nunca têm artigo próprio
        fem = t.filter(pc.equal(t["property"], "P2521"))
        for r in fem.to_pylist():
            v = valor(r["datavalue"], r["datavalue_type"])
            if v and r["rank"] != "deprecated":
                femininos.setdefault(r["id"], v)
        mask = pc.is_in(t["id"], value_set=conj_pt)
        t = t.filter(mask)
        for k, c in collections.Counter(t.column("id").to_pylist()).items():
            n_decl[k] += c
        t = t.filter(pc.is_in(t["property"], value_set=conj_props))
        for r in t.to_pylist():
            if r["rank"] == "deprecated":
                continue
            v = valor(r["datavalue"], r["datavalue_type"])
            if v is None:
                continue
            lista = fatos[r["id"]][r["property"]]
            entrada = (v, r["rank"] == "preferred")
            if entrada not in lista and len(lista) < 6:
                lista.append(entrada)
        os.remove(arq)
        print(f"parte {i + 1}/{PARTES}: {len(fatos)} itens", flush=True)

    # classe de cada item
    alvo = {}
    for q, props in fatos.items():
        tipos = {v for v, _ in props.get("P31", [])}
        for nome, cls in CLASSES.items():
            if tipos & cls:
                alvo[q] = nome
                break
    print("itens nas classes:", len(alvo), flush=True)

    # nomes e descrições em português (dos itens e dos valores)
    precisa = set(alvo)
    for q in alvo:
        for p, vals in fatos[q].items():
            for v, _ in vals:
                if isinstance(v, str) and v[:1] == "Q" and v[1:].isdigit():
                    precisa.add(v)
    # Nomes: pt, depois pt-br, depois "mul". Desde 2024 o Wikidata guarda o nome de muita gente famosa só em
    # "mul" (multilíngue): só com pt, Albert Einstein, Shakespeare, Da Vinci e Darwin ficavam sem nome e de fora
    # (achado na conversa de 15/12/2026). Descrições: pt, depois pt-br.
    rot = {}
    for nome, idiomas in (("labels", ("pt", "pt-br", "mul")), ("descriptions", ("pt", "pt-br"))):
        rot[nome] = {}
        for idioma in idiomas:
            arq = baixar(HF + f"wikidata-{nome}/resolve/main/{idioma}/part-0-of-1.parquet", tmp / f"{nome}.parquet")
            t = pq.read_table(arq)
            print("colunas", nome, idioma, t.column_names, flush=True)
            cid = "id" if "id" in t.column_names else t.column_names[0]
            cval = "value" if "value" in t.column_names else t.column_names[-1]
            t = t.filter(pc.is_in(t[cid], value_set=pa.array(list(precisa))))
            antes = len(rot[nome])
            for q, v in zip(t.column(cid).to_pylist(), t.column(cval).to_pylist()):
                rot[nome].setdefault(q, v)
            print(f"  {nome} {idioma}: +{len(rot[nome]) - antes}", flush=True)
            os.remove(arq)

    entidades = []
    for q, classe in alvo.items():
        nome = rot["labels"].get(q)
        if not nome:
            continue
        fs = {}
        for p, vals in fatos[q].items():
            if p == "P31":
                continue
            vals = sorted(vals, key=lambda x: not x[1])  # preferidos primeiro
            out = []
            for v, _ in vals:
                if p == "P21":
                    v = {"Q6581072": "f", "Q1052281": "f", "Q6581097": "m", "Q2449503": "m"}.get(v)
                    if v:
                        out.append({"v": v})
                elif isinstance(v, str) and v[:1] == "Q" and v[1:].isdigit():
                    if v in rot["labels"]:
                        item = {"v": rot["labels"][v]}
                        if v in femininos:
                            item["f"] = femininos[v]
                        out.append(item)
                else:
                    out.append({"v": v})
            if out:
                fs[p] = out[:4]
        entidades.append({"qid": q, "classe": classe, "nome": nome, "descricao": rot["descriptions"].get(q, ""),
                          "declaracoes": n_decl[q], "fatos": fs})
    entidades.sort(key=lambda e: -e["declaracoes"])
    dados = {"origem": "Wikidata (CC0 1.0), cópia em parquet permutans/wikidata-* no Hugging Face",
             "data": time.strftime("%Y-%m-%d"), "entidades": entidades}
    with gzip.open(saida, "wt", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    print("entidades:", len(entidades), collections.Counter(e["classe"] for e in entidades), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
