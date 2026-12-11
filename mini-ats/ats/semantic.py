"""RN04 — Score semântico com embeddings (Sentence-BERT).

* Cosseno entre o vetor da vaga e o vetor do currículo.
* O currículo também é quebrado em frases e a frase mais parecida com a vaga
  é guardada como explicação (RN09).

Modelo: ``paraphrase-multilingual-MiniLM-L12-v2`` (multilíngue, 384 dimensões,
CPU). O modelo é carregado de ``models/`` para rodar sem internet (RN10).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from .config import MAX_PALAVRAS_POR_BLOCO, MODEL_LOCAL_DIR, MODEL_NAME
from .preprocessing import dividir_frases

log = logging.getLogger(__name__)


class Codificador(Protocol):
    """Qualquer objeto que transforme textos em vetores L2-normalizados."""

    def encode(self, textos: Sequence[str]) -> np.ndarray: ...


class ModeloIndisponivel(RuntimeError):
    """O modelo SBERT não pôde ser carregado (sem pacote ou sem arquivos locais)."""


class CodificadorSBERT:
    """Wrapper preguiçoso em torno do ``SentenceTransformer``."""

    def __init__(self, nome_modelo: str = MODEL_NAME, pasta_local: Path = MODEL_LOCAL_DIR) -> None:
        self.nome_modelo = nome_modelo
        self.pasta_local = Path(pasta_local)
        self._modelo = None
        self.origem = ""

    @property
    def carregado(self) -> bool:
        return self._modelo is not None

    def carregar(self) -> str:
        """Carrega o modelo e devolve uma descrição de onde ele veio."""
        if self._modelo is not None:
            return self.origem
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ModeloIndisponivel(
                "O pacote 'sentence-transformers' não está instalado (pip install -r requirements.txt)."
            ) from exc

        if (self.pasta_local / "modules.json").exists():
            self._modelo = SentenceTransformer(str(self.pasta_local), device="cpu")
            self.origem = f"local ({self.pasta_local.name})"
            return self.origem

        try:  # cache do Hugging Face, sem rede
            self._modelo = SentenceTransformer(self.nome_modelo, device="cpu", local_files_only=True)
            self.origem = "cache do Hugging Face"
        except Exception:
            try:  # última tentativa: baixar (precisa de internet)
                self._modelo = SentenceTransformer(self.nome_modelo, device="cpu")
                self.origem = "baixado do Hugging Face"
            except Exception as exc:
                raise ModeloIndisponivel(
                    "Modelo SBERT não encontrado localmente e sem acesso à internet. "
                    "Rode 'python scripts/preparar_offline.py' com internet antes da apresentação."
                ) from exc
        try:
            self._modelo.save(str(self.pasta_local))
        except Exception as exc:  # pragma: no cover - permissão de disco
            log.warning("Não foi possível salvar o modelo em %s: %s", self.pasta_local, exc)
        return self.origem

    def encode(self, textos: Sequence[str]) -> np.ndarray:
        if self._modelo is None:
            self.carregar()
        vetores = self._modelo.encode(
            list(textos), batch_size=32, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return np.asarray(vetores, dtype=np.float32)


def _blocos(texto: str, max_palavras: int = MAX_PALAVRAS_POR_BLOCO) -> list[str]:
    """Quebra textos longos em blocos de frases (o MiniLM trunca em 128 tokens)."""
    if len(texto.split()) <= max_palavras:
        return [texto]
    blocos, atual = [], []
    for frase in dividir_frases(texto) or [texto]:
        palavras = frase.split()
        if atual and len(atual) + len(palavras) > max_palavras:
            blocos.append(" ".join(atual))
            atual = []
        atual.extend(palavras[: max_palavras * 2])
    if atual:
        blocos.append(" ".join(atual))
    return blocos


@dataclass
class FraseSimilar:
    frase: str
    score: float


class RankerSemantico:
    def __init__(self, codificador: Codificador) -> None:
        self.codificador = codificador

    def pontuar(self, vaga: str, textos: list[str]) -> tuple[np.ndarray, list[FraseSimilar]]:
        """Cosseno vaga × currículo e frase mais similar de cada currículo."""
        blocos = [_blocos(t) for t in textos]
        frases = [dividir_frases(t) or [t] for t in textos]

        # Codifica cada string única uma única vez: textos idênticos recebem
        # vetores idênticos, o que garante diferença zero no RN07.
        unicos = list(dict.fromkeys([vaga, *(b for bs in blocos for b in bs), *(f for fs in frases for f in fs)]))
        matriz = self.codificador.encode(unicos)
        vetor = {s: matriz[i] for i, s in enumerate(unicos)}
        v_vaga = vetor[vaga]

        scores = np.zeros(len(textos), dtype=float)
        melhores: list[FraseSimilar] = []
        for i, (bs, fs) in enumerate(zip(blocos, frases, strict=True)):
            doc = np.mean([vetor[b] for b in bs], axis=0)
            norma = np.linalg.norm(doc)
            scores[i] = float(np.dot(doc / norma, v_vaga)) if norma > 0 else 0.0
            sims = [float(np.dot(vetor[f], v_vaga)) for f in fs]
            j = int(np.argmax(sims))
            melhores.append(FraseSimilar(fs[j], sims[j]))
        return scores, melhores

