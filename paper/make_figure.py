import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(11, 6.6), dpi=220)
ax.set_xlim(0, 110); ax.set_ylim(0, 66); ax.axis("off")

NAVY, TEAL, GREY = "#1f3a5f", "#1b8a8f", "#666666"

def box(x, y, w, h, title, lines, planned=False, fc="#ffffff"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.2",
                 fc=fc, ec=GREY if planned else NAVY, lw=1.4, ls="--" if planned else "-"))
    ax.text(x + w/2, y + h - 2.1, title, ha="center", va="top", fontsize=7.4, fontweight="bold", color=NAVY)
    ax.text(x + w/2, y + h - 5.4, "\n".join(lines), ha="center", va="top", fontsize=6.5, color="#222222", linespacing=1.35)

def arrow(x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=11, lw=1.3, color=NAVY))

def stage(x, w, label):
    ax.add_patch(FancyBboxPatch((x, 61), w, 4, boxstyle="round,pad=0.1,rounding_size=0.8", fc=NAVY, ec=NAVY))
    ax.text(x + w/2, 63, label, ha="center", va="center", fontsize=7.4, color="white", fontweight="bold")

W = 19.5
xs = [1, 23, 45, 67, 89]
stage(xs[0], W, "1  Data acquisition")
stage(xs[1], W, "2  Processing")
stage(xs[2], W, "3  Intelligence")
stage(xs[3], W, "4  Opportunity scoring")
stage(xs[4], 20, "5  Serving & display")

# Stage 1
box(xs[0], 44, W, 15, "OSM + Overture Maps", ["POIs: restaurants, cafes, fast", "food, malls, colleges, hospitals;", "OSM roads; Overture merged", "after de-duplication"])
box(xs[0], 27, W, 15, "WorldPop + WorldCover", ["Population raster to people/km²;", "10 m land cover gives the", "built-up share of each cell"])
box(xs[0], 10, W, 15, "Satellite & reviews", ["Sentinel-2 / licensed tiles;", "licensed review exports", "(no scraping)"], planned=True)

# Stage 2
box(xs[1], 44, W, 15, "Validation & cleaning", ["Coordinate checks, duplicate", "removal, source / licence /", "date kept per record"])
box(xs[1], 27, W, 15, "500 m grid + features", ["Counts & densities per cell:", "competitors, commercial,", "residential, education, roads,", "population  →  Dataset C"])
box(xs[1], 10, W, 15, "Text & image prep", ["Review cleaning; tile", "normalisation, tiling, YOLO", "dataset layout"], planned=True)

# Stage 3
box(xs[2], 44, W, 15, "Geospatial ML", ["DBSCAN / HDBSCAN", "on haversine distance:", "K-Means market segments"])
box(xs[2], 27, W, 15, "NLP", ["Sentiment: lexicon /", "DistilBERT; 6 aspects:", "pricing, quality, service,", "parking, access, ambience"], planned=True)
box(xs[2], 10, W, 15, "Computer vision", ["Change detection (done);", "YOLO buildings, SegFormer", "land use (need training data)"], planned=True)

# Stage 4
box(xs[3], 38, W, 21, "Weighted index", ["8 features, robust min-max,", "weights sum to 1", "score 0–100, tiers,", "under-served flag,", "per-feature evidence"])
box(xs[3], 10, W, 24, "Suitability model", ["Logistic regression, tuned", "with 3 km spatial-block", "validation; exported to ONNX.", "Sales model: needs outcome", "data (not available)"])

# Stage 5
box(xs[4], 44, 20, 15, "FastAPI backend", ["/api/market: grid,", "clusters, score, report,", "analyst; /api/nlp, /vision"])
box(xs[4], 27, 20, 15, "God's Eye View layer", ["geomarket-intelligence: scored", "cells, clusters, click-a-cell", "report card on 3D globe"])
box(xs[4], 10, 20, 15, "Static site (Pages)", ["Precomputed JSON + saved", "ONNX model run in the", "browser; no server"])

for i in range(4):
    arrow(xs[i] + W + 0.4, 36, xs[i+1] - 0.4, 36)

ax.text(55, 4.2, "Solid border: implemented and run on the real dataset     Dashed border: written but awaiting data or training",
        ha="center", fontsize=7.4, color=GREY, style="italic")
ax.text(55, 0.8, "Training happens in a notebook and the saved models are loaded by the deployed site.",
        ha="center", fontsize=7.4, color=GREY, style="italic")
plt.savefig("workflow.png", bbox_inches="tight", facecolor="white")
