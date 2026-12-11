"""Ponto de entrada do Mini-ATS (RN10: um único comando).

    python main.py           → interface gráfica (PyQt6)
    python main.py --cli     → linha de comando (veja --cli --help)
"""

from __future__ import annotations

import sys


def main() -> int:
    if "--cli" in sys.argv[1:]:
        from ats.cli import main as cli_main

        return cli_main([a for a in sys.argv[1:] if a != "--cli"])

    from gui.app import executar

    return executar(sys.argv)


if __name__ == "__main__":
    sys.exit(main())

