import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

const API_BASE = "https://api.polyhaven.com";
const HEADERS = { "User-Agent": "Planta3D-TextureFetcher/1.0" };
const OUT_DIR = path.resolve("texturas");
const DRY_RUN = process.argv.includes("--dry-run");

// Se quiser forçar algum slug específico depois de ver os links, preencha aqui:
const OVERRIDES = {
  // madeira: "wood_floor_deck",
};

const PENALIDADES_GLOBAIS = [
  "dirty", "dirt", "damaged", "damage", "broken", "cracked", "crack",
  "moss", "mossy", "wet", "puddle", "mud", "muddy", "snow", "ice",
  "leaves", "debris", "rust", "rusty", "burnt", "charred", "rotten",
  "stained", "stain", "graffiti", "worn", "weathered", "old",
  "peeling", "mold", "algae", "gravel", "rubble", "ruined", "trash",
];

const CRITERIOS = [
  {
    chave: "madeira",
    tituloObrigatorio: ["plank", "planks", "floor", "laminate", "parquet"],
    exigirTambem: ["wood", "wooden", "oak", "pine", "walnut", "laminate"],
    preferir: ["wood_floor", "planks", "clean", "smooth", "medium", "varnished", "parquet", "oak"],
    evitar: ["bark", "log", "trunk", "burned", "painted", "shutter", "fence", "plywood", "dark", "bleached"],
  },
  {
    chave: "cimentado",
    tituloObrigatorio: ["concrete"],
    exigirTambem: ["floor", "smooth", "clean", "slab", "polished", "plain", "pavement"],
    preferir: ["floor", "smooth", "clean", "polished", "light", "gray", "grey", "plain"],
    evitar: ["plaster", "wall", "brick", "block", "tiles", "patterned", "asphalt", "checkered"],
  },
  {
    chave: "granito",
    tituloObrigatorio: [],
    obrigatorioQualquer: ["granite"],
    exigirTambem: ["granite", "stone", "rock"],
    preferir: ["granite", "grey", "gray", "dark", "black", "polished", "smooth", "tile"],
    evitar: ["cliff", "boulder", "cobble", "cobblestone", "brick", "wall", "pink", "red"],
  },
  {
    chave: "marmore",
    tituloObrigatorio: ["marble"],
    exigirTambem: ["marble"],
    preferir: ["white", "light", "clean", "polished", "smooth", "vein", "carrara"],
    evitar: ["dark", "black", "green", "red", "brown", "tiles", "checker", "mosaic"],
  },
  {
    chave: "ardosia",
    tituloObrigatorio: [],
    obrigatorioQualquer: ["slate"],
    exigirTambem: ["slate"],
    preferir: ["floor", "tile", "tiles", "smooth", "clean", "dark", "grey", "gray", "stone"],
    evitar: ["roof", "shingle", "wall", "cliff", "rubble", "moss"],
  },
  {
    chave: "grama",
    tituloObrigatorio: ["grass", "lawn"],
    exigirTambem: ["grass", "lawn", "turf"],
    preferir: ["lawn", "short", "clean", "green", "aerial", "park", "meadow"],
    evitar: ["rock", "rocky", "terrain", "mud", "path", "dirt", "snow", "dry", "dead", "brown", "leaves", "sand", "paving"],
  },
  {
    chave: "telha",
    tituloObrigatorio: ["roof"],
    exigirTambem: ["tile", "tiles", "terracotta", "clay", "ceramic"],
    preferir: ["terracotta", "clay", "orange", "red", "spanish", "ceramic", "tiles"],
    evitar: ["slate", "metal", "wood", "shingle", "grey", "gray", "black", "asphalt", "thatch"],
  },
  {
    chave: "calcada",
    tituloObrigatorio: ["sidewalk", "pavement", "paving", "concrete"],
    exigirTambem: ["sidewalk", "pavement", "slab", "slabs", "tile", "tiles", "walkway"],
    preferir: ["sidewalk", "concrete", "pavement", "clean", "light", "grey", "gray", "square"],
    evitar: ["checkered", "cobble", "cobblestone", "brick", "interlocking", "asphalt", "hex", "grass"],
  },
  {
    chave: "intertravado",
    tituloObrigatorio: ["paver", "pavers", "paving", "brick", "interlocking"],
    exigirTambem: ["concrete", "block", "blocks", "paver", "pavers", "paving", "herringbone"],
    preferir: ["paver", "pavers", "interlocking", "concrete", "block", "grey", "gray", "herringbone", "clean"],
    evitar: ["wall", "asphalt", "grass", "moss", "red", "clay", "cobblestone", "sand", "checkered"],
  },
  {
    chave: "reboco",
    tituloObrigatorio: ["plaster", "stucco", "paint", "painted", "wall"],
    exigirTambem: ["plaster", "wall", "stucco", "white", "painted"],
    preferir: ["plaster", "white", "clean", "smooth", "light", "painted", "beige", "cream", "plain"],
    evitar: ["brick", "peeling", "damaged", "cracked", "rough", "brown", "red", "blue", "green", "yellow", "pink"],
  },
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function fetchJson(url) {
  const res = await fetch(url, { headers: HEADERS });
  if (!res.ok) throw new Error(`HTTP ${res.status} em ${url}`);
  return res.json();
}

function scoreAsset(slug, asset, criterio) {
  const titulo = `${slug} ${asset.name ?? ""}`.toLowerCase();
  const textoCompleto = [
    titulo,
    ...(asset.categories ?? []),
    ...(asset.tags ?? []),
  ].join(" ").toLowerCase();

  if (criterio.tituloObrigatorio?.length > 0) {
    const bateuTitulo = criterio.tituloObrigatorio.some((t) => titulo.includes(t));
    if (!bateuTitulo) return -Infinity;
  }

  if (criterio.obrigatorioQualquer?.length > 0) {
    const bateuGeral = criterio.obrigatorioQualquer.some((t) => textoCompleto.includes(t));
    if (!bateuGeral) return -Infinity;
  }

  const temSecundario = criterio.exigirTambem.some((t) => textoCompleto.includes(t));
  if (!temSecundario) return -Infinity;

  let score = 0;

  for (const termo of criterio.preferir) {
    if (textoCompleto.includes(termo)) score += 12;
  }
  for (const termo of criterio.evitar) {
    if (textoCompleto.includes(termo)) score -= 28;
  }
  for (const termo of PENALIDADES_GLOBAIS) {
    if (textoCompleto.includes(termo)) score -= 18;
  }

  if (Array.isArray(asset.dimensions) && asset.dimensions.length >= 2) {
    score += 5;
  }
  if (typeof asset.download_count === "number") {
    score += Math.min(8, Math.log10(asset.download_count + 1));
  }

  return score;
}

function extract1kJpgMaps(filesData) {
  const pick = (keys) => {
    for (const k of keys) {
      const url = filesData?.[k]?.["1k"]?.jpg?.url;
      if (url) return url;
    }
    return null;
  };

  const diff = pick(["Diffuse", "diff", "Albedo"]);
  const nor = pick(["nor_gl"]);
  const rough = pick(["Rough", "rough"]);

  if (!diff || !nor || !rough) return null;
  return { diff, nor, rough };
}

async function downloadFile(url, destPath) {
  const res = await fetch(url, { headers: HEADERS });
  if (!res.ok) throw new Error(`Falha ao baixar ${url}: HTTP ${res.status}`);
  const buffer = Buffer.from(await res.arrayBuffer());
  await writeFile(destPath, buffer);
}

async function main() {
  console.log("Consultando catálogo de texturas do Poly Haven...");
  const assets = await fetchJson(`${API_BASE}/assets?type=textures`);
  const entries = Object.entries(assets);
  const usados = new Set();
  const manifest = [];

  if (!DRY_RUN) {
    await mkdir(OUT_DIR, { recursive: true });
  }

  for (const criterio of CRITERIOS) {
    let candidatos;

    if (OVERRIDES[criterio.chave]) {
      const slug = OVERRIDES[criterio.chave];
      if (!assets[slug]) {
        throw new Error(`Override inválido para "${criterio.chave}": slug "${slug}" não existe.`);
      }
      candidatos = [[slug, assets[slug], 999]];
    } else {
      candidatos = entries
        .filter(([slug]) => !usados.has(slug))
        .map(([slug, asset]) => [slug, asset, scoreAsset(slug, asset, criterio)])
        .filter(([, , score]) => Number.isFinite(score))
        .sort((a, b) => b[2] - a[2])
        .slice(0, 15);
    }

    let escolhido = null;

    for (const [slug, asset] of candidatos) {
      await sleep(150);
      const filesData = await fetchJson(`${API_BASE}/files/${slug}`);
      const maps = extract1kJpgMaps(filesData);
      if (maps) {
        escolhido = { slug, asset, maps };
        break;
      }
    }

    if (!escolhido) {
      console.warn(`[AVISO] Nenhuma textura encontrada para "${criterio.chave}".`);
      continue;
    }

    const { slug, asset, maps } = escolhido;
    usados.add(slug);

    // A API do Poly Haven informa dimensions em milímetros; dividimos por 10 para salvar em cm.
    const dims = Array.isArray(asset.dimensions) ? asset.dimensions : null;
    const tamanhoCm = dims
      ? { largura_cm: Math.round(dims[0] / 10), altura_cm: Math.round(dims[1] / 10) }
      : null;

    if (!DRY_RUN) {
      await Promise.all([
        downloadFile(maps.diff, path.join(OUT_DIR, `${criterio.chave}_diff.jpg`)),
        downloadFile(maps.nor, path.join(OUT_DIR, `${criterio.chave}_nor.jpg`)),
        downloadFile(maps.rough, path.join(OUT_DIR, `${criterio.chave}_rough.jpg`)),
      ]);
    }

    manifest.push({
      chave: criterio.chave,
      slug,
      nome: asset.name ?? slug,
      link: `https://polyhaven.com/a/${slug}`,
      tamanho_cm: tamanhoCm,
    });
  }

  if (!DRY_RUN) {
    await writeFile(
      path.join(OUT_DIR, "manifest.json"),
      JSON.stringify(manifest, null, 2) + "\n",
      "utf-8"
    );

    const licenseText = [
      "As texturas desta pasta foram obtidas no Poly Haven (https://polyhaven.com).",
      "",
      "Licença: CC0 1.0 Universal (Domínio Público)",
      "https://creativecommons.org/publicdomain/zero/1.0/",
      "",
      "Você pode copiar, modificar, distribuir e usar comercialmente sem necessidade de permissão.",
      "Consulte manifest.json para a lista completa de slugs, links e dimensões originais.",
      "",
    ].join("\n");

    await writeFile(path.join(OUT_DIR, "LICENSE.txt"), licenseText, "utf-8");
  }

  console.log(`\nTexturas selecionadas (${DRY_RUN ? "MODO DRY-RUN" : "BAIXADAS"}):\n`);
  console.table(
    manifest.map((item) => ({
      chave: item.chave,
      slug: item.slug,
      nome: item.nome,
      tamanho_cm: item.tamanho_cm
        ? `${item.tamanho_cm.largura_cm} x ${item.tamanho_cm.altura_cm} cm`
        : "não informado",
      link: item.link,
    }))
  );
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
