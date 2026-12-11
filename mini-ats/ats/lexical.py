"""RN03 — Score lexical com BM25 (``rank_bm25.BM25Okapi``, k1 = 1,5; b = 0,75).

A vaga inteira é a consulta. Além do score, o módulo informa quais requisitos
obrigatórios/desejáveis foram encontrados (ex.: 3/4).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import BM25_B, BM25_K1
from .preprocessing import contem_sequencia, preprocessar

_TOKEN_VAZIO = "__documento_vazio__"


class RankerBM25:
    def __init__(self, k1: float = BM25_K1, b: float = BM25_B) -> None:
        self.k1 = k1
        self.b = b

    def pontuar(self, consulta: list[str], documentos: list[list[str]]) -> np.ndarray:
        """Score BM25 de cada documento (já tokenizado) para a consulta."""
        if not documentos:
            return np.zeros(0)
        from rank_bm25 import BM25Okapi

        corpus = [doc if doc else [_TOKEN_VAZIO] for doc in documentos]
        bm25 = BM25Okapi(corpus, k1=self.k1, b=self.b)
        return np.asarray(bm25.get_scores(consulta), dtype=float)


@dataclass
class ChecagemRequisitos:
    encontrados: list[str] = field(default_factory=list)
    ausentes: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.encontrados) + len(self.ausentes)

    @property
    def fracao(self) -> str:
        return f"{len(self.encontrados)}/{self.total}"


def checar_requisitos(
    tokens_doc: list[str], requisitos: list[str], usar_sinonimos: bool = False, lematizar: bool = False
) -> ChecagemRequisitos:
    """Procura cada requisito (pré-processado pelo mesmo RN01) nos tokens do documento."""
    resultado = ChecagemRequisitos()
    for req in requisitos:
        alvo = preprocessar(req, usar_sinonimos=usar_sinonimos, lematizar=lematizar)
        (resultado.encontrados if contem_sequencia(tokens_doc, alvo) else resultado.ausentes).append(req)
    return resultado

