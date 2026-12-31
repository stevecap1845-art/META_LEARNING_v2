"""
seeds.py
--------
The study's seed ranges (rules.md, rule 9). Each purpose has its own range,
and no two ranges overlap, so a seed says what it was used for.
"""

PROBLEMS = 4_000  # a problem's index is below this; the study's last one is 3,071
RUN_START = 1_000_000
RUNS_PER_PROBLEM = 1_000
LLM_START = 5_000_000  # right after the runs' last possible seed
CALLS_PER_PROBLEM = 10

# purpose: (first seed, last seed)
RANGES = {
    "fold assignment": (1, 1),
    "development problems": (10_000, 19_999),
    "test problems": (90_000, 99_999),
    "feature samples": (100_000, 199_999),
    "runs": (RUN_START, RUN_START + RUNS_PER_PROBLEM * PROBLEMS - 1),
    "LLM calls": (LLM_START, LLM_START + CALLS_PER_PROBLEM * PROBLEMS - 1),
}


def _seed(start: int, per_problem: int, problem_index: int, number: int, what: str) -> int:
    if not 0 <= problem_index < PROBLEMS:
        raise ValueError(f"problem index must be in 0..{PROBLEMS - 1}, got {problem_index}")
    if not 0 <= number < per_problem:
        raise ValueError(f"{what} must be in 0..{per_problem - 1}, got {number}")
    return start + per_problem * problem_index + number


def run_seed(problem_index: int, run: int) -> int:
    """Seed of run ``run`` on problem ``problem_index``, both counted from 0:
    1,000,000 + 1,000 × problem index + run. Every candidate gets the same seed
    on the same problem and run."""
    return _seed(RUN_START, RUNS_PER_PROBLEM, problem_index, run, "run")


def llm_seed(problem_index: int, repeat: int) -> int:
    """Seed of the LLM call number ``repeat`` on problem ``problem_index``,
    both counted from 0 (rule 15): 5,000,000 + 10 × problem index + repeat."""
    return _seed(LLM_START, CALLS_PER_PROBLEM, problem_index, repeat, "repeat")


def check_ranges(ranges: dict = None) -> None:
    """Raise ValueError if any two seed ranges overlap."""
    spans = sorted((ranges or RANGES).items(), key=lambda item: item[1][0])
    for (name_a, (_, last_a)), (name_b, (first_b, _)) in zip(spans, spans[1:]):
        if first_b <= last_a:
            raise ValueError(f"seed ranges overlap: {name_a} and {name_b}")
