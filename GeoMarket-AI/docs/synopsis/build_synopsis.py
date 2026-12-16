"""Build the GeoMarket AI project synopsis (Word) in the research-paper template."""
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).parent
SHOT = Path(r"C:/Users/ayush/.claude/projects/C--Users-ayush-Desktop-Laptop-Drive-2-Projects-God-s-eye/"
            r"688e1eb6-aace-4db3-baf4-4bba4d93012e/tool-results/mcp-Claude_Browser-blob-1794851479174-jb84c7.jpg")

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

BODY_WORDS = []  # text counted from Abstract to Future Work


COUNTING = True


def count(text):
    if COUNTING:
        BODY_WORDS.append(text)


def para(text="", bold=False, italic=False, align=None, size=None, counted=True, space_after=None, keep=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if align == "j":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif align == "c":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    if keep:
        p.paragraph_format.keep_with_next = True
    if counted:
        count(text)
    return p


def h1(text):
    p = para(text, bold=True, size=13, keep=True)
    p.paragraph_format.space_before = Pt(12)


def h2(text):
    p = para(text, bold=True, italic=True, size=11, keep=True)
    p.paragraph_format.space_before = Pt(6)


def body(text):
    return para(text, align="j")


def numbered(items, prefix="{}."):
    for i, t in enumerate(items, 1):
        p = para(f"{prefix.format(i)} {t}", align="j", space_after=3)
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
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def table(caption, header, rows, widths=None, size=9):
    cap = para(caption, bold=True, size=10, keep=True, space_after=3)
    cap.paragraph_format.space_before = Pt(6)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold, r.font.size = True, Pt(size)
        shade(c, "DCE6F1")
        count(h)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(size)
            count(str(v))
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    for row in t.rows:
        for c in row.cells:
            c.paragraphs[0].paragraph_format.space_after = Pt(1)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(path, width_cm, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    p.paragraph_format.keep_with_next = True
    c = para(caption, italic=True, size=10, align="c")


# ------------------------------------------------------------------ title block
para("GeoMarket AI: Geospatial Machine Learning for Competitor Intelligence and "
     "Market Opportunity Detection in Quick Service Restaurants", bold=True, size=16, align="c",
     counted=False, space_after=4)
para("Project Synopsis · Pilot study: Bhubaneswar, Odisha, India", italic=True, align="c", counted=False)
para("Ayushman\n[Department, Institution, City, Country]", align="c", counted=False)
para("Prototype status as of 19 November 2026. Figures in Section 4 come from a running prototype; "
     "no result in this synopsis is a validated forecast of outlet performance.",
     italic=True, size=9.5, align="c", counted=False)

# ------------------------------------------------------------------ abstract
h1("Abstract")
body("Businesses entering new cities struggle to locate commercially attractive sites because competitor, "
     "demand and sentiment information is scattered across unconnected sources. This study introduces GeoMarket AI, "
     "a geospatial decision-support pipeline that combines open map data, gridded population estimates and review "
     "text to rank candidate locations for quick service restaurants (QSR) in Bhubaneswar, India. The prototype "
     "uses 539 OpenStreetMap points of interest and a 2020 WorldPop population raster, aggregated on a 500 m grid "
     "of 1,558 cells. The method has five stages: data acquisition, validation and feature engineering, density "
     "clustering and segmentation, transparent weighted scoring, and delivery through a FastAPI service to a "
     "three-dimensional globe. On the real data, DBSCAN with a 300 m radius groups 18 of 35 competitor outlets into "
     "5 clusters, and K-Means with four segments reaches a silhouette score of 0.59 and a Davies-Bouldin index of "
     "0.92. The weighted score places 5 cells in the high tier and 263 in the moderate tier. These figures describe a "
     "working prototype, not a validated forecast: review, satellite and outlet-performance data are not yet "
     "available, so the sentiment, vision and supervised models remain untested on real data. The study "
     "demonstrates that a reproducible, evidence-linked market map can be assembled from open data alone.")
para("Keywords: geospatial machine learning; site selection; DBSCAN; competitor analysis; OpenStreetMap; "
     "WorldPop; quick service restaurants; decision support", italic=True, size=10, counted=False)

# ------------------------------------------------------------------ 1 introduction
h1("1  Introduction")
body("Location is among the most consequential and least reversible decisions a food-service business makes. "
     "A lease, a fit-out and a staff base are committed before the first sale, so a poorly chosen site is costly "
     "to correct. In fast-growing Indian cities such as Bhubaneswar, where commercial corridors expand faster than "
     "directories are updated, this decision is increasingly made on partial evidence.")
body("A site decision requires at least five kinds of information: where competitors operate, how many people "
     "live nearby, how the surrounding land is used, how reachable the location is, and how customers feel about "
     "the existing outlets. In practice these are gathered separately through surveys, broker advice and ad hoc "
     "map searches, which makes the analysis slow, hard to repeat and difficult to audit.")
body("Open data now covers part of this need. OpenStreetMap supplies volunteered points of interest and road "
     "networks [1], and WorldPop publishes gridded population estimates for every country [2]. Classical retail "
     "theory, notably the Huff trade-area model [3], explains how attractiveness and distance shape store "
     "patronage, but it presumes consumer or sales data that open sources do not provide. Commercial site-selection "
     "tools exist, yet they are proprietary, and their scoring logic cannot be inspected.")
body("This study builds an open and inspectable alternative. GeoMarket AI collects open geographic data, divides "
     "the city into 500 m cells, derives eight market features per cell, clusters competitor locations, scores each "
     "cell with an explicit weighted index and presents the result on the three-dimensional globe of the open-source "
     "God's Eye View platform. Every score is returned with its supporting evidence, and results computed from "
     "synthetic demonstration data are labelled as such.")
body("The contributions of this paper are:")
numbered([
    "An open-data pipeline that builds a 1,558-cell, 500 m marketing dataset for Bhubaneswar from 539 OpenStreetMap "
    "points of interest and a population raster, keeping source and licence for every record.",
    "A clustering and segmentation module that applies DBSCAN and HDBSCAN to competitor locations and K-Means "
    "to grid cells, evaluated with the silhouette score, Davies-Bouldin index and run-to-run stability.",
    "A transparent eight-feature scoring index with per-cell evidence that switches off features without variation, "
    "together with an explicit statement that it ranks cells and does not predict revenue.",
    "An integrated globe layer with click-a-cell market reports served by a separate FastAPI backend.",
    "A documented evaluation plan for the language, vision and supervised modules that await data.",
])
body("The remainder of the paper is organised as follows: Section 2 reviews related work, Section 3 describes the "
     "proposed methodology, Section 4 reports preliminary results and the evaluation plan, and Sections 5 to 7 give "
     "the conclusion, limitations and future work.")

# ------------------------------------------------------------------ 2 literature review
h1("2  Literature Review")
body("Prior work relevant to this study falls into four groups: open geographic and population data, trade-area "
     "and site-selection theory, density-based and supervised learning methods, and language and vision models for "
     "reviews and overhead imagery. Table 1 summarises representative contributions and the gap each leaves.")
table("Table 1. Related work and research gaps.", ["Citation", "Summary", "Research gap"], [
    ["[1] Haklay and Weber, 2008", "Describes OpenStreetMap as a volunteered, user-generated street map.",
     "Completeness of commercial points of interest varies by city and is rarely measured."],
    ["[2] Tatem, 2017", "Presents WorldPop open gridded population datasets for spatial demography.",
     "Population layers are not combined with business locations for siting."],
    ["[3] Huff, 1964", "Defines a probabilistic trade-area model linking attractiveness and distance.",
     "Needs consumer or sales data and has no automated geospatial pipeline."],
    ["[4] Ester et al., 1996", "Introduces DBSCAN, density clustering that labels sparse points as noise.",
     "Not applied together with demand and sentiment features for restaurant siting."],
    ["[5] Campello et al., 2013", "Proposes HDBSCAN, hierarchical density clustering without a fixed radius.",
     "Behaviour on small, sparse points-of-interest sets is rarely reported."],
    ["[6] Chen and Guestrin, 2016", "Presents XGBoost, a scalable gradient-boosted tree system.",
     "Requires validated outcome labels, which open data does not contain."],
    ["[7] Sanh et al., 2019", "Describes DistilBERT, a smaller and faster distilled BERT model.",
     "General sentiment models are not tuned to aspects of local food outlets."],
    ["[8] Grootendorst, 2022", "Introduces BERTopic, transformer-based topic modelling.",
     "Complaint topics are not linked to geographic cells."],
    ["[9] Redmon et al., 2016", "Presents YOLO, real-time single-pass object detection.",
     "Needs labelled overhead imagery; individual restaurants are not visible at open resolutions."],
    ["[10] Xie et al., 2021", "Presents SegFormer, a transformer for semantic segmentation.",
     "Land-use training data for Indian cities is scarce."],
    ["[11] Lam et al., 2018; [12] Van Etten et al., 2018", "Provide xView and SpaceNet overhead-imagery datasets.",
     "Licences and geography differ from the pilot city and from commercial use."],
], widths=[3.4, 6.6, 6.6], size=8.5)
body("The table shows that each ingredient needed for data-driven site selection exists in isolation: open map and "
     "population data, density clustering, supervised learning, and language and vision models. What is missing is an "
     "open, inspectable pipeline that joins them at neighbourhood scale, states plainly which parts are measured and "
     "which are assumed, and delivers the result in an interactive geographic interface. This study addresses this gap "
     "by assembling the pipeline on open data for one city and reporting its limits openly.")

# ------------------------------------------------------------------ 3 methodology
h1("3  Proposed Methodology")
h2("3.1  Overview")
body("Figure 1 shows the workflow. Data are acquired from open sources, validated, and aggregated onto a regular grid. "
     "Three families of intelligence modules then operate on the grid and its points: geospatial machine learning, "
     "language analysis of reviews, and computer vision on satellite imagery. Their outputs feed a transparent scoring "
     "index, which a supervised model is intended to replace once outlet-performance data exist. Results are served by "
     "a FastAPI backend and drawn on a three-dimensional globe. Solid borders in the figure mark stages that were "
     "implemented and run, and dashed borders mark stages that are written but not yet run on real data.")
figure(HERE / "workflow.png", 16.4, "Fig. 1. Proposed methodology workflow of GeoMarket AI.")
h2("3.2  Data summary")
body("The pilot area is a bounding box of about 20 km by 20 km over Bhubaneswar. Points of interest and roads come "
     "from OpenStreetMap through the Overpass interface; population comes from the WorldPop 2020 1 km count raster for "
     "India. The study area is divided into 500 m cells, and each record keeps its source, collection date and licence "
     "(see Annexure A).")
h2("3.3  Preprocessing")
body("The following steps were applied. Step 1: coordinates were converted to numbers, and rows with missing or "
     "out-of-range latitude and longitude were removed. Step 2: records outside the study box and duplicates, by "
     "identifier and by name, category and location, were dropped. Step 3: each point and each road segment midpoint "
     "was assigned to a grid cell by integer division of its offset from the south-west corner. Step 4: for every "
     "cell, point counts were converted to densities per square kilometre, and road length was converted to "
     "kilometres of road per square kilometre.")
body("Step 5: the WorldPop raster, whose pixels are about 1 km wide, was sampled at each cell centre and divided by "
     "the pixel's ground area to give people per square kilometre. Neighbouring cells inside one pixel therefore share "
     "a value, so the population surface is no finer than the raster. Step 6: cell features were scaled by a robust "
     "min-max transform that clips at the 5th and 95th percentiles, so that a few extreme cells do not compress the "
     "rest. Review text, when available, is cleaned of web addresses and repeated whitespace, and duplicate "
     "reviews per business are removed.")
h2("3.4  Models and algorithms")
body("Distances between locations use the haversine formula, where R is the Earth radius and φ and λ denote "
     "latitude and longitude:")
equation("d = 2R · arcsin( √( sin²(Δφ/2) + cos φ₁ · cos φ₂ · sin²(Δλ/2) ) )", 1)
body("Competitor clustering. DBSCAN [4] declares a competitor a core point when at least m outlets, itself included, "
     "lie within radius ε, and groups points reachable from core points:")
equation("N_ε(p) = { q : d(p, q) ≤ ε },   p is core if |N_ε(p)| ≥ m", 2)
body("where ε = 300 m and m = 3 in the prototype, and isolated outlets are labelled as noise. HDBSCAN [5] is run as "
     "a check that removes the fixed radius, with a minimum cluster size of 4.")
body("Market segmentation. K-Means [13] partitions standardised cell features into k segments by minimising the "
     "within-segment squared distance, implemented in 'scikit-learn' [14]:")
equation("J = Σₖ Σ_{x ∈ Cₖ} ‖ x − μₖ ‖²", 3)
body("where Cₖ is segment k and μₖ its centroid. Segments are named from the position of their centroid among the "
     "others, for example dense and under-served.")
body("Opportunity score. Each feature j is normalised to x̃ⱼ in [0, 1] by the robust transform of Section 3.3, "
     "inverted for features where lower is better, and combined with fixed weights wⱼ that sum to one after any rescaling:")
equation("S = 100 · Σⱼ wⱼ · x̃ⱼ′,    x̃ⱼ′ = x̃ⱼ  or  1 − x̃ⱼ", 4)
body("The nominal weights are 0.22 for population density, 0.15 for commercial density, 0.15 for competitor density "
     "(inverted), 0.10 each for residential density, nearby colleges and universities, road density and competitor "
     "customer sentiment (inverted), and 0.08 for infrastructure growth. A feature with no variation across the study "
     "area cannot rank cells, so it is switched off and the remaining weights are rescaled to sum to one. On the real "
     "data, sentiment and infrastructure growth were switched off, giving effective weights of 0.27 for population, "
     "0.18 each for commercial and competitor density, and 0.12 each for residential density, education and roads.")
body("A cell is flagged under-served when its mean demand feature lies in the top tenth of cells, it contains no "
     "competitor, and at least one competitor lies in the surrounding three-by-three block of cells (about 1.5 km). "
     "The last condition requires that demand is proven by nearby outlets. The index is a stated assumption that demand "
     "raises attractiveness and competition lowers it. It is not trained.")
body("Supervised model (planned). Once validated outlet-performance data exist, gradient-boosted trees [6] will "
     "replace the index. Each new tree is fitted to reduce a regularised objective:")
equation("L = Σᵢ l(yᵢ, ŷᵢ) + Σₖ Ω(fₖ),    Ω(f) = γT + ½ λ ‖w‖²", 5)
body("where l is the squared error, T the number of leaves and w the leaf weights. Cells are grouped into blocks of six "
     "by six cells for cross-validation so that neighbouring cells never appear in both training and test folds.")
body("Language analysis. Review sentiment is scored by a transparent word-list model by default, with DistilBERT [7], "
     "a distilled form of BERT [16], as the intended classifier after fine-tuning. Each review is also assigned to "
     "pricing, quality, service, parking, accessibility or ambience by keyword matching, and TF-IDF [15] and topic "
     "modelling [8] surface recurring complaints. Vision. Bi-temporal change detection compares two aligned images "
     "after brightness matching; YOLO [9] and a segmentation network such as SegFormer [10] or U-Net [17] are "
     "intended for buildings and land use once labelled imagery from sources such as xView [11] and SpaceNet [12] "
     "is licensed.")
h2("3.5  Experimental setup")
table("Table 2. Experimental setup of the prototype.", ["Item", "Setting"], [
    ["Hardware", "Windows 11 laptop, CPU only; no GPU used"],
    ["Software", "Python 3.13; pandas 2.3.1; NumPy 2.3.2; scikit-learn 1.7.1; XGBoost 3.0.4; FastAPI 0.139"],
    ["Interface", "God's Eye View fork: Vue 3, Pinia, CesiumJS, Vite"],
    ["Grid", "500 m by 500 m cells over a 20 km by 20 km box; 1,558 cells"],
    ["DBSCAN", "ε = 300 m; m = 3; haversine metric; ball-tree search"],
    ["HDBSCAN", "Minimum cluster size 4; haversine metric"],
    ["K-Means", "k = 4; 10 initialisations; random seed 42; standardised features"],
    ["XGBoost (configured)", "300 trees; depth 4; learning rate 0.05; subsample 0.9; not yet trained on real data"],
    ["Under-served rule", "Top-decile demand; no competitor in the cell; at least one in the 3 by 3 block"],
    ["Random seed", "42 for all stochastic steps"],
], widths=[4.0, 12.6], size=9)
h2("3.6  Evaluation metrics")
body("Clustering is judged by the silhouette score [18], where a(i) is the mean distance of point i to its own "
     "segment and b(i) its mean distance to the nearest other segment, by the Davies-Bouldin index [19], and by run-to-run "
     "stability measured with the adjusted Rand index [20] between runs with different seeds:")
equation("s(i) = ( b(i) − a(i) ) / max( a(i), b(i) )", 6)
body("Planned supervised evaluation uses mean absolute error, root mean squared error and the coefficient of "
     "determination R² under spatial-block cross-validation. Planned sentiment evaluation uses accuracy, precision, "
     "recall, F1-score and a confusion matrix. Planned vision evaluation uses precision, recall, mAP50, mAP50-95 and "
     "intersection over union.")

# ------------------------------------------------------------------ 4 results
h1("4  Results and Analysis")
h2("4.1  Setup")
body("The prototype was run on real data collected on 19 November 2026. The Overpass query for the study box "
     "returned in 102 seconds on the first run. The methods in this section are unsupervised or rule-based, so no train and test split "
     "applies, and all stochastic steps used seed 42. Table 3 lists what was collected.")
table("Table 3. Real data collected for Bhubaneswar.", ["Item", "Count"], [
    ["Points of interest (total)", "539"],
    ["Residential / hospital / restaurant / commercial", "198 / 108 / 66 / 61"],
    ["Fast food / cafe / college / shopping centre / university", "31 / 28 / 22 / 16 / 9"],
    ["Competitor outlets used for clustering", "35"],
    ["Road segments (total length)", "106,832 (3,230 km)"],
    ["Grid cells", "1,558"],
    ["Cells containing at least one competitor", "23"],
    ["Cells with observed review sentiment", "0"],
], widths=[10.6, 6.0])
h2("4.2  Main results")
body("Table 4 reports the clustering results. With ε = 300 m, DBSCAN groups 18 of the 35 competitors into five "
     "clusters, and the remaining 17 are isolated. Widening the radius to 500 m yields six clusters and 21 clustered "
     "outlets, while HDBSCAN finds five clusters containing 30 outlets. The three settings agree on the number of "
     "clusters to within one, which suggests that the competitor hot spots are not an artefact of one radius.")
table("Table 4. Clustering and segmentation results.", ["Method / setting", "Clusters or k", "Result"], [
    ["DBSCAN, ε = 300 m, m = 3", "5", "18 of 35 outlets clustered"],
    ["DBSCAN, ε = 500 m, m = 3", "6", "21 of 35 outlets clustered"],
    ["HDBSCAN, min size 4", "5", "30 of 35 outlets clustered"],
    ["K-Means, k = 3", "3", "Silhouette 0.59; Davies-Bouldin 1.21"],
    ["K-Means, k = 4", "4", "Silhouette 0.59; Davies-Bouldin 0.92"],
    ["K-Means, k = 5", "5", "Silhouette 0.59; Davies-Bouldin 0.80"],
    ["K-Means stability, k = 4", "4", "Mean adjusted Rand index 0.97"],
], widths=[6.4, 3.4, 6.8])
body("K-Means segments are very stable across seeds, with an adjusted Rand index of 0.97. The silhouette score is "
     "essentially flat at 0.59 for k from 3 to 5, so it does not identify a best k, and a search over k from 2 to 7 "
     "selects k = 2. The choice of k = 4 was therefore made for interpretability and not by the metric. Table 5 reports "
     "the opportunity score.")
table("Table 5. Opportunity score on real data.", ["Quantity", "Value"], [
    ["Cells in high / moderate / low tier", "5 / 263 / 1,290"],
    ["Score range (minimum – mean – maximum)", "13.9 – 28.2 – 66.1"],
    ["Cells flagged under-served (corrected rule)", "55 of 1,558 (3.5%)"],
    ["Features switched off (no variation)", "Customer sentiment; infrastructure growth"],
], widths=[10.6, 6.0])
h2("4.3  Baseline comparison")
body("No baseline comparison has been run, because no outcome variable exists against which the index and a "
     "baseline could be compared. Table 6 lists the comparisons planned once outlet-performance data are obtained. "
     "The largest expected difference is between the index and a competitor-density-only ranking, since competitors "
     "occupy only 23 cells in the prototype.")
table("Table 6. Planned baseline comparisons.", ["Baseline", "What it tests", "Metric"], [
    ["Random ranking", "Whether any signal exists", "Rank correlation with outlet revenue"],
    ["Population-only ranking", "Value of non-demographic features", "Rank correlation; MAE"],
    ["Competitor-density-only ranking", "Value of demand features", "Rank correlation; MAE"],
    ["Huff gravity model [3]", "Value over classical theory", "RMSE; R²"],
    ["Weighted index versus XGBoost", "Value of learning the weights", "MAE; RMSE; R² under spatial CV"],
], widths=[5.0, 6.0, 5.6])
h2("4.4  Case study: diagnosing and correcting the prototype")
body("Running on real data exposed two weaknesses that synthetic data had hidden, and both were corrected. Step 1: the "
     "first under-served rule, top-fifth demand with at most one competitor, was applied. Step 2: it flagged 307 of 1,558 "
     "cells, or 19.7%, far too many to be a useful shortlist. Step 3: the cause was competitor sparsity, since 1,535 "
     "cells contain no competitor, so the competitor condition held almost everywhere and only the demand threshold "
     "selected cells. Step 4: the sentiment feature was found constant, because no reviews were loaded and every cell "
     "received the neutral city mean. Because the feature is inverted, it added exactly 10 points to every cell and "
     "could not rank them.")
body("Step 5: the rule was tightened to top-decile demand, no competitor in the cell and at least one in the "
     "surrounding block, which reduced the flagged cells to 55, or 3.5%. Step 6: features without variation were "
     "switched off and the remaining weights rescaled, so that scores spread from 13.9 to 66.1 with a mean of 28.2. "
     "Each correction is covered by an automated test, and the switched-off features are named in every report.")
h2("4.5  Interpretation")
body("The results support the first three contributions: a 1,558-cell dataset was built from open data, competitor "
     "clusters are stable under three settings, and every score carries traceable evidence. They also show the limits "
     "of open data in this city. The prototype reached 539 points of interest and 125 food outlets (66 restaurants, "
     "31 fast-food outlets and 28 cafes) against collection targets of 1,000 and 300, so the competitor picture is "
     "incomplete. The 5 high-tier and 263 moderate-tier cells should therefore be read as a ranking dominated by demand "
     "signals, because competition varies in only 23 cells and sentiment is switched off until reviews are added.")

# ------------------------------------------------------------------ 5-7
h1("5  Conclusion")
body("This study introduced GeoMarket AI, an open-data pipeline that turns map, population and review information "
     "into a ranked, evidence-linked market map for quick service restaurants in Bhubaneswar. A prototype built from "
     "539 OpenStreetMap points of interest and a WorldPop raster produced a 1,558-cell dataset and grouped 18 of 35 "
     "competitor outlets into 5 clusters.")
body("K-Means segmentation was stable, with a silhouette score of 0.59, a Davies-Bouldin index of 0.92 and an adjusted "
     "Rand index of 0.97 at k = 4. The weighted index placed 5 cells in the high tier and 263 in the moderate tier. "
     "The first run exposed an over-permissive under-served flag (307 cells) and a constant sentiment feature; "
     "after correction the flag marks 55 cells and features without variation are switched off.")
body("The practical implication is that an inspectable site-screening tool can be assembled without proprietary data, "
     "provided its limits are stated. It should be used to shortlist areas for field verification and not as a "
     "forecast of outlet revenue.")
h1("6  Limitations")
numbered([
    "Open-data coverage is thin: 539 points of interest and 35 competitors fall short of the collection targets, and "
    "OpenStreetMap completeness for restaurants in Bhubaneswar was not independently measured.",
    "No outcome variable exists, so the scoring weights are assumptions that have not been validated against "
    "outlet performance.",
    "Population comes from a 1 km raster, so the 500 m cells share values and the surface is coarser than the grid.",
    "Sentiment, vision and supervised models were not evaluated on real data, and the corrected under-served rule "
    "has not been validated against any outcome.",
])
h1("7  Future Work")
numbered([
    "Obtain licensed review data and outlet-performance data, then fine-tune DistilBERT and train XGBoost under "
    "spatial cross-validation, which would test whether learned weights outperform the index.",
    "Validate the corrected under-served rule against field visits or outlet openings and tune its demand "
    "threshold, which would show whether the 55 flagged cells are genuine gaps.",
    "Cross-check OpenStreetMap restaurants against a second licensed directory, which would quantify the coverage "
    "gap behind the 35 competitors.",
    "Train YOLO and a segmentation model on licensed overhead imagery and feed a change-based growth index into the "
    "score, replacing the zero placeholder that is currently switched off.",
    "Run the baseline comparisons of Table 6 and report them with confidence intervals.",
])

# ------------------------------------------------------------------ references (not counted)
COUNTING = False
p = para("References", bold=True, size=13, counted=False, keep=True)
p.paragraph_format.space_before = Pt(12)
refs = [
    'M. Haklay and P. Weber, "OpenStreetMap: User-generated street maps," IEEE Pervasive Computing, vol. 7, no. 4, pp. 12-18, 2008.',
    'A. J. Tatem, "WorldPop, open data for spatial demography," Scientific Data, vol. 4, Art. no. 170004, 2017.',
    'D. L. Huff, "Defining and estimating a trading area," Journal of Marketing, vol. 28, no. 3, pp. 34-38, 1964.',
    'M. Ester, H.-P. Kriegel, J. Sander and X. Xu, "A density-based algorithm for discovering clusters in large spatial databases with noise," in Proc. KDD, 1996, pp. 226-231.',
    'R. J. G. B. Campello, D. Moulavi and J. Sander, "Density-based clustering based on hierarchical density estimates," in PAKDD 2013, LNCS 7819, pp. 160-172.',
    'T. Chen and C. Guestrin, "XGBoost: A scalable tree boosting system," in Proc. KDD, 2016, pp. 785-794.',
    'V. Sanh, L. Debut, J. Chaumond and T. Wolf, "DistilBERT, a distilled version of BERT: smaller, faster, cheaper and lighter," arXiv:1910.01108, 2019.',
    'M. Grootendorst, "BERTopic: Neural topic modeling with a class-based TF-IDF procedure," arXiv:2203.05794, 2022.',
    'J. Redmon, S. Divvala, R. Girshick and A. Farhadi, "You only look once: Unified, real-time object detection," in Proc. CVPR, 2016, pp. 779-788.',
    'E. Xie et al., "SegFormer: Simple and efficient design for semantic segmentation with transformers," in Advances in Neural Information Processing Systems, vol. 34, 2021.',
    'D. Lam et al., "xView: Objects in context in overhead imagery," arXiv:1802.07856, 2018.',
    'A. Van Etten, D. Lindenbaum and T. M. Bacastow, "SpaceNet: A remote sensing dataset and challenge series," arXiv:1807.01232, 2018.',
    'S. P. Lloyd, "Least squares quantization in PCM," IEEE Trans. Information Theory, vol. 28, no. 2, pp. 129-137, 1982.',
    'F. Pedregosa et al., "Scikit-learn: Machine learning in Python," J. Machine Learning Research, vol. 12, pp. 2825-2830, 2011.',
    'G. Salton and C. Buckley, "Term-weighting approaches in automatic text retrieval," Information Processing & Management, vol. 24, no. 5, pp. 513-523, 1988.',
    'J. Devlin, M.-W. Chang, K. Lee and K. Toutanova, "BERT: Pre-training of deep bidirectional transformers for language understanding," in Proc. NAACL-HLT, 2019, pp. 4171-4186.',
    'O. Ronneberger, P. Fischer and T. Brox, "U-Net: Convolutional networks for biomedical image segmentation," in MICCAI 2015, LNCS 9351, pp. 234-241.',
    'P. J. Rousseeuw, "Silhouettes: A graphical aid to the interpretation and validation of cluster analysis," J. Computational and Applied Mathematics, vol. 20, pp. 53-65, 1987.',
    'D. L. Davies and D. W. Bouldin, "A cluster separation measure," IEEE Trans. Pattern Analysis and Machine Intelligence, vol. PAMI-1, no. 2, pp. 224-227, 1979.',
    'L. Hubert and P. Arabie, "Comparing partitions," J. Classification, vol. 2, no. 1, pp. 193-218, 1985.',
]
for i, r in enumerate(refs, 1):
    q = para(f"[{i}] {r}", size=9.5, counted=False, space_after=2)
    q.paragraph_format.left_indent = Cm(0.9)
    q.paragraph_format.first_line_indent = Cm(-0.9)

# ------------------------------------------------------------------ annexures (not counted)
doc.add_page_break()
para("Annexure A: Dataset Description", bold=True, size=13, counted=False)
para("A.1 Sources, access and licences", bold=True, counted=False, keep=True)
table_rows = [
    ["OpenStreetMap points of interest and roads", "Overpass API, queried 19 Nov 2026", "ODbL 1.0; attribute © OpenStreetMap contributors"],
    ["WorldPop India 2020, 1 km count raster", "data.worldpop.org, file ind_ppp_2020_1km_Aggregated.tif (19.1 MB)", "CC BY 4.0"],
    ["Reviews", "None loaded", "Licensed exports required; no scraping"],
    ["Satellite imagery", "None loaded", "Provider terms must permit use"],
]
table("Table A1. Data sources.", ["Source", "Access", "Licence"], table_rows, widths=[5.4, 6.0, 5.2], size=8.5)
para("A.2 Size and classes", bold=True, counted=False, keep=True)
para("The dataset has 539 points of interest in nine categories (counts in Table 3), 106,832 road segments, and "
     "1,558 grid cells. There is no target variable, and therefore no class balancing or train, validation and test "
     "split. Missing names affect 30.6% of points of interest.", counted=False, align="j")
para("A.3 Grid feature table", bold=True, counted=False, keep=True)
feat = [
    ["grid_id", "text", "Cell identifier (row and column)", "g000_000 to g040_037"],
    ["population_density", "float", "People per km², WorldPop 2020", "10.2 to 20,190"],
    ["competitor_density", "float", "QSR outlets per km²", "0 and above"],
    ["commercial_density", "float", "Commercial and shopping points per km²", "0 and above"],
    ["residential_density", "float", "Residential points per km²", "0 and above"],
    ["road_density", "float", "Kilometres of road per km²", "0 and above"],
    ["education_count", "int", "Colleges and universities in cell", "0 and above"],
    ["customer_sentiment", "float", "Mean competitor review sentiment (0 to 1); neutral fill if none; switched off when constant", "0 to 1"],
    ["infrastructure_growth", "float", "Growth index from change detection; 0 and switched off when unavailable", "0 to 1"],
    ["location_attractiveness", "float", "Weighted score, Eq. (4)", "0 to 100"],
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
para("A.4 Preprocessing", bold=True, counted=False, keep=True)
para("Cleaning, gridding and scaling follow Section 3.3. Duplicates were removed by identifier and by name, category "
     "and location.", counted=False, align="j")
para("A.5 Prototype interface (synthetic demonstration data)", bold=True, counted=False, keep=True)
figure(SHOT, 12.0, "Fig. A1. Opportunity map on the globe. This screenshot uses SYNTHETIC demonstration data, "
                   "not the real data of Section 4. Green: high tier; yellow: moderate; white outline: under-served.")
para("A.6 Ethics", bold=True, counted=False, keep=True)
para("The data contain business locations and aggregate population counts only. No personal data, user accounts or "
     "individual reviews were processed.", counted=False, align="j")

doc.add_page_break()
para("Annexure B: Code", bold=True, size=13, counted=False)
para("The full implementation is in the project folder GeoMarket-AI (backend) and gods-eye-view (interface fork). "
     "Selected listings follow.", counted=False, align="j")


def listing(title, code):
    para(title, bold=True, counted=False, keep=True)
    p = doc.add_paragraph()
    r = p.add_run(code)
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    p.paragraph_format.left_indent = Cm(0.5)


listing("Listing B.1 Environment",
        "Python 3.13; pandas 2.3.1; numpy 2.3.2; scikit-learn 1.7.1; xgboost 3.0.4; fastapi 0.139; rasterio 1.5.2\n"
        "Windows 11, CPU only")
listing("Listing B.2 Competitor clustering (models/clustering/dbscan.py)",
        "model = DBSCAN(eps=eps_m / EARTH_RADIUS_M, min_samples=min_samples,\n"
        "               metric=\"haversine\", algorithm=\"ball_tree\")\n"
        "labels = model.fit_predict(np.radians(points[[\"latitude\", \"longitude\"]]))")
listing("Listing B.3 Scoring weights (models/prediction/scoring.py)",
        "WEIGHTS = {  # feature: (weight, direction); rescaled if a feature is constant\n"
        "  \"population_density\": (0.22, +1), \"commercial_density\": (0.15, +1),\n"
        "  \"residential_density\": (0.10, +1), \"education_count\": (0.10, +1),\n"
        "  \"road_density\": (0.10, +1), \"infrastructure_growth\": (0.08, +1),\n"
        "  \"competitor_density\": (0.15, -1), \"customer_sentiment\": (0.10, -1)}")
listing("Listing B.4 Population sampling (data_collection/population_collector.py)",
        "vals = [v[0] for v in src.sample(zip(grid.longitude, grid.latitude))]\n"
        "pixel_km2 = (res_y*111.32) * (res_x*111.32*np.cos(np.radians(lat)))\n"
        "population_density = vals / pixel_km2")
listing("Listing B.5 Reproducibility",
        "Random seed 42 throughout. Rebuild the real dataset:\n"
        "  python scripts/build_dataset.py --source osm\n"
        "Run the 51 automated tests:  python -m pytest -q")

out = HERE / "GeoMarket-AI_Project_Synopsis.docx"
doc.save(out)

words = sum(len(t.split()) for t in BODY_WORDS)
print("saved", out)
print("counted words (Abstract to Future Work, incl. tables and equations):", words)
