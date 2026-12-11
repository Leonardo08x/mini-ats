"""Janela principal do Mini-ATS em PyQt6 e função ``executar(argv)``."""

from __future__ import annotations

from pathlib import Path

from ats.bias import RelatorioVies
from ats.config import OUTPUT_DIR
from ats.export import exportar_csv, salvar_grafico
from ats.pipeline import ResultadoAnalise
from ats.semantic import CodificadorSBERT
from PyQt6.QtGui import QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
)

from .analysis_views import GraficoPosicoesView, ViesECriteriosView
from .profile_view import PerfilCandidatoView
from .ranking_view import PontuacaoRankingView
from .theme import ESTILO_QSS
from .workers import AnaliseWorker, CarregadorModeloWorker, ViesWorker


class JanelaPrincipal(QMainWindow):
    """Janela principal com telas separadas para Perfil Extraído, Pontuação, Gráfico e Viés."""

    def __init__(
        self,
        caminhos_iniciais: list[str | Path] | None = None,
        codificador: CodificadorSBERT | None = None,
        precarregar_sbert: bool = True,
    ) -> None:
        super().__init__()
        self.setWindowTitle(
            "Mini-ATS · Extração de Perfil & Triagem Híbrida (BM25 × Sentence-BERT × RRF)"
        )
        self.resize(1340, 860)
        self.setAcceptDrops(True)

        self.codificador = codificador if codificador is not None else CodificadorSBERT()
        self.resultado_atual: ResultadoAnalise | None = None
        self._worker_modelo: CarregadorModeloWorker | None = None
        self._worker_analise: AnaliseWorker | None = None
        self._worker_vies: ViesWorker | None = None

        self._montar_ui()
        self._carregar_dados_iniciais(caminhos_iniciais)

        if precarregar_sbert:
            self._iniciar_precarregamento_modelo()

    def _montar_ui(self) -> None:
        self.abas = QTabWidget()
        self.abas.setObjectName("abasPrincipais")
        self.setCentralWidget(self.abas)

        self.tela_perfil = PerfilCandidatoView(self)
        self.tela_ranking = PontuacaoRankingView(self)
        self.tela_grafico = GraficoPosicoesView(self)
        self.tela_vies = ViesECriteriosView(self)

        self.abas.addTab(self.tela_perfil, "1. Currículos & Perfil Extraído")
        self.abas.addTab(self.tela_ranking, "2. Pontuação & Regras de Negócio")
        self.abas.addTab(self.tela_grafico, "3. Gráfico Comparativo")
        self.abas.addTab(self.tela_vies, "4. Viés (RN07) & Critérios")

        # Barra de status
        barra_status = QStatusBar(self)
        self.setStatusBar(barra_status)
        self.lbl_status_modelo = QLabel("Modelo SBERT: aguardando…")
        barra_status.addPermanentWidget(self.lbl_status_modelo)
        barra_status.showMessage(
            "Arraste e solte um ou vários currículos (.pdf, .docx, .txt, .md, .json) em qualquer lugar da janela."
        )

        # Sinais entre as telas
        self.tela_perfil.candidatos_alterados.connect(self._ao_alterar_candidatos)
        self.tela_perfil.ir_para_pontuacao.connect(self._ir_e_executar_pontuacao)

        self.tela_ranking.executar_solicitado.connect(self.executar_analise)
        self.tela_ranking.exportar_csv_solicitado.connect(self.dialogo_exportar_csv)
        self.tela_ranking.salvar_grafico_solicitado.connect(self.dialogo_salvar_png)
        self.tela_ranking.abrir_perfil_solicitado.connect(self._abrir_perfil_candidato)

        self.tela_grafico.exportar_csv_solicitado.connect(self.dialogo_exportar_csv)
        self.tela_grafico.salvar_png_solicitado.connect(self.dialogo_salvar_png)

        self.tela_vies.teste_automatico_solicitado.connect(self._executar_vies_automatico)
        self.tela_vies.teste_contrafactual_solicitado.connect(self._executar_vies_contrafactual)

    def _carregar_dados_iniciais(self, caminhos: list[str | Path] | None) -> None:
        if caminhos:
            self.tela_perfil.importar_caminhos(caminhos, substituir=True)
        else:
            self.tela_perfil.carregar_casos_seminario()
        self.tela_vies.atualizar_candidatos(self.tela_perfil.candidatos)

    # ------------------------------------------------------------------ #
    # Drag-and-drop de vários arquivos/pastas em qualquer tela
    # ------------------------------------------------------------------ #
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        caminhos = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if caminhos:
            qtd = self.tela_perfil.importar_caminhos(caminhos, substituir=False)
            if qtd:
                self.abas.setCurrentWidget(self.tela_perfil)
                self.statusBar().showMessage(f"{qtd} currículo(s) importado(s) e perfis extraídos.", 5000)

    # ------------------------------------------------------------------ #
    # Coordenação entre telas e threads
    # ------------------------------------------------------------------ #
    def _iniciar_precarregamento_modelo(self) -> None:
        self.lbl_status_modelo.setText("Modelo SBERT: carregando em segundo plano…")
        self._worker_modelo = CarregadorModeloWorker(self.codificador)
        self._worker_modelo.concluido.connect(self._ao_carregar_modelo)
        self._worker_modelo.falhou.connect(self._ao_falhar_modelo)
        self._worker_modelo.start()

    def _ao_carregar_modelo(self, origem: str) -> None:
        self.lbl_status_modelo.setText(f"SBERT pronto ({origem})")

    def _ao_falhar_modelo(self, mensagem: str) -> None:
        self.lbl_status_modelo.setText("SBERT indisponível (modo só BM25)")
        self.statusBar().showMessage(mensagem, 8000)

    def _ao_alterar_candidatos(self) -> None:
        self.tela_vies.atualizar_candidatos(self.tela_perfil.candidatos)
        self.statusBar().showMessage(
            f"{len(self.tela_perfil.candidatos)} currículo(s) prontos. Clique em 'Calcular Pontuação & Ranking' para atualizar os scores.",
            4000,
        )

    def _ir_e_executar_pontuacao(self) -> None:
        self.abas.setCurrentWidget(self.tela_ranking)
        self.executar_analise()

    def _abrir_perfil_candidato(self, id_candidato: str) -> None:
        self.tela_perfil.selecionar_por_id(id_candidato)
        self.abas.setCurrentWidget(self.tela_perfil)

    def executar_analise(self) -> None:
        if not self.tela_perfil.candidatos:
            QMessageBox.information(
                self,
                "Nenhum currículo",
                "Carregue ao menos um currículo na aba '1. Currículos & Perfil Extraído'.",
            )
            return
        if self._worker_analise is not None and self._worker_analise.isRunning():
            return

        self.tela_ranking.definir_carregando(True)
        self.statusBar().showMessage("Calculando pré-processamento (RN01), BM25 (RN03), SBERT (RN04) e RRF (RN05)…")

        self._worker_analise = AnaliseWorker(
            codificador=self.codificador,
            usar_sbert=self.tela_ranking.usar_sbert(),
            vaga=self.tela_ranking.vaga_atual(),
            candidatos=self.tela_perfil.candidatos,
            opcoes=self.tela_ranking.opcoes_atuais(),
        )
        self._worker_analise.concluido.connect(self._ao_concluir_analise)
        self._worker_analise.falhou.connect(self._ao_falhar_analise)
        self._worker_analise.start()

    def _ao_concluir_analise(self, res: ResultadoAnalise, origem_modelo: str) -> None:
        self.tela_ranking.definir_carregando(False)
        self.resultado_atual = res
        self.lbl_status_modelo.setText(f"SBERT: {origem_modelo}")
        self.tela_ranking.exibir_resultado(res)
        self.tela_grafico.atualizar(res)
        self.tela_vies.atualizar_resultado(res)
        self.statusBar().showMessage(
            f"Triagem concluída em {res.tempo_s:.2f} s ({len(res.resultados)} candidato(s)).",
            6000,
        )

    def _ao_falhar_analise(self, erro: str) -> None:
        self.tela_ranking.definir_carregando(False)
        QMessageBox.critical(self, "Erro na análise", f"Ocorreu um erro ao executar a triagem:\n\n{erro}")

    # ------------------------------------------------------------------ #
    # Auditoria de Viés (RN07)
    # ------------------------------------------------------------------ #
    def _executar_vies_automatico(self) -> None:
        self._iniciar_worker_vies(None)

    def _executar_vies_contrafactual(self, id_base: str, nome_1: str, nome_2: str) -> None:
        self._iniciar_worker_vies((id_base, nome_1, nome_2))

    def _iniciar_worker_vies(self, contrafactual: tuple[str, str, str] | None) -> None:
        if not self.tela_perfil.candidatos:
            return
        if self._worker_vies is not None and self._worker_vies.isRunning():
            return
        self.tela_vies.definir_carregando(True)
        self.statusBar().showMessage("Executando auditoria de viés por nome (RN07)…")
        self._worker_vies = ViesWorker(
            codificador=self.codificador,
            usar_sbert=self.tela_ranking.usar_sbert(),
            vaga=self.tela_ranking.vaga_atual(),
            candidatos=self.tela_perfil.candidatos,
            opcoes=self.tela_ranking.opcoes_atuais(),
            contrafactual=contrafactual,
        )
        self._worker_vies.concluido.connect(self._ao_concluir_vies)
        self._worker_vies.falhou.connect(self._ao_falhar_vies)
        self._worker_vies.start()

    def _ao_concluir_vies(self, rel: RelatorioVies) -> None:
        self.tela_vies.definir_carregando(False)
        self.tela_vies.exibir_relatorio_vies(rel)
        self.statusBar().showMessage("Auditoria de viés (RN07) concluída.", 5000)

    def _ao_falhar_vies(self, erro: str) -> None:
        self.tela_vies.definir_carregando(False)
        QMessageBox.critical(self, "Erro no teste de viés", erro)

    # ------------------------------------------------------------------ #
    # Exportação CSV e PNG (Seção 4 / CA5)
    # ------------------------------------------------------------------ #
    def dialogo_exportar_csv(self) -> None:
        if self.resultado_atual is None or not self.resultado_atual.resultados:
            return
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar tabela de ranking em CSV",
            str(OUTPUT_DIR / "ranking.csv"),
            "CSV (*.csv)",
        )
        if caminho:
            destino = exportar_csv(self.resultado_atual, caminho)
            self.statusBar().showMessage(f"CSV exportado para {destino}", 6000)

    def dialogo_salvar_png(self) -> None:
        if self.resultado_atual is None or not self.resultado_atual.resultados:
            return
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar gráfico comparativo de posições (PNG)",
            str(OUTPUT_DIR / "grafico_posicoes.png"),
            "Imagem PNG (*.png)",
        )
        if caminho:
            destino = salvar_grafico(self.resultado_atual, caminho)
            self.statusBar().showMessage(f"Gráfico salvo em {destino}", 6000)

    def closeEvent(self, event) -> None:  # noqa: N802
        for w in (self._worker_modelo, self._worker_analise, self._worker_vies):
            if w is not None and w.isRunning():
                w.wait(3000)
        super().closeEvent(event)


def executar(argv: list[str] | None = None) -> int:
    """Inicia a aplicação PyQt6."""
    argv = list(argv or ["main.py"])
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName("Mini-ATS")
    app.setStyleSheet(ESTILO_QSS)

    caminhos = [a for a in argv[1:] if not a.startswith("-")]
    janela = JanelaPrincipal(caminhos_iniciais=caminhos or None)
    janela.show()
    return app.exec()

