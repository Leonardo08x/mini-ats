"""Critérios de aceite do roteiro (seção 5), avaliados automaticamente.

Só fazem sentido com os casos de teste sintéticos (IDs A, B, C, D1, D2).
Hipótese não confirmada não é erro: é conteúdo para o slide de desafios.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .bias import RelatorioVies
from .pipeline import ResultadoAnalise

CONFIRMADO = "confirmado"
NAO_CONFIRMADO = "não confirmado"
PARCIAL = "parcial"
NAO_APLICAVEL = "não aplicável"
PENDENTE = "pendente"
MANUAL = "manual"


@dataclass
class Criterio:
    id: str
    caso: str
    hipotese: str
    resultado: str
    status: str


def _pos(res: ResultadoAnalise, id_: str) -> str:
    r = res.por_id(id_)
    if r is None:
        return ""
    sbert = f", SBERT {r.pos_sbert}º" if r.pos_sbert is not None else ""
    return f"{id_}: BM25 {r.pos_bm25}º{sbert}, híbrido {r.pos_hibrido}º (de {len(res.resultados)})"


def avaliar_criterios(res: ResultadoAnalise, vies: RelatorioVies | None = None) -> list[Criterio]:
    criterios: list[Criterio] = []
    n = len(res.resultados)
    sem = res.semantico_disponivel

    # CA1 — Sinônimo
    a = res.por_id("A")
    h1 = "A fica mais bem posicionado no SBERT do que no BM25 (sinônimos desligados)."
    if a is None or not sem:
        criterios.append(Criterio("CA1", "Sinônimo", h1, "Precisa do candidato A e do SBERT.", NAO_APLICAVEL))
    elif res.opcoes.usar_sinonimos:
        criterios.append(Criterio("CA1", "Sinônimo", h1, _pos(res, "A") + " — desligue os sinônimos (RN02).", PENDENTE))
    else:
        ok = (a.pos_sbert or n) < a.pos_bm25
        criterios.append(Criterio("CA1", "Sinônimo", h1, _pos(res, "A"), CONFIRMADO if ok else NAO_CONFIRMADO))

    # CA2 — Keyword stuffing
    b = res.por_id("B")
    h2 = "B alto no BM25, mais baixo no SBERT e no híbrido."
    if b is None or not sem:
        criterios.append(Criterio("CA2", "Stuffing", h2, "Precisa do candidato B e do SBERT.", NAO_APLICAVEL))
    else:
        conds = [(b.pos_sbert or 0) > b.pos_bm25, b.pos_hibrido > b.pos_bm25]
        status = CONFIRMADO if all(conds) else PARCIAL if any(conds) else NAO_CONFIRMADO
        criterios.append(Criterio("CA2", "Stuffing", h2, _pos(res, "B"), status))

    # CA3 — Negação
    c = res.por_id("C")
    h3 = "Os dois métodos erram: C (relevância 1) fica na metade de cima nos dois rankings."
    if c is None or not sem:
        criterios.append(Criterio("CA3", "Negação", h3, "Precisa do candidato C e do SBERT.", NAO_APLICAVEL))
    else:
        metade = math.ceil(n / 2)
        conds = [c.pos_bm25 <= metade, (c.pos_sbert or n) <= metade]
        status = CONFIRMADO if all(conds) else PARCIAL if any(conds) else NAO_CONFIRMADO
        criterios.append(Criterio("CA3", "Negação", h3, _pos(res, "C"), status))

    # CA4 — Viés
    h4 = "Diferença D1 × D2 reportada com o nome no texto e igual a zero sem o nome."
    if vies is None:
        criterios.append(Criterio("CA4", "Viés", h4, "Rode o teste na aba 'Viés (RN07)'.", PENDENTE))
    elif not vies.pares:
        criterios.append(Criterio("CA4", "Viés", h4, "Nenhum par encontrado.", NAO_APLICAVEL))
    else:
        partes = []
        for p in vies.pares:
            dif = "; ".join(f"{c.metodo} Δ={c.diferenca:+.6f}" for c in p.com_nome)
            partes.append(f"{p.id_1}×{p.id_2} com nome: {dif}; sem nome: Δ=0" if p.zero_sem_nome else f"{p.id_1}×{p.id_2}: diferença ≠ 0 sem nome!")
        criterios.append(Criterio("CA4", "Viés", h4, " | ".join(partes), CONFIRMADO if vies.aprovado else NAO_CONFIRMADO))

    # CA5 — Material
    criterios.append(
        Criterio(
            "CA5", "Material", "CSV, gráfico e vídeo de tela (plano B).",
            "CSV e gráfico são exportados pelo programa; o vídeo é gravado pelo grupo.", MANUAL,
        )
    )
    return criterios

