"""Scores the answer search on questions worded the way callers might say them.

salon.json has 60 saved answers. Each comes with three made-up ways a caller might ask for it. The first
was used to choose the search method. The other two were held back, so the scores below are for wording
the method was never tuned on.

Run from the backend folder: python -m evals.search
"""

import json
from pathlib import Path
from time import perf_counter

from knowledge import closest

SAVED = json.loads((Path(__file__).parent / "salon.json").read_text())
HELD_BACK = [(phrase, entry) for entry in SAVED for phrase in entry["callers_say"][1:]]


def closest_by_keywords(question, entries, limit):
    """For comparison: count the three-letter runs that the two texts share."""

    def runs(text):
        text = f" {text.lower()} "
        return {text[i : i + 3] for i in range(len(text) - 2)}

    def shared(entry):
        return len(runs(question) & runs(f"{entry['question']} {entry['answer']}"))

    return sorted(entries, key=shared, reverse=True)[:limit]


def found(search, limit):
    """How many of the held-back questions have the right saved answer in the first `limit` results."""
    return sum(right in search(phrase, SAVED, limit) for phrase, right in HELD_BACK)


if __name__ == "__main__":
    closest("hello", SAVED)  # read the saved answers first, as the API does when it starts
    start = perf_counter()
    for phrase, _ in HELD_BACK:
        closest(phrase, SAVED)
    milliseconds = (perf_counter() - start) / len(HELD_BACK) * 1000

    print(f"{len(HELD_BACK)} caller questions, {len(SAVED)} saved answers\n")
    print("Right answer in the:      first    top 3    top 5   top 20")
    for name, search in {"Keyword search": closest_by_keywords, "Search by meaning": closest}.items():
        print(f"{name:22}" + "".join(f"{found(search, limit) / len(HELD_BACK):9.1%}" for limit in (1, 3, 5, 20)))
    print(f"\nOne search takes {milliseconds:.1f} ms")
