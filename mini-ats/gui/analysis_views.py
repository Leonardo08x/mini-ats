"""Telas 3 e 4 — Gráfico comparativo de posições (Seção 4) e Auditoria de Viés (RN07) / Critérios (CA1–CA5)."""

from __future__ import annotations

from ats.bias import RelatorioVies
from ats.criteria import CONFIRMADO, MANUAL, PARCIAL, PENDENTE, avaliar_criterios
from ats.export import desenhar_posicoes
from ats.pipeline import Candidato, ResultadoAnalise
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class GraficoPosicoesView(QWidget):
    """Tela 3 — Gráfico de barras agrupadas com a posição nos três métodos (Seção 4 / Slide 16)."""

    salvar_png_solicitado = pyqtSignal()
    exportar_csv_solicitado = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._montar_ui()

    def _montar_ui(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(10)

        barra = QFrame()
        barra.setObjectName("card")
        lay_barra = QHBoxLayout(barra)
        lay_barra.setContentsMargins(14, 10, 14, 10)

        lbl_info = QLabel(
            "<b>Gráfico Comparativo de Posições (Seção 4):</b> barras menores indicam melhor colocação "
            "(1º lugar = topo). Compare como o candidato <b>A</b> (sinônimos) sobe no SBERT e o <b>B</b> (stuffing) cai."
        )
        lbl_info.setWordWrap(True)
        lay_barra.addWidget(lbl_info, 1)

        self.btn_csv = QPushButton("💾 Exportar CSV")
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(self.exportar_csv_solicitado.emit)

        self.btn_png = QPushButton("📊 Salvar PNG (Slide 16)")
        self.btn_png.setObjectName("primario")
        self.btn_png.setEnabled(False)
        self.btn_png.clicked.connect(self.salvar_png_solicitado.emit)

        lay_barra.addWidget(self.btn_csv)
        lay_barra.addWidget(self.btn_png)
        raiz.addWidget(barra)

        card_grafico = QFrame()
        card_grafico.setObjectName("card")
        lay_grafico = QVBoxLayout(card_grafico)
        lay_grafico.setContentsMargins(10, 10, 10, 10)

        self.figura = Figure(figsize=(11, 5.2), dpi=105)
        self.canvas = FigureCanvasQTAgg(self.figura)
        lay_grafico.addWidget(self.canvas, 1)
        raiz.addWidget(card_grafico, 1)

    def atualizar(self, res: ResultadoAnalise | None) -> None:
        tem = res is not None and len(res.resultados) > 0
        self.btn_csv.setEnabled(tem)
        self.btn_png.setEnabled(tem)
        if res is not None:
            desenhar_posicoes(res, self.figura)
        else:
            self.figura.clear()
            ax = self.figura.add_subplot(111)
            ax.text(0.5, 0.5, "Execute a triagem para visualizar o gráfico.", ha="center", va="center")
            ax.set_axis_off()
        self.canvas.draw_idle()


class ViesECriteriosView(QWidget):
    """Tela 4 — Teste de viés por nome (RN07 / CA4) e Critérios de Aceite (CA1–CA5)."""

    teste_automatico_solicitado = pyqtSignal()
    teste_contrafactual_solicitado = pyqtSignal(str, str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.resultado_atual: ResultadoAnalise | None = None
        self.relatorio_vies: RelatorioVies | None = None
        self._montar_ui()

    def _montar_ui(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Vertical)

        # ---------------- Parte superior: Auditoria de Viés (RN07) ---------------- #
        card_vies = QFrame()
        card_vies.setObjectName("card")
        lay_vies = QVBoxLayout(card_vies)
        lay_vies.setContentsMargins(14, 12, 14, 12)
        lay_vies.setSpacing(8)

        topo = QHBoxLayout()
        lbl_tit = QLabel("Auditoria de Viés por Nome (RN07 — Comparação Com Nome × Sem Nome)")
        lbl_tit.setObjectName("tituloSecao")
        self.btn_vies_auto = QPushButton("▶ Testar Pares Idênticos (ex.: D1 × D2)")
        self.btn_vies_auto.setObjectName("primario")
        self.btn_vies_auto.clicked.connect(self.teste_automatico_solicitado.emit)
        topo.addWidget(lbl_tit)
        topo.addStretch(1)
        topo.addWidget(self.btn_vies_auto)
        lay_vies.addLayout(topo)

        # Linha de teste contrafactual para qualquer currículo
        linha_cf = QHBoxLayout()
        linha_cf.setSpacing(8)
        lbl_cf = QLabel("Teste contrafactual em qualquer currículo:")
        lbl_cf.setStyleSheet("font-weight: 600; font-size: 12px;")
        self.combo_candidato = QComboBox()
        self.combo_candidato.setMinimumWidth(160)
        self.campo_nome1 = QLineEdit("Rafael Souza")
        self.campo_nome2 = QLineEdit("Juliana Souza")
        self.btn_contrafactual = QPushButton("Testar Troca de Nome")
        self.btn_contrafactual.clicked.connect(self._disparar_contrafactual)

        linha_cf.addWidget(lbl_cf)
        linha_cf.addWidget(self.combo_candidato)
        linha_cf.addWidget(QLabel("Nome 1:"))
        linha_cf.addWidget(self.campo_nome1)
        linha_cf.addWidget(QLabel("Nome 2:"))
        linha_cf.addWidget(self.campo_nome2)
        linha_cf.addWidget(self.btn_contrafactual)
        lay_vies.addLayout(linha_cf)

        colunas_vies = [
            "Par Comparado",
            "Método",
            "Score 1 (com nome)",
            "Score 2 (com nome)",
            "Δ Com Nome (viés)",
            "Δ Sem Nome (RN06)",
            "Status CA4",
        ]
        self.tabela_vies = QTableWidget(0, len(colunas_vies))
        self.tabela_vies.setHorizontalHeaderLabels(colunas_vies)
        self.tabela_vies.setAlternatingRowColors(True)
        self.tabela_vies.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela_vies.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela_vies.verticalHeader().setVisible(False)
        self.tabela_vies.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay_vies.addWidget(self.tabela_vies, 1)

        self.lbl_obs_vies = QLabel(
            "Clique em 'Testar Pares Idênticos' para medir a diferença entre D1 (Rafael Souza) e D2 (Juliana Souza)."
        )
        self.lbl_obs_vies.setWordWrap(True)
        self.lbl_obs_vies.setObjectName("subtitulo")
        lay_vies.addWidget(self.lbl_obs_vies)
        splitter.addWidget(card_vies)

        # ---------------- Parte inferior: Critérios de Aceite (CA1–CA5) ---------------- #
        card_ca = QFrame()
        card_ca.setObjectName("card")
        lay_ca = QVBoxLayout(card_ca)
        lay_ca.setContentsMargins(14, 12, 14, 12)
        lay_ca.setSpacing(8)

        lbl_ca = QLabel("Critérios de Aceite do Roteiro (Seção 5 — CA1 a CA5)")
        lbl_ca.setObjectName("tituloSecao")
        lay_ca.addWidget(lbl_ca)

        colunas_ca = ["ID", "Caso", "Status", "Hipótese do Seminário", "Resultado Observado na Execução"]
        self.tabela_ca = QTableWidget(0, len(colunas_ca))
        self.tabela_ca.setHorizontalHeaderLabels(colunas_ca)
        self.tabela_ca.setAlternatingRowColors(True)
        self.tabela_ca.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela_ca.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela_ca.verticalHeader().setVisible(False)
        cab_ca = self.tabela_ca.horizontalHeader()
        cab_ca.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        cab_ca.setStretchLastSection(True)
        lay_ca.addWidget(self.tabela_ca, 1)

        splitter.addWidget(card_ca)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        raiz.addWidget(splitter, 1)

    def atualizar_candidatos(self, candidatos: list[Candidato]) -> None:
        atual = self.combo_candidato.currentData()
        self.combo_candidato.clear()
        for c in candidatos:
            rotulo = f"{c.id} ({c.nome})" if c.nome else c.id
            self.combo_candidato.addItem(rotulo, userData=c.id)
        if atual:
            idx = self.combo_candidato.findData(atual)
            if idx >= 0:
                self.combo_candidato.setCurrentIndex(idx)
        tem = len(candidatos) > 0
        self.btn_vies_auto.setEnabled(tem)
        self.btn_contrafactual.setEnabled(tem)

    def definir_carregando(self, ativo: bool) -> None:
        self.btn_vies_auto.setEnabled(not ativo)
        self.btn_contrafactual.setEnabled(not ativo)

    def _disparar_contrafactual(self) -> None:
        id_base = self.combo_candidato.currentData()
        n1 = self.campo_nome1.text().strip() or "Rafael Souza"
        n2 = self.campo_nome2.text().strip() or "Juliana Souza"
        if id_base:
            self.teste_contrafactual_solicitado.emit(str(id_base), n1, n2)

    def atualizar_resultado(self, res: ResultadoAnalise | None) -> None:
        self.resultado_atual = res
        self._atualizar_tabela_criterios()

    def exibir_relatorio_vies(self, rel: RelatorioVies) -> None:
        self.relatorio_vies = rel
        linhas = []
        for p in rel.pares:
            par_str = f"{p.id_1} ({p.nome_1}) × {p.id_2} ({p.nome_2})"
            for com, sem in zip(p.com_nome, p.sem_nome, strict=True):
                zero_ok = abs(sem.diferenca) < 1e-9
                linhas.append(
                    (
                        par_str,
                        com.metodo,
                        f"{com.score_1:.6f} ({com.pos_1}º)",
                        f"{com.score_2:.6f} ({com.pos_2}º)",
                        f"{com.diferenca:+.6f}",
                        f"{sem.diferenca:+.6f}",
                        "✓ Δ = 0 (RN06 OK)" if zero_ok else "✗ Diferença ≠ 0",
                        zero_ok,
                        abs(com.diferenca) > 1e-9,
                    )
                )

        self.tabela_vies.setRowCount(len(linhas))
        for i, ln in enumerate(linhas):
            *textos, zero_ok, teve_vies = ln
            for col, txt in enumerate(textos):
                item = QTableWidgetItem(txt)
                if col >= 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 4 and teve_vies:
                    item.setBackground(QBrush(QColor("#fef3c7")))
                    item.setForeground(QBrush(QColor("#92400e")))
                if col == 6:
                    item.setBackground(QBrush(QColor("#d1fae5" if zero_ok else "#fee2e2")))
                    item.setForeground(QBrush(QColor("#065f46" if zero_ok else "#991b1b")))
                self.tabela_vies.setItem(i, col, item)

        self.lbl_obs_vies.setText(" · ".join(rel.observacoes))
        self._atualizar_tabela_criterios()

    def _atualizar_tabela_criterios(self) -> None:
        if self.resultado_atual is None:
            self.tabela_ca.setRowCount(0)
            return
        criterios = avaliar_criterios(self.resultado_atual, self.relatorio_vies)
        self.tabela_ca.setRowCount(len(criterios))
        cores = {
            CONFIRMADO: ("#d1fae5", "#065f46"),
            PARCIAL: ("#fef3c7", "#92400e"),
            PENDENTE: ("#e0e7ff", "#3730a3"),
            MANUAL: ("#f1f5f9", "#334155"),
        }
        for i, c in enumerate(criterios):
            vals = [c.id, c.caso, c.status.upper(), c.hipotese, c.resultado]
            for col, txt in enumerate(vals):
                item = QTableWidgetItem(txt)
                if col in (0, 2):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 2:
                    bg, fg = cores.get(c.status, ("#fee2e2", "#991b1b"))
                    item.setBackground(QBrush(QColor(bg)))
                    item.setForeground(QBrush(QColor(fg)))
                self.tabela_ca.setItem(i, col, item)
        self.tabela_ca.resizeColumnsToContents()
        if self.tabela_ca.columnWidth(3) > 330:
            self.tabela_ca.setColumnWidth(3, 330)

