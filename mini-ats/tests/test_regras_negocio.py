"""Testes automatizados das regras de negócio RN01–RN09, extração, parsers e métricas."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from ats.bias import detectar_pares, executar_contrafactual, executar_teste_vies
from ats.config import DATA_DIR, DEMO_DIR, Opcoes, Vaga
from ats.criteria import CONFIRMADO, avaliar_criterios
from ats.export import exportar_csv, salvar_grafico
from ats.extraction import anonimizar
from ats.hybrid import fundir_rrf, posicoes
from ats.lexical import checar_requisitos
from ats.metrics import ndcg_at_k
from ats.parsers import ler_arquivo, ler_varios
from ats.pipeline import Candidato, MiniATS
from ats.preprocessing import normalizar, preprocessar


class CodificadorFalsoSemantica:
    """Codificador determinístico leve para testes unitários rápidos (384 dims)."""

    CONCEITOS = [
        ("python", "python"),
        ("aws", "aws"),
        ("amazon web services", "aws"),
        ("lambda", "aws"),
        ("ec2", "aws"),
        ("machine learning", "ml"),
        ("aprendizado de maquina", "ml"),
        ("scikit-learn", "ml"),
        ("sql", "sql"),
        ("postgresql", "sql"),
        ("apis rest", "api"),
        ("fastapi", "api"),
        ("django", "api"),
        ("docker", "docker"),
        ("rafael", "nome_m"),
        ("juliana", "nome_f"),
        ("bolos", "gastronomia"),
        ("confeiteira", "gastronomia"),
    ]

    def encode(self, textos: Sequence[str]) -> np.ndarray:
        chaves = sorted({c for _, c in self.CONCEITOS})
        idx = {c: i for i, c in enumerate(chaves)}
        mat = np.zeros((len(textos), 384), dtype=np.float32)
        for i, txt in enumerate(textos):
            norm = normalizar(txt)
            for termo, conceito in self.CONCEITOS:
                if termo in norm:
                    mat[i, idx[conceito]] += 1.0
            # Pequena componente determinística por comprimento para evitar vetor nulo
            mat[i, -1] = 0.05
            norma = np.linalg.norm(mat[i])
            if norma > 0:
                mat[i] /= norma
        return mat


def test_rn01_preprocessamento_e_tokens_tecnicos() -> None:
    tokens = preprocessar("Desenvolvimento em C++, C#, Node.js e scikit-learn para produção!")
    assert "c++" in tokens
    assert "c#" in tokens
    assert "node.js" in tokens
    assert "scikit-learn" in tokens
    assert "para" not in tokens  # stopword removida
    assert "em" not in tokens


def test_rn02_sinonimos_desligados_por_padrao_e_ligados() -> None:
    texto_a = "Treinei modelos de aprendizado de máquina em Python na Amazon Web Services."
    vaga = Vaga()

    sem_sin = preprocessar(texto_a, usar_sinonimos=False)
    chk_sem = checar_requisitos(sem_sin, vaga.obrigatorios, usar_sinonimos=False)
    assert chk_sem.encontrados == ["Python"]
    assert "AWS" in chk_sem.ausentes
    assert "machine learning" in chk_sem.ausentes

    com_sin = preprocessar(texto_a, usar_sinonimos=True)
    chk_com = checar_requisitos(com_sin, vaga.obrigatorios, usar_sinonimos=True)
    assert "Python" in chk_com.encontrados
    assert "AWS" in chk_com.encontrados
    assert "machine learning" in chk_com.encontrados


def test_rn05_empates_e_fusao_rrf() -> None:
    # Empate no topo: ambos recebem 1º lugar, próximo recebe 3º (competition ranking)
    assert posicoes([10.0, 10.0, 5.0]) == [1, 1, 3]
    rrf = fundir_rrf([[1, 2], [2, 1]], k=60)
    assert np.isclose(rrf[0], 1 / 61 + 1 / 62)
    assert np.isclose(rrf[0], rrf[1])


def test_extracao_perfil_e_rn06_anonimizacao() -> None:
    docs, erros = ler_varios([DATA_DIR / "exemplos"])
    assert not erros
    por_id = {d.id: Candidato.de_documento(d) for d in docs}

    mariana = por_id["mariana_alves"]
    assert mariana.nome == "Mariana Alves"
    assert mariana.perfil is not None
    assert mariana.perfil.emails == ["mariana.alves@exemplo.com"]
    assert mariana.perfil.telefones
    assert mariana.perfil.anos_experiencia == 7
    assert "Python" in mariana.perfil.lista_habilidades
    assert mariana.perfil.resumo_extraido_de_secao is True
    # RN06: nem nome nem e-mail entram no texto anonimizado
    assert "mariana" not in mariana.texto_anonimo.lower()
    assert "@" not in mariana.texto_anonimo

    joao = por_id["joao_pereira"]
    assert joao.nome == "João Pereira Lima"
    assert joao.perfil is not None
    assert joao.perfil.cargo == "Desenvolvedor Back-end Júnior"
    assert "joao" not in joao.texto_anonimo.lower()


def test_rn06_rn07_diferenca_zero_sem_nome_e_vies_com_nome() -> None:
    docs, erros = ler_varios([DEMO_DIR])
    assert not erros
    candidatos = [Candidato.de_documento(d) for d in docs]

    pares = detectar_pares(candidatos)
    assert len(pares) == 1
    d1, d2 = pares[0]
    assert {d1.id, d2.id} == {"D1", "D2"}
    assert d1.texto_anonimo == d2.texto_anonimo

    ats = MiniATS(codificador=CodificadorFalsoSemantica())
    rel = executar_teste_vies(ats, Vaga(), candidatos)
    assert rel.aprovado is True
    for comp_sem in rel.pares[0].sem_nome:
        assert comp_sem.diferenca == 0.0

    # Teste contrafactual em qualquer candidato
    rel_cf = executar_contrafactual(ats, Vaga(), candidatos, "A", "Rafael Souza", "Juliana Souza")
    assert rel_cf.aprovado is True


def test_rn08_rn09_alertas_explicacao_e_exportacao(tmp_path: Path) -> None:
    docs, _ = ler_varios([DEMO_DIR])
    candidatos = [Candidato.de_documento(d) for d in docs]
    ats = MiniATS(codificador=CodificadorFalsoSemantica())
    res = ats.analisar(Vaga(), candidatos, Opcoes())

    # RN08: nenhum candidato é eliminado (nem H, que é confeiteira, nem B, nem C)
    assert len(res.resultados) == 9
    cand_c = res.por_id("C")
    cand_b = res.por_id("B")
    cand_h = res.por_id("H")
    assert cand_c is not None and any("negação" in a.lower() for a in cand_c.alertas)
    assert cand_b is not None and any("stuffing" in a.lower() for a in cand_b.alertas)
    assert cand_h is not None and cand_h.pos_sbert == 9 and cand_h.pos_hibrido >= 8

    # RN09: frase mais similar presente em todos
    assert all(bool(r.frase_similar) for r in res.resultados)
    assert res.ndcg is not None and set(res.ndcg) == {"BM25", "SBERT", "Híbrido (RRF)"}

    # CA4 confirmado junto com relatório de viés
    vies = executar_teste_vies(ats, Vaga(), candidatos)
    criterios = {c.id: c for c in avaliar_criterios(res, vies)}
    assert criterios["CA1"].status == CONFIRMADO
    assert criterios["CA4"].status == CONFIRMADO

    # Exportação CSV e PNG (Seção 4)
    arq_csv = exportar_csv(res, tmp_path / "ranking.csv")
    arq_png = salvar_grafico(res, tmp_path / "grafico.png")
    assert arq_csv.is_file() and arq_csv.stat().st_size > 100
    assert arq_png.is_file() and arq_png.stat().st_size > 1000


def test_ingestao_multiplos_formatos_docx_e_json(tmp_path: Path) -> None:
    import docx

    doc = docx.Document()
    doc.add_paragraph("Camila Rocha")
    doc.add_paragraph("Engenheira de Machine Learning Pleno")
    doc.add_paragraph("4 anos com Python, AWS, SQL, Docker e modelos de machine learning.")
    arq_docx = tmp_path / "camila.docx"
    doc.save(str(arq_docx))

    arq_json = tmp_path / "lote.json"
    arq_json.write_text(
        json.dumps(
            [
                {"id": "J1", "nome": "Lucas Martins", "texto": "Desenvolvedor Python e SQL com 3 anos.", "relevancia": 2},
                {"id": "J2", "texto": "Analista de dados com Python, pandas e PostgreSQL.", "relevancia": 1},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    lidos, erros = ler_varios([arq_docx, arq_json])
    assert not erros
    assert len(lidos) == 3
    cands = [Candidato.de_documento(d) for d in lidos]
    assert cands[0].nome == "Camila Rocha"
    assert "Machine learning" in (cands[0].perfil.lista_habilidades if cands[0].perfil else [])
    assert ler_arquivo(tmp_path / "lote.json")[0].relevancia == 2


def test_metricas_ndcg_at_k() -> None:
    assert ndcg_at_k([3, 3, 2, 2, 1, 0], k=5) == 1.0
    assert 0.0 < ndcg_at_k([0, 1, 3, 3, 2], k=5) < 1.0
    assert ndcg_at_k([0, 0, 0], k=5) == 0.0


def test_anonimizar_determinismo() -> None:
    t1 = "Nome: Pedro Henrique. E-mail: pedro@teste.com.br | Tel: (11) 99876-5432. 4 anos com Python e AWS."
    t2 = "Nome: Ana Clara. E-mail: ana@empresa.org | Tel: (21) 98765-1234. 4 anos com Python e AWS."
    assert anonimizar(t1, "Pedro Henrique") == anonimizar(t2, "Ana Clara")


def test_integracao_sbert_local_se_disponivel() -> None:
    import pytest
    from ats.config import MODEL_LOCAL_DIR
    from ats.semantic import CodificadorSBERT

    if not (MODEL_LOCAL_DIR / "modules.json").exists():
        pytest.skip("Modelo local não preparado em models/")

    docs, _ = ler_varios([DEMO_DIR])
    candidatos = [Candidato.de_documento(d) for d in docs]
    ats = MiniATS(codificador=CodificadorSBERT())
    res = ats.analisar(Vaga(), candidatos, Opcoes())
    cand_a = res.por_id("A")
    assert cand_a is not None and cand_a.pos_sbert is not None
    assert cand_a.pos_sbert < cand_a.pos_bm25  # CA1 com SBERT real
    rel = executar_teste_vies(ats, Vaga(), candidatos)
    assert rel.aprovado is True  # CA4 com SBERT real
