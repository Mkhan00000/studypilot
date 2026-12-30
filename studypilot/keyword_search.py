"""BM25 keyword search, the classic search-engine formula.

Embeddings understand meaning but can miss short exact terms: searching "gini" by
meaning alone found the wrong page of the sample notes. BM25 is the opposite. It only
matches words, and rewards rare words that appear often in a short chunk.
"""

from __future__ import annotations

import math
import re
from collections import Counter

K1 = 1.5  # how quickly repeating the same word stops helping
B = 0.75  # how strongly long chunks are held back

_STOP_WORDS = frozenset(
    "a about all am an and any are as at be been but by can could did do does each example "
    "explain for from give had has have how i if in into is it its just like me mean means more "
    "my no not of on one or other our out so some such tell than that the their them then there "
    "these they thing this those to us use used using want was we were what whats when where "
    "which who why will with work works would you your".split()
)


def tokenize(text: str) -> list[str]:
    """Lower-case words without filler words, with common endings removed."""
    words = re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))
    return [_stem(word) for word in words if word not in _STOP_WORDS]


def _stem(word: str) -> str:
    """A light stemmer: 'gradients' -> 'gradient', 'regularization' -> 'regularisation'."""
    word = word.replace("ization", "isation").replace("izing", "ising").replace("izer", "iser")
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is", "ias")):
        return word[:-1]
    return word


class KeywordIndex:
    def __init__(self, texts: list[str]):
        self._counts = [Counter(tokenize(text)) for text in texts]
        self._lengths = [sum(counts.values()) for counts in self._counts]
        self._average_length = sum(self._lengths) / max(len(texts), 1) or 1.0
        self._containing = Counter(word for counts in self._counts for word in counts)

    def scores(self, query: str) -> list[float]:
        """One BM25 score per text. Zero means no words in common."""
        total = len(self._counts)
        results = [0.0] * total
        for word in set(tokenize(query)):
            containing = self._containing.get(word, 0)
            if not containing:
                continue
            rarity = math.log(1 + (total - containing + 0.5) / (containing + 0.5))
            for index, counts in enumerate(self._counts):
                count = counts.get(word, 0)
                if count:
                    length_ratio = self._lengths[index] / self._average_length
                    results[index] += (
                        rarity * count * (K1 + 1) / (count + K1 * (1 - B + B * length_ratio))
                    )
        return results
