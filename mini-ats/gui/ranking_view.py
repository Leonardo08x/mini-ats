"""Tela 2 — Configuração da vaga, regras de negócio (RN01–RN09), ranking e explicação."""

from __future__ import annotations

from ats.config import (
    NDCG_K,
    REQUISITOS_DESEJAVEIS,
    REQUISITOS_OBRIGATORIOS,
    RRF_K,
    VAGA_PADRAO,
    Opcoes,
    Vaga,
)
from ats.pipeline import ResultadoAnalise, ResultadoCandidato
from ats.preprocessing import lematizacao_disponivel
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .theme import criar_badge

COLUNAS_TABELA = [
    "Pos. Híbrido",
    "ID",
    "Nome (RN06)",
    "Relev.",
    "RRF",
    "BM25",
    "Pos. BM25",
    "Cosseno",
    "Pos. SBERT",
    "Obrig.",
    "Encontrados",
    "Ausentes",
    "Alertas (RN08)",
    "Frase mais similar (RN04/RN09)",
]


class PontuacaoRankingView(QWidget):
    """Tela de triagem híbrida (BM25 × SBERT × RRF) e explicação detalhada (RN09)."""

    executar_solicitado = pyqtSignal()
    exportar_csv_solicitado = pyqtSignal()
    salvar_grafico_solicitado = pyqtSignal()
    abrir_perfil_solicitado = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.resultado_atual: ResultadoAnalise | None = None
        self._montar_ui()

    def _montar_ui(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(10)

        # Banner ético e regulatório (RN08 — LGPD Art. 20 / EU AI Act Anexo III & Art. 14)
        banner = QFrame()
        banner.setObjectName("bannerEtico")
        lay_banner = QHBoxLayout(banner)
        lay_banner.setContentsMargins(14, 9, 14, 9)
        lbl_etico = QLabel(
            "⚖️ <b>RN08 — Supervisão Humana (LGPD Art. 20 · EU AI Act Anexo III / Art. 14):</b> "
            "Este sistema <b>não reprova nem elimina ninguém</b>. Ele apenas ordena, explica cada score (RN09) "
            "e sinaliza requisitos ausentes, negações ou <i>keyword stuffing</i> como alertas para decisão humana."
        )
        lbl_etico.setWordWrap(True)
        lbl_etico.setStyleSheet("color: #1e3a8a; font-size: 12px;")
        lay_banner.addWidget(lbl_etico)
        raiz.addWidget(banner)

        # Card de configuração da Vaga e Regras de Negócio
        card_cfg = QFrame()
        card_cfg.setObjectName("card")
        lay_cfg = QVBoxLayout(card_cfg)
        lay_cfg.setContentsMargins(14, 12, 14, 12)
        lay_cfg.setSpacing(8)

        topo_vaga = QHBoxLayout()
        lbl_vaga = QLabel("Descrição da Vaga (consulta integral no BM25 e no SBERT — RN03 / RN04)")
        lbl_vaga.setObjectName("tituloSecao")
        self.btn_restaurar_vaga = QPushButton("Restaurar vaga padrão")
        self.btn_restaurar_vaga.clicked.connect(self.restaurar_vaga_padrao)
        topo_vaga.addWidget(lbl_vaga)
        topo_vaga.addStretch(1)
        topo_vaga.addWidget(self.btn_restaurar_vaga)
        lay_cfg.addLayout(topo_vaga)

        grade_vaga = QGridLayout()
        grade_vaga.setHorizontalSpacing(14)
        grade_vaga.setVerticalSpacing(6)

        self.txt_vaga = QPlainTextEdit(VAGA_PADRAO)
        self.txt_vaga.setFixedHeight(64)
        grade_vaga.addWidget(self.txt_vaga, 0, 0, 2, 1)

        self.campo_obrigatorios = QLineEdit(", ".join(REQUISITOS_OBRIGATORIOS))
        self.campo_desejaveis = QLineEdit(", ".join(REQUISITOS_DESEJAVEIS))
        lbl_ob = QLabel("Obrigatórios (vírgula):")
        lbl_ob.setStyleSheet("font-weight: 600; font-size: 12px;")
        lbl_de = QLabel("Desejáveis (vírgula):")
        lbl_de.setStyleSheet("font-weight: 600; font-size: 12px;")

        grade_vaga.addWidget(lbl_ob, 0, 1)
        grade_vaga.addWidget(self.campo_obrigatorios, 0, 2)
        grade_vaga.addWidget(lbl_de, 1, 1)
        grade_vaga.addWidget(self.campo_desejaveis, 1, 2)
        grade_vaga.setColumnStretch(0, 3)
        grade_vaga.setColumnStretch(2, 2)
        lay_cfg.addLayout(grade_vaga)

        # Opções das regras de negócio + botões de ação
        linha_opcoes = QHBoxLayout()
        linha_opcoes.setSpacing(14)

        self.chk_sinonimos = QCheckBox("RN02: Dicionário de sinônimos (AWS ↔ Amazon Web Services, ML ↔ aprendizado de máquina)")
        self.chk_sinonimos.setChecked(False)
        self.chk_sinonimos.setToolTip(
            "Desligado por padrão para demonstrar o problema do vocabulário (Furnas et al., 1987) no candidato A."
        )

        self.chk_sbert = QCheckBox("RN04: Semântico (SBERT)")
        self.chk_sbert.setChecked(True)

        self.chk_lematizar = QCheckBox("RN01: Lematizar (spaCy)")
        spacy_ok = lematizacao_disponivel()
        self.chk_lematizar.setEnabled(spacy_ok)
        self.chk_lematizar.setToolTip(
            "Usa spaCy pt_core_news_sm." if spacy_ok else "Opcional: instale spacy e pt_core_news_sm para habilitar."
        )

        self.chk_incluir_nome = QCheckBox("RN06/07: Incluir nome no texto (modo ingênuo)")
        self.chk_incluir_nome.setChecked(False)
        self.chk_incluir_nome.setToolTip(
            "Por padrão o nome fica fora do texto pontuado (RN06). Ligue apenas para demonstrar viés."
        )

        linha_opcoes.addWidget(self.chk_sinonimos)
        linha_opcoes.addWidget(self.chk_sbert)
        linha_opcoes.addWidget(self.chk_lematizar)
        linha_opcoes.addWidget(self.chk_incluir_nome)
        linha_opcoes.addStretch(1)

        self.btn_exportar_csv = QPushButton("💾 Exportar CSV")
        self.btn_exportar_csv.setEnabled(False)
        self.btn_exportar_csv.clicked.connect(self.exportar_csv_solicitado.emit)

        self.btn_salvar_png = QPushButton("📊 Salvar Gráfico PNG")
        self.btn_salvar_png.setEnabled(False)
        self.btn_salvar_png.clicked.connect(self.salvar_grafico_solicitado.emit)

        self.btn_executar = QPushButton("▶ Executar Triagem")
        self.btn_executar.setObjectName("primario")
        self.btn_executar.clicked.connect(self.executar_solicitado.emit)

        linha_opcoes.addWidget(self.btn_exportar_csv)
        linha_opcoes.addWidget(self.btn_salvar_png)
        linha_opcoes.addWidget(self.btn_executar)
        lay_cfg.addLayout(linha_opcoes)
        raiz.addWidget(card_cfg)

        # Barra de resumo e métricas nDCG@5 (Seção 7)
        barra_metricas = QFrame()
        barra_metricas.setObjectName("card")
        self.lay_metricas = QHBoxLayout(barra_metricas)
        self.lay_metricas.setContentsMargins(14, 8, 14, 8)
        self.lay_metricas.setSpacing(10)
        self.lbl_resumo_execucao = QLabel("Pronto para executar a triagem.")
        self.lbl_resumo_execucao.setObjectName("subtitulo")
        self.lay_metricas.addWidget(self.lbl_resumo_execucao)
        self.lay_metricas.addStretch(1)
        self.container_ndcg = QWidget()
        self.lay_ndcg = QHBoxLayout(self.container_ndcg)
        self.lay_ndcg.setContentsMargins(0, 0, 0, 0)
        self.lay_ndcg.setSpacing(8)
        self.lay_metricas.addWidget(self.container_ndcg)
        raiz.addWidget(barra_metricas)

        # Splitter vertical: Tabela de Ranking em cima, Explicação RN09 embaixo
        splitter = QSplitter(Qt.Orientation.Vertical)

        self.tabela = QTableWidget(0, len(COLUNAS_TABELA))
        self.tabela.setHorizontalHeaderLabels(COLUNAS_TABELA)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        cab.setStretchLastSection(True)
        self.tabela.itemSelectionChanged.connect(self._ao_selecionar_candidato)
        self.tabela.cellDoubleClicked.connect(self._ao_duplo_clique)
        splitter.addWidget(self.tabela)

        # Painel inferior: Explicação de cada score (RN09)
        card_exp = QFrame()
        card_exp.setObjectName("card")
        lay_exp = QVBoxLayout(card_exp)
        lay_exp.setContentsMargins(16, 12, 16, 12)
        lay_exp.setSpacing(8)

        topo_exp = QHBoxLayout()
        self.lbl_exp_titulo = QLabel("Explicação Detalhada do Score (RN09) — selecione um candidato na tabela")
        self.lbl_exp_titulo.setObjectName("tituloSecao")
        self.btn_ver_perfil = QPushButton("👤 Abrir Ficha de Perfil Extraído")
        self.btn_ver_perfil.setEnabled(False)
        self.btn_ver_perfil.clicked.connect(self._abrir_perfil_atual)
        topo_exp.addWidget(self.lbl_exp_titulo)
        topo_exp.addStretch(1)
        topo_exp.addWidget(self.btn_ver_perfil)
        lay_exp.addLayout(topo_exp)

        self.lbl_exp_scores = QLabel("—")
        self.lbl_exp_scores.setWordWrap(True)
        self.lbl_exp_scores.setStyleSheet("font-size: 13px; color: #0f172a;")
        lay_exp.addWidget(self.lbl_exp_scores)

        grade_exp = QGridLayout()
        grade_exp.setHorizontalSpacing(18)
        grade_exp.setVerticalSpacing(6)

        self.lbl_exp_requisitos = QLabel("—")
        self.lbl_exp_requisitos.setWordWrap(True)
        self.lbl_exp_requisitos.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.lbl_exp_frase = QLabel("—")
        self.lbl_exp_frase.setWordWrap(True)
        self.lbl_exp_frase.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_exp_frase.setStyleSheet(
            "background-color: #eef2ff; border: 1px solid #c7d2fe; border-radius: 6px; "
            "padding: 8px 10px; color: #1e1b4b;"
        )

        self.lbl_exp_alertas = QLabel("Nenhum alerta.")
        self.lbl_exp_alertas.setWordWrap(True)
        self.lbl_exp_alertas.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        grade_exp.addWidget(self.lbl_exp_requisitos, 0, 0)
        grade_exp.addWidget(self.lbl_exp_frase, 0, 1)
        grade_exp.addWidget(self.lbl_exp_alertas, 1, 0, 1, 2)
        grade_exp.setColumnStretch(0, 1)
        grade_exp.setColumnStretch(1, 1)
        lay_exp.addLayout(grade_exp)

        splitter.addWidget(card_exp)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        raiz.addWidget(splitter, 1)

    # ------------------------------------------------------------------ #
    # Leitura das configurações atuais
    # ------------------------------------------------------------------ #
    def vaga_atual(self) -> Vaga:
        obrig = [x.strip() for x in self.campo_obrigatorios.text().split(",") if x.strip()]
        desej = [x.strip() for x in self.campo_desejaveis.text().split(",") if x.strip()]
        return Vaga(
            texto=self.txt_vaga.toPlainText().strip() or VAGA_PADRAO,
            obrigatorios=obrig,
            desejaveis=desej,
        )

    def opcoes_atuais(self) -> Opcoes:
        return Opcoes(
            usar_sinonimos=self.chk_sinonimos.isChecked(),
            incluir_nome=self.chk_incluir_nome.isChecked(),
            lematizar=self.chk_lematizar.isChecked() and self.chk_lematizar.isEnabled(),
        )

    def usar_sbert(self) -> bool:
        return self.chk_sbert.isChecked()

    def restaurar_vaga_padrao(self) -> None:
        self.txt_vaga.setPlainText(VAGA_PADRAO)
        self.campo_obrigatorios.setText(", ".join(REQUISITOS_OBRIGATORIOS))
        self.campo_desejaveis.setText(", ".join(REQUISITOS_DESEJAVEIS))

    def definir_carregando(self, ativo: bool) -> None:
        self.btn_executar.setEnabled(not ativo)
        self.btn_executar.setText("⏳ Calculando…" if ativo else "▶ Executar Triagem")

    # ------------------------------------------------------------------ #
    # Preenchimento dos resultados
    # ------------------------------------------------------------------ #
    def _limpar_ndcg(self) -> None:
        while self.lay_ndcg.count():
            item = self.lay_ndcg.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def exibir_resultado(self, res: ResultadoAnalise) -> None:
        self.resultado_atual = res
        tem_linhas = len(res.resultados) > 0
        self.btn_exportar_csv.setEnabled(tem_linhas)
        self.btn_salvar_png.setEnabled(tem_linhas)

        # Barra de métricas e nDCG@5
        avisos_curtos = " · ".join(res.avisos)
        self.lbl_resumo_execucao.setText(
            f"{len(res.resultados)} candidato(s) avaliados em {res.tempo_s:.2f} s · {avisos_curtos}"
        )
        self._limpar_ndcg()
        if res.ndcg:
            tons = {"BM25": "alerta", "SBERT": "roxo", "Híbrido (RRF)": "sucesso"}
            for metodo, valor in res.ndcg.items():
                self.lay_ndcg.addWidget(criar_badge(f"nDCG@{NDCG_K} {metodo}: {valor:.3f}", tons.get(metodo, "info")))

        # Tabela
        self.tabela.setRowCount(len(res.resultados))
        for i, r in enumerate(res.resultados):
            encontrados = r.obrigatorios.encontrados + r.desejaveis.encontrados
            ausentes = r.obrigatorios.ausentes + r.desejaveis.ausentes
            resumo_alertas = f"⚠ {len(r.alertas)} alerta(s)" if r.alertas else "✓ Sem alertas"
            celulas = [
                f"{r.pos_hibrido}º",
                r.id,
                r.nome or "—",
                "—" if r.relevancia is None else str(r.relevancia),
                f"{r.rrf:.5f}",
                f"{r.bm25:.4f}",
                f"{r.pos_bm25}º",
                "—" if r.cosseno is None else f"{r.cosseno:.4f}",
                "—" if r.pos_sbert is None else f"{r.pos_sbert}º",
                r.obrigatorios.fracao,
                ", ".join(encontrados) or "—",
                ", ".join(ausentes) or "—",
                resumo_alertas,
                r.frase_similar or "—",
            ]
            for col, texto in enumerate(celulas):
                item = QTableWidgetItem(texto)
                if col in (0, 3, 4, 5, 6, 7, 8, 9):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 0 and r.pos_hibrido == 1:
                    item.setBackground(QBrush(QColor("#d1fae5")))
                    item.setForeground(QBrush(QColor("#065f46")))
                if col == 12 and r.alertas:
                    cor_bg = "#fee2e2" if (r.negados or len(r.alertas) >= 2) else "#fef3c7"
                    cor_fg = "#991b1b" if (r.negados or len(r.alertas) >= 2) else "#92400e"
                    item.setBackground(QBrush(QColor(cor_bg)))
                    item.setForeground(QBrush(QColor(cor_fg)))
                    item.setToolTip("\n".join(r.alertas))
                self.tabela.setItem(i, col, item)

        self.tabela.resizeColumnsToContents()
        for col, larg_max in ((10, 170), (11, 170), (13, 360)):
            if self.tabela.columnWidth(col) > larg_max:
                self.tabela.setColumnWidth(col, larg_max)

        if tem_linhas:
            self.tabela.selectRow(0)
        else:
            self._preencher_explicacao(None)

    def _resultado_selecionado(self) -> ResultadoCandidato | None:
        if self.resultado_atual is None:
            return None
        linha = self.tabela.currentRow()
        if 0 <= linha < len(self.resultado_atual.resultados):
            return self.resultado_atual.resultados[linha]
        return None

    def _ao_selecionar_candidato(self) -> None:
        self._preencher_explicacao(self._resultado_selecionado())

    def _ao_duplo_clique(self, linha: int, _col: int) -> None:
        if self.resultado_atual and 0 <= linha < len(self.resultado_atual.resultados):
            self.abrir_perfil_solicitado.emit(self.resultado_atual.resultados[linha].id)

    def _abrir_perfil_atual(self) -> None:
        r = self._resultado_selecionado()
        if r is not None:
            self.abrir_perfil_solicitado.emit(r.id)

    def _preencher_explicacao(self, r: ResultadoCandidato | None) -> None:
        if r is None:
            self.lbl_exp_titulo.setText("Explicação Detalhada do Score (RN09) — nenhum candidato selecionado")
            self.btn_ver_perfil.setEnabled(False)
            self.lbl_exp_scores.setText("—")
            self.lbl_exp_requisitos.setText("—")
            self.lbl_exp_frase.setText("—")
            self.lbl_exp_alertas.setText("—")
            return

        self.btn_ver_perfil.setEnabled(True)
        nome_str = f" · {r.nome} (fora do score — RN06)" if (r.nome and not self.opcoes_atuais().incluir_nome) else (
            f" · {r.nome} (DENTRO do score)" if r.nome else ""
        )
        self.lbl_exp_titulo.setText(f"Explicação do Score (RN09) — Candidato {r.id}{nome_str}")

        if r.cosseno is not None and r.pos_sbert is not None:
            parcela_bm25 = 1.0 / (RRF_K + r.pos_bm25)
            parcela_sbert = 1.0 / (RRF_K + r.pos_sbert)
            formula_rrf = (
                f"1/({RRF_K}+{r.pos_bm25}) + 1/({RRF_K}+{r.pos_sbert}) = "
                f"{parcela_bm25:.5f} + {parcela_sbert:.5f} = <b>{r.rrf:.5f}</b>"
            )
            bloco_sbert = f"<b>SBERT (cosseno):</b> {r.cosseno:.4f} ({r.pos_sbert}º lugar) &nbsp;·&nbsp; "
        else:
            formula_rrf = f"1/({RRF_K}+{r.pos_bm25}) = <b>{r.rrf:.5f}</b>"
            bloco_sbert = "<b>SBERT:</b> indisponível &nbsp;·&nbsp; "

        self.lbl_exp_scores.setText(
            f"<b>Ranking Híbrido (RRF):</b> {r.pos_hibrido}º lugar ({formula_rrf}) &nbsp;·&nbsp; "
            f"<b>BM25:</b> {r.bm25:.4f} ({r.pos_bm25}º lugar) &nbsp;·&nbsp; {bloco_sbert}"
            f"<b>Obrigatórios atendidos:</b> {r.obrigatorios.fracao}"
        )

        enc_ob = ", ".join(r.obrigatorios.encontrados) or "nenhum"
        aus_ob = ", ".join(r.obrigatorios.ausentes) or "nenhum"
        enc_de = ", ".join(r.desejaveis.encontrados) or "nenhum"
        comuns = ", ".join(r.termos_comuns[:14]) or "nenhum"
        self.lbl_exp_requisitos.setText(
            f"<b>Obrigatórios encontrados:</b> {enc_ob}<br>"
            f"<b>Obrigatórios ausentes:</b> {aus_ob}<br>"
            f"<b>Desejáveis encontrados:</b> {enc_de}<br>"
            f"<b>Tokens em comum com a vaga (RN01):</b> {comuns}"
        )

        if r.frase_similar:
            sim_txt = f" (cosseno = {r.score_frase:.4f})" if r.score_frase is not None else ""
            self.lbl_exp_frase.setText(
                f"<b>Frase mais similar à vaga (RN04 / RN09){sim_txt}:</b><br>“{r.frase_similar}”"
            )
        else:
            self.lbl_exp_frase.setText("<b>Frase mais similar à vaga:</b> disponível apenas com SBERT ativo.")

        if r.alertas:
            itens_html = "".join(f"<li>{a}</li>" for a in r.alertas)
            self.lbl_exp_alertas.setStyleSheet("color: #92400e;")
            self.lbl_exp_alertas.setText(
                f"<b>⚠ Alertas para Revisão Humana (RN08 — não eliminam o candidato):</b><ul style='margin:2px 0;'>{itens_html}</ul>"
            )
        else:
            self.lbl_exp_alertas.setStyleSheet("color: #065f46;")
            self.lbl_exp_alertas.setText("✓ <b>Sem alertas:</b> todos os requisitos obrigatórios foram encontrados sem indícios de negação ou stuffing.")

