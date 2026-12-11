"""Avaliação opcional (seção 7 do roteiro): nDCG@k por método.

Usa ganho linear (``rel / log2(i + 1)``), como no ``sklearn.metrics.ndcg_score``.
A relevância é o gabarito definido pelo grupo (0 = não serve, 3 = ideal).
"""

from __future__ import annotations

import math
from collections.abc import Sequence


def dcg(relevancias: Sequence[float], k: int) -> float:
    return sum(rel / math.log2(i + 2) for i, rel in enumerate(relevancias[:k]))


def ndcg_at_k(relevancias_na_ordem: Sequence[float], k: int) -> float:
    """nDCG@k para uma lista de relevâncias na ordem produzida pelo ranking."""
    ideal = dcg(sorted(relevancias_na_ordem, reverse=True), k)
    return dcg(relevancias_na_ordem, k) / ideal if ideal > 0 else 0.0

