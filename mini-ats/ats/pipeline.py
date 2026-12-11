"""Orquestração do Mini-ATS: junta RN01–RN09 numa única chamada.

    ats = MiniATS(codificador=CodificadorSBERT())
    resultado = ats.analisar(Vaga(), candidatos, Opcoes())

O sistema **não reprova ninguém** (RN08): ele ordena, explica e sinaliza
alertas. A decisão é sempre humana (LGPD, art. 20; AI Act, art. 14 e Anexo III).
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass, field

import numpy as np

from . import synonyms
from .config import NDCG_K, Opcoes, Vaga
from .extraction import PerfilCandidato, anonimizar, extrair_perfil, texto_com_nome
from .hybrid import fundir_rrf, posicoes
from .lexical import ChecagemRequisitos, RankerBM25, checar_requisitos
from .metrics import ndcg_at_k
from .negation import termos_negados
from .parsers import DocumentoBruto
from .preprocessing import fonte_stopwords, lematizacao_disponivel, normalizar, preprocessar
from .semantic import Codificador, RankerSemantico

METODOS = ("BM25", "SBERT", "Híbrido (RRF)")


# --------------------------------------------------------------------------- #
# Modelos de dados
# --------------------------------------------------------------------------- #
@dataclass
class Candidato:
    """Um currículo carregado, com o perfil extraído e o nome em campo separado (RN06)."""

    id: str
    texto: str
    origem: str = ""
    nome_informado: str | None = None
    relevancia: int | None = None
    perfil: PerfilCandidato | None = None

    def __post_init__(self) -> None:
        if self.perfil is None:
            self.reextrair()

    @classmethod
    def de_documento(cls, doc: DocumentoBruto) -> Candidato:
        return cls(id=doc.id, texto=doc.texto, origem=doc.origem, nome_informado=doc.nome, relevancia=doc.relevancia)

    def reextrair(self) -> None:
        self.perfil = extrair_perfil(self.texto, self.nome_informado)

    def definir_nome(self, nome: str | None) -> None:
        """Corrige manualmente o nome (a extração é heurística)."""
        self.nome_informado = (nome or "").strip() or None
        self.reextrair()

    @property
    def nome(self) -> str | None:
        return self.nome_informado or (self.perfil.nome if self.perfil else None)

    @property
    def texto_anonimo(self) -> str:
        return anonimizar(self.texto, self.nome)

    def texto_pontuado(self, incluir_nome: bool = False) -> str:
        """RN06: por padrão o nome fica fora do texto pontuado."""
        return texto_com_nome(self.texto, self.nome) if incluir_nome else self.texto_anonimo


@dataclass
class ResultadoCandidato:
    candidato: Candidato
    texto_pontuado: str
    bm25: float
    pos_bm25: int
    rrf: float
    pos_hibrido: int
    obrigatorios: ChecagemRequisitos
    desejaveis: ChecagemRequisitos
    cosseno: float | None = None
    pos_sbert: int | None = None
    frase_similar: str = ""
    score_frase: float | None = None
    termos_comuns: list[str] = field(default_factory=list)
    negados: list[str] = field(default_factory=list)
    alertas: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return self.candidato.id

    @property
    def nome(self) -> str | None:
        return self.candidato.nome

    @property
    def relevancia(self) -> int | None:
        return self.candidato.relevancia

    def posicao(self, metodo: str) -> int | None:
        return {"BM25": self.pos_bm25, "SBERT": self.pos_sbert, "Híbrido (RRF)": self.pos_hibrido}[metodo]


@dataclass
class ResultadoAnalise:
    resultados: list[ResultadoCandidato]
    vaga: Vaga
    opcoes: Opcoes
    semantico_disponivel: bool
    tempo_s: float
    avisos: list[str] = field(default_factory=list)
    ndcg: dict[str, float] | None = None
    relevancias_definidas: int = 0

    def por_id(self, id_: str) -> ResultadoCandidato | None:
        return next((r for r in self.resultados if r.id == id_), None)

    @property
    def metodos(self) -> list[str]:
        return [m for m in METODOS if self.semantico_disponivel or m != "SBERT"]


# --------------------------------------------------------------------------- #
# Heurísticas de alerta (não alteram score)
# --------------------------------------------------------------------------- #
def _fracao_stuffing(tokens: list[str], vocab_vaga: set[str]) -> float | None:
    """Sinaliza texto feito quase só de termos da vaga e com muita repetição."""
    if len(tokens) < 6:
        return None
    frac_vaga = sum(t in vocab_vaga for t in tokens) / len(tokens)
    repeticao = 1 - len(set(tokens)) / len(tokens)
    return frac_vaga if frac_vaga >= 0.6 and repeticao >= 0.3 else None


def _requisitos_negados(texto: str, requisitos: list[str], usar_sinonimos: bool) -> list[str]:
    termos = {}
    for req in requisitos:
        base = " ".join(normalizar(req).split())
        termos[req] = synonyms.variantes_de(base) if usar_sinonimos else [base]
    return termos_negados(texto, termos)


# --------------------------------------------------------------------------- #
# Pipeline
# --------------------------------------------------------------------------- #
class MiniATS:
    def __init__(self, codificador: Codificador | None = None) -> None:
        self.codificador = codificador
        self.bm25 = RankerBM25()

    @property
    def semantico_disponivel(self) -> bool:
        return self.codificador is not None

    def analisar(self, vaga: Vaga, candidatos: Iterable[Candidato], opcoes: Opcoes | None = None) -> ResultadoAnalise:
        opcoes = opcoes or Opcoes()
        candidatos = list(candidatos)
        inicio = time.perf_counter()
        avisos: list[str] = [f"Stopwords: {fonte_stopwords()}."]

        lematizar = opcoes.lematizar
        if lematizar and not lematizacao_disponivel():
            lematizar = False
            avisos.append("Lematização pedida, mas o spaCy 'pt_core_news_sm' não está instalado — ignorada.")
        if opcoes.incluir_nome:
            avisos.append("Modo ingênuo: o nome está DENTRO do texto pontuado (use só para o teste de viés, RN07).")

        if not candidatos:
            return ResultadoAnalise([], vaga, opcoes, self.semantico_disponivel, 0.0, avisos)

        # RN06 — texto que de fato é pontuado
        textos = [c.texto_pontuado(opcoes.incluir_nome) for c in candidatos]

        # RN01/RN02/RN03 — modo keyword
        kw = dict(usar_sinonimos=opcoes.usar_sinonimos, lematizar=lematizar)
        consulta = preprocessar(vaga.texto, **kw)
        docs_tokens = [preprocessar(t, **kw) for t in textos]
        scores_bm25 = self.bm25.pontuar(consulta, docs_tokens)
        pos_bm25 = posicoes(scores_bm25)

        # RN04 — modo semântico
        cossenos: np.ndarray | None = None
        frases = None
        pos_sbert: list[int] | None = None
        if self.codificador is not None:
            cossenos, frases = RankerSemantico(self.codificador).pontuar(vaga.texto, textos)
            pos_sbert = posicoes(cossenos)
        else:
            avisos.append("SBERT indisponível: o híbrido usa apenas o ranking do BM25.")

        # RN05 — fusão RRF
        rankings = [pos_bm25] + ([pos_sbert] if pos_sbert is not None else [])
        scores_rrf = fundir_rrf(rankings)
        pos_hib = posicoes(scores_rrf)

        vocab_vaga = set(consulta)
        resultados: list[ResultadoCandidato] = []
        for i, cand in enumerate(candidatos):
            tokens = docs_tokens[i]
            obrig = checar_requisitos(tokens, vaga.obrigatorios, **kw)
            desej = checar_requisitos(tokens, vaga.desejaveis, **kw)
            negados = _requisitos_negados(textos[i], obrig.encontrados + desej.encontrados, opcoes.usar_sinonimos)

            # RN08 — alertas, nunca eliminação
            alertas: list[str] = []
            if obrig.ausentes:
                alertas.append(f"Requisito obrigatório ausente: {', '.join(obrig.ausentes)} (alerta — não elimina).")
            if negados:
                alertas.append(
                    f"Possível negação: {', '.join(negados)} aparece(m) em contexto negativo; "
                    "BM25 e SBERT contam o termo mesmo assim."
                )
            frac = _fracao_stuffing(tokens, vocab_vaga)
            if frac is not None:
                alertas.append(f"Possível keyword stuffing: {frac:.0%} dos termos são palavras da vaga, com muita repetição.")
            if len(tokens) < 5:
                alertas.append("Texto muito curto para uma avaliação confiável.")

            resultados.append(
                ResultadoCandidato(
                    candidato=cand,
                    texto_pontuado=textos[i],
                    bm25=float(scores_bm25[i]),
                    pos_bm25=pos_bm25[i],
                    rrf=float(scores_rrf[i]),
                    pos_hibrido=pos_hib[i],
                    obrigatorios=obrig,
                    desejaveis=desej,
                    cosseno=float(cossenos[i]) if cossenos is not None else None,
                    pos_sbert=pos_sbert[i] if pos_sbert is not None else None,
                    frase_similar=frases[i].frase if frases else "",
                    score_frase=frases[i].score if frases else None,
                    termos_comuns=sorted(vocab_vaga & set(tokens)),
                    negados=negados,
                    alertas=alertas,
                )
            )

        resultados.sort(key=lambda r: (r.pos_hibrido, r.id))
        resultado = ResultadoAnalise(
            resultados=resultados,
            vaga=vaga,
            opcoes=opcoes,
            semantico_disponivel=cossenos is not None,
            tempo_s=time.perf_counter() - inicio,
            avisos=avisos,
        )
        self._calcular_ndcg(resultado)
        return resultado

    @staticmethod
    def _calcular_ndcg(resultado: ResultadoAnalise, k: int = NDCG_K) -> None:
        definidas = [r for r in resultado.resultados if r.relevancia is not None]
        resultado.relevancias_definidas = len(definidas)
        if not definidas:
            return
        resultado.ndcg = {}
        for metodo in resultado.metodos:
            ordem = sorted(resultado.resultados, key=lambda r: (r.posicao(metodo), r.id))
            resultado.ndcg[metodo] = ndcg_at_k([r.relevancia or 0 for r in ordem], k)

