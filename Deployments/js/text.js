/** Port of models/nlp/sentiment.py and ner.py: transparent word-list sentiment, aspects and entity matching. */
import { clamp } from './geo.js';

const POS = new Set(['great','good','excellent','delicious','tasty','fresh','friendly','quick','fast','clean','comfortable','lovely','love','loved','amazing','awesome','best','reasonable','cheap','value','polite','easy','convenient','plenty','nice','perfect','worth','filling']);
const NEG = new Set(['bad','terrible','awful','poor','slow','rude','dirty','cold','stale','bland','oily','expensive','overpriced','disappointing','disappointed','worst','noisy','crowded','unclean','uncomfortable','hard','difficult','nightmare','stuck','high','long','wait','unsafe']);
const NEGATORS = new Set(['not','no','never',"isn't","wasn't","don't","didn't",'without','hardly']);
const NEG_PHRASES = ['no parking','not worth','too expensive','too much','hard to find','long wait'];
export const ASPECTS = {
  pricing: ['price','prices','expensive','cheap','value','overpriced','cost','money','affordable'],
  quality: ['food','taste','tasty','delicious','fresh','stale','bland','burger','pizza','quality','cold','oily'],
  service: ['service','staff','waiter','rude','polite','friendly','slow','wait','quick','fast'],
  parking: ['parking','park','valet'],
  accessibility: ['reach','access','location','traffic','find','connected','road','metro','bus','entrance'],
  ambience: ['ambience','atmosphere','seating','clean','dirty','noisy','crowded','comfortable','music','decor','tables'],
};
const tokens = (t) => t.toLowerCase().match(/[a-z']+/g) ?? [];

/** Sentiment in [-1, 1]. */
export function lexiconScore(text) {
  const toks = tokens(text);
  let score = 0;
  toks.forEach((t, i) => {
    let v = POS.has(t) ? 1 : NEG.has(t) ? -1 : 0;
    if (v && i > 0 && NEGATORS.has(toks[i - 1])) v = -v;
    score += v;
  });
  const low = toks.join(' ');
  for (const ph of NEG_PHRASES) if (low.includes(ph)) score -= 1;
  return clamp(score / Math.max(2, Math.sqrt(Math.max(toks.length, 1))), -1, 1);
}

export function classifyAspects(text) {
  const set = new Set(tokens(text));
  const found = Object.entries(ASPECTS).filter(([, kws]) => kws.some((k) => set.has(k))).map(([a]) => a);
  return found.length ? found : ['other'];
}

export function analyse(text) {
  const sentiment = Math.round(lexiconScore(text) * 1e4) / 1e4;
  return { text, sentiment, label: sentiment > 0.15 ? 'positive' : sentiment < -0.15 ? 'negative' : 'neutral',
           aspects: classifyAspects(text) };
}

const QSR_BRANDS = ["mcdonald's",'mcdonalds','kfc',"domino's",'dominos','pizza hut','burger king','subway',"wendy's","haldiram's",'haldirams','pizza corner','chicking','biryani by kilo','faasos','taco bell'];
const LOCALITIES = ['saheed nagar','jaydev vihar','patia','infocity','chandrasekharpur','nayapalli','khandagiri','rasulgarh','old town','master canteen','kharvel nagar','unit 1','unit 4','baramunda','laxmisagar','vani vihar','sahid nagar','bapuji nagar','kalinga nagar','acharya vihar'];
const PRICE = /(?:₹|rs\.?|inr)\s?\d+(?:,\d{2,3})*(?:\.\d+)?/gi;
const isLetter = (c) => c !== undefined && c >= 'a' && c <= 'z';

function findAll(text, terms, label) {
  const low = text.toLowerCase();
  const out = [];
  for (const term of terms) {
    let from = 0;
    for (;;) {
      const i = low.indexOf(term, from);
      if (i < 0) break;
      const end = i + term.length;
      if (!isLetter(low[i - 1]) && !isLetter(low[end])) out.push({ text: text.slice(i, end), label, start: i, end });
      from = i + 1;
    }
  }
  return out;
}

/** Brands, localities, known businesses and prices; entities inside a longer match are dropped. */
export function extractEntities(text, businesses = []) {
  let ents = [...findAll(text, QSR_BRANDS, 'BRAND'), ...findAll(text, LOCALITIES, 'LOCALITY')];
  const have = new Set(ents.map((e) => e.text.toLowerCase()));
  const known = [...new Set(businesses.filter((b) => typeof b === 'string' && b.length > 3).map((b) => b.toLowerCase()))].filter((b) => !have.has(b));
  ents.push(...findAll(text, known, 'BUSINESS'));
  for (const m of text.matchAll(PRICE)) ents.push({ text: m[0], label: 'PRICE', start: m.index, end: m.index + m[0].length });
  ents.sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start));
  const kept = [];
  for (const e of ents) if (!kept.some((k) => k.start <= e.start && e.end <= k.end)) kept.push(e);
  return kept;
}
