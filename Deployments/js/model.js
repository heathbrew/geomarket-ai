/**
 * Loads the models saved by Notebook/ModelTraining.ipynb (in /Models) and runs them in the browser.
 *  - qsr_suitability.onnx : ONNX model, executed with onnxruntime-web (WebAssembly, single thread)
 *  - kmeans_segments.json : scaler + centroids, evaluated in plain JavaScript
 */
const BASES = ['./Models/', '../Models/']; // deployed site copies Models next to index.html; locally it is one level up

let basePromise = null;
/** Find where the Models folder is, once, so only one probe can 404. */
function modelBase() {
  basePromise ??= (async () => {
    for (const b of BASES) {
      const r = await fetch(b + 'feature_spec.json', { method: 'HEAD' }).catch(() => null);
      if (r?.ok) return b;
    }
    throw new Error('Models folder not found (looked in ' + BASES.join(' and ') + ')');
  })();
  return basePromise;
}

async function fetchModelFile(name, kind) {
  const b = await modelBase();
  const r = await fetch(b + name);
  if (!r.ok) throw new Error(`${b + name}: HTTP ${r.status}`);
  return { value: kind === 'json' ? await r.json() : kind === 'text' ? await r.text() : await r.arrayBuffer(), base: b };
}
export const modelUrl = async (name) => { try { const b = await modelBase(); const r = await fetch(b + name, { method: 'HEAD' }); return r.ok ? b + name : null; } catch { return null; } };

export function featureVector(spec, obj) {
  return Float32Array.from(spec.features.map((f) => {
    if (f.transform === 'log1p(population_density)') return Math.log1p(obj.population_density);
    return Number(obj[f.name]);
  }));
}

export async function loadModels() {
  const out = { spec: null, session: null, segments: null, metrics: null, card: null, errors: [] };
  try {
    out.spec = (await fetchModelFile('feature_spec.json', 'json')).value;
    out.metrics = (await fetchModelFile('qsr_suitability.metrics.json', 'json')).value;
    out.card = (await fetchModelFile('MODEL_CARD.md', 'text')).value;
    out.segments = (await fetchModelFile('kmeans_segments.json', 'json')).value;
  } catch (e) { out.errors.push(`model metadata: ${e.message}`); }
  try {
    const ort = globalThis.ort;
    if (!ort) throw new Error('onnxruntime-web did not load');
    ort.env.wasm.wasmPaths = new URL('./vendor/ort/', document.baseURI).href;
    ort.env.wasm.numThreads = 1; // GitHub Pages cannot send the cross-origin-isolation headers threads need
    const { value } = await fetchModelFile(out.spec.model_file, 'bin');
    out.session = await ort.InferenceSession.create(new Uint8Array(value), { executionProviders: ['wasm'] });
  } catch (e) { out.errors.push(`ONNX model: ${e.message}`); }
  return out;
}

/** rows: array of objects with the feature fields. Returns an array of probabilities (positive class). */
export async function predict(models, rows) {
  const { spec, session } = models;
  const n = rows.length, k = spec.features.length;
  const flat = new Float32Array(n * k);
  rows.forEach((r, i) => flat.set(featureVector(spec, r), i * k));
  const res = await session.run({ [spec.input_name]: new globalThis.ort.Tensor('float32', flat, [n, k]) });
  const data = res[spec.output_name].data;
  const cols = data.length / n;
  return Array.from({ length: n }, (_, i) => data[i * cols + spec.positive_class_index]);
}

/** K-Means segment of an object with the model's feature fields: nearest centroid in standardised space. */
export function assignSegment(seg, obj) {
  const z = seg.features.map((f, i) => (Number(obj[f]) - seg.mean[i]) / seg.scale[i]);
  let best = 0, bd = Infinity;
  seg.centroids.forEach((c, j) => { const d = c.reduce((s, v, i) => s + (v - z[i]) ** 2, 0); if (d < bd) { bd = d; best = j; } });
  return { index: best, name: seg.names[best] };
}
