"""
seeds.py
--------
The study's seed ranges (rules.md, rule 9). Each purpose has its own range,
and no two ranges overlap, so a seed says what it was used for.
"""

RUN_START = 1_000_000
RUNS_PER_PROBLEM = 1_000

# purpose: (first seed, last seed); runs have no last seed
RANGES = {
    "fold assignment": (1, 1),
    "development problems": (10_000, 19_999),
    "test problems": (90_000, 99_999),
    "feature samples": (100_000, 199_999),
    "runs": (RUN_START, None),
}


def run_seed(problem_index: int, run: int) -> int:
    """Seed of run ``run`` on problem ``problem_index``, both counted from 0:
    1,000,000 + 1,000 × problem index + run. Every candidate gets the same seed
    on the same problem and run."""
    if problem_index < 0:
        raise ValueError(f"problem index must be 0 or more, got {problem_index}")
    if not 0 <= run < RUNS_PER_PROBLEM:
        raise ValueError(f"run must be in 0..{RUNS_PER_PROBLEM - 1}, got {run}")
    return RUN_START + RUNS_PER_PROBLEM * problem_index + run


def check_ranges(ranges: dict = None) -> None:
    """Raise ValueError if any two seed ranges overlap."""
    spans = sorted((ranges or RANGES).items(), key=lambda item: item[1][0])
    for (name_a, (_, last_a)), (name_b, (first_b, _)) in zip(spans, spans[1:]):
        if last_a is None or first_b <= last_a:
            raise ValueError(f"seed ranges overlap: {name_a} and {name_b}")
