"""RN05 — Ranking híbrido por Reciprocal Rank Fusion (Cormack et al., 2009).

score_RRF(d) = Σ_m 1 / (k + posição_m(d)), com k = 60.

Não é preciso normalizar as escalas do BM25 e do cosseno: só as posições
importam.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .config import RRF_K

#: Casas decimais usadas para decidir empates (evita ruído de ponto flutuante).
_PRECISAO_EMPATE = 9


def posicoes(scores: Sequence[float]) -> list[int]:
    """Posição 1-based de cada item (maior score = posição 1).

    Empates recebem a **mesma** posição (ranking de competição, "1224"):
    dois currículos idênticos não devem ser desempatados arbitrariamente.
    """
    arred = np.round(np.asarray(scores, dtype=float), _PRECISAO_EMPATE)
    return [int(np.sum(arred > s)) + 1 for s in arred]


def fundir_rrf(listas_de_posicoes: Sequence[Sequence[int]], k: int = RRF_K) -> np.ndarray:
    """Soma 1 / (k + posição) em todos os rankings fornecidos."""
    if not listas_de_posicoes:
        return np.zeros(0)
    matriz = np.asarray(listas_de_posicoes, dtype=float)
    return np.sum(1.0 / (k + matriz), axis=0)

