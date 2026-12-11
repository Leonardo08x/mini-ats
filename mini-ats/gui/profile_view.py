"""Tela 1 — Ingestão em lote e ficha de perfil extraído do candidato ("tela à parte").

Extrai e exibe:
* **Nome** (editável manualmente e isolado do score por padrão — RN06)
* **Perfil / Cargo**, **Senioridade**, **Área inferida** e **Tempo de experiência**
* **Dados** (e-mails, telefones, links, formação acadêmica e idiomas)
* **Resumo** do candidato (de seção explícita ou sintetizado do texto anonimizado)
* **Habilidades por categoria** + **alertas de termos em contexto de negação**
* Comparação entre **Texto Anonimizado (enviado ao Score)** e **Texto Original**
"""

from __future__ import annotations

from pathlib import Path

from ats.config import DATA_DIR, DEMO_DIR
from ats.parsers import FILTRO_ARQUIVOS, DocumentoBruto, ler_varios
from ats.pipeline import Candidato
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .theme import criar_badge


class DialogoColarCurriculo(QDialog):
    """Permite colar manualmente o texto de um currículo sem precisar de arquivo."""

    def __init__(self, proximo_id: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Colar texto de currículo")
        self.resize(560, 420)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.campo_id = QLineEdit(proximo_id)
        self.campo_relevancia = QComboBox()
        self.campo_relevancia.addItems(
            ["Sem gabarito", "0 — Não atende", "1 — Baixa", "2 — Boa", "3 — Ideal"]
        )
        form.addRow("Identificador (ID):", self.campo_id)
        form.addRow("Relevância (opcional):", self.campo_relevancia)
        layout.addLayout(form)

        lbl = QLabel("Cole abaixo o texto completo do currículo:")
        layout.addWidget(lbl)
        self.campo_texto = QPlainTextEdit()
        self.campo_texto.setPlaceholderText(
            "Ex.: Mariana Alves\nDesenvolvedora Python Sênior\nmariana@exemplo.com\n\nResumo\n..."
        )
        layout.addWidget(self.campo_texto, 1)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botoes.accepted.connect(self._validar)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

    def _validar(self) -> None:
        if not self.campo_texto.toPlainText().strip():
            QMessageBox.warning(self, "Texto vazio", "Cole o conteúdo do currículo antes de confirmar.")
            return
        self.accept()

    def documento(self) -> DocumentoBruto:
        idx = self.campo_relevancia.currentIndex()
        rel = None if idx <= 0 else idx - 1
        id_cand = self.campo_id.text().strip() or "CV"
        return DocumentoBruto(
            id=id_cand,
            texto=self.campo_texto.toPlainText().strip(),
            origem="texto colado",
            relevancia=rel,
        )


def _card(titulo: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    vbox = QVBoxLayout(frame)
    vbox.setContentsMargins(16, 14, 16, 14)
    vbox.setSpacing(10)
    if titulo:
        lbl = QLabel(titulo)
        lbl.setObjectName("tituloSecao")
        vbox.addWidget(lbl)
    return frame, vbox


def _bloco_campo(rotulo: str) -> tuple[QWidget, QLabel]:
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(3)
    lbl_rot = QLabel(rotulo)
    lbl_rot.setObjectName("rotuloCampo")
    lbl_val = QLabel("—")
    lbl_val.setWordWrap(True)
    lbl_val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    lbl_val.setStyleSheet("font-size: 13px; font-weight: 600; color: #0f172a;")
    v.addWidget(lbl_rot)
    v.addWidget(lbl_val)
    return box, lbl_val


class PerfilCandidatoView(QWidget):
    """Tela dedicada à ingestão múltipla e visualização do perfil extraído."""

    candidatos_alterados = pyqtSignal()
    ir_para_pontuacao = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.candidatos: list[Candidato] = []
        self._atualizando_ficha = False
        self._montar_ui()

    def _montar_ui(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(12)

        # Barra superior de ingestão em lote
        barra_frame, barra_vbox = _card()
        barra_vbox.setContentsMargins(12, 10, 12, 10)
        linha_botoes = QHBoxLayout()
        linha_botoes.setSpacing(8)

        self.btn_arquivos = QPushButton("＋ Adicionar currículos…")
        self.btn_arquivos.setToolTip("Selecione um ou vários arquivos (.txt, .md, .pdf, .docx, .json)")
        self.btn_arquivos.clicked.connect(self._dialogo_arquivos)

        self.btn_pasta = QPushButton("📁 Carregar pasta…")
        self.btn_pasta.setToolTip("Importa todos os currículos suportados de uma pasta")
        self.btn_pasta.clicked.connect(self._dialogo_pasta)

        self.btn_colar = QPushButton("📋 Colar texto…")
        self.btn_colar.clicked.connect(self._dialogo_colar)

        self.btn_demo = QPushButton("🎓 Casos do Seminário (A–H)")
        self.btn_demo.setToolTip("Carrega os 9 currículos sintéticos do roteiro (A, B, C, D1, D2, E, F, G, H)")
        self.btn_demo.clicked.connect(self.carregar_casos_seminario)

        self.btn_exemplos = QPushButton("👤 Exemplos Completos")
        self.btn_exemplos.setToolTip("Adiciona currículos multi-seção completos (Mariana Alves e João Pereira)")
        self.btn_exemplos.clicked.connect(self.adicionar_exemplos_completos)

        self.btn_limpar = QPushButton("Limpar")
        self.btn_limpar.setObjectName("perigo")
        self.btn_limpar.clicked.connect(self.limpar_candidatos)

        self.btn_ir_ranking = QPushButton("Calcular Pontuação & Ranking →")
        self.btn_ir_ranking.setObjectName("primario")
        self.btn_ir_ranking.clicked.connect(self.ir_para_pontuacao.emit)

        for b in (
            self.btn_arquivos,
            self.btn_pasta,
            self.btn_colar,
            self.btn_demo,
            self.btn_exemplos,
            self.btn_limpar,
        ):
            linha_botoes.addWidget(b)
        linha_botoes.addStretch(1)
        linha_botoes.addWidget(self.btn_ir_ranking)
        barra_vbox.addLayout(linha_botoes)
        raiz.addWidget(barra_frame)

        # Corpo dividido: lista à esquerda, ficha completa do perfil à direita
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Painel esquerdo — lista de candidatos
        esq_frame, esq_vbox = _card("Currículos Carregados")
        self.lbl_contagem = QLabel("0 currículos · arraste arquivos aqui")
        self.lbl_contagem.setObjectName("subtitulo")
        esq_vbox.addWidget(self.lbl_contagem)

        self.lista_candidatos = QListWidget()
        self.lista_candidatos.currentRowChanged.connect(self._ao_selecionar_linha)
        esq_vbox.addWidget(self.lista_candidatos, 1)

        rodape_lista = QHBoxLayout()
        self.btn_remover = QPushButton("Remover selecionado")
        self.btn_remover.clicked.connect(self.remover_selecionado)
        rodape_lista.addWidget(self.btn_remover)
        rodape_lista.addStretch(1)
        esq_vbox.addLayout(rodape_lista)
        esq_frame.setMinimumWidth(260)
        splitter.addWidget(esq_frame)

        # Painel direito — área rolável com os cards do perfil extraído
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        conteudo = QWidget()
        self.ficha_layout = QVBoxLayout(conteudo)
        self.ficha_layout.setContentsMargins(4, 0, 4, 8)
        self.ficha_layout.setSpacing(12)

        # 1) Card de Cabeçalho: ID, Nome (RN06) e Gabarito
        card_id, vbox_id = _card()
        topo_id = QHBoxLayout()
        self.lbl_titulo_candidato = QLabel("Selecione ou carregue um currículo")
        self.lbl_titulo_candidato.setObjectName("valorDestaque")
        self.badge_rn06 = criar_badge("RN06 · Nome fora do score por padrão", "sucesso")
        topo_id.addWidget(self.lbl_titulo_candidato)
        topo_id.addStretch(1)
        topo_id.addWidget(self.badge_rn06)
        vbox_id.addLayout(topo_id)

        self.lbl_origem = QLabel("Origem: —")
        self.lbl_origem.setObjectName("subtitulo")
        vbox_id.addWidget(self.lbl_origem)

        linha_edicao = QHBoxLayout()
        linha_edicao.setSpacing(10)
        lbl_nome = QLabel("Nome extraído:")
        lbl_nome.setStyleSheet("font-weight: 600;")
        self.campo_nome = QLineEdit()
        self.campo_nome.setPlaceholderText("Não identificado no texto (opcional — editável)")
        self.campo_nome.editingFinished.connect(self._ao_editar_nome)

        self.btn_reextrair = QPushButton("Autoextrair")
        self.btn_reextrair.setToolTip("Restaura o nome detectado automaticamente pela heurística")
        self.btn_reextrair.clicked.connect(self._restaurar_nome_automatico)

        lbl_rel = QLabel("Gabarito (0–3):")
        lbl_rel.setStyleSheet("font-weight: 600;")
        self.combo_relevancia = QComboBox()
        self.combo_relevancia.addItems(
            ["Sem gabarito", "0 — Não serve", "1 — Baixa", "2 — Boa", "3 — Ideal"]
        )
        self.combo_relevancia.currentIndexChanged.connect(self._ao_mudar_relevancia)

        linha_edicao.addWidget(lbl_nome)
        linha_edicao.addWidget(self.campo_nome, 1)
        linha_edicao.addWidget(self.btn_reextrair)
        linha_edicao.addSpacing(8)
        linha_edicao.addWidget(lbl_rel)
        linha_edicao.addWidget(self.combo_relevancia)
        vbox_id.addLayout(linha_edicao)
        self.ficha_layout.addWidget(card_id)

        # 2) Card de Perfil Profissional & Dados Extraídos
        card_dados, vbox_dados = _card("Perfil Profissional & Dados Extraídos")
        grade = QGridLayout()
        grade.setHorizontalSpacing(20)
        grade.setVerticalSpacing(12)

        b_cargo, self.val_cargo = _bloco_campo("Perfil / Cargo Identificado")
        b_sen, self.val_senioridade = _bloco_campo("Senioridade")
        b_area, self.val_area = _bloco_campo("Área Inferida")
        b_exp, self.val_experiencia = _bloco_campo("Tempo de Experiência")
        b_email, self.val_emails = _bloco_campo("E-mails (removidos no RN06)")
        b_tel, self.val_telefones = _bloco_campo("Telefones (removidos no RN06)")
        b_links, self.val_links = _bloco_campo("Links / Portfólio (removidos no RN06)")
        b_idiomas, self.val_idiomas = _bloco_campo("Idiomas")
        b_form, self.val_formacao = _bloco_campo("Formação Acadêmica")

        grade.addWidget(b_cargo, 0, 0)
        grade.addWidget(b_sen, 0, 1)
        grade.addWidget(b_area, 1, 0)
        grade.addWidget(b_exp, 1, 1)
        grade.addWidget(b_email, 2, 0)
        grade.addWidget(b_tel, 2, 1)
        grade.addWidget(b_links, 3, 0)
        grade.addWidget(b_idiomas, 3, 1)
        grade.addWidget(b_form, 4, 0, 1, 2)
        vbox_dados.addLayout(grade)
        self.ficha_layout.addWidget(card_dados)

        # 3) Card de Resumo do Candidato
        card_resumo, vbox_resumo = _card()
        cab_resumo = QHBoxLayout()
        lbl_res_tit = QLabel("Resumo do Candidato")
        lbl_res_tit.setObjectName("tituloSecao")
        self.badge_origem_resumo = criar_badge("Síntese automática", "info")
        cab_resumo.addWidget(lbl_res_tit)
        cab_resumo.addStretch(1)
        cab_resumo.addWidget(self.badge_origem_resumo)
        vbox_resumo.addLayout(cab_resumo)

        self.lbl_resumo = QLabel("—")
        self.lbl_resumo.setWordWrap(True)
        self.lbl_resumo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_resumo.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding: 10px 12px; font-size: 13px; line-height: 1.45; color: #1e293b;"
        )
        vbox_resumo.addWidget(self.lbl_resumo)
        self.ficha_layout.addWidget(card_resumo)

        # 4) Card de Habilidades por Categoria & Contexto de Negação
        card_hab, vbox_hab = _card("Habilidades Identificadas (Taxonomia) & Contexto")
        self.box_negadas = QFrame()
        self.box_negadas.setObjectName("bannerAlerta")
        lay_neg = QHBoxLayout(self.box_negadas)
        lay_neg.setContentsMargins(10, 8, 10, 8)
        self.lbl_negadas = QLabel("")
        self.lbl_negadas.setWordWrap(True)
        self.lbl_negadas.setStyleSheet("color: #92400e; font-weight: 600;")
        lay_neg.addWidget(self.lbl_negadas)
        self.box_negadas.setVisible(False)
        vbox_hab.addWidget(self.box_negadas)

        self.container_habilidades = QWidget()
        self.layout_habilidades = QVBoxLayout(self.container_habilidades)
        self.layout_habilidades.setContentsMargins(0, 0, 0, 0)
        self.layout_habilidades.setSpacing(6)
        vbox_hab.addWidget(self.container_habilidades)
        self.ficha_layout.addWidget(card_hab)

        # 5) Card de Comparação: Texto Anonimizado (RN06) × Texto Original Bruto
        card_txt, vbox_txt = _card("Auditoria de Texto (RN06 — O que entra na Pontuação)")
        self.abas_texto = QTabWidget()
        self.txt_anonimo = QPlainTextEdit()
        self.txt_anonimo.setReadOnly(True)
        self.txt_anonimo.setMinimumHeight(140)
        self.txt_original = QPlainTextEdit()
        self.txt_original.setReadOnly(True)
        self.txt_original.setMinimumHeight(140)
        self.abas_texto.addTab(self.txt_anonimo, "Texto Anonimizado → enviado ao Score (RN06)")
        self.abas_texto.addTab(self.txt_original, "Texto Original Bruto")
        vbox_txt.addWidget(self.abas_texto)
        self.ficha_layout.addWidget(card_txt)

        self.ficha_layout.addStretch(1)
        scroll.setWidget(conteudo)
        splitter.addWidget(scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        raiz.addWidget(splitter, 1)

    # ------------------------------------------------------------------ #
    # Operações de carga e edição de candidatos
    # ------------------------------------------------------------------ #
    def _id_unico(self, base: str) -> str:
        existentes = {c.id for c in self.candidatos}
        if base not in existentes:
            return base
        i = 2
        while f"{base}_{i}" in existentes:
            i += 1
        return f"{base}_{i}"

    def adicionar_documentos(self, docs: list[DocumentoBruto], substituir: bool = False) -> int:
        if substituir:
            self.candidatos.clear()
        adicionados = 0
        for d in docs:
            d.id = self._id_unico(d.id)
            self.candidatos.append(Candidato.de_documento(d))
            adicionados += 1
        self._atualizar_lista(selecionar_indice=0 if substituir else len(self.candidatos) - 1)
        if adicionados or substituir:
            self.candidatos_alterados.emit()
        return adicionados

    def importar_caminhos(self, caminhos: list[str | Path], substituir: bool = False) -> int:
        docs, erros = ler_varios(caminhos)
        qtd = self.adicionar_documentos(docs, substituir=substituir) if docs else 0
        if erros:
            QMessageBox.warning(
                self,
                "Avisos na leitura de arquivos",
                "Alguns arquivos não puderam ser importados:\n\n• " + "\n• ".join(erros),
            )
        return qtd

    def carregar_casos_seminario(self) -> None:
        self.importar_caminhos([DEMO_DIR], substituir=True)

    def adicionar_exemplos_completos(self) -> None:
        pasta_ex = DATA_DIR / "exemplos"
        if pasta_ex.is_dir():
            self.importar_caminhos([pasta_ex], substituir=False)

    def _dialogo_arquivos(self) -> None:
        arquivos, _ = QFileDialog.getOpenFileNames(
            self,
            "Selecionar um ou vários currículos",
            str(DATA_DIR),
            FILTRO_ARQUIVOS,
        )
        if arquivos:
            self.importar_caminhos(arquivos, substituir=False)

    def _dialogo_pasta(self) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Selecionar pasta com currículos", str(DATA_DIR))
        if pasta:
            self.importar_caminhos([pasta], substituir=False)

    def _dialogo_colar(self) -> None:
        sugestao = self._id_unico(f"CV{len(self.candidatos) + 1}")
        dlg = DialogoColarCurriculo(sugestao, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.adicionar_documentos([dlg.documento()], substituir=False)

    def remover_selecionado(self) -> None:
        idx = self.lista_candidatos.currentRow()
        if 0 <= idx < len(self.candidatos):
            self.candidatos.pop(idx)
            self._atualizar_lista(selecionar_indice=min(idx, len(self.candidatos) - 1))
            self.candidatos_alterados.emit()

    def limpar_candidatos(self) -> None:
        if not self.candidatos:
            return
        self.candidatos.clear()
        self._atualizar_lista(selecionar_indice=-1)
        self.candidatos_alterados.emit()

    def selecionar_por_id(self, id_candidato: str) -> None:
        for i, c in enumerate(self.candidatos):
            if c.id == id_candidato:
                self.lista_candidatos.setCurrentRow(i)
                break

    # ------------------------------------------------------------------ #
    # Sincronização da lista e da ficha
    # ------------------------------------------------------------------ #
    @staticmethod
    def _rotulo_item(c: Candidato) -> str:
        perfil = c.perfil
        subtitulo = c.nome or (perfil.cargo if perfil and perfil.cargo else "Sem nome/cargo")
        rel = "" if c.relevancia is None else f" · Rel. {c.relevancia}"
        return f"[{c.id}] {subtitulo}{rel}"

    def _atualizar_lista(self, selecionar_indice: int = 0) -> None:
        self.lista_candidatos.blockSignals(True)
        self.lista_candidatos.clear()
        for c in self.candidatos:
            item = QListWidgetItem(self._rotulo_item(c))
            self.lista_candidatos.addItem(item)
        self.lista_candidatos.blockSignals(False)

        n = len(self.candidatos)
        self.lbl_contagem.setText(
            f"{n} currículo{'s' if n != 1 else ''} carregado{'s' if n != 1 else ''} · arraste arquivos na janela"
        )
        self.btn_ir_ranking.setEnabled(n > 0)
        self.btn_remover.setEnabled(n > 0)

        if 0 <= selecionar_indice < n:
            self.lista_candidatos.setCurrentRow(selecionar_indice)
            self._preencher_ficha(self.candidatos[selecionar_indice])
        else:
            self._preencher_ficha(None)

    def _ao_selecionar_linha(self, idx: int) -> None:
        cand = self.candidatos[idx] if 0 <= idx < len(self.candidatos) else None
        self._preencher_ficha(cand)

    def _candidato_atual(self) -> Candidato | None:
        idx = self.lista_candidatos.currentRow()
        return self.candidatos[idx] if 0 <= idx < len(self.candidatos) else None

    def _ao_editar_nome(self) -> None:
        if self._atualizando_ficha:
            return
        cand = self._candidato_atual()
        if cand is None:
            return
        novo = self.campo_nome.text().strip() or None
        if novo == cand.nome:
            return
        cand.definir_nome(novo)
        idx = self.lista_candidatos.currentRow()
        item = self.lista_candidatos.item(idx)
        if item is not None:
            item.setText(self._rotulo_item(cand))
        self._preencher_ficha(cand)
        self.candidatos_alterados.emit()

    def _restaurar_nome_automatico(self) -> None:
        cand = self._candidato_atual()
        if cand is None:
            return
        cand.definir_nome(None)
        idx = self.lista_candidatos.currentRow()
        item = self.lista_candidatos.item(idx)
        if item is not None:
            item.setText(self._rotulo_item(cand))
        self._preencher_ficha(cand)
        self.candidatos_alterados.emit()

    def _ao_mudar_relevancia(self, idx_combo: int) -> None:
        if self._atualizando_ficha:
            return
        cand = self._candidato_atual()
        if cand is None:
            return
        nova_rel = None if idx_combo <= 0 else idx_combo - 1
        if cand.relevancia == nova_rel:
            return
        cand.relevancia = nova_rel
        idx = self.lista_candidatos.currentRow()
        item = self.lista_candidatos.item(idx)
        if item is not None:
            item.setText(self._rotulo_item(cand))
        self.candidatos_alterados.emit()

    def _limpar_habilidades(self) -> None:
        while self.layout_habilidades.count():
            item = self.layout_habilidades.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _preencher_ficha(self, cand: Candidato | None) -> None:
        self._atualizando_ficha = True
        try:
            self._limpar_habilidades()
            if cand is None or cand.perfil is None:
                self.lbl_titulo_candidato.setText("Nenhum currículo selecionado")
                self.lbl_origem.setText("Origem: —")
                self.campo_nome.setText("")
                self.campo_nome.setEnabled(False)
                self.btn_reextrair.setEnabled(False)
                self.combo_relevancia.setCurrentIndex(0)
                self.combo_relevancia.setEnabled(False)
                for lbl in (
                    self.val_cargo,
                    self.val_senioridade,
                    self.val_area,
                    self.val_experiencia,
                    self.val_emails,
                    self.val_telefones,
                    self.val_links,
                    self.val_idiomas,
                    self.val_formacao,
                ):
                    lbl.setText("—")
                self.lbl_resumo.setText("Importe um ou mais currículos acima para extrair o perfil.")
                self.box_negadas.setVisible(False)
                self.txt_anonimo.setPlainText("")
                self.txt_original.setPlainText("")
                return

            p = cand.perfil
            self.campo_nome.setEnabled(True)
            self.btn_reextrair.setEnabled(True)
            self.combo_relevancia.setEnabled(True)

            titulo = f"Candidato {cand.id}" + (f" · {cand.nome}" if cand.nome else " · (sem nome no texto)")
            self.lbl_titulo_candidato.setText(titulo)
            self.lbl_origem.setText(f"Origem: {cand.origem or 'memória'}")
            self.campo_nome.setText(cand.nome or "")
            self.combo_relevancia.setCurrentIndex(0 if cand.relevancia is None else cand.relevancia + 1)

            self.val_cargo.setText(p.cargo or "Não identificado explicitamente")
            self.val_senioridade.setText(p.senioridade or "Não informada")
            self.val_area.setText(p.area or "Não inferida")
            if p.anos_experiencia is not None:
                self.val_experiencia.setText(f"{p.anos_experiencia} ano(s) ({p.origem_experiencia})")
            else:
                self.val_experiencia.setText("Não informado")

            self.val_emails.setText(", ".join(p.emails) if p.emails else "Nenhum detectado")
            self.val_telefones.setText(", ".join(p.telefones) if p.telefones else "Nenhum detectado")
            self.val_links.setText(", ".join(p.links) if p.links else "Nenhum detectado")
            self.val_idiomas.setText(", ".join(p.idiomas) if p.idiomas else "Não informado")
            self.val_formacao.setText(" · ".join(p.formacao) if p.formacao else "Não informada no texto")

            self.lbl_resumo.setText(p.resumo or "(Texto curto demais para gerar resumo)")
            if p.resumo_extraido_de_secao:
                self.badge_origem_resumo.setText("Extraído da seção 'Resumo / Perfil'")
            else:
                self.badge_origem_resumo.setText("Síntese das frases iniciais (texto anonimizado)")

            if p.habilidades_negadas:
                self.lbl_negadas.setText(
                    "⚠ Atenção (contexto de negação detectado): "
                    + ", ".join(p.habilidades_negadas)
                    + " aparece(m) acompanhado(s) de marcador negativo (ex.: 'não', 'sem', 'nem')."
                )
                self.box_negadas.setVisible(True)
            else:
                self.box_negadas.setVisible(False)

            if not p.habilidades:
                vazio = QLabel("Nenhuma habilidade cadastrada na taxonomia foi detectada neste texto.")
                vazio.setObjectName("subtitulo")
                self.layout_habilidades.addWidget(vazio)
            else:
                neg_set = set(p.habilidades_negadas)
                for categoria, itens in p.habilidades.items():
                    linha_w = QWidget()
                    hl = QHBoxLayout(linha_w)
                    hl.setContentsMargins(0, 2, 0, 2)
                    hl.setSpacing(6)
                    lbl_cat = QLabel(f"{categoria}:")
                    lbl_cat.setMinimumWidth(115)
                    lbl_cat.setStyleSheet("font-weight: 700; color: #334155; font-size: 12px;")
                    hl.addWidget(lbl_cat)
                    for hab in itens:
                        if hab in neg_set:
                            hl.addWidget(criar_badge(f"{hab} (negado)", "alerta"))
                        else:
                            hl.addWidget(criar_badge(hab, "info"))
                    hl.addStretch(1)
                    self.layout_habilidades.addWidget(linha_w)

            self.txt_anonimo.setPlainText(cand.texto_anonimo)
            self.txt_original.setPlainText(cand.texto)
        finally:
            self._atualizando_ficha = False

