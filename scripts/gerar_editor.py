"""Gera os arquivos de preços do Editor de planta 3D (um por estado) a partir das tabelas do SINAPI.

Entrada: as 3 tabelas normalizadas do mês (composições, analítico e insumos, com os 27 estados).
Saída:   editor/UF-AAAA-MM.js e .json (27 arquivos cada), editor/indice.js e indice.json, e editor/avisos-AAAA-MM.txt.

Uso: python gerar_editor.py PASTA_DAS_TABELAS AAAA-MM PASTA_DE_SAIDA [codigos.json]
"""
import json, re, sys, os

UFS = ["AC","AL","AM","AP","BA","CE","DF","ES","GO","MA","MG","MS","MT","PA","PB","PE","PI","PR","RJ","RN","RO","RR","RS","SC","SE","SP","TO"]
CAP = {"AC":"Rio Branco","AL":"Maceió","AM":"Manaus","AP":"Macapá","BA":"Salvador","CE":"Fortaleza","DF":"Brasília","ES":"Vitória","GO":"Goiânia","MA":"São Luís","MG":"Belo Horizonte","MS":"Campo Grande","MT":"Cuiabá","PA":"Belém","PB":"João Pessoa","PE":"Recife","PI":"Teresina","PR":"Curitiba","RJ":"Rio de Janeiro","RN":"Natal","RO":"Porto Velho","RR":"Boa Vista","RS":"Porto Alegre","SC":"Florianópolis","SE":"Aracaju","SP":"São Paulo","TO":"Palmas"}
NOME = {"AC":"Acre","AL":"Alagoas","AM":"Amazonas","AP":"Amapá","BA":"Bahia","CE":"Ceará","DF":"Distrito Federal","ES":"Espírito Santo","GO":"Goiás","MA":"Maranhão","MG":"Minas Gerais","MS":"Mato Grosso do Sul","MT":"Mato Grosso","PA":"Pará","PB":"Paraíba","PE":"Pernambuco","PI":"Piauí","PR":"Paraná","RJ":"Rio de Janeiro","RN":"Rio Grande do Norte","RO":"Rondônia","RR":"Roraima","RS":"Rio Grande do Sul","SC":"Santa Catarina","SE":"Sergipe","SP":"São Paulo","TO":"Tocantins"}
UNI = {"M2":"m²","M3":"m³","M":"m","UN":"un","KG":"kg","M3XKM":"m³×km","H":"h","L":"l","T":"t"}
MESN = ["janeiro","fevereiro","março","abril","maio","junho","julho","agosto","setembro","outubro","novembro","dezembro"]
# Jornada de trabalho por semana que a tabela da Caixa usa, a partir do mês de referência.
# A Emenda Constitucional 141/2026 baixa a jornada para 42 h (16/12/2026) e 40 h (16/12/2027),
# e a Caixa disse que refaz os encargos a partir da referência de janeiro de 2027.
# Quando a Caixa publicar, confira nas notas da tabela e corrija aqui se for diferente.
JORNADA = [("2028-01", 40), ("2027-01", 42)]

def jornada_de(mes):
    for m, h in JORNADA:
        if mes >= m: return h
    return 44

ENC = "COM ENCARGOS COMPLEMENTARES"
REG = "SD"  # sem desoneração

def nm(d):
    d = re.sub(r"\s+", " ", d or "").strip()
    return d if len(d) <= 150 else d[:148] + "…"

def carregar(pasta, mes):
    C = {c["codigo"]: c for c in json.load(open(os.path.join(pasta, f"sinapi-composicoes-{mes}.json"), encoding="utf-8"))}
    A = json.load(open(os.path.join(pasta, f"sinapi-analitico-{mes}.json"), encoding="utf-8"))
    I = json.load(open(os.path.join(pasta, f"sinapi-insumos-{mes}.json"), encoding="utf-8"))
    return C, A, I

def gerar_uf(uf, mes, codigos, C, A, I, prof0):
    # Sem preço coletado no estado, a Caixa usa o preço de São Paulo (preço atribuído).
    def pc(c):  # preço de composição
        x = C.get(c); return (x["custos"][REG].get(uf) or x["custos"][REG].get("SP") or 0.0) if x else 0.0
    def pi(c):  # preço de insumo
        x = I.get(c); return (x["precos"][REG].get(uf) or x["precos"][REG].get("SP") or 0.0) if x else 0.0
    def preco(it): return pc(it["codigo"]) if it["tipo"] == "COMPOSIÇÃO" else pi(it["codigo"])
    def cls(it):
        if it["tipo"] == "COMPOSIÇÃO":
            if ENC in it["descricao"]: return "o"
            if it["unidade"] in ("CHP", "CHI"): return "e"
            return "c"
        if re.match(r"LOCA[CÇ][AÃ]O", it["descricao"]): return "e"
        return "m"
    PROF = list(prof0); PRC = {}
    SIN, SPL, MATL, INS, CMP, DSC, HRS = {}, {}, {}, {}, {}, {}, {}
    aviso = []
    sem_p = []
    def walk(code, mult, acc, mats, hrs, pilha):
        for it in A.get(code, []):
            q = mult * it["coef"]; c = it["codigo"]; k = cls(it)
            if k == "o":
                p = pc(c); acc["mo"] += q * p
                nome = re.sub(r"\s*COM ENCARGOS COMPLEMENTARES.*", "", it["descricao"]).strip()
                if nome not in PROF: PROF.append(nome)
                PRC[nome] = p; i = PROF.index(nome); hrs[i] = hrs.get(i, 0) + q
            elif k == "c" and c in A and c not in pilha:
                walk(c, q, acc, mats, hrs, pilha | {c})
            elif k in ("e", "c"):
                acc["eq"] += q * preco(it)
            else:
                p = pi(c); acc["mat"] += q * p
                e = mats.setdefault(c, [0, it, p]); e[0] += q
    for k in codigos:
        x = C[k]; p = x["custos"][REG].get(uf) or 0.0
        if p <= 0: sem_p.append(k)
        SIN[k] = [UNI.get(x["unidade"], x["unidade"].lower()), round(p, 2), nm(x["descricao"]) if len(x["descricao"]) <= 400 else x["descricao"]]
        SIN[k][2] = re.sub(r"\s+", " ", x["descricao"]).strip()
        acc = {"mo": 0.0, "mat": 0.0, "eq": 0.0}; mats = {}; hrs = {}
        walk(k, 1.0, acc, mats, hrs, {k})
        T = sum(acc.values())
        SPL[k] = [round(acc["mo"] / T, 4), round(acc["mat"] / T, 4)] if T > 0 else [0, 0]
        if p > 0 and T > 0 and abs(T / p - 1) > 0.03: aviso.append(f"{k}: analítico soma {T:.2f}, tabela {p:.2f} ({uf})")
        MATL[k] = [[ic, round(q, 6)] for ic, (q, it, pp) in mats.items() if q > 0]
        for ic, (q, it, pp) in mats.items():
            INS[ic] = [nm(it["descricao"]), it["unidade"], round(pp, 2)]
        CMP[k] = [[it["codigo"], it["coef"]] for it in A.get(k, [])]
        for it in A.get(k, []):
            DSC[it["codigo"]] = [nm(it["descricao"]), it["unidade"], round(preco(it), 2), cls(it)]
        HRS[k] = [[i, round(h, 5)] for i, h in sorted(hrs.items()) if h > 0]
    meta = {"fonte": "SINAPI", "uf": uf, "estado": NOME[uf], "cidade": CAP[uf], "mes": mes, "des": False,
            "jornada": jornada_de(mes), "div": jornada_de(mes) * 5, "enc": None, "ana": mes, "formato": 1}
    d = {"meta": meta, "SIN": SIN, "SPL": SPL, "MATL": MATL, "INS": INS, "CMP": CMP, "DSC": DSC, "HRS": HRS,
         "PROF": [[n, round(PRC.get(n, 0), 2)] for n in PROF]}
    return d, aviso, PROF, sem_p

def texto(d):
    m = d["meta"]; y, mm = m["mes"].split("-")
    head = (f"/* Preços do SINAPI (Caixa) usados pelo Editor de planta 3D. {m['cidade']} ({m['uf']}), "
            f"{MESN[int(mm)-1]} de {y}, sem desoneração. Arquivo gerado; não editar à mão. */\n")
    return head + "window.SINAPI_DATA=" + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n"

def texto_json(d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n"

def meses_na_pasta(saida):
    """Meses que têm os 27 estados na pasta, do mais velho ao mais novo."""
    achados = {}
    for f in os.listdir(saida):
        m = re.match(r"([A-Z]{2})-(\d{4}-\d{2})\.js$", f)
        if m: achados.setdefault(m.group(2), set()).add(m.group(1))
    return sorted(m for m, u in achados.items() if len(u) == len(UFS))

def indice(saida):
    """indice.js e indice.json: o mês mais novo (o editor usa ele) e a lista dos meses guardados (para comparar)."""
    ms = meses_na_pasta(saida)
    if not ms: return
    ind = {"mes": ms[-1], "meses": [[m, jornada_de(m)] for m in ms], "ufs": [[u, NOME[u], CAP[u]] for u in UFS],
           "arquivo": "{uf}-" + ms[-1] + ".js", "modelo": "{uf}-{mes}.js"}
    js_str = json.dumps(ind, ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(saida, "indice.js"), "w", encoding="utf-8").write(
        "/* Meses do SINAPI disponíveis para o Editor de planta 3D; o último é o que ele usa. Arquivo gerado. */\nwindow.SINAPI_INDICE="
        + js_str + ";\n")
    open(os.path.join(saida, "indice.json"), "w", encoding="utf-8").write(js_str + "\n")

def aplicar_proprias(C, A, I, arquivo):
    """Acrescenta as composições próprias (scripts/proprias.json) às tabelas do mês, como se fossem da Caixa:
    o analítico vem dos coeficientes do arquivo e o preço de cada estado é a soma coeficiente × preço
    da mão de obra e dos insumos daquele estado (sem preço no estado, o de São Paulo, como a Caixa faz).
    Devolve os códigos acrescentados e os avisos (item que não existe no mês ou sem preço)."""
    if not arquivo or not os.path.exists(arquivo):
        return [], []
    cfg = json.load(open(arquivo, encoding="utf-8"))
    codigos, avisos = [], []
    for k, cp in cfg.get("composicoes", {}).items():
        itens, falta = [], []
        for it in cp["itens"]:
            c = it["codigo"]
            x = C.get(c) if it["tipo"] == "COMPOSIÇÃO" else I.get(c)
            if not x:
                falta.append(c)
                continue
            itens.append({"tipo": it["tipo"], "codigo": c, "descricao": x["descricao"], "unidade": x["unidade"], "coef": it["coef"]})
        if falta:
            avisos.append(f"{k}: {', '.join(falta)} não existe(m) na tabela do mês; composição própria não gerada")
            continue
        custos = {}
        for uf in UFS:
            t = 0.0
            for it in itens:
                if it["tipo"] == "COMPOSIÇÃO":
                    pr = C[it["codigo"]]["custos"][REG]
                else:
                    pr = I[it["codigo"]]["precos"][REG]
                p = pr.get(uf) or pr.get("SP") or 0.0
                if p <= 0:
                    avisos.append(f"{k}: {it['codigo']} sem preço em {uf} nem em SP")
                t += it["coef"] * p
            custos[uf] = round(t, 2)
        C[k] = {"codigo": k, "descricao": cp["descricao"], "unidade": cp["unidade"], "custos": {REG: custos}}
        A[k] = itens
        codigos.append(k)
    return codigos, avisos

def main(pasta, mes, saida, codigos_json=None, exigir_todos=True):
    C, A, I = carregar(pasta, mes)
    proprias, av_prop = aplicar_proprias(C, A, I, os.path.join(os.path.dirname(os.path.abspath(__file__)), "proprias.json"))
    codigos_json = codigos_json or os.path.join(os.path.dirname(os.path.abspath(__file__)), "codigos.json")
    cfg = json.load(open(codigos_json, encoding="utf-8"))
    codigos = [c for c in cfg["codigos"] if c in C] + [c for c in proprias if c not in cfg["codigos"]]
    faltam = [c for c in cfg["codigos"] if c not in C]
    if faltam and exigir_todos:
        raise SystemExit(
            f"Erro: {len(faltam)} código(s) de codigos.json não existem na tabela da Caixa de {mes}: "
            + ", ".join(faltam)
        )
    os.makedirs(saida, exist_ok=True)
    avisos = [f"{c} não existe na tabela de {mes}" for c in faltam] + av_prop
    sem_preco = {}
    for uf in UFS:
        d, av, _, sp = gerar_uf(uf, mes, codigos, C, A, I, [])
        avisos += av
        for c in sp:
            sem_preco.setdefault(c, []).append(uf)
        open(os.path.join(saida, f"{uf}-{mes}.js"), "w", encoding="utf-8").write(texto(d))
        open(os.path.join(saida, f"{uf}-{mes}.json"), "w", encoding="utf-8").write(texto_json(d))
    for c, ufs_sp in sem_preco.items():
        if len(ufs_sp) == len(UFS):
            avisos.append(f"{c} sem preço em todos os {len(UFS)} estados")
        else:
            avisos.append(f"{c} sem preço em {len(ufs_sp)} estado(s): {', '.join(ufs_sp)}")
    indice(saida)
    open(os.path.join(saida, f"avisos-{mes}.txt"), "w", encoding="utf-8").write("\n".join(avisos) + "\n")
    print(f"{len(UFS)} arquivos de {mes} (.js e .json) em {saida}; {len(codigos)} serviços; {len(avisos)} avisos")
    return avisos

if __name__ == "__main__":
    main(*sys.argv[1:5])
