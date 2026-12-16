"""Build the data-gap solution proposal (Word)."""
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).parent
doc = Document()
s = doc.sections[0]
s.page_width, s.page_height = Cm(21), Cm(29.7)
s.left_margin = s.right_margin = Cm(2.0)
s.top_margin = s.bottom_margin = Cm(2.0)
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(10.5)
st.paragraph_format.space_after = Pt(5)


def p(text, bold=False, italic=False, size=None, align=None, after=None, keep=False):
    para = doc.add_paragraph()
    r = para.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if align == "c":
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if after is not None:
        para.paragraph_format.space_after = Pt(after)
    if keep:
        para.paragraph_format.keep_with_next = True
    return para


def h1(t):
    x = p(t, bold=True, size=13, keep=True)
    x.paragraph_format.space_before = Pt(10)


def h2(t):
    x = p(t, bold=True, size=11, keep=True)
    x.paragraph_format.space_before = Pt(5)


def bullets(items):
    for t in items:
        para = doc.add_paragraph(style="List Bullet")
        para.add_run(t)
        para.paragraph_format.space_after = Pt(2)


def shade(cell, color):
    pr = cell._tc.get_or_add_tcPr()
    e = OxmlElement("w:shd")
    e.set(qn("w:val"), "clear")
    e.set(qn("w:color"), "auto")
    e.set(qn("w:fill"), color)
    pr.append(e)


def table(header, rows, widths, size=9):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold, r.font.size = True, Pt(size)
        shade(c, "DCE6F1")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(v)
            r.font.size = Pt(size)
            if i == 0:
                r.bold = True
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
        for c in row.cells:
            c.paragraphs[0].paragraph_format.space_after = Pt(1)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


# ---------------------------------------------------------------- title
p("GeoMarket AI: Proposal to Close the Data Gaps", bold=True, size=18, align="c", after=2)
p("From a working prototype to a validated market-intelligence product", italic=True, align="c", after=2)
p("Prepared 19 November 2026 · Pilot: Quick Service Restaurants, Bhubaneswar", size=9.5, align="c", after=8)

h1("1  Purpose")
p("The GeoMarket AI prototype runs end to end on real Bhubaneswar data, but four gaps keep it from being a "
  "validated product. Sentiment is switched off because no reviews are loaded. The vision models are untrained. The "
  "score is a hand-weighted index because no outlet-performance data exist. And OpenStreetMap yields only 539 points "
  "of interest and 35 competitors, against targets of 1,000 and 300 restaurant listings. This proposal sets out how "
  "to close each gap, in what order, at what risk, and which decisions are needed from you.")

h1("2  Summary of recommendation")
bullets([
    "Merge two open point-of-interest sources into OpenStreetMap, then verify a sample on the ground. This is the "
    "cheapest step and removes the weakest input first.",
    "Replace two planned training projects with existing open products: building footprints and land-cover maps "
    "instead of a trained YOLO and SegFormer. Keep the trained models for a later phase with high-resolution imagery.",
    "Build a small, hand-labelled review set from licensed or self-collected reviews, and fine-tune DistilBERT on it "
    "after warming up on public corpora.",
    "Obtain real outlet performance through one partnership with a QSR operator. This is the only route to a "
    "genuine predictive model, and it is the longest lead-time item, so start the conversation now.",
])

# ---------------------------------------------------------------- gaps
h1("3  Proposed solutions by gap")

h2("3.1  Gap A: thin point-of-interest and competitor coverage")
table(["Option", "What it adds", "Licence and cost", "Verdict"], [
    ["Foursquare Open Source Places", "Large global POI table with categories and coordinates",
     "Apache 2.0 (verify current terms); free", "Use: merge and de-duplicate"],
    ["Overture Maps places", "Merged POIs from several contributors",
     "Open licence for the places theme (verify); free", "Use: merge and de-duplicate"],
    ["Field survey of the main corridors", "Ground truth; fixes missing outlets and names",
     "Team time; can also be contributed back to OpenStreetMap", "Use: 200 to 300 outlets as a verification sample"],
    ["Google Places API", "Strong coverage and ratings",
     "Commercial; terms restrict storing and reusing results", "Only if licensed for storage"],
    ["Government licence registers (for example food-business licences)", "Authoritative operator list",
     "Availability and format unknown", "Investigate; do not assume"],
], [4.0, 4.6, 4.6, 3.8])
p("Method. Convert each source to the existing POI schema, keep source, licence and date per record, and match "
  "duplicates by name similarity within about 50 m. Report coverage as the recall of each source against the field "
  "sample, so that the improvement is measured and not assumed. Note that merging OpenStreetMap data into a "
  "database triggers ODbL share-alike obligations; keep the merged table's licence record explicit.")

h2("3.2  Gap B: no reviews, so no sentiment")
table(["Option", "What it provides", "Constraint", "Verdict"], [
    ["Client or partner feedback", "Real customer text about real outlets", "Needs a written agreement; remove reviewer names",
     "Best source if the operator partnership in 3.4 succeeds"],
    ["Own survey or intercepts", "Owned, consented, location-tagged text", "Slow; small volume; needs consent wording",
     "Use for the local test set (about 500 reviews)"],
    ["Platform exports under licence", "Volume and coverage", "Most platforms forbid scraping; some sell or license data",
     "Only through a licence or official API terms"],
    ["Public corpora for warm-up", "English and Hinglish sentiment labels",
     "Each has its own licence; some are academic or non-commercial only",
     "Use to pre-train; never as the final test"],
], [3.8, 4.4, 4.8, 4.0])
p("Method. Fine-tune DistilBERT in two steps: first on a public sentiment corpus, then on the local labelled set. "
  "Evaluate only on a held-out local set, because a model that scores well on public text can still fail on short "
  "code-mixed Odia, Hindi and English reviews. The existing lexicon engine stays as the baseline to beat. Handling of "
  "any personal data (reviewer names, profile links) must follow India's Digital Personal Data Protection Act, 2023; "
  "the safest course is to strip identifiers at ingestion.")

h2("3.3  Gap C: vision models without training data")
p("Training YOLO and SegFormer from scratch needs thousands of labelled aerial tiles that do not exist for "
  "Bhubaneswar, and free satellite imagery at 10 m cannot show individual buildings. Two existing open products solve "
  "the same business questions without training.", after=3)
table(["Need", "Existing product (instead of training)", "Licence (verify)", "Replaces"], [
    ["Building footprints and density", "Open building-footprint datasets covering South Asia",
     "Open licences (CC BY or ODbL families)", "YOLO buildings"],
    ["Land use and built-up share", "10 m global land-cover maps (ESA WorldCover, Dynamic World)",
     "CC BY 4.0", "SegFormer zones"],
    ["Infrastructure growth", "Footprint or land-cover change between two years; night-time lights as a cross-check",
     "Open", "The zero placeholder now switched off"],
], [3.4, 6.2, 3.8, 3.6])
p("Result. The score gains a real infrastructure-growth feature and a built-up share feature within a few weeks, and "
  "the change-detection code already written is used on real data. Training YOLO or SegFormer is deferred to a later "
  "phase that needs sub-metre imagery with a licence that allows model training; the overhead datasets named in the "
  "proposal (xView, SpaceNet, LoveDA) carry differing terms, several non-commercial, which must be checked before "
  "any commercial use.")

h2("3.4  Gap D: no outlet-performance target for XGBoost")
p("A predictive model needs a measured outcome for enough locations. Without it the platform should keep calling "
  "its score an index. Three routes, in order of value:", after=3)
table(["Route", "Target available", "Strength", "Limit"], [
    ["Operator partnership", "Monthly sales or transactions per outlet, anonymised",
     "Real outcome; supports MAE, RMSE and R² under spatial cross-validation",
     "Lead time; confidentiality; needs enough outlets (the more cities pooled the better)"],
    ["Survival proxy from open history", "Whether an outlet stayed open or closed over time",
     "Free; uses OpenStreetMap history", "Weak signal; closures are under-recorded"],
    ["Expert rankings", "Pairwise judgements from franchise managers on candidate cells",
     "Fast; captures local knowledge", "Subjective; small sample; learns opinion not sales"],
], [3.4, 4.4, 4.6, 4.6])
p("Method. Join outlet records to the 500 m grid, hold out whole spatial blocks for testing (already implemented), "
  "and report error against two baselines: the current weighted index and a competitor-density-only ranking. Adopt "
  "the supervised model only if it beats the index on held-out blocks. As a sample-size guide, plan for at least a "
  "few hundred outlets with outcomes before expecting a stable model; fewer than that supports ranking validation "
  "of the index, not training.")

# ---------------------------------------------------------------- plan
h1("4  Phased plan")
p("Durations are planning estimates for one developer plus part-time field help, and depend on data access.", italic=True, size=9.5)
table(["Phase", "Weeks", "Work", "Done when"], [
    ["1  Coverage", "1 to 3", "Merge two open POI sources; field-verify 200 to 300 outlets; re-run the pipeline",
     "POI and restaurant counts reported against the 1,000 and 300 targets; recall of each source measured"],
    ["2  Open vision products", "2 to 5", "Add built-up share and growth features from footprints and land cover",
     "Both features vary across cells and enter the score; effective weights shown in reports"],
    ["3  Reviews and sentiment", "3 to 8", "Collect or license reviews; hand-label about 500; fine-tune DistilBERT",
     "Macro-F1 beats the lexicon baseline on the held-out local set; sentiment feature switched back on"],
    ["4  Performance data", "Start week 1; 6 to 14", "Operator partnership or proxy labels; train XGBoost with spatial cross-validation",
     "Held-out error beats both baselines, or the index is retained and the result reported"],
    ["5  Deployment checks", "10 to 12", "Run Docker and PostGIS for real; verify MLflow logging; refresh the synopsis figures",
     "Stack starts from one command; end-to-end test passes on the deployed host"],
], [3.0, 2.2, 6.4, 5.4])

h1("5  Proposed success measures")
p("These are targets to agree, not promises; each is set against a baseline measured in the same phase.", italic=True, size=9.5)
bullets([
    "Coverage: at least 1,000 points of interest and 300 restaurant listings after merging, with measured recall "
    "against the field sample.",
    "Sentiment: macro-F1 above the lexicon baseline on at least 500 locally labelled reviews, with the confusion "
    "matrix reported.",
    "Features: infrastructure-growth and built-up share both non-constant, and reported with the evidence in every card.",
    "Prediction: lower held-out MAE than the weighted index under spatial-block cross-validation, or an explicit "
    "decision to keep the index.",
])

h1("6  Risks")
table(["Risk", "Effect", "Mitigation"], [
    ["Operator declines to share data", "No supervised model", "Run the proxy and expert-ranking routes; keep the index and label it as one"],
    ["Merged POIs are duplicated or stale", "Inflated competitor counts", "Match within 50 m; verify against the field sample; record dates"],
    ["Licence conflict (share-alike, non-commercial)", "Cannot commercialise", "Record licence per record; legal check before any paid use"],
    ["Review volume stays small", "Overfit sentiment model", "Keep lexicon baseline; report confidence; collect continuously"],
    ["Open products are coarse (10 m, annual)", "Weak growth signal", "State resolution in reports; add high-resolution imagery later"],
], [4.6, 3.8, 8.6])

h1("7  Decisions needed from you")
bullets([
    "Which operator or franchisor can we approach for outlet performance, and who owns that conversation?",
    "Is there budget for a field survey and for a licensed review source or API?",
    "Is the product commercial from the start? If so, non-commercial datasets are excluded now.",
    "Who can label 500 reviews (Odia, Hindi and English), and in what time?",
])
p("Terms and licences named here are from general knowledge and must be verified at the source before use. No cost "
  "figures are given because they depend on quotes and on choices above.", italic=True, size=9)

out = HERE / "GeoMarket-AI_Data_Gap_Proposal.docx"
doc.save(out)
print("saved", out)
