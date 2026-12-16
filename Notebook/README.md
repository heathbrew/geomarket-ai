# Notebook

`ModelTraining.ipynb` is the single source of truth for model training. It

1. imports the downloaded dataset (`GeoMarket-AI/data/raw` and `data/processed`),
2. trains and tunes candidate models with **spatial** cross-validation and a held-out spatial test,
3. reports model statistics against honest baselines (with block-bootstrap intervals),
4. saves the chosen model and its statistics to [`../Models`](../Models), which the website in [`../Deployments`](../Deployments) loads.

The notebook is committed **with its outputs**, so the statistics are visible on GitHub without running anything.

Re-run it (about a minute on a laptop CPU):

```
pip install -r requirements-notebook.txt
python Notebook/build_notebook.py        # assembles and executes the notebook, rewriting Models/
```

or open it in Jupyter / VS Code and run all cells. `build_notebook.py` only assembles the cells and executes them.
