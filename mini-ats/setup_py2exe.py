"""Configuração para gerar executável Windows (.exe) via py2exe.

A biblioteca py2exe é exclusiva para o sistema operacional Windows.
Para gerar o executável .exe no Windows:

    1. Instale o py2exe:
       pip install py2exe

    2. Execute o comando de compilação:
       python setup_py2exe.py py2exe

O executável gerado e as DLLs de suporte serão criados na pasta dist/.
"""

from __future__ import annotations

import sys
from pathlib import Path
from setuptools import setup

if sys.platform != "win32":
    print("=" * 70)
    print("AVISO: O pacote 'py2exe' é exclusivo do Windows.")
    print("No Linux (seu sistema operacional atual), use o executável gerado pelo PyInstaller:")
    print("    cd mini-ats && ./dist/MiniATS/MiniATS")
    print("Caso queira compilar no Windows, copie este projeto para uma máquina Windows e rode:")
    print("    pip install py2exe")
    print("    python setup_py2exe.py py2exe")
    print("=" * 70)
    if "py2exe" not in sys.argv:
        sys.exit(0)

try:
    import py2exe  # type: ignore[import-not-found]
except ImportError:
    print("py2exe não encontrado. No Windows, instale com: pip install py2exe")
    sys.exit(1)

ROOT = Path(__file__).resolve().parent

data_files = [
    ("data", [str(p) for p in (ROOT / "data").glob("*") if p.is_file()]),
    ("data/curriculos", [str(p) for p in (ROOT / "data" / "curriculos").glob("*") if p.is_file()]),
    ("data/exemplos", [str(p) for p in (ROOT / "data" / "exemplos").glob("*") if p.is_file()]),
]

# Inclui os modelos locais se já estiverem baixados (RN10)
if (ROOT / "models").is_dir():
    for pasta in (ROOT / "models").rglob("*"):
        if pasta.is_file():
            rel_dir = pasta.parent.relative_to(ROOT)
            data_files.append((str(rel_dir), [str(pasta)]))

setup(
    name="MiniATS",
    version="1.0.0",
    description="Mini-ATS: Extração de Perfil e Triagem Híbrida de Currículos (BM25 x SBERT x RRF)",
    windows=[
        {
            "script": "main.py",
            "dest_base": "MiniATS",
        }
    ],
    console=[
        {
            "script": "main.py",
            "dest_base": "MiniATS_CLI",
        }
    ],
    options={
        "py2exe": {
            "packages": [
                "ats",
                "gui",
                "numpy",
                "rank_bm25",
                "sentence_transformers",
                "torch",
                "matplotlib",
                "pypdf",
                "docx",
            ],
            "includes": [
                "PyQt6.QtCore",
                "PyQt6.QtGui",
                "PyQt6.QtWidgets",
            ],
            "bundle_files": 3,
            "compressed": True,
        }
    },
    data_files=data_files,
)

