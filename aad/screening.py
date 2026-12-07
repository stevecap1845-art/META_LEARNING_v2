"""
screening.py
------------
The screening rule (rules.md, rule 13), set by the owner on 2026-12-05 after
seeing the pilot: a candidate is dropped if any of its runs failed, or if its
median score beats random search's on none of the pilot problems. Of two
candidates whose median scores differ by less than 0.1 on every problem, the
one listed first is kept.
"""

DUPLICATE_MARGIN = 0.1


def screen(candidate_ids, medians: dict, reference: dict, failures: dict):
    """Apply the screening rule.

    Parameters
    ----------
    candidate_ids : the candidates, in the order of ``aad.candidates.CANDIDATES``
    medians : {candidate: {problem: median score}}
    reference : {problem: random search's median score}
    failures : {candidate: number of failed runs}

    Returns
    -------
    (kept, dropped): both lists of dicts with the candidate and the number of
    problems on which it beats random search; a dropped one also has the
    reason.
    """
    kept, dropped = [], []
    for c in candidate_ids:
        entry = {"candidate": c,
                 "beats_random_search": sum(medians[c][p] < reference[p] for p in reference)}
        twin = next((k["candidate"] for k in kept
                     if all(abs(medians[c][p] - medians[k["candidate"]][p]) < DUPLICATE_MARGIN
                            for p in reference)), None)
        if failures.get(c, 0):
            dropped.append({**entry, "reason": f"{failures[c]} failed runs"})
        elif entry["beats_random_search"] == 0:
            dropped.append({**entry, "reason": "beats random search on no problem"})
        elif twin:
            dropped.append({**entry, "reason": f"near-duplicate of {twin}"})
        else:
            kept.append(entry)
    return kept, dropped
