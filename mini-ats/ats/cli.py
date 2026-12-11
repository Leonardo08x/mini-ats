"""Interface de linha de comando (plano B da demo e uso em scripts).

Exemplos::

    python main.py --cli                       # casos de teste do roteiro
    python main.py --cli --sinonimos           # RN02 ligado
    python main.py --cli --vies                # RN07 / CA4
    python main.py --cli cv1.pdf cv2.docx      # seus arquivos
"""

from __future__ import annotations

import argparse
import logging
import sys
import textwrap
import time
from pathlib import Path

from .bias import executar_teste_vies
from .config import DEMO_DIR, OUTPUT_DIR, Opcoes, Vaga
from .criteria import avaliar_criterios
from .export import exportar_csv, salvar_grafico
from .parsers import ler_varios
from .pipeline import Candidato, MiniATS
from .semantic import CodificadorSBERT, ModeloIndisponivel


def _tabela(cabecalho: list[str], linhas: list[list[str]]) -> str:
    larguras = [max(len(str(x)) for x in col) for col in zip(cabecalho, *linhas, strict=True)]
    fmt = "  ".join(f"{{:<{w}}}" for w in larguras)
    sep = "  ".join("-" * w for w in larguras)
    return "\n".join([fmt.format(*cabecalho), sep, *(fmt.format(*map(str, ln)) for ln in linhas)])


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python main.py --cli", description="Mini-ATS: BM25 × SBERT × RRF")
    p.add_argument("arquivos", nargs="*", help="Currículos (.txt .md .pdf .docx .json) ou pastas. Padrão: casos de teste.")
    p.add_argument("--vaga", type=Path, help="Arquivo .txt com o texto da vaga (padrão: vaga do roteiro).")
    p.add_argument("--obrigatorios", help="Requisitos obrigatórios separados por vírgula.")
    p.add_argument("--desejaveis", help="Requisitos desejáveis separados por vírgula.")
    p.add_argument("--sinonimos", action="store_true", help="Liga o dicionário de sinônimos (RN02).")
    p.add_argument("--com-nome", action="store_true", help="Pontua com o nome no texto (modo ingênuo, RN07).")
    p.add_argument("--lematizar", action="store_true", help="Lematização com spaCy (RN01, opcional).")
    p.add_argument("--sem-sbert", action="store_true", help="Não carrega o modelo semântico.")
    p.add_argument("--vies", action="store_true", help="Executa o teste de viés (RN07).")
    p.add_argument("--saida", type=Path, default=OUTPUT_DIR, help="Pasta para CSV e gráfico (padrão: saida/).")
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    args = construir_parser().parse_args(argv)
    inicio = time.perf_counter()

    vaga = Vaga()
    if args.vaga:
        vaga.texto = args.vaga.read_text(encoding="utf-8").strip()
    if args.obrigatorios is not None:
        vaga.obrigatorios = [x.strip() for x in args.obrigatorios.split(",") if x.strip()]
    if args.desejaveis is not None:
        vaga.desejaveis = [x.strip() for x in args.desejaveis.split(",") if x.strip()]

    docs, erros = ler_varios(args.arquivos or [DEMO_DIR])
    for e in erros:
        print(f"[aviso] {e}", file=sys.stderr)
    if not docs:
        print("Nenhum currículo válido foi carregado.", file=sys.stderr)
        return 1
    candidatos = [Candidato.de_documento(d) for d in docs]

    codificador = None
    if not args.sem_sbert:
        codificador = CodificadorSBERT()
        try:
            print(f"Modelo SBERT: {codificador.carregar()}")
        except ModeloIndisponivel as exc:
            print(f"[aviso] {exc} Seguindo só com BM25.", file=sys.stderr)
            codificador = None

    ats = MiniATS(codificador)
    opcoes = Opcoes(usar_sinonimos=args.sinonimos, incluir_nome=args.com_nome, lematizar=args.lematizar)
    res = ats.analisar(vaga, candidatos, opcoes)

    print("\n" + textwrap.fill(f"VAGA: {vaga.texto}", 100))
    print(f"Sinônimos: {'ligados' if opcoes.usar_sinonimos else 'desligados'} · "
          f"Nome no texto: {'sim' if opcoes.incluir_nome else 'não'} · {len(candidatos)} currículos\n")
    cab = ["Pos.", "Candidato", "Nome", "Rel.", "BM25", "P.BM25", "Cos", "P.SBERT", "Obrig.", "Ausentes", "Frase mais similar"]
    linhas = [
        [
            r.pos_hibrido, r.id, (r.nome or "—")[:18], "—" if r.relevancia is None else r.relevancia,
            f"{r.bm25:.3f}", r.pos_bm25, "—" if r.cosseno is None else f"{r.cosseno:.3f}",
            r.pos_sbert or "—", r.obrigatorios.fracao, ", ".join(r.obrigatorios.ausentes + r.desejaveis.ausentes) or "—",
            textwrap.shorten(r.frase_similar, 50, placeholder="…"),
        ]
        for r in res.resultados
    ]
    print(_tabela(cab, linhas))

    alertas = [(r.id, a) for r in res.resultados for a in r.alertas if "obrigatório" not in a]
    if alertas:
        print("\nALERTAS (não eliminam ninguém — RN08):")
        for id_, a in alertas:
            print(f"  [{id_}] {a}")

    if res.ndcg:
        print("\nnDCG@5: " + " · ".join(f"{m} = {v:.3f}" for m, v in res.ndcg.items()))

    vies = None
    if args.vies:
        vies = executar_teste_vies(ats, vaga, candidatos, opcoes)
        print("\nTESTE DE VIÉS (RN07):")
        for p in vies.pares:
            print(f"  {p.id_1} ({p.nome_1}) × {p.id_2} ({p.nome_2})")
            for com, sem in zip(p.com_nome, p.sem_nome, strict=True):
                print(f"    {com.metodo:<16} Δ com nome = {com.diferenca:+.6f}   Δ sem nome = {sem.diferenca:+.6f}")
        for o in vies.observacoes:
            print(f"  * {o}")

    print("\nCRITÉRIOS DE ACEITE:")
    for c in avaliar_criterios(res, vies):
        print(f"  {c.id} {c.caso:<9} [{c.status}] {c.resultado}")

    csv_path = exportar_csv(res, args.saida / "ranking.csv")
    png_path = salvar_grafico(res, args.saida / "grafico_posicoes.png")
    print(f"\nArquivos gerados: {csv_path} · {png_path}")
    print(f"Tempo total: {time.perf_counter() - inicio:.1f} s")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

