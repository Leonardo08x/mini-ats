"""Mini-ATS: triagem explicável de currículos com BM25, SBERT e fusão RRF.

O pacote ``ats`` concentra toda a regra de negócio (RN01–RN10) e não depende
da interface gráfica. A GUI (pacote ``gui``) e a CLI (``ats.cli``) apenas
orquestram as funções daqui.
"""

__version__ = "1.0.0"
__all__ = ["__version__"]

