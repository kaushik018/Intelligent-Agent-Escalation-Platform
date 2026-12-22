"""Finds the saved answers closest in meaning to a caller's question."""

from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding

# Turns text into numbers that stand for its meaning. It runs on this computer, so a search takes
# milliseconds and costs nothing. The first run downloads it (90 MB).
model = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2", cache_dir=str(Path.home() / ".cache" / "fastembed"))


@lru_cache(maxsize=10_000)  # each saved answer only needs to be read once
def _meaning(text):
    """The closer two texts are in meaning, the bigger the result of `_meaning(one) @ _meaning(other)`."""
    return next(iter(model.embed([text])))


def closest(question, entries, limit=20):
    """The voice agent's language model makes the final call on which of these, if any, answers the question."""
    asked = _meaning(question)

    def similarity(entry):
        return asked @ _meaning(entry["question"]) + asked @ _meaning(entry["answer"])

    return sorted(entries, key=similarity, reverse=True)[:limit]
