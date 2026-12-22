"""Finds the saved answers closest to a caller's question."""


def _trigrams(text):
    """Every run of three letters. "haircut" and "haircuts" share most of theirs, so small changes still match."""
    text = f" {text.lower()} "
    return {text[i : i + 3] for i in range(len(text) - 2)}


def closest(question, entries, limit=20):
    """The voice agent's language model makes the final call on which of these, if any, answers the question."""
    wanted = _trigrams(question)

    def shared(entry):
        return len(wanted & _trigrams(f"{entry['question']} {entry['answer']}"))

    return sorted(entries, key=shared, reverse=True)[:limit]
