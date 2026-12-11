"""RN02 — Dicionário de sinônimos (desligado por padrão).

Quando ligado, as variantes são reescritas para a forma canônica antes da
tokenização, por exemplo "amazon web services" → "aws". O dicionário fica em
``data/sinonimos.json`` e pode ser editado à mão — o que ilustra o custo de
manutenção apontado no roteiro (e o "problema do vocabulário" de Furnas et al.,
1987).
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from .config import DATA_DIR

log = logging.getLogger(__name__)

ARQUIVO_SINONIMOS: Path = DATA_DIR / "sinonimos.json"

SINONIMOS_PADRAO: dict[str, list[str]] = {
    "aws": ["amazon web services"],
    "machine learning": ["aprendizado de maquina", "aprendizagem de maquina", "aprendizado automatico"],
}


def _norm(texto: str) -> str:
    # Implementação local para evitar import circular com preprocessing.
    t = unicodedata.normalize("NFKD", texto.lower())
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split())


@lru_cache(maxsize=1)
def carregar() -> dict[str, list[str]]:
    """Lê ``data/sinonimos.json`` (formato ``{"sinonimos": {canônico: [variantes]}}``)."""
    bruto: dict[str, list[str]] = SINONIMOS_PADRAO
    if ARQUIVO_SINONIMOS.exists():
        try:
            dados = json.loads(ARQUIVO_SINONIMOS.read_text(encoding="utf-8"))
            bruto = dados.get("sinonimos", dados) if isinstance(dados, dict) else bruto
        except (OSError, json.JSONDecodeError) as exc:
            log.warning("Não foi possível ler %s (%s); usando dicionário padrão.", ARQUIVO_SINONIMOS, exc)
    return {
        _norm(canonico): [_norm(v) for v in variantes if _norm(v)]
        for canonico, variantes in bruto.items()
        if isinstance(variantes, list)
    }


@lru_cache(maxsize=1)
def _compilado() -> tuple[re.Pattern[str] | None, dict[str, str]]:
    mapa = {var: canon for canon, variantes in carregar().items() for var in variantes if var != canon}
    if not mapa:
        return None, {}
    alternativas = "|".join(re.escape(v) for v in sorted(mapa, key=len, reverse=True))
    return re.compile(rf"(?<![a-z0-9])(?:{alternativas})(?![a-z0-9])"), mapa


def aplicar(texto_normalizado: str) -> str:
    """Reescreve variantes para a forma canônica (texto já normalizado)."""
    padrao, mapa = _compilado()
    if padrao is None:
        return texto_normalizado
    return padrao.sub(lambda m: mapa[m.group(0)], texto_normalizado)


def variantes_de(termo_normalizado: str) -> list[str]:
    """Forma canônica + variantes de um termo (para detectar negação)."""
    return [termo_normalizado, *carregar().get(termo_normalizado, [])]


def recarregar() -> None:
    """Limpa o cache — útil após editar o JSON com o programa aberto."""
    carregar.cache_clear()
    _compilado.cache_clear()

