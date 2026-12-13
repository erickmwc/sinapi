"""Lê o zip (ou a planilha) do SINAPI baixado da Caixa e grava as 3 tabelas do mês em JSON.

A Caixa publica um zip "SINAPI-AAAA-MM-formato-xlsx.zip" com a planilha "SINAPI_Referência_AAAA_MM.xlsx".
Abas usadas: CSD/CCD/CSE (preço das composições por estado), ISD/ICD/ISE (preço dos insumos por estado)
e Analítico (o que entra em cada composição). SD = sem desoneração, CD = com, SE = sem encargos.

Saída: sinapi-composicoes-AAAA-MM.json, sinapi-analitico-AAAA-MM.json e sinapi-insumos-AAAA-MM.json.
Uso: python caixa_para_tabelas.py ARQUIVO.zip|ARQUIVO.xlsx PASTA_DE_SAIDA
Devolve o mês (AAAA-MM) na última linha.
"""
import json, math, os, re, sys, tempfile, zipfile
import openpyxl

UFS = ["AC","AL","AM","AP","BA","CE","DF","ES","GO","MA","MG","MS","MT","PA","PB","PE","PI","PR","RJ","RN","RO","RR","RS","SC","SE","SP","TO"]

def codigo(v):
    """Código da célula: número, texto com zeros à esquerda ou fórmula =HYPERLINK(...; 87262)."""
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, (int, float)):
        return str(int(v)) if int(v) else None
    s = str(v).strip()
    m = re.search(r"[,;]\s*\"?(\d{1,7})\"?\s*\)\s*$", s)
    if m: return str(int(m.group(1)))
    m = re.fullmatch(r"0*(\d{1,7})(?:\.0+)?", s)
    return str(int(m.group(1))) if m and int(m.group(1)) else None

def numero(v, casas=None):
    if v is None or isinstance(v, bool): return 0.0
    if isinstance(v, (int, float)): r = float(v)
    else:
        s = str(v).strip().replace("R$", "").strip()
        if s in ("", "-", "nan"): return 0.0
        if "," in s: s = s.replace(".", "").replace(",", ".")
        try: r = float(s)
        except ValueError: return 0.0
    if math.isnan(r) or math.isinf(r): return 0.0
    return round(r, casas) if casas is not None else r

def texto(v):
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""

def cabecalho(ws, n=15):
    """Acha a linha que traz as siglas dos estados e devolve (linha, {UF: coluna})."""
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=n, values_only=True), start=1):
        col = {}
        for j, v in enumerate(row):
            s = texto(v).upper()
            if s in UFS and s not in col: col[s] = j
        if len(col) >= 20: return i, col
    raise RuntimeError(f"aba {ws.title}: não achei a linha com as siglas dos estados")

def linha_titulos(ws, palavras, n=15):
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=n, values_only=True), start=1):
        t = [texto(v).upper() for v in row]
        if all(any(p in c for c in t) for p in palavras): return i, t
    raise RuntimeError(f"aba {ws.title}: não achei o cabeçalho com {palavras}")

def aba(wb, *nomes):
    for n in nomes:
        for s in wb.sheetnames:
            if s.strip().upper() == n.upper(): return wb[s]
    raise RuntimeError(f"a planilha não tem a aba {nomes[0]} (tem: {wb.sheetnames})")

def ler_composicoes(ws):
    lin, col = cabecalho(ws)
    out = {}
    for row in ws.iter_rows(min_row=lin + 1, values_only=True):
        if len(row) < 4: continue
        c = codigo(row[1])
        if not c: continue
        out[c] = {"grupo": texto(row[0]), "descricao": texto(row[2]), "unidade": texto(row[3]),
                  "custos": {u: numero(row[j], 2) if j < len(row) else 0.0 for u, j in col.items()}}
    return out

def ler_insumos(ws):
    lin, col = cabecalho(ws)
    out = {}
    for row in ws.iter_rows(min_row=lin + 1, values_only=True):
        if len(row) < 4: continue
        c = codigo(row[1])
        if not c: continue
        out[c] = {"classif": texto(row[0]), "descricao": texto(row[2]), "unidade": texto(row[3]),
                  "precos": {u: numero(row[j], 2) if j < len(row) else 0.0 for u, j in col.items()}}
    return out

def ler_analitico(ws):
    lin, t = linha_titulos(ws, ["COEF"])
    def ach(*ps, d=None):
        for j, c in enumerate(t):
            if any(p in c for p in ps): return j
        return d
    jc, jtipo = 1, ach("TIPO", d=2)
    jitem = ach("CÓDIGO DO ITEM", "CODIGO DO ITEM", d=3)
    jdesc, jun, jcoef = ach("DESCRI", d=4), ach("UNIDADE", d=5), ach("COEF", d=6)
    jsit = ach("SITUA", d=7)
    out = {}
    for row in ws.iter_rows(min_row=lin + 1, values_only=True):
        if len(row) <= jcoef: continue
        tipo = texto(row[jtipo]).upper()
        if not tipo: continue
        comp, item = codigo(row[jc]), codigo(row[jitem])
        coef = numero(row[jcoef])
        if not comp or not item or coef == 0: continue
        out.setdefault(comp, []).append({
            "tipo": "COMPOSIÇÃO" if "COMPOS" in tipo else "INSUMO", "codigo": item,
            "descricao": texto(row[jdesc]), "unidade": texto(row[jun]), "coef": coef,
            "situacao": texto(row[jsit]) if jsit is not None and jsit < len(row) else ""})
    return out

def planilha(caminho, tmp):
    if caminho.lower().endswith(".xlsx"): return caminho
    with zipfile.ZipFile(caminho) as z:
        nomes = [n for n in z.namelist() if re.search(r"refer.*\.xlsx$", n, re.I)]
        if not nomes: raise RuntimeError(f"o zip não tem a planilha de Referência: {z.namelist()}")
        z.extract(nomes[0], tmp)
        return os.path.join(tmp, nomes[0])

def mes_de(nome):
    m = re.search(r"(20\d\d)[_-](\d\d)", os.path.basename(nome))
    if not m: raise RuntimeError(f"não achei o mês no nome {nome}")
    return f"{m.group(1)}-{m.group(2)}"

def converter(arquivo, saida):
    with tempfile.TemporaryDirectory() as tmp:
        xlsx = planilha(arquivo, tmp)
        mes = mes_de(xlsx)
        print("Lendo", os.path.basename(xlsx), flush=True)
        wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=False)
        comp = {r: ler_composicoes(aba(wb, "C" + r)) for r in ("SD", "CD", "SE")}
        ins = {r: ler_insumos(aba(wb, "I" + r)) for r in ("SD", "CD", "SE")}
        ana = ler_analitico(aba(wb, "Analítico", "Analitico"))
        wb.close()
    zero = {u: 0.0 for u in UFS}
    composicoes = [{"codigo": c, "descricao": x["descricao"], "grupo": x["grupo"], "unidade": x["unidade"],
                    "custos": {r: {**zero, **comp[r].get(c, {}).get("custos", {})} for r in comp}}
                   for c, x in comp["SD"].items()]
    insumos = {c: {"classif": x["classif"], "descricao": x["descricao"], "unidade": x["unidade"],
                   "precos": {r: {**zero, **ins[r].get(c, {}).get("precos", {})} for r in ins}}
               for c, x in ins["SD"].items()}
    os.makedirs(saida, exist_ok=True)
    for nome, dado in (("composicoes", composicoes), ("analitico", ana), ("insumos", insumos)):
        with open(os.path.join(saida, f"sinapi-{nome}-{mes}.json"), "w", encoding="utf-8") as f:
            json.dump(dado, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{mes}: {len(composicoes)} composições, {len(ana)} com analítico, {len(insumos)} insumos")
    if len(composicoes) < 5000 or len(ana) < 5000 or len(insumos) < 3000:
        raise RuntimeError("a planilha veio muito menor que o normal; confira se é o arquivo certo")
    print(mes)
    return mes

if __name__ == "__main__":
    converter(sys.argv[1], sys.argv[2])
