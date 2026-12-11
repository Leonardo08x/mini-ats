"""Threads em segundo plano para manter a interface PyQt6 responsiva."""

from __future__ import annotations

from ats.bias import RelatorioVies, executar_contrafactual, executar_teste_vies
from ats.config import Opcoes, Vaga
from ats.pipeline import Candidato, MiniATS
from ats.semantic import CodificadorSBERT, ModeloIndisponivel
from PyQt6.QtCore import QThread, pyqtSignal


class CarregadorModeloWorker(QThread):
    """Pré-carrega o modelo Sentence-BERT sem travar a janela principal."""

    concluido = pyqtSignal(str)
    falhou = pyqtSignal(str)

    def __init__(self, codificador: CodificadorSBERT) -> None:
        super().__init__()
        self.codificador = codificador

    def run(self) -> None:
        try:
            origem = self.codificador.carregar()
            self.concluido.emit(origem)
        except ModeloIndisponivel as exc:
            self.falhou.emit(str(exc))
        except Exception as exc:  # pragma: no cover - erro inesperado de runtime
            self.falhou.emit(f"Falha ao carregar SBERT: {exc}")


class AnaliseWorker(QThread):
    """Executa o pipeline completo do Mini-ATS (BM25 + SBERT + RRF) em background."""

    concluido = pyqtSignal(object, str)  # (ResultadoAnalise, origem_modelo)
    falhou = pyqtSignal(str)

    def __init__(
        self,
        codificador: CodificadorSBERT | None,
        usar_sbert: bool,
        vaga: Vaga,
        candidatos: list[Candidato],
        opcoes: Opcoes,
    ) -> None:
        super().__init__()
        self.codificador = codificador
        self.usar_sbert = usar_sbert
        self.vaga = vaga
        self.candidatos = list(candidatos)
        self.opcoes = opcoes

    def run(self) -> None:
        try:
            cod_ativo = None
            origem = "desativado pelo usuário"
            aviso_sbert = ""
            if self.usar_sbert and self.codificador is not None:
                try:
                    origem = self.codificador.carregar()
                    cod_ativo = self.codificador
                except ModeloIndisponivel as exc:
                    aviso_sbert = str(exc)
                    origem = "indisponível (modo só BM25)"
            ats = MiniATS(codificador=cod_ativo)
            res = ats.analisar(self.vaga, self.candidatos, self.opcoes)
            if aviso_sbert:
                res.avisos.insert(0, aviso_sbert)
            self.concluido.emit(res, origem)
        except Exception as exc:
            self.falhou.emit(str(exc))


class ViesWorker(QThread):
    """Executa a auditoria de viés por nome (RN07) automática ou contrafactual."""

    concluido = pyqtSignal(object)  # RelatorioVies
    falhou = pyqtSignal(str)

    def __init__(
        self,
        codificador: CodificadorSBERT | None,
        usar_sbert: bool,
        vaga: Vaga,
        candidatos: list[Candidato],
        opcoes: Opcoes,
        contrafactual: tuple[str, str, str] | None = None,
    ) -> None:
        super().__init__()
        self.codificador = codificador
        self.usar_sbert = usar_sbert
        self.vaga = vaga
        self.candidatos = list(candidatos)
        self.opcoes = opcoes
        self.contrafactual = contrafactual

    def run(self) -> None:
        try:
            cod_ativo = None
            if self.usar_sbert and self.codificador is not None:
                try:
                    self.codificador.carregar()
                    cod_ativo = self.codificador
                except ModeloIndisponivel:
                    cod_ativo = None
            ats = MiniATS(codificador=cod_ativo)
            if self.contrafactual is not None:
                id_base, nome_1, nome_2 = self.contrafactual
                rel: RelatorioVies = executar_contrafactual(
                    ats, self.vaga, self.candidatos, id_base, nome_1, nome_2, self.opcoes
                )
            else:
                rel = executar_teste_vies(ats, self.vaga, self.candidatos, self.opcoes)
            self.concluido.emit(rel)
        except Exception as exc:
            self.falhou.emit(str(exc))

