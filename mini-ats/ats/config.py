"""Configurações centrais do Mini-ATS (caminhos, modelo, vaga padrão e opções)."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------- #
# Caminhos
# --------------------------------------------------------------------------- #
if getattr(sys, "frozen", False):
    # Executável compilado (PyInstaller, py2exe, etc.)
    _base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    if not (_base / "data").exists() and (Path(sys.executable).resolve().parent / "data").exists():
        _base = Path(sys.executable).resolve().parent
    ROOT_DIR = _base
    OUTPUT_DIR = Path.cwd() / "saida"
else:
    ROOT_DIR = Path(__file__).resolve().parent.parent
    OUTPUT_DIR = ROOT_DIR / "saida"

DATA_DIR = ROOT_DIR / "data"
DEMO_DIR = DATA_DIR / "curriculos"
MODELS_DIR = ROOT_DIR / "models"
NLTK_DIR = ROOT_DIR / "nltk_data"

# --------------------------------------------------------------------------- #
# Modelos e parâmetros (RN03, RN04, RN05)
# --------------------------------------------------------------------------- #
#: Encoder multilíngue, 384 dimensões, roda em CPU (RN04).
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
#: Cópia local do modelo, criada por ``scripts/preparar_offline.py`` (RN10).
MODEL_LOCAL_DIR = MODELS_DIR / "paraphrase-multilingual-MiniLM-L12-v2"

BM25_K1 = 1.5  # RN03 — parâmetros padrão do BM25Okapi
BM25_B = 0.75
RRF_K = 60  # RN05 — Cormack et al. (2009)
NDCG_K = 5  # Seção 7 do roteiro

#: O MiniLM trunca a entrada em 128 *word pieces*. Textos maiores que isso
#: (em palavras) são quebrados em blocos e o vetor final é a média dos blocos.
MAX_PALAVRAS_POR_BLOCO = 90

# --------------------------------------------------------------------------- #
# Vaga padrão (seção 2 do roteiro)
# --------------------------------------------------------------------------- #
VAGA_PADRAO = (
    "Pessoa Desenvolvedora Python Pleno. Desenvolvimento de APIs REST e modelos "
    "de machine learning em produção na AWS. Obrigatórios: Python, AWS, machine "
    "learning, SQL. Desejável: Docker."
)
REQUISITOS_OBRIGATORIOS = ["Python", "AWS", "machine learning", "SQL"]
REQUISITOS_DESEJAVEIS = ["Docker"]


@dataclass
class Vaga:
    """Descrição da vaga: o texto inteiro é a consulta (RN03)."""

    texto: str = VAGA_PADRAO
    obrigatorios: list[str] = field(default_factory=lambda: list(REQUISITOS_OBRIGATORIOS))
    desejaveis: list[str] = field(default_factory=lambda: list(REQUISITOS_DESEJAVEIS))


@dataclass
class Opcoes:
    """Chaves que mudam o comportamento do pipeline."""

    #: RN02 — dicionário de sinônimos, desligado por padrão.
    usar_sinonimos: bool = False
    #: RN06/RN07 — se True, o nome entra no texto pontuado (sistema "ingênuo").
    incluir_nome: bool = False
    #: RN01 — lematização com spaCy ``pt_core_news_sm`` (opcional).
    lematizar: bool = False

