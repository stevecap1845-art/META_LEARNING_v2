"""Compute pflacco features for one sample (rules.md, rule 10).

Run with .venv-pflacco's Python; aad.features does this:

    python scripts/pflacco_worker.py sample.csv features.json seed

sample.csv has one row per point: the f value first, then the coordinates.
features.json gets the features, the time pflacco measured for each group
("seconds"), and the error of any group that failed ("failed"): a group that
fails loses only its own features, and the other groups still run. This
script imports only numpy, pandas and pflacco, because .venv-pflacco has none
of the packages the aad package needs.
"""

import json
import sys

import numpy as np
import pandas as pd
from pflacco.classical_ela_features import (calculate_dispersion, calculate_ela_distribution,
                                            calculate_ela_level, calculate_ela_meta,
                                            calculate_information_content, calculate_nbc,
                                            calculate_pca)

GROUPS = (("ela_meta", calculate_ela_meta), ("ela_distr", calculate_ela_distribution),
          ("ela_level", calculate_ela_level), ("pca", calculate_pca), ("nbc", calculate_nbc),
          ("disp", calculate_dispersion))


def main(sample_path, out_path, seed):
    data = np.loadtxt(sample_path, delimiter=",", ndmin=2)
    f = data[:, 0]
    X = pd.DataFrame(data[:, 1:], columns=[f"x{i}" for i in range(1, data.shape[1])])
    y = pd.Series((f - f.min()) / (f.max() - f.min()))  # scaled to [0, 1] first
    np.random.seed(seed)  # some groups draw random numbers; seeded so reruns agree
    calls = [(name, lambda group=group: group(X, y)) for name, group in GROUPS]
    calls.append(("ic", lambda: calculate_information_content(X, y, seed=seed)))
    features, seconds, failed = {}, {}, {}
    for name, call in calls:
        try:
            values = call()
        except Exception as exc:  # recorded; the other groups still run
            failed[name] = f"{type(exc).__name__}: {exc}"
            continue
        features.update({k: float(v) for k, v in values.items() if ".costs_" not in k})
        seconds[name] = float(values[f"{name}.costs_runtime"])
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"features": features, "seconds": seconds, "failed": failed}, fh)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
