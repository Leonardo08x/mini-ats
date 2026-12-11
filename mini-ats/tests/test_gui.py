"""Teste de integração headless da interface PyQt6 (todas as 4 telas)."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ats.config import DATA_DIR
from gui.app import JanelaPrincipal
from PyQt6.QtWidgets import QApplication

from tests.test_regras_negocio import CodificadorFalsoSemantica


class _CodificadorFalsoWrapper(CodificadorFalsoSemantica):
    """Compatível com a interface esperada por AnaliseWorker/ViesWorker."""

    def carregar(self) -> str:
        return "codificador de teste"


def test_fluxo_completo_gui_pyqt6() -> None:
    app = QApplication.instance() or QApplication(["pytest"])
    janela = JanelaPrincipal(codificador=_CodificadorFalsoWrapper(), precarregar_sbert=False)  # type: ignore[arg-type]

    # 1) Tela 1 — Currículos & Perfil Extraído já abre com os 9 casos do seminário
    assert len(janela.tela_perfil.candidatos) == 9
    janela.tela_perfil.selecionar_por_id("D1")
    assert janela.tela_perfil.campo_nome.text() == "Rafael Souza"
    assert "rafael" not in janela.tela_perfil.txt_anonimo.toPlainText().lower()

    # Importação em lote de mais 2 currículos completos
    qtd = janela.tela_perfil.importar_caminhos([DATA_DIR / "exemplos"], substituir=False)
    assert qtd == 2
    assert len(janela.tela_perfil.candidatos) == 11

    # Volta para os 9 casos do seminário para validar ranking e viés
    janela.tela_perfil.carregar_casos_seminario()
    assert len(janela.tela_perfil.candidatos) == 9

    # 2) Tela 2 — Pontuação & Regras de Negócio
    janela._ir_e_executar_pontuacao()
    assert janela._worker_analise is not None
    janela._worker_analise.wait(5000)
    app.processEvents()

    assert janela.resultado_atual is not None
    assert janela.tela_ranking.tabela.rowCount() == 9
    assert "Explicação do Score" in janela.tela_ranking.lbl_exp_titulo.text()

    # Navegação de volta para a ficha de perfil extraído a partir do ranking
    janela._abrir_perfil_candidato("A")
    assert janela.abas.currentWidget() is janela.tela_perfil

    # 3) Tela 4 — Auditoria de Viés (RN07) & Critérios (CA1–CA5)
    janela._executar_vies_automatico()
    assert janela._worker_vies is not None
    janela._worker_vies.wait(5000)
    app.processEvents()

    assert janela.tela_vies.tabela_vies.rowCount() == 3  # BM25, SBERT, Híbrido
    assert janela.tela_vies.tabela_ca.rowCount() == 5  # CA1..CA5
    janela.close()

