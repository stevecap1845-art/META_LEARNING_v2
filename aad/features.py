"""
features.py
-----------
pflacco landscape features (rules.md, rule 10). pflacco needs older numpy and
pandas than the main environment, so it runs in ``.venv-pflacco``: this
module writes the sample to a file, runs ``scripts/pflacco_worker.py`` with
that environment's Python, and reads the features back.
"""

import json
import os
import subprocess
import tempfile
import warnings

import numpy as np
from scipy.stats import qmc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKER = os.path.join(ROOT, "scripts", "pflacco_worker.py")
POINTS_PER_DIMENSION = 50


def pflacco_python() -> str:
    """Path of .venv-pflacco's Python."""
    if os.name == "nt":
        return os.path.join(ROOT, ".venv-pflacco", "Scripts", "python.exe")
    return os.path.join(ROOT, ".venv-pflacco", "bin", "python")


def sobol_sample(dimension: int, seed: int, lower: float = -5.0, upper: float = 5.0):
    """One scrambled Sobol sample of 50 × d points in [lower, upper]^d."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # Sobol prefers 2^k points; 50 × d rarely is
        unit = qmc.Sobol(dimension, scramble=True, seed=seed).random(POINTS_PER_DIMENSION * dimension)
    return lower + unit * (upper - lower)


def compute_features(X, f, seed: int) -> dict:
    """The 7 pflacco groups of rule 10 for the points *X* and their f values,
    computed in .venv-pflacco. Any random draw inside pflacco uses *seed*.
    Raises RuntimeError if any group fails."""
    features, _, failed = compute_features_timed(X, f, seed)
    if failed:
        raise RuntimeError("; ".join(f"{group}: {error}" for group, error in failed.items()))
    return features


def compute_features_timed(X, f, seed: int):
    """The features of every group that works, the seconds pflacco measured
    for each of those groups, and the error of each group that failed.

    A group that fails loses only its own features. pflacco runs on one
    thread, so that the features do not depend on how many other runs share
    the computer. Returns (features, {group: seconds}, {group: error}).
    """
    single_thread = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                     "MKL_NUM_THREADS": "1"}
    with tempfile.TemporaryDirectory() as folder:
        sample = os.path.join(folder, "sample.csv")
        out = os.path.join(folder, "features.json")
        np.savetxt(sample, np.column_stack([f, X]), delimiter=",", fmt="%.17g")
        done = subprocess.run([pflacco_python(), WORKER, sample, out, str(seed)],
                              capture_output=True, text=True, env=single_thread)
        if done.returncode:
            lines = done.stderr.strip().splitlines()
            raise RuntimeError(lines[-1] if lines else f"pflacco worker exit code {done.returncode}")
        with open(out, encoding="utf-8") as fh:
            result = json.load(fh)
    return result["features"], result["seconds"], result["failed"]
