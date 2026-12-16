"""Named-entity recognition for reviews.

Default engine is a transparent gazetteer + pattern matcher (brands, Bhubaneswar
localities, prices) that needs no download. If GEOMARKET_NER=spacy and the
`en_core_web_sm` model is installed, spaCy entities are added. GLiNER can be
plugged in the same way for zero-shot labels.
"""
from __future__ import annotations

import os
import re

from core.config import QSR_BRANDS

LOCALITIES = [
    "saheed nagar", "jaydev vihar", "patia", "infocity", "chandrasekharpur", "nayapalli", "khandagiri",
    "rasulgarh", "old town", "master canteen", "kharvel nagar", "unit 1", "unit 4", "baramunda",
    "laxmisagar", "vani vihar", "sahid nagar", "bapuji nagar", "kalinga nagar", "acharya vihar",
]
PRICE = re.compile(r"(?:₹|rs\.?|inr)\s?\d+(?:,\d{2,3})*(?:\.\d+)?", re.I)


def _find_all(text: str, terms, label: str):
    low = text.lower()
    out = []
    for term in sorted(terms, key=len, reverse=True):
        for m in re.finditer(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])", low):
            out.append({"text": text[m.start():m.end()], "label": label, "start": m.start(), "end": m.end()})
    return out


def extract_entities(text: str, extra_businesses: list[str] | None = None, use_spacy: bool | None = None) -> list[dict]:
    ents = _find_all(text, QSR_BRANDS, "BRAND")
    ents += _find_all(text, LOCALITIES, "LOCALITY")
    if extra_businesses:
        known = {b.lower() for b in extra_businesses if isinstance(b, str) and len(b) > 3} - {e["text"].lower() for e in ents}
        ents += _find_all(text, known, "BUSINESS")
    ents += [{"text": m.group(), "label": "PRICE", "start": m.start(), "end": m.end()} for m in PRICE.finditer(text)]
    want_spacy = os.getenv("GEOMARKET_NER") == "spacy" if use_spacy is None else use_spacy
    if want_spacy:
        try:
            import spacy
            doc = spacy.load("en_core_web_sm")(text)
            ents += [{"text": e.text, "label": e.label_, "start": e.start_char, "end": e.end_char}
                     for e in doc.ents if e.label_ in {"ORG", "GPE", "FAC", "MONEY"}]
        except Exception as exc:  # model missing: say so, keep gazetteer results
            print(f"[ner] spaCy unavailable ({exc}); gazetteer only")
    # drop entities fully inside a longer one, then sort by position
    ents.sort(key=lambda e: (e["start"], -(e["end"] - e["start"])))
    kept = []
    for e in ents:
        if not any(k["start"] <= e["start"] and e["end"] <= k["end"] for k in kept):
            kept.append(e)
    return kept
