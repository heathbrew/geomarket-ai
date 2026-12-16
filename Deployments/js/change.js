/**
 * Bi-temporal change detection in the browser (port of models/computer_vision/change_detection.py).
 * Inputs are RGBA pixel arrays of equal size. Classical differencing: shadows and season cause false positives.
 */
function gray(rgba, w, h) {
  const g = new Float32Array(w * h);
  let max = 0;
  for (let i = 0; i < w * h; i++) {
    const v = (rgba[i * 4] + rgba[i * 4 + 1] + rgba[i * 4 + 2]) / 3;
    g[i] = v;
    if (v > max) max = v;
  }
  if (max > 1) for (let i = 0; i < g.length; i++) g[i] /= max;
  return g;
}

function gaussianBlur(src, w, h, sigma) {
  if (sigma <= 0) return Float32Array.from(src);
  const r = Math.ceil(4 * sigma);
  const k = [];
  let sum = 0;
  for (let i = -r; i <= r; i++) { const v = Math.exp(-(i * i) / (2 * sigma * sigma)); k.push(v); sum += v; }
  for (let i = 0; i < k.length; i++) k[i] /= sum;
  const tmp = new Float32Array(w * h);
  const out = new Float32Array(w * h);
  const clampi = (v, n) => (v < 0 ? 0 : v >= n ? n - 1 : v);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let s = 0;
    for (let i = -r; i <= r; i++) s += k[i + r] * src[y * w + clampi(x + i, w)];
    tmp[y * w + x] = s;
  }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let s = 0;
    for (let i = -r; i <= r; i++) s += k[i + r] * tmp[clampi(y + i, h) * w + x];
    out[y * w + x] = s;
  }
  return out;
}

const CROSS = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]];
function morph(mask, w, h, erode) {
  const out = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let all = 1, any = 0;
    for (const [dx, dy] of CROSS) {
      const xx = x + dx, yy = y + dy;
      const v = xx >= 0 && yy >= 0 && xx < w && yy < h ? mask[yy * w + xx] : 0;
      all &= v; any |= v;
    }
    out[y * w + x] = erode ? all : any;
  }
  return out;
}

export function detectChanges(before, after, w, h, { threshold = 0.2, minAreaPx = 25, blur = 1 } = {}) {
  const a = gray(before, w, h);
  const b = gray(after, w, h);
  let ma = 0, mb = 0;
  for (let i = 0; i < a.length; i++) { ma += a[i]; mb += b[i]; }
  const shift = ma / a.length - mb / b.length;
  for (let i = 0; i < b.length; i++) b[i] += shift; // match brightness: uniform exposure shifts are not changes
  const ga = gaussianBlur(a, w, h, blur);
  const gb = gaussianBlur(b, w, h, blur);
  const diff = new Float32Array(w * h);
  let mask = new Uint8Array(w * h);
  for (let i = 0; i < diff.length; i++) { diff[i] = Math.abs(ga[i] - gb[i]); mask[i] = diff[i] > threshold ? 1 : 0; }
  mask = morph(morph(mask, w, h, true), w, h, false); // opening removes isolated pixels
  let changed = 0;
  const label = new Int32Array(w * h);
  const regions = [];
  let next = 0;
  for (let i = 0; i < mask.length; i++) {
    changed += mask[i];
    if (!mask[i] || label[i]) continue;
    next++;
    const stack = [i];
    label[i] = next;
    let area = 0, sumDiff = 0, x0 = w, y0 = h, x1 = 0, y1 = 0;
    while (stack.length) {
      const p = stack.pop();
      const x = p % w, y = (p / w) | 0;
      area++; sumDiff += diff[p];
      if (x < x0) x0 = x; if (x + 1 > x1) x1 = x + 1; if (y < y0) y0 = y; if (y + 1 > y1) y1 = y + 1;
      for (const [dx, dy] of CROSS.slice(1)) {
        const xx = x + dx, yy = y + dy;
        if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
        const q = yy * w + xx;
        if (mask[q] && !label[q]) { label[q] = next; stack.push(q); }
      }
    }
    if (area >= minAreaPx) regions.push({ bbox: [x0, y0, x1, y1], areaPx: area, meanChange: sumDiff / area });
  }
  regions.sort((p, q) => q.areaPx - p.areaPx);
  const frac = changed / mask.length;
  return { changedFraction: frac, regions, growthIndex: Math.min(1, frac * 10) };
}
