"""RN10 — Baixa antecipadamente os artefatos para execução 100% offline.

Uso (com internet, antes da apresentação)::

    python scripts/preparar_offline.py

O script:
1. Baixa o corpus ``stopwords`` do NLTK em ``nltk_data/``;
2. Baixa o modelo ``paraphrase-multilingual-MiniLM-L12-v2`` e salva uma cópia
   completa em ``models/paraphrase-multilingual-MiniLM-L12-v2/``;
3. Verifica o carregamento local e a codificação de uma frase em CPU.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ats.config import MODEL_LOCAL_DIR, MODEL_NAME, NLTK_DIR  # noqa: E402
from ats.semantic import CodificadorSBERT  # noqa: E402


def preparar_nltk() -> None:
    import nltk

    NLTK_DIR.mkdir(mode=0o755, parents=True, exist_ok=True)
    NLTK_DIR.chmod(0o755)
    print(f"[1/3] Baixando stopwords do NLTK em {NLTK_DIR} ...")
    ok = nltk.download("stopwords", download_dir=str(NLTK_DIR), quiet=True)
    if not ok:
        ok = nltk.download("stopwords", quiet=True)
    if not ok:
        print("      Aviso: usando lista de stopwords embutida (equivalente ao NLTK).")
    else:
        print("      Stopwords do NLTK prontas.")


def preparar_sbert() -> None:
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    from sentence_transformers import SentenceTransformer

    MODEL_LOCAL_DIR.parent.mkdir(parents=True, exist_ok=True)
    if (MODEL_LOCAL_DIR / "modules.json").exists():
        print(f"[2/3] Modelo já presente em {MODEL_LOCAL_DIR}.")
        return

    print(f"[2/3] Baixando {MODEL_NAME} (CPU, ~470 MB na primeira vez) ...")
    t0 = time.perf_counter()
    modelo = SentenceTransformer(MODEL_NAME, device="cpu")
    modelo.save(str(MODEL_LOCAL_DIR))
    print(f"      Salvo em {MODEL_LOCAL_DIR} ({time.perf_counter() - t0:.1f} s).")


def verificar_offline() -> None:
    print("[3/3] Verificando carregamento local (offline) ...")
    cod = CodificadorSBERT()
    origem = cod.carregar()
    vec = cod.encode(["Desenvolvedor Python com aprendizado de máquina na AWS."])
    assert vec.shape == (1, 384), f"Dimensão inesperada: {vec.shape}"
    print(f"      OK! Origem: {origem} · vetor shape={vec.shape}.")


def main() -> int:
    preparar_nltk()
    preparar_sbert()
    verificar_offline()
    print("\nAmbiente pronto para rodar sem internet: python main.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

