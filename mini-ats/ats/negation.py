"""Heurística de negação (apoio ao RN08/RN09 e ao caso C).

Nem o BM25 nem o SBERT entendem negação (Ettinger, 2020). Esta heurística
**não altera nenhum score**: ela só gera um alerta para o recrutador quando um
termo aparece depois de um marcador de negação na mesma frase.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

from .preprocessing import dividir_frases, normalizar

_NEGACAO_RE = re.compile(r"(?<![a-z0-9])(nao|nunca|sem|nenhum|nenhuma|jamais|nem)(?![a-z0-9])")


def _contem(trecho: str, termo: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(termo)}(?![a-z0-9])", trecho) is not None


def termos_negados(texto: str, termos: Mapping[str, Iterable[str]]) -> list[str]:
    """Devolve os rótulos de ``termos`` que aparecem em contexto negativo.

    ``termos`` mapeia rótulo → variantes já normalizadas (minúsculas, sem acento).
    """
    negados: list[str] = []
    for frase in dividir_frases(normalizar(texto)):
        m = _NEGACAO_RE.search(frase)
        if not m:
            continue
        trecho = frase[m.start() :]
        for rotulo, variantes in termos.items():
            if rotulo not in negados and any(_contem(trecho, v) for v in variantes):
                negados.append(rotulo)
    return negados

