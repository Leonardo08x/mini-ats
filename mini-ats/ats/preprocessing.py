"""RN01 — Pré-processamento do modo keyword.

Minúsculas, remoção de acentos, tokenização e remoção de stopwords em
português. A **mesma** função é aplicada à vaga, aos currículos e aos
requisitos, garantindo que todos falem a mesma "língua" de termos.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from functools import lru_cache

from . import synonyms
from .config import NLTK_DIR
from .stopwords_pt import STOPWORDS_PT_FALLBACK

log = logging.getLogger(__name__)

#: Tokens alfanuméricos; preserva termos técnicos como ``scikit-learn``,
#: ``node.js``, ``c++`` e ``c#`` como um único token.
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.+#-][a-z0-9]+)*[+#]*")

#: Quebra de frases: pontuação final seguida de espaço, ou quebra de linha.
_FRASE_RE = re.compile(r"(?<=[.!?;])\s+|\n+")


@lru_cache(maxsize=4096)
def _normalizar_char(c: str) -> str:
    base = "".join(x for x in unicodedata.normalize("NFKD", c.lower()) if not unicodedata.combining(x))
    return base[:1] if base else c


def normalizar(texto: str) -> str:
    """Minúsculas e sem acentos, **preservando o comprimento** do texto.

    Preservar o comprimento permite mapear posições do texto normalizado de
    volta para o texto original (usado na extração de perfil).
    """
    return "".join(_normalizar_char(c) for c in texto)


def tokenizar(texto_normalizado: str) -> list[str]:
    return _TOKEN_RE.findall(texto_normalizado)


def dividir_frases(texto: str) -> list[str]:
    """Quebra o texto em frases (usado no RN04 e nos alertas)."""
    frases = (f.strip(" \t•-–|") for f in _FRASE_RE.split(texto))
    return [f for f in frases if len(f) >= 3]


# --------------------------------------------------------------------------- #
# Stopwords (NLTK com fallback embutido)
# --------------------------------------------------------------------------- #
_fonte_stopwords = "não carregada"


@lru_cache(maxsize=1)
def carregar_stopwords() -> frozenset[str]:
    """Stopwords do NLTK; se o corpus não estiver baixado, usa a lista embutida."""
    global _fonte_stopwords
    palavras: list[str] | tuple[str, ...]
    try:
        import nltk

        if (NLTK_DIR / "corpora").exists() and str(NLTK_DIR) not in nltk.data.path:
            nltk.data.path.insert(0, str(NLTK_DIR))
        from nltk.corpus import stopwords

        palavras = stopwords.words("portuguese")
        _fonte_stopwords = "NLTK"
    except Exception as exc:  # ImportError ou LookupError (corpus ausente)
        log.info("Stopwords do NLTK indisponíveis (%s); usando lista embutida.", exc)
        palavras = STOPWORDS_PT_FALLBACK
        _fonte_stopwords = "lista embutida (equivalente ao NLTK)"
    return frozenset(normalizar(p) for p in palavras)


def fonte_stopwords() -> str:
    carregar_stopwords()
    return _fonte_stopwords


# --------------------------------------------------------------------------- #
# Lematização opcional (spaCy)
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=1)
def _carregar_spacy():
    try:
        import spacy

        return spacy.load("pt_core_news_sm", disable=["parser", "ner"])
    except Exception as exc:
        log.info("spaCy pt_core_news_sm indisponível: %s", exc)
        return None


def lematizacao_disponivel() -> bool:
    return _carregar_spacy() is not None


# --------------------------------------------------------------------------- #
# Função principal
# --------------------------------------------------------------------------- #
def preprocessar(texto: str, usar_sinonimos: bool = False, lematizar: bool = False) -> list[str]:
    """Aplica o pipeline do RN01 (e o RN02, se ligado) e devolve a lista de tokens.

    Ordem: normalizar → sinônimos (antes das stopwords, para que
    "aprendizado *de* máquina" ainda case) → tokenizar → remover stopwords →
    lematizar (opcional).
    """
    t = normalizar(texto)
    if usar_sinonimos:
        t = synonyms.aplicar(t)
    sw = carregar_stopwords()
    tokens = [tk for tk in tokenizar(t) if tk not in sw]
    if lematizar and tokens:
        nlp = _carregar_spacy()
        if nlp is not None:
            lemas = (normalizar(tok.lemma_) for tok in nlp(" ".join(tokens)))
            tokens = [lm for lm in lemas if lm.strip() and lm not in sw]
    return tokens


def contem_sequencia(tokens: list[str], alvo: list[str]) -> bool:
    """True se ``alvo`` aparece como sequência contígua em ``tokens``."""
    n = len(alvo)
    if n == 0:
        return False
    return any(tokens[i : i + n] == alvo for i in range(len(tokens) - n + 1))

