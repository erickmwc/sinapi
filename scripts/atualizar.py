"""Rotina do SINAPI para o Editor de planta 3D.

1. Procura o mês mais novo do SINAPI:
   a) um zip (ou planilha) da Caixa na pasta caixa/ deste repositório;
   b) as tabelas que um robô público já tira do zip da Caixa todo mês
      (github.com/engmiltonjose/miltonjose-sinapi), para quando ninguém subiu o zip.
2. Se esse mês ainda não foi publicado, gera os 27 arquivos do editor (um por estado)
   e grava na pasta de publicação (o ramo "editor" do repositório).
3. Guarda também os meses anteriores (até 6 no total), para o editor comparar
   o orçamento antes e depois de uma mudança, como a jornada de 42 h em janeiro de 2027.

Uso: python atualizar.py PASTA_DE_PUBLICACAO [--forcar]
"""
import json, os, re, shutil, sys, tempfile, urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))
import gerar_editor

ESPELHO = "https://raw.githubusercontent.com/engmiltonjose/miltonjose-sinapi/main/dados/"
MESES_GUARDADOS = 6
MAX_AVISOS = 20

def baixar(url, destino=None):
    req = urllib.request.Request(url, headers={"User-Agent": "rotina-sinapi-editor"})
    with urllib.request.urlopen(req, timeout=300) as r:
        dado = r.read()
    if destino: Path(destino).write_bytes(dado)
    return dado

def mes_publicado(pub):
    f = Path(pub) / "editor" / "indice.js"
    if not f.exists(): return ""
    m = re.search(r'"mes":"(\d{4}-\d{2})"', f.read_text(encoding="utf-8"))
    return m.group(1) if m else ""

def zips_locais():
    achados = []
    for f in sorted((RAIZ / "caixa").glob("*")) if (RAIZ / "caixa").exists() else []:
        if f.suffix.lower() not in (".zip", ".xlsx"): continue
        m = re.search(r"(20\d\d)[_-](\d\d)", f.name)
        if m:
            ret = re.search(r"Retificacao(\d+)", f.name, re.I)
            achados.append((f"{m.group(1)}-{m.group(2)}", int(ret.group(1)) if ret else 0, f))
    return sorted(achados)

def mes_espelho():
    try:
        man = json.loads(baixar(ESPELHO + "manifesto.json"))
        return man.get("mais_recente", ""), man
    except Exception as e:
        print("Não consegui ler o robô público:", e)
        return "", None

def gerar_mes(alvo, destino, locais, m_local, exigir_todos=True):
    """Gera os 27 arquivos de um mês, do zip da Caixa (se for o mês dele) ou do robô público."""
    with tempfile.TemporaryDirectory() as tmp:
        if m_local == alvo:
            import caixa_para_tabelas
            fonte = f"zip da Caixa {locais[-1][2].name}"
            mes = caixa_para_tabelas.converter(str(locais[-1][2]), tmp)
        else:
            fonte = "tabelas do robô público engmiltonjose/miltonjose-sinapi, tiradas do zip da Caixa"
            for t in ("composicoes", "analitico", "insumos"):
                baixar(f"{ESPELHO}sinapi-{t}-{alvo}.json", os.path.join(tmp, f"sinapi-{t}-{alvo}.json"))
            mes = alvo
        avisos = gerar_editor.main(tmp, mes, str(destino), str(AQUI / "codigos.json"), exigir_todos=exigir_todos)
    if len(avisos) > MAX_AVISOS:
        for f in destino.glob(f"*-{mes}.js"): f.unlink()
        gerar_editor.indice(str(destino))
        raise SystemExit(f"{len(avisos)} avisos ao gerar {mes}; não publiquei. Veja editor/avisos-{mes}.txt.")
    return mes, fonte

def main(pub, forcar=False):
    pub = Path(pub); destino = pub / "editor"; destino.mkdir(parents=True, exist_ok=True)
    atual = mes_publicado(pub)
    print("Publicado hoje:", atual or "nada")
    locais = zips_locais()
    m_local = locais[-1][0] if locais else ""
    m_esp, man = mes_espelho()
    print("Zip na pasta caixa/:", m_local or "nenhum", "| robô público:", m_esp or "fora do ar")
    alvo = max(m_local, m_esp)
    if not alvo:
        raise SystemExit("Nenhuma fonte do SINAPI disponível.")
    mudou = False
    if alvo > atual or forcar:
        mes, fonte = gerar_mes(alvo, destino, locais, m_local, exigir_todos=True)
        (destino / "fonte.txt").write_text(f"{mes}: {fonte}\n", encoding="utf-8")
        print(f"Publicado {mes} ({fonte}).")
        mudou = True
    # Meses anteriores, para o editor comparar antes e depois (por exemplo, a jornada nova em janeiro de 2027).
    if man:
        ja = set(gerar_editor.meses_na_pasta(str(destino)))
        velhos = sorted({b["data"] for b in man.get("bases", []) if b.get("data", "") < alvo and b.get("validacao_passou", True)})
        for m in velhos[-(MESES_GUARDADOS - 1):]:
            if m in ja and not forcar: continue
            try:
                gerar_mes(m, destino, [], "", exigir_todos=False); print(f"Guardado {m} para comparação."); mudou = True
            except (Exception, SystemExit) as e:
                print(f"Não consegui guardar {m}:", e)
    meses = gerar_editor.meses_na_pasta(str(destino))
    for velho in meses[:-MESES_GUARDADOS]:
        for f in destino.glob(f"*-{velho}.*"): f.unlink()
        mudou = True
    gerar_editor.indice(str(destino))
    if (destino / "avisos.txt").exists(): (destino / "avisos.txt").unlink(); mudou = True
    if not mudou: print("Nada novo.")
    return mudou

if __name__ == "__main__":
    main(sys.argv[1], "--forcar" in sys.argv)
