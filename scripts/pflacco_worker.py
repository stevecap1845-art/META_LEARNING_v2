"""Compute pflacco features for one sample (rules.md, rule 10).

Run with .venv-pflacco's Python; aad.features does this:

    python scripts/pflacco_worker.py sample.csv features.json seed

sample.csv has one row per point: the f value first, then the coordinates.
This script imports only numpy, pandas and pflacco, because .venv-pflacco has
none of the packages the aad package needs.
"""

import json
import sys

import numpy as np
import pandas as pd
from pflacco.classical_ela_features import (calculate_dispersion, calculate_ela_distribution,
                                            calculate_ela_level, calculate_ela_meta,
                                            calculate_information_content, calculate_nbc,
                                            calculate_pca)

GROUPS = (calculate_ela_meta, calculate_ela_distribution, calculate_ela_level, calculate_pca,
          calculate_nbc, calculate_dispersion)


def main(sample_path, out_path, seed):
    data = np.loadtxt(sample_path, delimiter=",", ndmin=2)
    f = data[:, 0]
    X = pd.DataFrame(data[:, 1:], columns=[f"x{i}" for i in range(1, data.shape[1])])
    y = pd.Series((f - f.min()) / (f.max() - f.min()))  # scaled to [0, 1] first
    np.random.seed(seed)  # some groups draw random numbers; seeded so reruns agree
    features = {}
    for group in GROUPS:
        features.update(group(X, y))
    features.update(calculate_information_content(X, y, seed=seed))
    features = {k: float(v) for k, v in features.items() if ".costs_" not in k}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(features, fh)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
