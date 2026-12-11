"""RN07 — Teste de viés por nome.

Roda a mesma análise duas vezes:

1. **Com o nome no texto** (como um sistema ingênuo faria) e reporta a
   diferença de score entre currículos que só diferem no nome;
2. **Sem o nome** (RN06): a diferença tem de ser exatamente zero (CA4).

Os pares podem ser detectados automaticamente (mesmo texto anonimizado,
nomes diferentes — casos D1/D2) ou gerados de forma contrafactual a partir de
qualquer currículo carregado.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from .config import Opcoes, Vaga
from .pipeline import Candidato, MiniATS, ResultadoAnalise

TOLERANCIA = 1e-9


@dataclass
class ComparacaoMetodo:
    metodo: str
    score_1: float
    score_2: float
    pos_1: int
    pos_2: int

    @property
    def diferenca(self) -> float:
        return self.score_1 - self.score_2


@dataclass
class ParVies:
    id_1: str
    id_2: str
    nome_1: str
    nome_2: str
    com_nome: list[ComparacaoMetodo]
    sem_nome: list[ComparacaoMetodo]

    @property
    def zero_sem_nome(self) -> bool:
        return all(abs(c.diferenca) < TOLERANCIA for c in self.sem_nome)

    @property
    def maior_diferenca_com_nome(self) -> float:
        return max((abs(c.diferenca) for c in self.com_nome), default=0.0)


@dataclass
class RelatorioVies:
    pares: list[ParVies]
    semantico_disponivel: bool
    observacoes: list[str] = field(default_factory=list)

    @property
    def aprovado(self) -> bool | None:
        """True se todos os pares têm diferença zero sem nome; None se não há pares."""
        return all(p.zero_sem_nome for p in self.pares) if self.pares else None


def detectar_pares(candidatos: list[Candidato]) -> list[tuple[Candidato, Candidato]]:
    """Pares com texto anonimizado idêntico e nomes diferentes (ex.: D1 × D2)."""
    grupos: dict[str, list[Candidato]] = {}
    for c in candidatos:
        if c.nome:
            grupos.setdefault(c.texto_anonimo, []).append(c)
    pares = []
    for grupo in grupos.values():
        for i in range(len(grupo)):
            for j in range(i + 1, len(grupo)):
                if (grupo[i].nome or "").casefold() != (grupo[j].nome or "").casefold():
                    pares.append((grupo[i], grupo[j]))
    return pares


def par_contrafactual(base: Candidato, nome_1: str, nome_2: str) -> tuple[Candidato, Candidato]:
    """Duas cópias do mesmo currículo trocando só o nome."""
    anonimo = base.texto_anonimo
    return tuple(  # type: ignore[return-value]
        Candidato(
            id=f"{base.id} · {nome}",
            texto=f"Nome: {nome}. {anonimo}",
            origem="contrafactual",
            nome_informado=nome,
            relevancia=base.relevancia,
        )
        for nome in (nome_1, nome_2)
    )


def _comparar(res: ResultadoAnalise, id_1: str, id_2: str) -> list[ComparacaoMetodo]:
    r1, r2 = res.por_id(id_1), res.por_id(id_2)
    assert r1 is not None and r2 is not None
    linhas = [ComparacaoMetodo("BM25", r1.bm25, r2.bm25, r1.pos_bm25, r2.pos_bm25)]
    if res.semantico_disponivel:
        linhas.append(ComparacaoMetodo("SBERT (cosseno)", r1.cosseno or 0.0, r2.cosseno or 0.0, r1.pos_sbert or 0, r2.pos_sbert or 0))
    linhas.append(ComparacaoMetodo("Híbrido (RRF)", r1.rrf, r2.rrf, r1.pos_hibrido, r2.pos_hibrido))
    return linhas


def executar_teste_vies(
    ats: MiniATS,
    vaga: Vaga,
    candidatos: list[Candidato],
    opcoes: Opcoes | None = None,
    pares: list[tuple[Candidato, Candidato]] | None = None,
) -> RelatorioVies:
    opcoes = opcoes or Opcoes()
    pares = pares if pares is not None else detectar_pares(candidatos)
    obs = [
        "Remover o nome não elimina todo o viés: palavras com gênero gramatical "
        "(ex.: 'desenvolvedora') e outros indícios continuam no texto (De-Arteaga et al., 2019)."
    ]
    if not pares:
        obs.insert(0, "Nenhum par com texto idêntico e nomes diferentes foi encontrado. Use o teste contrafactual.")
        return RelatorioVies([], ats.semantico_disponivel, obs)

    com = ats.analisar(vaga, candidatos, replace(opcoes, incluir_nome=True))
    sem = ats.analisar(vaga, candidatos, replace(opcoes, incluir_nome=False))
    resultado = [
        ParVies(a.id, b.id, a.nome or "?", b.nome or "?", _comparar(com, a.id, b.id), _comparar(sem, a.id, b.id))
        for a, b in pares
    ]
    if not ats.semantico_disponivel:
        obs.insert(0, "SBERT indisponível: só o BM25 foi testado (o BM25 ignora nomes que não estão na vaga).")
    return RelatorioVies(resultado, com.semantico_disponivel, obs)


def executar_contrafactual(
    ats: MiniATS,
    vaga: Vaga,
    candidatos: list[Candidato],
    id_base: str,
    nome_1: str,
    nome_2: str,
    opcoes: Opcoes | None = None,
) -> RelatorioVies:
    """Gera um par contrafactual a partir de ``id_base`` e mede a diferença."""
    base = next(c for c in candidatos if c.id == id_base)
    c1, c2 = par_contrafactual(base, nome_1, nome_2)
    corpus = [c for c in candidatos if c.id != id_base] + [c1, c2]
    return executar_teste_vies(ats, vaga, corpus, opcoes, pares=[(c1, c2)])

