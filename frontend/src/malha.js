/* Malha do IBGE para o mapa. No programa vem do servidor local; no painel exportado, de dentro do próprio arquivo. */
const cache = new Map();

let source = async (level, states) => {
  const response = await fetch(`/api/malha?nivel=${level}&ufs=${states.join(",")}`, { credentials: "same-origin" });
  if (!response.ok) throw new Error("Malha indisponível.");
  return response.json();
};

export function setMeshSource(fn) {
  source = fn;
  cache.clear();
}

/* Anéis em inteiros com diferença do ponto anterior, como gera scripts/preparar_malhas.py. */
function ring(encoded, scale) {
  const points = [];
  let x = 0, y = 0;
  for (let index = 0; index < encoded.length; index += 2) {
    x = index === 0 ? encoded[0] : x + encoded[index];
    y = index === 0 ? encoded[1] : y + encoded[index + 1];
    points.push([x / scale, y / scale]);
  }
  return points;
}

function geojson(part) {
  return {
    type: "FeatureCollection",
    features: Object.entries(part.areas).map(([code, polygons]) => ({
      type: "Feature",
      properties: { name: code },
      geometry: { type: "MultiPolygon", coordinates: polygons.map((polygon) => polygon.map((item) => ring(item, part.escala))) },
    })),
  };
}

/* Devolve { key, geo, nomes } e guarda para não refazer a cada desenho. */
export function loadMesh(level, states) {
  const sorted = [...new Set(states)].sort();
  const key = `br-${level}-${level === "uf" ? "todos" : sorted.join("-")}`;
  if (!cache.has(key)) {
    cache.set(key, source(level, sorted).then((part) => {
      const geo = geojson(part);
      // Latitude media da regiao: corrige a largura do desenho (no Sul o grau de longitude e mais curto).
      const starts = geo.features.map((feature) => feature.geometry.coordinates[0]?.[0]?.[0]?.[1]).filter(Number.isFinite);
      const lat = starts.length ? starts.reduce((sum, value) => sum + value, 0) / starts.length : -15;
      return { key, geo, lat, nomes: part.nomes || {} };
    }).catch((error) => {
      cache.delete(key);
      throw error;
    }));
  }
  return cache.get(key);
}
