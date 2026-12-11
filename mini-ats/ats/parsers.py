"""Ingestão de currículos: ``.txt``, ``.md``, ``.pdf``, ``.docx`` e ``.json``.

Um arquivo de texto/PDF/DOCX gera um candidato; um ``.json`` pode trazer
vários (formato do roteiro, seção 2). Se existir um ``gabarito.json`` na
mesma pasta dos arquivos, a relevância (0–3) de cada ID é lida dele.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

EXTENSOES_SUPORTADAS = (".txt", ".md", ".pdf", ".docx", ".json")
FILTRO_ARQUIVOS = "Currículos (*.txt *.md *.pdf *.docx *.json);;Todos os arquivos (*)"


class ErroLeitura(Exception):
    """Falha ao extrair texto de um arquivo."""


@dataclass
class DocumentoBruto:
    id: str
    texto: str
    origem: str = ""
    nome: str | None = None
    relevancia: int | None = None


def _relevancia_valida(valor: Any) -> int | None:
    try:
        r = int(valor)
    except (TypeError, ValueError):
        return None
    return r if 0 <= r <= 3 else None


def _ler_texto(caminho: Path) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return caminho.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ErroLeitura(f"{caminho.name}: codificação de texto não reconhecida.")


def _ler_pdf(caminho: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - depende do ambiente
        raise ErroLeitura("Instale 'pypdf' para ler PDFs (pip install pypdf).") from exc
    try:
        leitor = PdfReader(str(caminho))
        texto = "\n".join((pagina.extract_text() or "") for pagina in leitor.pages)
    except Exception as exc:
        raise ErroLeitura(f"{caminho.name}: PDF inválido ou protegido ({exc}).") from exc
    if not texto.strip():
        raise ErroLeitura(
            f"{caminho.name}: o PDF não tem camada de texto (provavelmente é imagem escaneada). "
            "OCR não faz parte deste mini-ATS."
        )
    return texto


def _ler_docx(caminho: Path) -> str:
    try:
        import docx
    except ImportError as exc:  # pragma: no cover - depende do ambiente
        raise ErroLeitura("Instale 'python-docx' para ler DOCX (pip install python-docx).") from exc
    try:
        documento = docx.Document(str(caminho))
    except Exception as exc:
        raise ErroLeitura(f"{caminho.name}: DOCX inválido ({exc}).") from exc
    partes = [p.text for p in documento.paragraphs]
    for tabela in documento.tables:
        for linha in tabela.rows:
            partes.append(" | ".join(c.text.strip() for c in linha.cells if c.text.strip()))
    return "\n".join(partes)


def _ler_json(caminho: Path) -> list[DocumentoBruto]:
    try:
        dados = json.loads(_ler_texto(caminho))
    except json.JSONDecodeError as exc:
        raise ErroLeitura(f"{caminho.name}: JSON inválido ({exc}).") from exc

    if isinstance(dados, dict):
        itens = dados.get("curriculos") or dados.get("candidatos") or [dados]
    elif isinstance(dados, list):
        itens = dados
    else:
        raise ErroLeitura(f"{caminho.name}: esperado uma lista de currículos.")

    docs: list[DocumentoBruto] = []
    for i, item in enumerate(itens, start=1):
        if isinstance(item, str):
            item = {"texto": item}
        if not isinstance(item, dict):
            continue
        texto = item.get("texto") or item.get("text") or item.get("curriculo") or ""
        if not str(texto).strip():
            continue
        docs.append(
            DocumentoBruto(
                id=str(item.get("id") or f"{caminho.stem}_{i}"),
                texto=str(texto),
                origem=str(caminho),
                nome=(str(item["nome"]).strip() or None) if item.get("nome") else None,
                relevancia=_relevancia_valida(item.get("relevancia", item.get("relevance"))),
            )
        )
    if not docs:
        raise ErroLeitura(f"{caminho.name}: nenhum currículo com campo 'texto' encontrado.")
    return docs


def carregar_gabarito(pasta: Path) -> dict[str, int]:
    """Lê ``gabarito.json`` (``{"A": 3, ...}``) se existir na pasta."""
    arq = pasta / "gabarito.json"
    if not arq.exists():
        return {}
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        dados = dados.get("relevancia", dados)
        return {str(k): r for k, v in dados.items() if (r := _relevancia_valida(v)) is not None}
    except (OSError, json.JSONDecodeError, AttributeError) as exc:
        log.warning("gabarito.json inválido em %s: %s", pasta, exc)
        return {}


def ler_arquivo(caminho: str | Path) -> list[DocumentoBruto]:
    """Lê um arquivo e devolve um ou mais documentos."""
    caminho = Path(caminho)
    if not caminho.is_file():
        raise ErroLeitura(f"Arquivo não encontrado: {caminho}")
    ext = caminho.suffix.lower()
    if ext not in EXTENSOES_SUPORTADAS:
        raise ErroLeitura(f"{caminho.name}: extensão '{ext}' não suportada.")
    if caminho.name == "gabarito.json":
        return []
    if ext == ".json":
        docs = _ler_json(caminho)
    else:
        leitor = {".pdf": _ler_pdf, ".docx": _ler_docx}.get(ext, _ler_texto)
        texto = leitor(caminho)
        if not texto.strip():
            raise ErroLeitura(f"{caminho.name}: arquivo vazio.")
        docs = [DocumentoBruto(id=caminho.stem, texto=texto, origem=str(caminho))]

    gabarito = carregar_gabarito(caminho.parent)
    for d in docs:
        if d.relevancia is None and d.id in gabarito:
            d.relevancia = gabarito[d.id]
    return docs


def ler_varios(caminhos: Iterable[str | Path]) -> tuple[list[DocumentoBruto], list[str]]:
    """Lê vários arquivos (ou pastas) e devolve ``(documentos, erros)``."""
    docs: list[DocumentoBruto] = []
    erros: list[str] = []
    expandidos: list[Path] = []
    for c in caminhos:
        p = Path(c)
        if p.is_dir():
            expandidos.extend(sorted(f for f in p.iterdir() if f.suffix.lower() in EXTENSOES_SUPORTADAS))
        else:
            expandidos.append(p)
    for p in expandidos:
        try:
            docs.extend(ler_arquivo(p))
        except ErroLeitura as exc:
            erros.append(str(exc))
    return docs, erros

