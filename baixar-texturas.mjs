import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

const API_BASE = "https://api.polyhaven.com";
const HEADERS = { "User-Agent": "Planta3D-TextureFetcher/1.0" };
const OUT_DIR = path.resolve("texturas");
const DRY_RUN = process.argv.includes("--dry-run");

// Se quiser trocar alguma escolha manualmente depois de ver os links, preencha o slug aqui:
const OVERRIDES = {
  // madeira: "wood_floor_deck",
};

// Termos penalizados para priorizar texturas limpas, neutras e com boa repetição (tiling)
const PENALIDADES_GLOBAIS = [
  "dirty", "dirt", "damaged", "damage", "broken", "cracked", "crack",
  "moss", "mossy", "wet", "puddle", "mud", "muddy", "snow", "ice",
  "leaves", "debris", "rust", "rusty", "burnt", "charred", "rotten",
  "stained", "stain", "graffiti", "worn", "weathered", "old", "rough_0",
  "peeling", "mold", "algae", "gravel", "rubble", "ruined", "trash",
];

const CRITERIOS = [
  {
    chave: "madeira",
    descricao: "piso de tábuas de madeira, tom médio",
    obrigatorio: ["plank", "planks", "floor", "laminate", "parquet"],
    exigirTambem: ["wood", "wooden", "oak", "pine", "walnut", "laminate"],
    preferir: ["wood_floor", "planks", "clean", "smooth", "medium", "varnished", "parquet", "oak"],
    evitar: ["bark", "log", "trunk", "burned", "painted", "shutter", "fence", "plywood", "dark", "bleached"],
  },
  {
    chave: "cimentado",
    descricao: "piso de concreto liso",
    obrigatorio: ["concrete"],
    exigirTambem: ["floor", "smooth", "clean", "slab", "polished", "plain"],
    preferir: ["floor", "smooth", "clean", "polished", "light", "gray", "grey", "plain"],
    evitar: ["wall", "brick", "block", "pavement", "sidewalk", "tiles", "patterned", "raw", "rough", "asphalt"],
  },
  {
    chave: "granito",
    descricao: "granito cinza ou escuro",
    obrigatorio: ["granite"],
    exigirTambem: ["granite", "stone", "rock"],
    preferir: ["granite", "grey", "gray", "dark", "black", "polished", "smooth", "tile"],
    evitar: ["cliff", "boulder", "cobble", "cobblestone", "brick", "wall", "rough", "pink", "red"],
  },
  {
    chave: "marmore",
    descricao: "mármore branco com veios leves",
    obrigatorio: ["marble"],
    exigirTambem: ["marble"],
    preferir: ["white", "light", "clean", "polished", "smooth", "vein", "carrara"],
    evitar: ["dark", "black", "green", "red", "brown", "tiles", "checker", "mosaic"],
  },
  {
    chave: "ardosia",
    descricao: "pedra ardósia",
    obrigatorio: ["slate"],
    exigirTambem: ["slate"],
    preferir: ["floor", "tile", "tiles", "smooth", "clean", "dark", "grey", "gray", "stone"],
    evitar: ["roof", "shingle", "wall", "cliff", "rubble", "moss"],
  },
  {
    chave: "grama",
    descricao: "grama vista de cima",
    obrigatorio: ["grass", "lawn"],
    exigirTambem: ["grass", "lawn", "turf"],
    preferir: ["lawn", "short", "clean", "green", "aerial", "park", "meadow"],
    evitar: ["rock", "mud", "path", "dirt", "snow", "dry", "dead", "brown", "leaves", "sand", "paving"],
  },
  {
    chave: "telha",
    descricao: "telhado de telha cerâmica alaranjada",
    obrigatorio: ["roof"],
    exigirTambem: ["tile", "tiles", "terracotta", "clay", "ceramic"],
    preferir: ["terracotta", "clay", "orange", "red", "spanish", "ceramic", "tiles"],
    evitar: ["slate", "metal", "wood", "shingle", "grey", "gray", "black", "asphalt", "thatch"],
  },
  {
    chave: "calcada",
    descricao: "calçada de concreto",
    obrigatorio: ["sidewalk", "pavement", "paving", "concrete"],
    exigirTambem: ["sidewalk", "pavement", "slab", "slabs", "tile", "tiles", "walkway"],
    preferir: ["sidewalk", "concrete", "pavement", "clean", "light", "grey", "gray", "square"],
    evitar: ["cobble", "cobblestone", "brick", "interlocking", "asphalt", "hex", "stone", "grass"],
  },
  {
    chave: "intertravado",
    descricao: "piso intertravado de blocos de concreto",
    obrigatorio: ["paver", "pavers", "paving", "cobble", "brick", "interlocking"],
    exigirTambem: ["concrete", "block", "blocks", "paver", "pavers", "paving", "herringbone"],
    preferir: ["paver", "pavers", "interlocking", "concrete", "block", "grey", "gray", "herringbone", "clean"],
    evitar: ["wall", "asphalt", "grass", "moss", "red", "clay", "cobblestone", "sand"],
  },
  {
    chave: "reboco",
    descricao: "reboco liso e claro, de parede pintada",
    obrigatorio: ["plaster", "stucco", "paint", "painted"],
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

function getSearchTokens(slug, asset) {
  const parts = [
    slug,
    asset.name ?? "",
    ...(asset.categories ?? []),
    ...(asset.tags ?? []),
  ];
  return parts.join(" ").toLowerCase();
}

function scoreAsset(slug, asset, criterio) {
  const texto = getSearchTokens(slug, asset);
  const temObrigatorio = criterio.obrigatorio.some((t) => texto.includes(t));
  const temSecundario = criterio.exigirTambem.some((t) => texto.includes(t));
  if (!temObrigatorio || !temSecundario) return -Infinity;

  let score = 0;

  for (const termo of criterio.preferir) {
    if (texto.includes(termo)) score += 12;
  }
  for (const termo of criterio.evitar) {
    if (texto.includes(termo)) score -= 25;
  }
  for (const termo of PENALIDADES_GLOBAIS) {
    if (texto.includes(termo)) score -= 18;
  }

  // Preferir texturas que informam dimensões físicas reais
  if (Array.isArray(asset.dimensions) && asset.dimensions.length >= 2) {
    score += 5;
  }

  // Leve desempate por popularidade (costuma correlacionar com bom tiling)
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
      console.warn(`[AVISO] Nenhuma textura com 1k JPG (Diffuse + nor_gl + Rough) encontrada para "${criterio.chave}".`);
      continue;
    }

    const { slug, asset, maps } = escolhido;
    usados.add(slug);

    // No Poly Haven, `dimensions` de texturas vem em centímetros [largura, altura] (ex: [200, 200] = 2x2 m).
    const dims = Array.isArray(asset.dimensions) ? asset.dimensions : null;
    const tamanhoCm = dims
      ? { largura_cm: Math.round(dims[0]), altura_cm: Math.round(dims[1]) }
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
