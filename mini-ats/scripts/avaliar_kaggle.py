"""Seção 7 (opcional) — Avaliação em dataset público (Kaggle Resume Dataset).

Dataset: https://www.kaggle.com/datasets/snehaanbhawal/resume-dataset
(2.484 currículos em inglês, 24 categorias; colunas ``ID``, ``Resume_str``, ``Category``).

Compara ``Precision@10`` e ``nDCG@10`` entre BM25, SBERT e Híbrido (RRF) usando
uma vaga de TI como consulta e considerando relevantes (1) os currículos da
categoria ``INFORMATION-TECHNOLOGY``.

Uso::

    python scripts/avaliar_kaggle.py caminho/para/Resume.csv [--limite 500]
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ats.hybrid import fundir_rrf, posicoes  # noqa: E402
from ats.lexical import RankerBM25  # noqa: E402
from ats.metrics import ndcg_at_k  # noqa: E402
from ats.preprocessing import normalizar, tokenizar  # noqa: E402
from ats.semantic import CodificadorSBERT, RankerSemantico  # noqa: E402

VAGA_TI_INGLES = (
    "Information Technology Software Engineer and Systems Administrator. "
    "Experience with Python, Java, SQL databases, cloud infrastructure (AWS), "
    "REST APIs, Linux servers, networking, security, and software development lifecycle."
)
CATEGORIA_ALVO = "INFORMATION-TECHNOLOGY"


def precision_at_k(relevancias_ordenadas: list[int], k: int = 10) -> float:
    topo = relevancias_ordenadas[:k]
    return sum(1 for r in topo if r > 0) / k if k > 0 else 0.0


def carregar_csv_kaggle(caminho: Path, limite: int | None = None) -> tuple[list[str], list[int]]:
    csv.field_size_limit(10_000_000)
    textos: list[str] = []
    relevancias: list[int] = []
    with caminho.open("r", encoding="utf-8", errors="replace") as f:
        leitor = csv.DictReader(f)
        for linha in leitor:
            txt = (linha.get("Resume_str") or linha.get("Resume") or "").strip()
            cat = (linha.get("Category") or "").strip().upper()
            if not txt:
                continue
            textos.append(txt)
            relevancias.append(1 if cat == CATEGORIA_ALVO else 0)
            if limite and len(textos) >= limite:
                break
    return textos, relevancias


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Avalia BM25 × SBERT × RRF no Resume Dataset do Kaggle.")
    p.add_argument("csv_kaggle", type=Path, help="Caminho para Resume.csv do Kaggle.")
    p.add_argument("--k", type=int, default=10, help="Corte k para Precision@k e nDCG@k (padrão: 10).")
    p.add_argument("--limite", type=int, help="Limita o número de linhas lidas para testes rápidos.")
    args = p.parse_args(argv)

    if not args.csv_kaggle.is_file():
        print(f"Arquivo não encontrado: {args.csv_kaggle}", file=sys.stderr)
        return 1

    t0 = time.perf_counter()
    textos, rels = carregar_csv_kaggle(args.csv_kaggle, args.limite)
    positivos = sum(rels)
    print(f"Carregados {len(textos)} currículos ({positivos} da categoria {CATEGORIA_ALVO}).")
    if not textos:
        return 1

    # Para o dataset em inglês, tokenizamos sem stopwords em português.
    q_tokens = tokenizar(normalizar(VAGA_TI_INGLES))
    doc_tokens = [tokenizar(normalizar(t)) for t in textos]
    scores_bm25 = RankerBM25().pontuar(q_tokens, doc_tokens)
    pos_bm25 = posicoes(scores_bm25)

    cod = CodificadorSBERT()
    print(f"Codificando com SBERT ({cod.carregar()}) ...")
    cossenos, _ = RankerSemantico(cod).pontuar(VAGA_TI_INGLES, textos)
    pos_sbert = posicoes(cossenos)

    scores_rrf = fundir_rrf([pos_bm25, pos_sbert])
    pos_rrf = posicoes(scores_rrf)

    print(f"\nConsulta: {VAGA_TI_INGLES}\n")
    print(f"{'Método':<18} {'Precision@' + str(args.k):>14} {'nDCG@' + str(args.k):>12}")
    print("-" * 46)
    for nome, ranking in (("BM25", pos_bm25), ("SBERT", pos_sbert), ("Híbrido (RRF)", pos_rrf)):
        ordem = sorted(range(len(textos)), key=lambda i: (ranking[i], i))
        rels_ord = [rels[i] for i in ordem]
        p_k = precision_at_k(rels_ord, args.k)
        n_k = ndcg_at_k(rels_ord, args.k)
        print(f"{nome:<18} {p_k:>14.3f} {n_k:>12.3f}")

    print(f"\nConcluído em {time.perf_counter() - t0:.1f} s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

