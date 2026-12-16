"""Build the GeoMarket AI research paper (Word), in the research-paper master template."""
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).parent
REPO = HERE.parent
M = json.loads((REPO / "Models" / "qsr_suitability.metrics.json").read_text())  # numbers come from the saved results

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin = sec.bottom_margin = Cm(2.2)
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.12

BODY, COUNTING = [], True


def count(t):
    if COUNTING:
        BODY.append(t)


def para(text="", bold=False, italic=False, align=None, size=None, counted=True, after=None, keep=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if align == "j":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif align == "c":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if keep:
        p.paragraph_format.keep_with_next = True
    if counted:
        count(text)
    return p


def h1(t):
    p = para(t, bold=True, size=13, keep=True)
    p.paragraph_format.space_before = Pt(12)


def h2(t):
    p = para(t, bold=True, italic=True, size=11, keep=True)
    p.paragraph_format.space_before = Pt(6)


def body(t):
    return para(t, align="j")


def numbered(items):
    for i, t in enumerate(items, 1):
        p = para(f"{i}. {t}", align="j", after=3)
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.first_line_indent = Cm(-0.6)


def equation(text, num):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"{text}        ({num})")
    r.italic = True
    r.font.name = "Cambria Math"
    p.paragraph_format.space_after = Pt(2)
    count(text)


def shade(cell, color):
    pr = cell._tc.get_or_add_tcPr()
    e = OxmlElement("w:shd")
    e.set(qn("w:val"), "clear")
    e.set(qn("w:color"), "auto")
    e.set(qn("w:fill"), color)
    pr.append(e)


def table(caption, header, rows, widths=None, size=9):
    c = para(caption, bold=True, size=10, keep=True, after=3)
    c.paragraph_format.space_before = Pt(6)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(h)
        r.bold, r.font.size = True, Pt(size)
        shade(cell, "DCE6F1")
        count(h)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            cells[i].paragraphs[0].add_run(str(v)).font.size = Pt(size)
            count(str(v))
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    for row in t.rows:
        for cell in row.cells:
            cell.paragraphs[0].paragraph_format.space_after = Pt(1)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(path, width_cm, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    p.paragraph_format.keep_with_next = True
    para(caption, italic=True, size=10, align="c")


f3 = lambda v: f"{v:.3f}"
f2 = lambda v: f"{v:.2f}"
sel = M["selected_held_out"]
vd = M["vs_demand_index"]
test = {r["model"].split("  <-")[0]: r for r in M["held_out_test"]}
base = {r["baseline"]: r for r in M["baselines_held_out"]}
cvt = {r["family"]: r for r in M["cv_table"]}
dem = base["hand-weighted demand index"]
assert M["selected_model"] == "logistic regression" and M["selected_params"] == {"C": 0.01}

# ======================================================================== title block
para("GeoMarket AI: Spatially Validated Site-Suitability Modelling and Competitor Clustering for Quick Service "
     "Restaurants in Bhubaneswar", bold=True, size=16, align="c", counted=False, after=4)
para("Research paper · Pilot study: Bhubaneswar, Odisha, India", italic=True, align="c", counted=False)
para("Ayushman Pranav¹ (ORCID iD: 0009-0002-7907-0724)", bold=True, align="c", counted=False, after=2)
para("¹ Post Graduate Diploma in Management (PGDM), International Management Institute (IMI) Bhubaneswar, "
     "Bhubaneswar, Odisha, India", align="c", size=10, counted=False, after=2)
para("Email: theayushmanpranav@gmail.com", align="c", size=10, counted=False)
para("Code, data, saved models and notebook: github.com/heathbrew/geomarket-ai · Live site: "
     "heathbrew.github.io/geomarket-ai. Results describe the prototype as of December 2026; none is a validated "
     "forecast of outlet sales.", italic=True, size=9.5, align="c", counted=False)

# ======================================================================== abstract
h1("Abstract")
body("Choosing where to open a restaurant outlet is costly to reverse, yet the evidence behind such decisions is scattered, "
     "rarely validated and difficult to reproduce. This study introduces GeoMarket AI, an open pipeline that ranks 500 m "
     "cells of a city, clusters competitors, and learns a site-suitability model that is deployed as a server-free web "
     "application. The data merge OpenStreetMap, Overture Maps places, WorldPop and ESA WorldCover for Bhubaneswar, India, "
     "giving 2,223 places, 1,558 cells and 149 quick service restaurant (QSR) competitors in 79 cells. The method combines "
     "place merging, density clustering, a transparent weighted index, and a logistic regression that predicts whether a cell "
     "hosts an outlet from seven demand-side variables, validated with 3 km spatial blocks and executed in the browser "
     "through ONNX. On held-out blocks the "
     "model reaches a ROC-AUC of 0.913 (95% CI 0.85 to 0.97) and finds 71% of outlet-hosting cells in its top decile, "
     "and merging Overture places raised the competitors found from 35 to 149. However, the model is not distinguishable "
     "from a hand-weighted demand index (ROC-AUC 0.898; paired difference +0.015, 95% CI -0.001 to +0.032). Thus open data "
     "supports reproducible screening, but sales data are needed to validate any ranking of sites.")
para("Keywords: site selection; spatial cross-validation; logistic regression; ONNX; DBSCAN; OpenStreetMap; Overture Maps; "
     "quick service restaurants", italic=True, size=10, counted=False)

# ======================================================================== 1 introduction
h1("1  Introduction")
body("Location is among the most consequential decisions a food-service business makes. A lease, a fit-out and a staff "
     "base are committed before the first sale, so a poorly chosen site is expensive to correct. In fast-growing Indian "
     "cities such as Bhubaneswar, commercial corridors expand faster than directories are updated, and decisions are "
     "often made on partial evidence.")
body("A siting decision needs at least five kinds of information: where competitors operate, how many people live "
     "nearby, how the land is used, how reachable the place is, and how customers feel about existing outlets. These are "
     "usually gathered separately through surveys, broker advice and ad hoc map searches, which makes the analysis slow, "
     "hard to repeat and difficult to audit. Moreover, the resulting rankings are seldom tested against data they were "
     "not built from.")
body("Open data now covers much of this need. OpenStreetMap supplies volunteered places and roads [1], WorldPop publishes "
     "gridded population estimates [2], Overture Maps merges place records from several contributors under open licences "
     "[3], and ESA WorldCover maps land cover at 10 m [4]. Retail theory, notably the Huff trade-area model [5], explains "
     "how attractiveness and distance shape patronage but presumes consumer or sales data. Ecology offers a related "
     "approach: suitability can be modelled from where a phenomenon is observed to occur [6], provided that validation "
     "respects spatial dependence [7].")
body("This study builds an open, validated and inspectable pipeline. GeoMarket AI merges four open sources, divides the city "
     "into 500 m cells, clusters competitor locations, scores each cell with an explicit weighted index, and trains a "
     "site-suitability model that predicts where QSR outlets already are. The model is tuned and tested with spatial blocks, "
     "compared with simple baselines, exported to ONNX, and executed in a static website. Every score is returned with its "
     "evidence, and the repository, notebook and saved models are public.")
body("The contributions of this paper are:")
numbered([
    "An open-data pipeline that merges OpenStreetMap and Overture places after de-duplication and builds a 1,558-cell, "
    "500 m dataset for Bhubaneswar, keeping source and licence for every record.",
    "A coverage ablation showing that the second place source raises competitors from 35 to 149 and DBSCAN clusters "
    "from 5 to 17 without changing cluster quality.",
    "A site-suitability model, a regularised logistic regression, validated with 3 km spatial blocks, which reaches a "
    "held-out ROC-AUC of 0.913 and is compared with five baselines using block-bootstrap intervals.",
    "A finding that the learned model is not distinguishable from a hand-weighted demand index, and that the hand-weighted "
    "opportunity score ranks outlet locations poorly (ROC-AUC 0.671).",
    "A reproducible deployment: a training notebook, saved ONNX model and a server-free site that runs the model in the "
    "browser with parity to the Python implementation.",
])
body("The remainder of the paper is organised as follows: Section 2 reviews related work, Section 3 describes the "
     "methodology, Section 4 reports results and analysis, and Sections 5 to 7 give the conclusion, limitations and "
     "future work.")

# ======================================================================== 2 literature review
h1("2  Literature Review")
body("Related work falls into four groups: open geographic and population data, trade-area and suitability modelling, "
     "spatially aware validation, and clustering and learning methods. Table 1 summarises representative contributions and "
     "the gap each leaves for restaurant siting.")
table("Table 1. Related work and research gaps.", ["Citation", "Summary", "Research gap"], [
    ["[1] Haklay and Weber, 2008", "Describes OpenStreetMap as a volunteered, user-generated street map.",
     "Completeness of commercial places varies by city and is rarely measured."],
    ["[2] Tatem, 2017", "Presents WorldPop open gridded population datasets.",
     "Population layers are not combined with business locations for siting."],
    ["[3] Overture Maps Foundation, 2026", "Publishes open places merged from several contributors, with per-record licences.",
     "Third-party records can be stale; accuracy for Indian cities is unreported."],
    ["[4] Zanaga et al., 2022", "Provides ESA WorldCover, a 10 m global land-cover map.",
     "Shows built-up land, not individual buildings or commercial use."],
    ["[5] Huff, 1964", "Defines a probabilistic trade-area model of attractiveness and distance.",
     "Needs consumer or sales data and has no automated pipeline."],
    ["[6] Phillips et al., 2006", "Models species suitability from presence records by maximum entropy.",
     "Not applied to retail outlets or tested against hand-built indices."],
    ["[7] Roberts et al., 2017", "Shows that random cross-validation overstates accuracy for spatial data.",
     "Rarely applied in retail-siting studies."],
    ["[8] Valavi et al., 2019", "Provides blocking strategies for spatial cross-validation.",
     "Block size and held-out intervals are seldom reported for small cities."],
    ["[9] Ester et al., 1996", "Introduces DBSCAN, density clustering that labels sparse points as noise.",
     "Rarely combined with demand and land-use features for restaurant siting."],
    ["[10] Campello et al., 2013", "Proposes HDBSCAN, hierarchical density clustering without a fixed radius.",
     "Behaviour on small, sparse place sets is seldom reported."],
    ["[11] Chen and Guestrin, 2016", "Presents XGBoost, a scalable gradient-boosted tree system.",
     "Requires validated outcome labels, which open data does not contain."],
], widths=[3.5, 6.4, 6.7], size=8.5)
body("The table shows that each ingredient of data-driven siting exists in isolation: open place, population and land-"
     "cover data, density clustering, suitability modelling and spatial validation. What is missing is an open pipeline "
     "that joins them at neighbourhood scale, tests the resulting model against simple baselines with spatially honest "
     "intervals, states which parts are measured and which are assumed, and delivers it in a form anyone can run. This "
     "study addresses this gap by assembling and evaluating such a pipeline for one city and publishing the notebook, "
     "the saved models and a server-free site.")

# ======================================================================== 3 methodology
h1("3  Proposed Methodology")
h2("3.1  Overview")
body("Figure 1 shows the workflow. Open sources are acquired, validated and aggregated onto a regular grid. Geospatial "
     "machine learning then clusters competitors and segments cells, and a transparent index scores each cell. Separately, "
     "a supervised model learns where outlets are located from demand-side features, using spatial blocks for tuning and "
     "testing. The saved model is exported to ONNX and loaded by a static site, which also receives precomputed "
     "results. Solid borders mark stages implemented and run on the real dataset, and dashed borders mark stages that "
     "await data or training.")
figure(HERE / "workflow.png", 16.4, "Fig. 1. Methodology workflow of GeoMarket AI.")
h2("3.2  Data summary")
body("The study area is a 20 km by 20 km box over Bhubaneswar, divided into 1,558 cells of 500 m. Places and roads come from "
     "OpenStreetMap through Overpass, and a second place set from the Overture Maps release of 18 November 2026. "
     "Population comes from the WorldPop 2020 1 km raster, and land cover from ESA WorldCover 2021. After merging, "
     "2,223 places remain, of which 149 are QSR competitors located in 79 cells. The classification target marks cells "
     "that contain at least one competitor, which is 5.1% of cells (see Annexure A).")
h2("3.3  Preprocessing")
body("The following steps were applied. Step 1: Overture places were filtered to confidence of at least 0.5 and open "
     "status, and categories were mapped to nine classes. Step 2: each Overture place was compared with OpenStreetMap "
     "places of the same group within 50 m, and was dropped when the names were similar, one extended the other, or either "
     "was missing; OpenStreetMap records took precedence. Step 3: places and road midpoints were assigned to cells, and counts "
     "were converted to densities per square kilometre.")
body("Step 4: population was sampled at each cell centre and divided by pixel area, and land cover was reduced to the "
     "share of each cell that is built-up. Step 5: the target was defined from competitor locations, and every "
     "competitor-derived feature was excluded from the model inputs to prevent leakage. Step 6: cells were grouped into "
     "blocks of six by six cells (3 km), and 20% of blocks, 330 cells with 17 positives, were held out as a test set that "
     "was used once. The remaining 1,228 cells with 62 positives were used for tuning with five-fold spatial "
     "cross-validation. Step 7: standardisation was fitted inside each training fold only, to avoid information leaking "
     "from validation cells.")
h2("3.4  Variables, models and algorithms")
body("The suitability model has one dependent variable and seven independent variables, defined in Table 2. The dependent "
     "variable y equals 1 when a 500 m cell contains at least one QSR competitor and 0 otherwise, and it is derived from the "
     "merged place data. The independent variables are demand-side descriptors of the cell only. Variables that describe "
     "competition, such as competitor count, competitor density and nearby competitors, are excluded from the inputs "
     "because they define y, and so are restaurant counts and the hand-weighted scores.")
table("Table 2. Variables of the site-suitability model.", ["Role", "Variable", "Definition", "Source"], [
    ["Dependent y", "outlet presence", "1 if the cell contains at least one QSR competitor (fast-food outlet or known quick-service brand), otherwise 0", "OpenStreetMap + Overture places"],
    ["Independent x1", "population density", "People per km² at the cell centre", "WorldPop 2020"],
    ["Independent x2", "commercial density", "Commercial and shopping places per km²", "OpenStreetMap + Overture"],
    ["Independent x3", "residential density", "Residential places per km²", "OpenStreetMap"],
    ["Independent x4", "road density", "Kilometres of road per km²", "OpenStreetMap"],
    ["Independent x5", "colleges and universities", "Number of colleges and universities in the cell", "OpenStreetMap + Overture"],
    ["Independent x6", "built-up share", "Fraction of the cell classed as built-up land", "ESA WorldCover 10 m"],
    ["Independent x7", "log population density", "log(1 + x1), which reduces the skew of x1", "Derived from x1"],
], widths=[2.6, 3.4, 7.0, 3.6], size=8.5)
body("In plain terms, the model does the following. For every cell it takes the seven independent variables, rescales each "
     "to zero mean and unit variance using the training data only, multiplies them by learned weights, adds an intercept, "
     "and passes the sum through the logistic function to obtain a probability between 0 and 1 that y equals 1. It therefore "
     "learns how much more likely a cell is to host a QSR outlet as built-up land, road density, population and similar "
     "demand indicators rise. The probability is then computed for every cell, including cells without an outlet, and is "
     "read as a site suitability: a cell with high suitability and no outlet is a candidate gap for field checking. The "
     "model uses no information about competitors, customers or sales.")
body("The other methods use different variables. DBSCAN and HDBSCAN use only the latitude and longitude of the competitors. "
     "K-Means uses five cell features: population, commercial, competitor, road and residential densities. The weighted "
     "opportunity index combines eight features with fixed weights and, unlike the model, includes competitor density with "
     "a negative sign. Distances use the haversine formula. Competitor clustering applies DBSCAN [9], which declares a "
     "competitor a core "
     "point when at least m outlets, itself included, lie within radius ε:")
equation("N_ε(p) = { q : d(p, q) ≤ ε },   p is core if |N_ε(p)| ≥ m", 1)
body("where d denotes great-circle distance, ε = 300 m and m = 3. HDBSCAN [10] is run as a check that removes the fixed "
     "radius. Market segmentation uses K-Means [12], implemented in 'scikit-learn' [13], which minimises the within-segment "
     "squared distance:")
equation("J = Σₖ Σ_{x ∈ Cₖ} ‖ x − μₖ ‖²", 2)
body("where Cₖ denotes segment k and μₖ its centroid. The transparent opportunity index normalises each feature j to x̃ⱼ in "
     "[0, 1], inverts it where lower is better, and combines features with weights wⱼ that sum to one over the features "
     "that vary in the data:")
equation("S = 100 · Σⱼ wⱼ · x̃ⱼ′", 3)
body("where x̃ⱼ′ equals x̃ⱼ or 1 − x̃ⱼ. Features without variation, here customer sentiment and infrastructure growth, are "
     "switched off and the remaining weights rescaled. The index is a stated assumption that demand raises attractiveness "
     "and competition lowers it; it is not trained.")
body("The site-suitability model estimates the probability that a cell hosts a QSR outlet. The primary candidate is L2-"
     "regularised logistic regression [14] on seven standardised inputs: population density, commercial density, "
     "residential density, road density, colleges and universities, built-up share, and log population density:")
equation("P(y = 1 | z) = 1 / ( 1 + exp( −(w·z + b) ) )", 4)
body("where y denotes the dependent variable, z the vector of the seven standardised independent variables, w the learned "
     "weights and b the intercept; the regularisation strength C controls how strongly w is shrunk. Three further families were tuned for comparison: random forest [15], gradient "
     "boosting [16] and XGBoost [11], each over a small grid (see Table 3). Model selection followed a rule fixed in advance: "
     "the simplest family whose mean cross-validated ROC-AUC lies within 0.01 of the best is chosen, in the order logistic "
     "regression, random forest, gradient boosting, XGBoost. The selected model was refitted on all cells and exported to "
     "ONNX [17], which is executed in the browser by ONNX Runtime Web [18].")
h2("3.5  Experimental setup")
table("Table 3. Experimental setup.", ["Item", "Setting"], [
    ["Hardware and software", "Windows 11 laptop, CPU only; Python 3.13; scikit-learn 1.7.1; XGBoost 3.0.4; ONNX Runtime 1.20.1"],
    ["Validation", "Blocks of 6 by 6 cells; 20% of blocks held out; 5-fold grouped cross-validation on the rest; seed 42"],
    ["Logistic regression", "L2 penalty; C in {0.01, 0.1, 1, 10}; standardised inputs"],
    ["Random forest", "300 trees; minimum leaf in {3, 5, 10}; depth in {unlimited, 6}"],
    ["Gradient boosting", "Trees in {100, 200}; depth in {2, 3}; learning rate 0.05; subsample 0.9"],
    ["XGBoost", "Trees in {100, 200}; depth in {2, 3}; learning rate 0.05; subsample 0.9"],
    ["Intervals", "Block bootstrap: 500 resamples for ROC-AUC intervals, 2,000 for paired differences"],
    ["Clustering", "DBSCAN ε = 300 m, m = 3; HDBSCAN minimum size 4; K-Means k = 4, 10 initialisations"],
], widths=[3.8, 12.8], size=9)
h2("3.6  Evaluation metrics")
body("ROC-AUC [19] is the probability that a randomly chosen outlet-hosting cell is scored above a cell without an outlet. "
     "PR-AUC, the average precision [20], is reported against the prevalence of 0.05, and recall in the top 10% of cells is "
     "reported as a screening measure. Probability quality is judged by the Brier score [21]:")
equation("Brier = (1/n) Σᵢ ( pᵢ − yᵢ )²", 5)
body("where pᵢ denotes the predicted probability and yᵢ the observed label. Clusters are judged by the silhouette score "
     "[22], the Davies-Bouldin index [23] and stability, measured as the adjusted Rand index [24] across seeds. The index "
     "is characterised by Spearman rank correlation [25] with single features. Uncertainty uses the bootstrap [26] with "
     "whole blocks resampled [27], so intervals respect spatial dependence, and models are compared with a paired block "
     "bootstrap of the ROC-AUC difference.")

# ======================================================================== 4 results
h1("4  Results and Analysis")
h2("4.1  Setup")
body("The pipeline was run on real data collected in November and December 2026, with all stochastic steps seeded at 42. "
     "The 49 spatial blocks were split into 10 test blocks and 39 training blocks. Tuning used only training blocks, and the "
     "test blocks were scored once after selection. Table 4 lists the data produced by merging the sources.")
table("Table 4. Real data after merging.", ["Item", "Value"], [
    ["OpenStreetMap places / Overture places usable", "539 / 1,781"],
    ["Duplicates removed / places added from Overture", "97 / 1,684"],
    ["Places after merging (share with a name)", "2,223 (92.6%)"],
    ["Restaurants / fast food / cafes", "738 / 142 / 224"],
    ["Competitors / cells containing a competitor", "149 / 79 of 1,558"],
    ["Built-up land in the study box", "21.3%"],
], widths=[10.6, 6.0])
h2("4.2  Main results")
body(f"Table 5 compares the four tuned families. Logistic regression with C = 0.01 had the best mean cross-validated "
     f"ROC-AUC ({f3(cvt['logistic regression']['cv_roc_auc'])}), so it was selected by the rule. On held-out blocks it "
     f"reached a ROC-AUC of {f3(sel['roc_auc'])} (95% CI {sel['roc_auc 95% CI'].replace('-', ' to ')}), a PR-AUC of "
     f"{f3(sel['pr_auc'])} against a test prevalence of 0.052, and found {f2(sel['recall_at_10pct'])} of outlet-hosting cells "
     f"in its top 10% (lift {sel['lift_at_10pct']:.1f}). Figure 2 shows the curves and calibration.")
rows4 = []
for fam in ["logistic regression", "random forest", "gradient boosting", "xgboost"]:
    t, c = test[fam], cvt[fam]
    rows4.append([fam, f"{f3(c['cv_roc_auc'])} ({f3(c['cv_auc_sd'])})", f"{f3(t['roc_auc'])} ({t['roc_auc 95% CI']})",
                  f3(t["pr_auc"]), f2(t["recall_at_10pct"]), f3(t["brier"])])
table("Table 5. Tuned candidates: cross-validation and held-out test.",
      ["Model", "CV ROC-AUC (sd)", "Test ROC-AUC (95% CI)", "Test PR-AUC", "Recall@10%", "Brier"], rows4,
      widths=[3.6, 2.9, 3.6, 2.2, 2.2, 2.0], size=8.5)
body("The four families are not clearly different: their test intervals overlap almost completely, and the "
     "ordering of PR-AUC differs from that of ROC-AUC. The logistic model's quintile calibration lies close to the diagonal and "
     "its Brier score is 0.040, although with only 17 positive cells this is a weak check. The ONNX file reproduces the "
     "scikit-learn probabilities to 1.1e-7.")
figure(REPO / "Models" / "figures" / "evaluation.png", 16.4,
       "Fig. 2. Held-out spatial test: ROC and precision-recall curves for the selected model and baselines, and calibration by quintile.")
h2("4.3  Baseline comparison")
body("Table 6 compares the selected model with five baselines on the same held-out blocks. The population-only and built-up-only "
     "rankings need no training, and the demand index is the project's hand-weighted combination of demand features. The "
     "opportunity score additionally subtracts competitor density, so it is expected to rank outlet locations poorly.")
order = ["random (prevalence)", "population density only", "built-up share only", "hand-weighted demand index",
         "hand-weighted opportunity score (uses competitors)"]
rows5 = [[b.replace(" (uses competitors)", "*"), f3(base[b]["roc_auc"]), base[b]["roc_auc 95% CI"], f3(base[b]["pr_auc"]),
          f2(base[b]["recall_at_10pct"])] for b in order]
rows5.append(["selected model (logistic regression)", f3(sel["roc_auc"]), sel["roc_auc 95% CI"], f3(sel["pr_auc"]), f2(sel["recall_at_10pct"])])
table("Table 6. Baselines on held-out spatial blocks (* uses competitor density).",
      ["Ranking", "ROC-AUC", "95% CI", "PR-AUC", "Recall@10%"], rows5, widths=[7.2, 2.3, 2.3, 2.3, 2.5], size=9)
body(f"The largest gap lies between the model and the hand-weighted opportunity score (ROC-AUC {f3(sel['roc_auc'])} against "
     f"{f3(base['hand-weighted opportunity score (uses competitors)']['roc_auc'])}), because the score treats existing outlets "
     f"as a penalty whereas outlets cluster where demand is high. The model improves on the demand index by only "
     f"{vd['delta_roc_auc']:+.3f} ROC-AUC (95% CI {vd['delta_roc_auc_ci95'][0]:+.3f} to {vd['delta_roc_auc_ci95'][1]:+.3f}) "
     f"and {vd['delta_pr_auc']:+.3f} PR-AUC (95% CI {vd['delta_pr_auc_ci95'][0]:+.3f} to {vd['delta_pr_auc_ci95'][1]:+.3f}); "
     f"both intervals include zero, so learning the weights adds no demonstrated ranking power.")
h2("4.4  Ablation: effect of the additional place source")
body("To measure what the second source adds, the pipeline was run on OpenStreetMap alone and on the merged set. Table 7 "
     "shows that merging raised places from 539 to 2,223 and competitors from 35 to 149. Cells containing a competitor rose "
     "from 23 to 79, and DBSCAN clusters from 5 to 17, whereas cluster quality was essentially unchanged. Consequently, "
     "the target used for the suitability model, outlet presence, exists for 79 cells and not for 23; with 23 positive "
     "cells a spatially validated model would have been hardly feasible.")
table("Table 7. Coverage ablation.", ["Measure", "OpenStreetMap only", "OpenStreetMap + Overture"], [
    ["Places / restaurants", "539 / 66", "2,223 / 738"],
    ["Competitors / cells containing a competitor", "35 / 23", "149 / 79"],
    ["DBSCAN clusters (ε = 300 m)", "5 (18 of 35 outlets)", "17 (86 of 149 outlets)"],
    ["K-Means k = 4: silhouette / Davies-Bouldin", "0.59 / 0.92", "0.58 / 0.97"],
    ["Adjusted Rand index, k = 4", "0.97", "0.98"],
], widths=[6.8, 4.6, 5.2], size=9)
h2("4.5  Interpretation")
body("The model learned a simple pattern. Table 8 shows the standardised coefficients and the permutation importance on "
     "held-out blocks. Built-up share, road density and the number of colleges contribute most, whereas residential "
     "density adds almost nothing, which explains why a built-up-only ranking already reaches 0.885.")
imp = {r["feature"]: r for r in M["permutation_importance"]}
coef = {"builtup_share": 0.277, "road_density": 0.251, "education_count": 0.226, "log_population_density": 0.205,
        "population_density": 0.151, "commercial_density": 0.131, "residential_density": 0.005}
table("Table 8. Selected model: coefficients and permutation importance.",
      ["Feature", "Standardised coefficient", "ROC-AUC drop when shuffled (sd)"],
      [[k, f"{v:.3f}", f"{imp[k]['auc_drop']:.3f} ({imp[k]['sd']:.3f})"] for k, v in coef.items()],
      widths=[5.4, 5.0, 6.2], size=9)
body("These results support the contributions. The model is accurate at ranking cells by outlet presence, but a transparent "
     "demand score does as well, so the practical value lies in a reproducible, calibrated and portable model and not in "
     "better ranking. In the browser, the same model scores all 1,558 cells in about five milliseconds, and its output "
     "agrees with the Python reference to 7.6e-7. Because the target is outlet presence and not sales, a cell with high "
     "suitability and no outlet is a candidate gap for field checking, not a forecast of success.")

h2("4.6  Comparison with prior studies")
V = M["validation_design_check"]
lr, rf = V["logistic regression"], V["random forest"]
body("To place the results in context, Table 9 compares this study with two published site-selection studies whose designs could "
     "be examined: Zhao et al. [28], who predicted coffee-shop presence in Beijing, and Karamshuk et al. [29], who ranked "
     "areas for chain stores in New York. The comparison concerns design and reporting only, because the studies differ in "
     "city, target and metric, so their reported accuracy values cannot be ranked against the ROC-AUC reported here.")
table("Table 9. Design and reporting compared with two prior studies.",
      ["Aspect", "Zhao et al. [28]", "Karamshuk et al. [29]", "This study"], [
    ["Target", "Cell contains a coffee shop; density regression", "Rank areas by check-in popularity", "Cell contains a QSR outlet"],
    ["Sample", "5,508 cells; 922 positive", "37,442 venues; 186, 104 and 66 stores per chain", "1,558 cells; 79 positive"],
    ["Validation", "70%/30% split, 50 runs; spatial handling not stated", "Geographic cross-validation reported; not assessed here", "3 km blocks; 20% held out; 5-fold grouped"],
    ["Uncertainty", "No intervals in the text reviewed", "No intervals in the text reviewed", "Block-bootstrap 95% intervals; paired difference"],
    ["Baselines", "Two linear regressions", "Random ranker; single features", "Random, single-feature, hand-weighted index and score"],
    ["Metrics", "Accuracy, recall, F1, R²", "NDCG, Accuracy@X%", "ROC-AUC, PR-AUC, recall, Brier"],
    ["Open data and code", "Data statement not applicable; code not stated", "Not stated", "Data, notebook, model and site public"],
], widths=[2.6, 4.6, 4.6, 4.8], size=8.5)
body("Three differences follow from the design. First, the test blocks are spatially separate from the training cells, whereas "
     "the coffee-shop study states a 70% to 30% split without describing how it was drawn or whether it was spatial. Second, every "
     "comparison here carries a block-bootstrap interval, so the finding that the model matches the demand index is stated with "
     "its uncertainty. Third, leakage is controlled explicitly by excluding competitor-derived inputs from the model.")
body(f"However, this study has fewer positive cells (79 against 922) and a single held-out split with 17 positives, so its "
     f"intervals are wide, and its target is outlet presence and not performance. The effect of the validation design was also "
     f"measured on the present data. Repeated random stratified cross-validation gave a ROC-AUC of {lr['random_roc_auc']:.3f} for "
     f"the logistic model against {lr['spatial_roc_auc']:.3f} for spatial blocks, and {rf['random_roc_auc']:.3f} against "
     f"{rf['spatial_roc_auc']:.3f} for the random forest, an optimism of {lr['optimism_roc_auc']:.3f} to "
     f"{rf['optimism_roc_auc']:.3f}. Spatial validation therefore makes the estimate defensible here but did not change the "
     f"conclusion.")

# ======================================================================== 5-7
h1("5  Conclusion")
body("This study introduced GeoMarket AI, an open pipeline that merges four open data sources for Bhubaneswar, clusters "
     "competitors, scores cells with a transparent index, and learns a site-suitability model validated with spatial "
     "blocks. Merging OpenStreetMap and Overture places produced 2,223 places in 1,558 cells and raised the competitors "
     "found from 35 to 149.")
body("The selected logistic regression reached a held-out ROC-AUC of 0.913 (95% CI 0.85 to 0.97) and found 71% of "
     "outlet-hosting cells in its top decile. However, it is not distinguishable from a hand-weighted demand index "
     "(0.898; paired difference +0.015, 95% CI -0.001 to +0.032), and the hand-weighted opportunity score reached only "
     "0.671 because it penalises competition.")
body("The practical implication is that an inspectable site-screening tool can be built, validated and deployed from open "
     "data alone, running entirely in a browser. It should shortlist areas for field verification and should not be used "
     "to forecast outlet revenue.")
h1("6  Limitations")
numbered([
    "The target is where outlets are, not how well they perform, and the place records are third-party and were not "
    "verified on the ground; stale or missing outlets change the labels.",
    "The held-out set contains only 17 positive cells and a single split, so intervals are wide and small differences "
    "between models are not meaningful.",
    "Features are coarse: a 1 km population raster and an annual 10 m land-cover map shared by neighbouring cells.",
    "The study covers one city at one point in time, and no reviews, sales data, or language and vision models were "
    "available to train or evaluate.",
])
h1("7  Future Work")
numbered([
    "Verify a field sample of 200 to 300 outlets, which would measure the recall and staleness of each place source "
    "and correct the labels.",
    "Obtain licensed outlet-performance data and train a supervised model under spatial cross-validation, which would "
    "test whether suitability relates to sales at all.",
    "Repeat the pipeline in further cities with held-out cities as the test set, which would show whether the model "
    "generalises beyond Bhubaneswar.",
    "Add licensed reviews and fine-tune a language model such as DistilBERT [30], and train an object detector on licensed "
    "imagery, which would add the customer and infrastructure signals now switched off.",
    "Validate over time by testing whether predicted gaps receive new outlets in later releases of the place data.",
])

# ======================================================================== references (not counted)
COUNTING = False
p = para("References", bold=True, size=13, counted=False, keep=True)
p.paragraph_format.space_before = Pt(12)
refs = [
    'M. Haklay and P. Weber, "OpenStreetMap: User-generated street maps," IEEE Pervasive Computing, vol. 7, no. 4, pp. 12-18, 2008.',
    'A. J. Tatem, "WorldPop, open data for spatial demography," Scientific Data, vol. 4, Art. no. 170004, 2017.',
    'Overture Maps Foundation, "Overture Maps places data, release 2026-11-18.0," https://overturemaps.org, accessed Dec. 2026.',
    'D. Zanaga et al., "ESA WorldCover 10 m 2021 v200," Zenodo, 2022, doi:10.5281/zenodo.7254221.',
    'D. L. Huff, "Defining and estimating a trading area," Journal of Marketing, vol. 28, no. 3, pp. 34-38, 1964.',
    'S. J. Phillips, R. P. Anderson and R. E. Schapire, "Maximum entropy modeling of species geographic distributions," Ecological Modelling, vol. 190, no. 3-4, pp. 231-259, 2006.',
    'D. R. Roberts et al., "Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure," Ecography, vol. 40, no. 8, pp. 913-929, 2017.',
    'R. Valavi, J. Elith, J. J. Lahoz-Monfort and G. Guillera-Arroita, "blockCV: An R package for generating spatially or environmentally separated folds for k-fold cross-validation of species distribution models," Methods in Ecology and Evolution, vol. 10, no. 2, pp. 225-232, 2019.',
    'M. Ester, H.-P. Kriegel, J. Sander and X. Xu, "A density-based algorithm for discovering clusters in large spatial databases with noise," in Proc. KDD, 1996, pp. 226-231.',
    'R. J. G. B. Campello, D. Moulavi and J. Sander, "Density-based clustering based on hierarchical density estimates," in PAKDD 2013, LNCS 7819, pp. 160-172.',
    'T. Chen and C. Guestrin, "XGBoost: A scalable tree boosting system," in Proc. KDD, 2016, pp. 785-794.',
    'S. P. Lloyd, "Least squares quantization in PCM," IEEE Trans. Information Theory, vol. 28, no. 2, pp. 129-137, 1982.',
    'F. Pedregosa et al., "Scikit-learn: Machine learning in Python," J. Machine Learning Research, vol. 12, pp. 2825-2830, 2011.',
    'D. R. Cox, "The regression analysis of binary sequences," J. Royal Statistical Society: Series B, vol. 20, no. 2, pp. 215-242, 1958.',
    'L. Breiman, "Random forests," Machine Learning, vol. 45, no. 1, pp. 5-32, 2001.',
    'J. H. Friedman, "Greedy function approximation: A gradient boosting machine," Annals of Statistics, vol. 29, no. 5, pp. 1189-1232, 2001.',
    'ONNX Project, "ONNX: Open Neural Network Exchange," https://onnx.ai, accessed Dec. 2026.',
    'ONNX Runtime developers, "ONNX Runtime," version 1.20.1, https://onnxruntime.ai, 2024.',
    'T. Fawcett, "An introduction to ROC analysis," Pattern Recognition Letters, vol. 27, no. 8, pp. 861-874, 2006.',
    'T. Saito and M. Rehmsmeier, "The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets," PLoS ONE, vol. 10, no. 3, e0118432, 2015.',
    'G. W. Brier, "Verification of forecasts expressed in terms of probability," Monthly Weather Review, vol. 78, no. 1, pp. 1-3, 1950.',
    'P. J. Rousseeuw, "Silhouettes: A graphical aid to the interpretation and validation of cluster analysis," J. Computational and Applied Mathematics, vol. 20, pp. 53-65, 1987.',
    'D. L. Davies and D. W. Bouldin, "A cluster separation measure," IEEE Trans. Pattern Analysis and Machine Intelligence, vol. PAMI-1, no. 2, pp. 224-227, 1979.',
    'L. Hubert and P. Arabie, "Comparing partitions," J. Classification, vol. 2, no. 1, pp. 193-218, 1985.',
    'C. Spearman, "The proof and measurement of association between two things," American Journal of Psychology, vol. 15, no. 1, pp. 72-101, 1904.',
    'B. Efron, "Bootstrap methods: Another look at the jackknife," Annals of Statistics, vol. 7, no. 1, pp. 1-26, 1979.',
    'H. R. Kunsch, "The jackknife and the bootstrap for general stationary observations," Annals of Statistics, vol. 17, no. 3, pp. 1217-1241, 1989.',
    'J. Zhao, B. Zong and L. Wu, "Site selection prediction for coffee shops based on multi-source space data using machine learning techniques," ISPRS International Journal of Geo-Information, vol. 12, no. 8, Art. no. 329, 2023, doi:10.3390/ijgi12080329.',
    'D. Karamshuk, A. Noulas, S. Scellato, V. Nicosia and C. Mascolo, "Geo-spotting: Mining online location-based services for optimal retail store placement," in Proc. KDD, 2013, arXiv:1306.1704.',
    'V. Sanh, L. Debut, J. Chaumond and T. Wolf, "DistilBERT, a distilled version of BERT: smaller, faster, cheaper and lighter," arXiv:1910.01108, 2019.',
]
for i, r in enumerate(refs, 1):
    q = para(f"[{i}] {r}", size=9.5, counted=False, after=2)
    q.paragraph_format.left_indent = Cm(0.9)
    q.paragraph_format.first_line_indent = Cm(-0.9)

# ======================================================================== annexures
doc.add_page_break()
para("Annexure A: Dataset Description", bold=True, size=13, counted=False)
para("A.1 Sources, access and licences", bold=True, counted=False, keep=True)
table("Table A1. Data sources.", ["Source", "Access", "Licence"], [
    ["OpenStreetMap places and roads", "Overpass API, queried Nov 2026", "ODbL 1.0; © OpenStreetMap contributors"],
    ["Overture Maps places", "Release 2026-11-18.0, Bhubaneswar box (2.1 MB parquet)", "CDLA-Permissive-2.0, Apache-2.0, CC0-1.0 per record"],
    ["WorldPop India 2020, 1 km", "worldpop.org, ind_ppp_2020_1km_Aggregated.tif (19.1 MB)", "CC BY 4.0"],
    ["ESA WorldCover 2021 v200", "Bhubaneswar window of tile N18E084 (0.5 MB)", "CC BY 4.0"],
    ["Reviews; satellite imagery; sales", "None loaded", "Licensed sources required; no scraping"],
], widths=[5.0, 6.4, 5.2], size=8.5)
para("A.2 Size, target and split", bold=True, counted=False, keep=True)
para("The merged set has 2,223 places in nine categories, 106,832 road segments and 1,558 grid cells. The target is binary: "
     "79 cells (5.07%) contain at least one QSR competitor and 1,479 do not. Class balancing was not applied, so that predicted "
     "probabilities stay calibrated. Cells were split by 3 km block: 1,228 training cells (62 positives) and 330 held-out test "
     "cells (17 positives). Missing names affect 7.4% of places. Overture records were kept at confidence 0.5 or above; "
     "21,855 places in the box reduced to 1,781 usable ones, of which 1,684 were added after removing 97 duplicates.",
     counted=False, align="j")
para("A.3 Feature table", bold=True, counted=False, keep=True)
feat = [
    ["population_density", "float", "People per km², WorldPop 2020", "10.2 to 20,190"],
    ["commercial_density", "float", "Commercial and shopping places per km²", "0 and above"],
    ["residential_density", "float", "Residential places per km²", "0 and above"],
    ["road_density", "float", "Kilometres of road per km²", "0 and above"],
    ["education_count", "int", "Colleges and universities in the cell", "0 and above"],
    ["builtup_share", "float", "Share of the cell that is built-up land (WorldCover)", "0 to 1"],
    ["log_population_density", "float", "log(1 + population_density)", "derived"],
    ["competitor_count", "int", "Target source only: QSR competitors in the cell", "excluded from inputs"],
]
t = doc.add_table(rows=1, cols=4)
t.style = "Table Grid"
for i, h in enumerate(["Feature", "Type", "Description", "Range or unit"]):
    t.rows[0].cells[i].text = ""
    r = t.rows[0].cells[i].paragraphs[0].add_run(h)
    r.bold, r.font.size = True, Pt(8.5)
    shade(t.rows[0].cells[i], "DCE6F1")
for row in feat:
    cells = t.add_row().cells
    for i, v in enumerate(row):
        cells[i].text = ""
        cells[i].paragraphs[0].add_run(v).font.size = Pt(8.5)
doc.add_paragraph()
para("A.4 Preprocessing and ethics", bold=True, counted=False, keep=True)
para("Cleaning, merging, gridding and splitting follow Section 3.3. The data contain business locations, aggregate "
     "population counts and land-cover shares only; no personal data, user accounts or individual reviews were processed. "
     "Merging with OpenStreetMap makes the combined database subject to ODbL share-alike.", counted=False, align="j")

doc.add_page_break()
para("Annexure B: Code", bold=True, size=13, counted=False)
para("The implementation is in the public repository folders Notebook (training), Models (saved models), Deployments "
     "(static site), GeoMarket-AI (backend and dataset) and gods-eye-view (globe fork).", counted=False, align="j")


def listing(title, code):
    para(title, bold=True, counted=False, keep=True)
    p = doc.add_paragraph()
    r = p.add_run(code)
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    p.paragraph_format.left_indent = Cm(0.5)


listing("Listing B.1 Environment",
        "Python 3.13; pandas 2.3.1; numpy 2.3.2; scikit-learn 1.7.1; xgboost 3.0.4; onnx 1.23; onnxruntime 1.20.1; skl2onnx 1.21\n"
        "Windows 11, CPU only. Browser: onnxruntime-web 1.20.1 (WebAssembly, single thread)")
listing("Listing B.2 Target and spatial split (Notebook/ModelTraining.ipynb)",
        "y = (df[\"competitor_count\"] > 0).astype(int)\n"
        "groups = (df[\"row\"] // 6) * 1000 + (df[\"col\"] // 6)          # 3 km blocks\n"
        "test_blocks = rng.choice(np.unique(groups), size=10, replace=False)")
listing("Listing B.3 Selected model definition",
        "model = make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=2000))")
listing("Listing B.4 Spatial cross-validation and selection rule",
        "for tr, va in GroupKFold(n_splits=5).split(Xtr, ytr, gtr):\n"
        "    m = make(**params).fit(Xtr.iloc[tr], ytr.iloc[tr])\n"
        "eligible = [f for f in ORDER if cv_auc[f] >= best_auc - 0.01]\n"
        "SELECTED = eligible[0]                                          # simplest within tolerance")
listing("Listing B.5 Block bootstrap interval",
        "pick = np.concatenate([idx[b] for b in rng.choice(blocks, len(blocks), replace=True)])\n"
        "stats.append(roc_auc_score(y[pick], score[pick]))")
listing("Listing B.6 Reproducibility",
        "Seed 42 throughout. Repository: https://github.com/heathbrew/geomarket-ai\n"
        "Live site: https://heathbrew.github.io/geomarket-ai/\n"
        "Retrain: python Notebook/build_notebook.py   |   Tests: python -m pytest -q GeoMarket-AI; node --test Deployments/tests/core.test.mjs")

out = HERE / "GeoMarket-AI_Research_Paper.docx"
try:
    doc.save(out)
except PermissionError:  # the file is open in Word: never fight the user's editor, save beside it
    out = HERE / "GeoMarket-AI_Research_Paper_updated.docx"
    doc.save(out)
    print("NOTE: the main file is open in Word; saved as", out.name)
print("saved", out)
print("body words (Abstract to Future Work, incl. tables, equations, captions):", sum(len(t.split()) for t in BODY))
