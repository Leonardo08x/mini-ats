"""Saídas da seção 4 do roteiro: tabela CSV e gráfico de barras das posições."""

from __future__ import annotations

import csv
from pathlib import Path

from matplotlib.figure import Figure

from .pipeline import ResultadoAnalise

COLUNAS_CSV = [
    "Candidato", "Nome (fora do score)", "Relev.", "BM25", "Pos. BM25", "Cosseno", "Pos. SBERT",
    "RRF", "Pos. híbrido", "Obrigatórios", "Encontrados", "Ausentes", "Alertas", "Frase mais similar",
]

CORES = {"BM25": "#f59e0b", "SBERT": "#6366f1", "Híbrido (RRF)": "#10b981"}


def linhas_tabela(res: ResultadoAnalise) -> list[dict[str, str]]:
    linhas = []
    for r in res.resultados:
        encontrados = r.obrigatorios.encontrados + r.desejaveis.encontrados
        ausentes = r.obrigatorios.ausentes + r.desejaveis.ausentes
        linhas.append(
            {
                "Candidato": r.id,
                "Nome (fora do score)": r.nome or "",
                "Relev.": "" if r.relevancia is None else str(r.relevancia),
                "BM25": f"{r.bm25:.4f}",
                "Pos. BM25": str(r.pos_bm25),
                "Cosseno": "" if r.cosseno is None else f"{r.cosseno:.4f}",
                "Pos. SBERT": "" if r.pos_sbert is None else str(r.pos_sbert),
                "RRF": f"{r.rrf:.5f}",
                "Pos. híbrido": str(r.pos_hibrido),
                "Obrigatórios": r.obrigatorios.fracao,
                "Encontrados": ", ".join(encontrados),
                "Ausentes": ", ".join(ausentes),
                "Alertas": " | ".join(r.alertas),
                "Frase mais similar": r.frase_similar,
            }
        )
    return linhas


def exportar_csv(res: ResultadoAnalise, caminho: str | Path) -> Path:
    """Grava a tabela ordenada pelo híbrido (UTF-8 com BOM, abre direto no Excel)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUNAS_CSV)
        escritor.writeheader()
        escritor.writerows(linhas_tabela(res))
    return caminho


def desenhar_posicoes(res: ResultadoAnalise, fig: Figure | None = None) -> Figure:
    """Barras agrupadas: posição de cada candidato em cada método (menor = melhor)."""
    fig = fig or Figure(figsize=(11, 5.2), dpi=110)
    fig.clear()
    ax = fig.add_subplot(111)
    if not res.resultados:
        ax.text(0.5, 0.5, "Sem resultados", ha="center", va="center")
        ax.set_axis_off()
        return fig

    metodos = res.metodos
    ids = [r.id for r in res.resultados]
    largura = 0.8 / len(metodos)
    for j, metodo in enumerate(metodos):
        xs = [i + (j - (len(metodos) - 1) / 2) * largura for i in range(len(ids))]
        valores = [r.posicao(metodo) or 0 for r in res.resultados]
        barras = ax.bar(xs, valores, largura * 0.95, label=metodo, color=CORES[metodo])
        ax.bar_label(barras, labels=[f"{v}º" for v in valores], fontsize=8, padding=2)

    ax.set_xticks(range(len(ids)), ids)
    ax.set_ylabel("Posição no ranking (1 = melhor)")
    ax.set_xlabel("Candidatos, na ordem do ranking híbrido")
    ax.set_ylim(0, len(ids) + 1.2)
    ax.set_yticks(range(1, len(ids) + 1))
    sufixo = " · sinônimos ligados" if res.opcoes.usar_sinonimos else ""
    sufixo += " · nome no texto" if res.opcoes.incluir_nome else ""
    ax.set_title(f"Posição de cada candidato nos três métodos (menor = melhor){sufixo}", fontsize=11)
    ax.legend(loc="upper left", ncols=len(metodos), frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    return fig


def salvar_grafico(res: ResultadoAnalise, caminho: str | Path) -> Path:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    desenhar_posicoes(res).savefig(caminho, dpi=150)
    return caminho

