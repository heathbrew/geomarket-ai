"""Build the GeoMarket AI term paper (Word), in the research-paper master template."""
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).parent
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

BODY = []
COUNTING = True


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


# ================================================================== title block
para("GeoMarket AI: Geospatial Machine Learning for Competitor Intelligence and Market Opportunity "
     "Detection in Quick Service Restaurants", bold=True, size=16, align="c", counted=False, after=4)
para("Term paper · Pilot study: Bhubaneswar, Odisha, India", italic=True, align="c", counted=False)
para("Ayushman Pranav¹ (ORCID iD: 0009-0002-7907-0724)", bold=True, align="c", counted=False, after=2)
para("¹ Post Graduate Diploma in Management (PGDM), International Management Institute (IMI) Bhubaneswar, "
     "Bhubaneswar, Odisha, India", align="c", size=10, counted=False, after=2)
para("Email: theayushmanpranav@gmail.com", align="c", size=10, counted=False)
para("Software, dataset and scripts: github.com/heathbrew/geomarket-ai (public repository). Figures describe the "
     "prototype as of December 2026; none is a validated forecast of outlet performance.",
     italic=True, size=9.5, align="c", counted=False)

# ================================================================== abstract
h1("Abstract")
body("Choosing where to open a restaurant outlet is costly to reverse, yet competitor, demand and land-use evidence is "
     "scattered across unconnected sources. This study introduces GeoMarket AI, a reproducible geospatial pipeline that "
     "ranks 500 m cells of a city for quick service restaurant (QSR) siting and explains every score. It combines "
     "OpenStreetMap, Overture Maps places, WorldPop population and ESA WorldCover land cover for Bhubaneswar, India, "
     "giving 2,223 points of interest and 1,558 grid cells. The method merges sources after de-duplication, derives eight "
     "market features, clusters competitors with DBSCAN and HDBSCAN, segments cells with K-Means, and scores cells with a "
     "transparent weighted index that switches off features lacking variation. Merging Overture places raised the competitor "
     "count from 35 to 149 and the DBSCAN clusters from 5 to 17, and K-Means segments were stable, with an adjusted Rand "
     "index of 0.98. The score ranks cells mainly by built-up land and population (Spearman 0.90 and 0.78), and its top "
     "decile is stable under 20% weight perturbations (mean overlap 0.96). The index is not validated against sales, so it "
     "is a screening tool that requires field verification.")
para("Keywords: geospatial machine learning; site selection; DBSCAN; Overture Maps; OpenStreetMap; WorldPop; "
     "land cover; quick service restaurants", italic=True, size=10, counted=False)

# ================================================================== 1 introduction
h1("1  Introduction")
body("Location is among the most consequential decisions a food-service business makes. A lease, a fit-out and a staff "
     "base are committed before the first sale, so a poorly chosen site is expensive to correct. In fast-growing Indian "
     "cities such as Bhubaneswar, commercial corridors expand faster than directories are updated, and decisions are "
     "often made on partial evidence.")
body("A siting decision needs at least five kinds of information: where competitors operate, how many people live "
     "nearby, how the land is used, how reachable the place is, and how customers feel about existing outlets. In practice "
     "these are collected separately through surveys, broker advice and ad hoc map searches, which makes the analysis slow, "
     "hard to repeat and difficult to audit.")
body("Open data now covers much of this need. OpenStreetMap supplies volunteered places and roads [1], WorldPop publishes "
     "gridded population estimates [2], Overture Maps merges place records from several contributors under open licences "
     "[3], and ESA WorldCover maps land cover at 10 m [4]. Classical retail theory, notably the Huff trade-area model [5], "
     "explains how attractiveness and distance shape store patronage, but it presumes consumer or sales data that open "
     "sources do not provide. Commercial siting tools exist, yet their scoring logic is proprietary and cannot be inspected.")
body("This study builds an open and inspectable alternative. GeoMarket AI collects the open sources above, divides the "
     "city into 500 m cells, derives market features per cell, clusters competitor locations, and scores each cell with an "
     "explicit weighted index. Results are served by a separate web service and drawn on the three-dimensional globe of "
     "God's Eye View, an open-source geospatial platform. Every score is returned with its evidence, and any result "
     "computed from synthetic data is labelled as such.")
body("The contributions of this paper are:")
numbered([
    "An open-data pipeline that merges OpenStreetMap and Overture places after de-duplication and builds a 1,558-cell, "
    "500 m marketing dataset for Bhubaneswar, keeping source and licence for every record.",
    "A measured coverage ablation showing that adding Overture places raises competitors from 35 to 149 and DBSCAN "
    "clusters from 5 to 17, with the cluster-quality metrics reported.",
    "A transparent eight-feature scoring index with per-cell evidence that switches off features without variation, "
    "together with rank-agreement and weight-perturbation analyses of what the index actually measures.",
    "An integrated globe layer and a five-screen web application, both reading the same real dataset, with a "
    "one-command local setup.",
    "A documented evaluation plan for the language, vision and supervised modules that need data not yet obtained.",
])
body("The remainder of the paper is organised as follows: Section 2 reviews related work, Section 3 describes the "
     "methodology, Section 4 reports results and analysis, and Sections 5 to 7 give the conclusion, limitations and "
     "future work.")

# ================================================================== 2 literature review
h1("2  Literature Review")
body("Related work falls into four groups: open geographic and population data, trade-area theory, density-based and "
     "supervised learning methods, and language and vision models for reviews and imagery. Table 1 summarises "
     "representative contributions and the gap each leaves for restaurant siting.")
table("Table 1. Related work and research gaps.", ["Citation", "Summary", "Research gap"], [
    ["[1] Haklay and Weber, 2008", "Describes OpenStreetMap as a volunteered, user-generated street map.",
     "Completeness of commercial places varies by city and is rarely measured."],
    ["[2] Tatem, 2017", "Presents WorldPop open gridded population datasets.",
     "Population layers are not combined with business locations for siting."],
    ["[3] Overture Maps Foundation, 2026", "Publishes open places merged from several contributors, with per-record licences.",
     "Third-party records can be stale; coverage and accuracy for Indian cities are unreported."],
    ["[4] Zanaga et al., 2022", "Provides ESA WorldCover, a 10 m global land-cover map.",
     "Shows built-up land, not individual buildings or commercial use."],
    ["[5] Huff, 1964", "Defines a probabilistic trade-area model of attractiveness and distance.",
     "Needs consumer or sales data and has no automated geospatial pipeline."],
    ["[6] Ester et al., 1996", "Introduces DBSCAN, density clustering that labels sparse points as noise.",
     "Rarely combined with demand and land-use features for restaurant siting."],
    ["[7] Campello et al., 2013", "Proposes HDBSCAN, hierarchical density clustering without a fixed radius.",
     "Behaviour on small, sparse place sets is seldom reported."],
    ["[8] Chen and Guestrin, 2016", "Presents XGBoost, a scalable gradient-boosted tree system.",
     "Requires validated outcome labels, which open data does not contain."],
    ["[9] Sanh et al., 2019", "Describes DistilBERT, a smaller and faster distilled BERT.",
     "General sentiment models are not tuned to aspects of local food outlets."],
    ["[10] Grootendorst, 2022", "Introduces BERTopic, transformer-based topic modelling.",
     "Complaint topics are not linked to geographic cells."],
    ["[11] Redmon et al., 2016", "Presents YOLO, real-time single-pass object detection.",
     "Needs labelled overhead imagery; restaurants are not visible at open resolutions."],
    ["[12] Xie et al., 2021", "Presents SegFormer, a transformer for semantic segmentation.",
     "Land-use training data for Indian cities is scarce."],
    ["[13] Lam et al., 2018; [14] Van Etten et al., 2018", "Provide xView and SpaceNet overhead-imagery datasets.",
     "Licences and geography differ from the pilot city and from commercial use."],
], widths=[3.5, 6.4, 6.7], size=8.5)
body("The table shows that each ingredient of data-driven siting exists in isolation: open place, population and land-"
     "cover data, density clustering, supervised learning, and language and vision models. What is missing is an open, "
     "inspectable pipeline that joins them at neighbourhood scale, measures how much each additional source changes the "
     "result, states which parts are measured and which are assumed, and delivers the outcome in an interactive "
     "geographic interface. This study addresses this gap by assembling and evaluating such a pipeline for one city.")

# ================================================================== 3 methodology
h1("3  Proposed Methodology")
h2("3.1  Overview")
body("Figure 1 shows the workflow. Open sources are acquired, validated and aggregated onto a regular grid. Intelligence "
     "modules then operate on the grid and its points: geospatial machine learning, language analysis of reviews, and "
     "computer vision. Their outputs feed a transparent scoring index, which a supervised model is intended to replace "
     "once outlet-performance data exist. A FastAPI service delivers results to a web application and to a globe layer. "
     "Solid borders mark stages implemented and run on the real dataset, and dashed borders mark stages that await data "
     "or training.")
figure(HERE / "workflow.png", 16.4, "Fig. 1. Methodology workflow of GeoMarket AI.")
h2("3.2  Data summary")
body("The study area is a 20 km by 20 km box over Bhubaneswar. Places and roads come from OpenStreetMap through the "
     "Overpass interface, and a second place set comes from the Overture Maps release of 18 November 2026. Population "
     "comes from the WorldPop 2020 1 km raster for India, and land cover from the ESA WorldCover 2021 map. The area is "
     "divided into 1,558 cells of 500 m, and every record keeps its source, date and licence (see Annexure A).")
h2("3.3  Preprocessing")
body("The following steps were applied. Step 1: Overture places were read for the study box, closed places and places "
     "with confidence below 0.5 were removed, and categories were mapped to the platform's nine classes. Step 2: "
     "coordinates were validated, and records outside the box or duplicated by identifier were dropped. Step 3: each "
     "Overture place was compared with OpenStreetMap places of the same group within 50 m, where restaurants, fast-food "
     "outlets and cafes form one food group. A place was treated as a duplicate when the names were similar, one name "
     "extended the other, or either name was missing, and OpenStreetMap records always took precedence.")
body("Step 4: each place and each road-segment midpoint was assigned to a cell by integer division of its offset from the "
     "south-west corner, and counts were converted to densities per square kilometre. Step 5: the population raster, "
     "whose pixels are about 1 km wide, was sampled at each cell centre and divided by the pixel's ground area, so "
     "neighbouring cells inside one pixel share a value. Step 6: the land-cover map was reduced to the share of each "
     "cell covered by built-up land, vegetation, cropland and water using cumulative sums over the raster. Step 7: "
     "features were scaled by a robust min-max transform clipped at the 5th and 95th percentiles.")
h2("3.4  Models and algorithms")
body("Distances use the haversine formula, where R is the Earth radius and φ and λ denote latitude and longitude:")
equation("d = 2R · arcsin( √( sin²(Δφ/2) + cos φ₁ · cos φ₂ · sin²(Δλ/2) ) )", 1)
body("Competitor clustering. DBSCAN [6] declares a competitor a core point when at least m outlets, itself included, lie "
     "within radius ε, and groups points reachable from core points:")
equation("N_ε(p) = { q : d(p, q) ≤ ε },   p is core if |N_ε(p)| ≥ m", 2)
body("where ε = 300 m and m = 3, and isolated outlets are labelled as noise. HDBSCAN [7] is run as a check that removes "
     "the fixed radius, with a minimum cluster size of 4. Competitors are fast-food outlets and outlets of known quick "
     "service brands.")
body("Market segmentation. K-Means [15] partitions standardised cell features into k segments by minimising the "
     "within-segment squared distance, implemented in 'scikit-learn' [16]:")
equation("J = Σₖ Σ_{x ∈ Cₖ} ‖ x − μₖ ‖²", 3)
body("where Cₖ is segment k and μₖ its centroid. Segments are named from the position of their centroid among the others.")
body("Opportunity score. Each feature j is normalised to x̃ⱼ in [0, 1], inverted where lower is better, and combined with "
     "fixed weights wⱼ that sum to one after any rescaling:")
equation("S = 100 · Σⱼ wⱼ · x̃ⱼ′,    x̃ⱼ′ = x̃ⱼ  or  1 − x̃ⱼ", 4)
body("The nominal weights are 0.20 for population density, 0.13 for commercial density, 0.15 for competitor density "
     "(inverted), 0.10 each for residential density, nearby colleges and universities and road density, 0.08 each for "
     "built-up share and infrastructure growth, and 0.06 for competitor customer sentiment (inverted). A feature with no "
     "variation across the study area cannot rank cells, so it is switched off and the remaining weights are rescaled. "
     "On the real data, sentiment and infrastructure growth were switched off, giving effective weights of 0.23 for "
     "population, 0.17 for competitor density, 0.15 for commercial density, 0.12 each for residential density, education "
     "and roads, and 0.09 for built-up share.")
body("A cell is flagged under-served when its mean demand feature lies in the top tenth of cells, it contains no "
     "competitor, and at least one competitor lies in the surrounding three-by-three block of cells, about 1.5 km. "
     "The index is a stated assumption that demand raises attractiveness and competition lowers it. It is not trained.")
body("Supervised model (planned). Once validated outlet-performance data exist, gradient-boosted trees [8] will replace "
     "the index, fitted to reduce a regularised objective:")
equation("L = Σᵢ l(yᵢ, ŷᵢ) + Σₖ Ω(fₖ),    Ω(f) = γT + ½ λ ‖w‖²", 5)
body("where l is the squared error, T the number of leaves and w the leaf weights. Cells are grouped into blocks of six "
     "by six cells for cross-validation, so that neighbouring cells never appear in both training and test folds.")
body("Language and vision (implemented, not trained). Review sentiment is scored by a word-list model by default, with "
     "DistilBERT [9], a distilled form of BERT [17], as the intended classifier after fine-tuning. Reviews are assigned to "
     "pricing, quality, service, parking, accessibility or ambience by keyword matching, and TF-IDF [18] and topic "
     "modelling [10] surface recurring complaints. Bi-temporal change detection compares two aligned images after "
     "brightness matching. YOLO [11] and a segmentation network such as SegFormer [12] or U-Net [19] are intended for "
     "buildings and land use once labelled imagery, for example from xView [13] and SpaceNet [14], is licensed.")
h2("3.5  Experimental setup")
table("Table 2. Experimental setup.", ["Item", "Setting"], [
    ["Hardware", "Windows 11 laptop, CPU only; no GPU used"],
    ["Software", "Python 3.13; pandas 2.3.1; NumPy 2.3.2; scikit-learn 1.7.1; XGBoost 3.0.4; FastAPI 0.139"],
    ["Interface", "God's Eye View fork: Vue 3, Pinia, CesiumJS, Vite; production build served by its preview server"],
    ["Grid", "500 m by 500 m cells over a 20 km by 20 km box; 1,558 cells"],
    ["Place merge", "Radius 50 m; name similarity 0.6; Overture confidence at least 0.5"],
    ["DBSCAN / HDBSCAN", "ε = 300 m, m = 3, haversine; minimum cluster size 4"],
    ["K-Means", "k = 4; 10 initialisations; random seed 42; standardised features"],
    ["Under-served rule", "Top-decile demand; no competitor in the cell; at least one in the 3 by 3 block"],
    ["XGBoost (configured)", "300 trees; depth 4; learning rate 0.05; subsample 0.9; not trained on real data"],
    ["Random seed", "42 for all stochastic steps"],
], widths=[4.0, 12.6], size=9)
h2("3.6  Evaluation metrics")
body("Clustering is judged by the silhouette score [20], where a(i) is the mean distance of point i to its own segment and "
     "b(i) its mean distance to the nearest other segment, by the Davies-Bouldin index [21], and by stability, measured "
     "as the adjusted Rand index [22] between runs with different seeds:")
equation("s(i) = ( b(i) − a(i) ) / max( a(i), b(i) )", 6)
body("Because no outcome variable exists, the index is characterised in two further ways. First, the Spearman rank "
     "correlation [23] between the index and single-feature rankings shows what the index mostly measures. Second, "
     "500 random perturbations that multiply each effective weight by a factor between 0.8 and 1.2 test whether the "
     "top-decile cells persist. Planned supervised evaluation uses mean absolute error, root mean squared error and R² "
     "under spatial-block cross-validation, and planned sentiment evaluation uses accuracy, precision, recall, F1-score "
     "and a confusion matrix.")

# ================================================================== 4 results
h1("4  Results and Analysis")
h2("4.1  Setup")
body("The pipeline was run on real data collected in November and December 2026. The methods in this section are "
     "unsupervised or rule-based, so no train and test split applies, and all stochastic steps used seed 42. "
     "Table 3 lists the data used.")
table("Table 3. Real data used for Bhubaneswar.", ["Item", "Count"], [
    ["OpenStreetMap places", "539"],
    ["Overture places in the study box", "21,855"],
    ["Overture places usable after filters", "1,781"],
    ["Duplicates removed / places added", "97 / 1,684"],
    ["Places after merging (named)", "2,223 (92.6%)"],
    ["Restaurant / college / hospital / cafe", "738 / 476 / 329 / 224"],
    ["Residential / fast food / commercial", "198 / 142 / 61"],
    ["Shopping centre / university", "46 / 9"],
    ["Road segments (total length)", "106,832 (3,230 km)"],
    ["Competitor outlets", "149"],
    ["Cells containing a competitor", "79 of 1,558"],
    ["Land cover: built-up / cropland / tree / grass", "21.3% / 34.4% / 30.1% / 10.7%"],
], widths=[10.6, 6.0])
h2("4.2  Main results")
body("Table 4 reports clustering and segmentation. With ε = 300 m, DBSCAN groups 86 of the 149 competitors into 17 "
     "clusters. Widening the radius to 500 m gives 17 clusters and 102 clustered outlets, and HDBSCAN gives 17 clusters "
     "and 112 clustered outlets. The three settings agree on the number of clusters, which suggests that the competitor "
     "hot spots are not an artefact of one radius.")
table("Table 4. Clustering and segmentation results.", ["Method / setting", "Clusters or k", "Result"], [
    ["DBSCAN, ε = 300 m, m = 3", "17", "86 of 149 outlets clustered"],
    ["DBSCAN, ε = 500 m, m = 3", "17", "102 of 149 outlets clustered"],
    ["HDBSCAN, min size 4", "17", "112 of 149 outlets clustered"],
    ["K-Means, k = 3", "3", "Silhouette 0.58; Davies-Bouldin 1.25"],
    ["K-Means, k = 4", "4", "Silhouette 0.58; Davies-Bouldin 0.97"],
    ["K-Means, k = 5", "5", "Silhouette 0.58; Davies-Bouldin 0.78"],
    ["K-Means stability, k = 4", "4", "Mean adjusted Rand index 0.98"],
], widths=[6.4, 3.4, 6.8])
body("K-Means segments are very stable across seeds, with an adjusted Rand index of 0.98. The silhouette score is flat at "
     "0.58 for k from 3 to 5, so it does not identify a best k, and the choice of k = 4 was made for interpretability and "
     "not by the metric. Table 5 reports the opportunity score and what it measures.")
table("Table 5. Opportunity score on real data.", ["Quantity", "Value"], [
    ["Cells in high / moderate / low tier", "66 / 263 / 1,229"],
    ["Score range (minimum – mean – maximum)", "10.8 – 29.3 – 73.8"],
    ["Cells flagged under-served", "83 of 1,558 (5.3%)"],
    ["Features switched off (no variation)", "Customer sentiment; infrastructure growth"],
    ["Spearman: index versus built-up share", "0.90"],
    ["Spearman: index versus population density", "0.78"],
    ["Spearman: index versus commercial density", "0.23"],
    ["Spearman: index versus raw competitor density", "0.13"],
    ["Top-decile overlap under ±20% weight noise (mean / minimum)", "0.96 / 0.93"],
    ["Rank correlation with base score under noise (mean / minimum)", "1.00 / 0.99"],
], widths=[10.6, 6.0])
h2("4.3  Baseline comparison")
body("No comparison against outcomes has been run, because no outlet-performance variable exists. Table 6 therefore "
     "compares the index with simple single-feature rankings by agreement, which shows what the index mostly measures but "
     "not whether it is correct. The index is strongly aligned with built-up share (0.90) and population (0.78), and only "
     "weakly with competitor density (0.13), because only 79 cells contain any competitor and the rest are tied.")
table("Table 6. Planned outcome-based baseline comparisons.", ["Baseline", "What it tests", "Metric"], [
    ["Random ranking", "Whether any signal exists", "Rank correlation with outlet revenue"],
    ["Population-only ranking", "Value of non-demographic features", "Rank correlation; MAE"],
    ["Competitor-density-only ranking", "Value of demand features", "Rank correlation; MAE"],
    ["Huff gravity model [5]", "Value over classical theory", "RMSE; R²"],
    ["Weighted index versus XGBoost", "Value of learning the weights", "MAE; RMSE; R² under spatial CV"],
], widths=[5.0, 6.0, 5.6])
h2("4.4  Ablation: effect of the additional place source")
body("To measure what the second place source adds, the pipeline was run on OpenStreetMap alone and on the merged set. "
     "Table 7 shows the result. Merging raised places from 539 to 2,223 and restaurants from 66 to 738, and competitors "
     "from 35 to 149. Cells containing a competitor rose from 23 to 79, and DBSCAN clusters from 5 to 17. Cluster "
     "quality and stability were essentially unchanged (silhouette 0.59 and 0.58, adjusted Rand index 0.97 and 0.98), so "
     "the gain is in coverage and not in segment quality. The OpenStreetMap-only run predates the built-up feature, so its "
     "score statistics are not strictly comparable.")
table("Table 7. Coverage ablation.", ["Measure", "OpenStreetMap only", "OpenStreetMap + Overture"], [
    ["Places", "539", "2,223"],
    ["Restaurants / fast food / cafes", "66 / 31 / 28", "738 / 142 / 224"],
    ["Competitors", "35", "149"],
    ["Cells containing a competitor", "23", "79"],
    ["DBSCAN clusters (ε = 300 m)", "5 (18 of 35 outlets)", "17 (86 of 149 outlets)"],
    ["K-Means k = 4: silhouette / Davies-Bouldin", "0.59 / 0.92", "0.58 / 0.97"],
    ["Adjusted Rand index, k = 4", "0.97", "0.98"],
    ["High-tier cells", "5", "66"],
    ["Cells flagged under-served", "55", "83"],
], widths=[6.6, 4.8, 5.2])
h2("4.5  Case study: diagnosing and correcting the prototype")
body("Running on real data exposed two weaknesses that synthetic data had hidden, and both were corrected. Step 1: the "
     "first under-served rule, top-fifth demand with at most one competitor, was applied to the OpenStreetMap-only data. "
     "Step 2: it flagged 307 of 1,558 cells, or 19.7%, far too many to be a useful shortlist. Step 3: the cause was "
     "competitor sparsity, since 1,535 cells held no competitor, so only the demand threshold selected cells. Step 4: the "
     "sentiment feature was found constant, because no reviews were loaded, and, being inverted, it added exactly 10 "
     "points to every cell without ranking any.")
body("Step 5: the rule was tightened to top-decile demand, no competitor in the cell and a competitor in the surrounding "
     "block, which reduced the flagged cells to 55. Step 6: features without variation were switched off and the weights "
     "rescaled. Each correction is covered by an automated test, and the switched-off features are named in every report.")
h2("4.6  Interpretation")
body("The results support the first three contributions. A 1,558-cell dataset was built from four open sources, the "
     "second place source changed the competitor picture substantially, and every score carries traceable evidence. They "
     "also show what the index is. Its ranking follows built-up land and population, its top cells persist under weight "
     "noise, and competition and sentiment currently add little, because only 79 cells contain a competitor and no "
     "reviews are loaded. The index should therefore be read as a demand-driven screening ranking. Because Overture "
     "records are third-party and unverified, the competitor counts may include stale outlets, and a field sample is "
     "needed before the 149 competitors are treated as ground truth.")

# ================================================================== 5-7
h1("5  Conclusion")
body("This study introduced GeoMarket AI, an open-data pipeline that turns map, place, population and land-cover "
     "information into a ranked, evidence-linked market map for quick service restaurants in Bhubaneswar. Merging "
     "OpenStreetMap and Overture places produced 2,223 places in 1,558 cells and 149 competitors, which DBSCAN grouped "
     "into 17 clusters.")
body("K-Means segmentation was stable, with a silhouette score of 0.58, a Davies-Bouldin index of 0.97 and an adjusted Rand "
     "index of 0.98 at k = 4. The weighted index placed 66 cells in the high tier and flagged 83 as under-served, ranks "
     "cells mainly by built-up land and population, and kept 96% of its top decile under weight noise. The coverage "
     "ablation showed that the second place source raised competitors from 35 to 149 without changing cluster quality.")
body("The practical implication is that an inspectable site-screening tool can be assembled and run locally from open "
     "data alone, provided its limits are stated. It should shortlist areas for field verification and not forecast "
     "outlet revenue.")
h1("6  Limitations")
numbered([
    "Overture places are third-party records of unmeasured accuracy; no outlet was verified on the ground, and category "
    "mapping treats pizza and burger restaurants as fast food and may count coaching institutes as colleges.",
    "No outcome variable exists, so the weights are assumptions, and rank agreement with baselines does not show that the "
    "index is correct.",
    "Population comes from a 1 km raster and land cover from a 10 m annual map, so both are coarser than individual "
    "sites and shared by neighbouring cells.",
    "Reviews, sentiment, vision and supervised models were not evaluated on real data, and competitor and sentiment "
    "features therefore contribute little to the current ranking.",
])
h1("7  Future Work")
numbered([
    "Verify a field sample of 200 to 300 outlets, which would measure the recall and staleness of each place source.",
    "Obtain licensed reviews and outlet-performance data, fine-tune DistilBERT and train XGBoost under spatial "
    "cross-validation, which would test whether learned weights outperform the index.",
    "Add a change-based infrastructure-growth feature from building footprints or land-cover change, replacing the "
    "currently switched-off placeholder.",
    "Run the outcome-based baseline comparisons of Table 6 with confidence intervals.",
    "Calibrate the under-served rule against field visits or outlet openings, which would show whether the 83 flagged "
    "cells are genuine gaps.",
])

# ================================================================== references (not counted)
COUNTING = False
p = para("References", bold=True, size=13, counted=False, keep=True)
p.paragraph_format.space_before = Pt(12)
refs = [
    'M. Haklay and P. Weber, "OpenStreetMap: User-generated street maps," IEEE Pervasive Computing, vol. 7, no. 4, pp. 12-18, 2008.',
    'A. J. Tatem, "WorldPop, open data for spatial demography," Scientific Data, vol. 4, Art. no. 170004, 2017.',
    'Overture Maps Foundation, "Overture Maps places data, release 2026-11-18.0," https://overturemaps.org, accessed Dec. 2026.',
    'D. Zanaga et al., "ESA WorldCover 10 m 2021 v200," Zenodo, 2022, doi:10.5281/zenodo.7254221.',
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
    'J. Devlin, M.-W. Chang, K. Lee and K. Toutanova, "BERT: Pre-training of deep bidirectional transformers for language understanding," in Proc. NAACL-HLT, 2019, pp. 4171-4186.',
    'G. Salton and C. Buckley, "Term-weighting approaches in automatic text retrieval," Information Processing & Management, vol. 24, no. 5, pp. 513-523, 1988.',
    'O. Ronneberger, P. Fischer and T. Brox, "U-Net: Convolutional networks for biomedical image segmentation," in MICCAI 2015, LNCS 9351, pp. 234-241.',
    'P. J. Rousseeuw, "Silhouettes: A graphical aid to the interpretation and validation of cluster analysis," J. Computational and Applied Mathematics, vol. 20, pp. 53-65, 1987.',
    'D. L. Davies and D. W. Bouldin, "A cluster separation measure," IEEE Trans. Pattern Analysis and Machine Intelligence, vol. PAMI-1, no. 2, pp. 224-227, 1979.',
    'L. Hubert and P. Arabie, "Comparing partitions," J. Classification, vol. 2, no. 1, pp. 193-218, 1985.',
    'C. Spearman, "The proof and measurement of association between two things," American Journal of Psychology, vol. 15, no. 1, pp. 72-101, 1904.',
]
for i, r in enumerate(refs, 1):
    q = para(f"[{i}] {r}", size=9.5, counted=False, after=2)
    q.paragraph_format.left_indent = Cm(0.9)
    q.paragraph_format.first_line_indent = Cm(-0.9)

# ================================================================== annexures
doc.add_page_break()
para("Annexure A: Dataset Description", bold=True, size=13, counted=False)
para("A.1 Sources, access and licences", bold=True, counted=False, keep=True)
rows = [
    ["OpenStreetMap places and roads", "Overpass API, queried Nov 2026", "ODbL 1.0; © OpenStreetMap contributors"],
    ["Overture Maps places", "Release 2026-11-18.0, Bhubaneswar box (2.1 MB parquet)", "CDLA-Permissive-2.0, Apache-2.0, CC0-1.0 per record"],
    ["WorldPop India 2020, 1 km", "worldpop.org, ind_ppp_2020_1km_Aggregated.tif (19.1 MB)", "CC BY 4.0"],
    ["ESA WorldCover 2021 v200", "Bhubaneswar window of tile N18E084 (0.5 MB)", "CC BY 4.0"],
    ["Reviews; satellite imagery", "None loaded", "Licensed sources required; no scraping"],
]
table("Table A1. Data sources.", ["Source", "Access", "Licence"], rows, widths=[5.0, 6.4, 5.2], size=8.5)
para("A.2 Size and classes", bold=True, counted=False, keep=True)
para("The merged set has 2,223 places in nine categories (Table 3), 106,832 road segments and 1,558 grid cells. There is "
     "no target variable, so no class balancing or train, validation and test split applies. Missing names affect 7.4% "
     "of places. Overture records were kept at confidence 0.5 or above, and 21,855 places in the box reduced to 1,781 "
     "usable ones, of which 1,684 were added after removing 97 duplicates.", counted=False, align="j")
para("A.3 Grid feature table", bold=True, counted=False, keep=True)
feat = [
    ["grid_id", "text", "Cell identifier (row and column)", "g000_000 to g040_037"],
    ["population_density", "float", "People per km², WorldPop 2020", "10.2 to 20,190"],
    ["competitor_density", "float", "QSR outlets per km²", "0 and above"],
    ["commercial_density", "float", "Commercial and shopping places per km²", "0 and above"],
    ["residential_density", "float", "Residential places per km²", "0 and above"],
    ["road_density", "float", "Kilometres of road per km²", "0 and above"],
    ["education_count", "int", "Colleges and universities in cell", "0 and above"],
    ["builtup_share", "float", "Share of cell that is built-up land (WorldCover)", "0 to 1"],
    ["customer_sentiment", "float", "Mean competitor review sentiment; switched off when constant", "0 to 1"],
    ["infrastructure_growth", "float", "Change-based growth index; switched off when unavailable", "0 to 1"],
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
para("A.4 Preprocessing and ethics", bold=True, counted=False, keep=True)
para("Cleaning, merging, gridding and scaling follow Section 3.3. The data contain business locations, aggregate "
     "population counts and land-cover shares only; no personal data, user accounts or individual reviews were "
     "processed. Merging with OpenStreetMap makes the combined database subject to ODbL share-alike.",
     counted=False, align="j")

doc.add_page_break()
para("Annexure B: Code", bold=True, size=13, counted=False)
para("The implementation is in the repository folders GeoMarket-AI (backend) and gods-eye-view (interface fork). "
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
        "Python 3.13; pandas 2.3.1; numpy 2.3.2; scikit-learn 1.7.1; xgboost 3.0.4; fastapi 0.139; qdrant-client\n"
        "Node.js 24; Windows 11, CPU only. Setup: 1.start.bat / 1.start.sh; run: 2.run.bat / 2.run.sh")
listing("Listing B.2 Competitor clustering (models/clustering/dbscan.py)",
        "model = DBSCAN(eps=eps_m / EARTH_RADIUS_M, min_samples=min_samples,\n"
        "               metric=\"haversine\", algorithm=\"ball_tree\")\n"
        "labels = model.fit_predict(np.radians(points[[\"latitude\", \"longitude\"]]))")
listing("Listing B.3 Place merge (preprocessing/poi_merge.py)",
        "# an extra place is a duplicate if a primary place of the same group lies within 50 m\n"
        "# and the names are similar, one extends the other, or either name is missing\n"
        "near = tree.query_radius(point, r=radius_m / EARTH_RADIUS_M)[0]\n"
        "if not norm(pn) or not norm(en) or name_similarity(pn, en) >= 0.6:\n"
        "    keep[j] = False")
listing("Listing B.4 Scoring weights (models/prediction/scoring.py)",
        "WEIGHTS = {  # feature: (weight, direction); rescaled if a feature has no variation\n"
        "  \"population_density\": (0.20, +1), \"commercial_density\": (0.13, +1),\n"
        "  \"residential_density\": (0.10, +1), \"education_count\": (0.10, +1),\n"
        "  \"road_density\": (0.10, +1), \"builtup_share\": (0.08, +1),\n"
        "  \"infrastructure_growth\": (0.08, +1), \"competitor_density\": (0.15, -1),\n"
        "  \"customer_sentiment\": (0.06, -1)}")
listing("Listing B.5 Reproducibility",
        "Random seed 42 throughout. Rebuild the real dataset (needs requirements-data.txt):\n"
        "  python GeoMarket-AI/scripts/build_dataset.py --source osm\n"
        "Run the 57 automated tests:  python -m pytest -q GeoMarket-AI")

out = HERE / "GeoMarket-AI_Term_Paper.docx"
doc.save(out)
print("saved", out)
print("body words (Abstract to Future Work, incl. tables and equations):", sum(len(t.split()) for t in BODY))
