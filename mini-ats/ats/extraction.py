"""Extração do perfil do candidato a partir do texto livre do currículo.

Etapa de "Extração" do pipeline de um ATS (slide 4): identifica **nome**,
**dados de contato**, **perfil/cargo**, **senioridade**, **tempo de
experiência**, **habilidades**, **formação**, **idiomas** e um **resumo**.

São heurísticas transparentes (regex + dicionário de habilidades), sem
modelo de NER, para que cada campo possa ser auditado e corrigido na tela.

Também implementa a anonimização do RN06: o nome (e os contatos) ficam num
campo separado e saem do texto que é pontuado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .negation import termos_negados
from .preprocessing import dividir_frases, normalizar

# --------------------------------------------------------------------------- #
# Dicionário de habilidades (inspirado em taxonomias como ESCO / O*NET)
# --------------------------------------------------------------------------- #
#: categoria → [(rótulo exibido, [variantes normalizadas])]
TAXONOMIA: dict[str, list[tuple[str, list[str]]]] = {
    "Linguagens": [
        ("Python", ["python"]), ("Java", ["java"]), ("JavaScript", ["javascript"]),
        ("TypeScript", ["typescript"]), ("C#", ["c#"]), ("C++", ["c++"]), ("Go", ["golang"]),
        ("Rust", ["rust"]), ("PHP", ["php"]), ("Ruby", ["ruby"]), ("Kotlin", ["kotlin"]),
        ("Swift", ["swift"]), ("Scala", ["scala"]),
    ],
    "Cloud": [
        ("AWS", ["aws"]), ("Amazon Web Services", ["amazon web services"]), ("AWS Lambda", ["lambda"]),
        ("S3", ["s3"]), ("EC2", ["ec2"]), ("Azure", ["azure"]), ("Google Cloud", ["google cloud", "gcp"]),
        ("Vercel", ["vercel"]), ("Heroku", ["heroku"]), ("Computação em nuvem", ["computacao em nuvem", "cloud computing"]),
    ],
    "Dados & ML": [
        ("Machine learning", ["machine learning"]), ("Aprendizado de máquina", ["aprendizado de maquina", "aprendizagem de maquina"]),
        ("Deep learning", ["deep learning", "aprendizado profundo"]), ("scikit-learn", ["scikit-learn", "sklearn", "scikit learn"]),
        ("pandas", ["pandas"]), ("NumPy", ["numpy"]), ("TensorFlow", ["tensorflow"]), ("PyTorch", ["pytorch"]),
        ("PLN / NLP", ["pln", "nlp", "processamento de linguagem natural"]), ("Classificação de texto", ["classificacao de texto"]),
        ("Ciência de dados", ["ciencia de dados", "data science"]), ("Estatística", ["estatistica"]),
        ("Power BI", ["power bi"]), ("Spark", ["spark", "pyspark"]),
    ],
    "Banco de dados": [
        ("SQL", ["sql"]), ("PostgreSQL", ["postgresql", "postgres"]), ("MySQL", ["mysql"]), ("MongoDB", ["mongodb"]),
        ("SQLite", ["sqlite"]), ("Redis", ["redis"]), ("Oracle", ["oracle"]), ("SQL Server", ["sql server"]),
    ],
    "Web & APIs": [
        ("APIs REST", ["apis rest", "api rest", "restful", "api restful"]), ("FastAPI", ["fastapi"]), ("Django", ["django"]),
        ("Flask", ["flask"]), ("Spring Boot", ["spring boot"]), ("React", ["react", "react.js", "reactjs"]),
        ("Angular", ["angular"]), ("Vue", ["vue", "vue.js"]), ("Node.js", ["node.js", "nodejs", "node"]),
        ("HTML", ["html"]), ("CSS", ["css"]), ("Front-end", ["front-end", "frontend", "front end"]),
        ("Back-end", ["back-end", "backend", "back end"]), ("GraphQL", ["graphql"]),
    ],
    "DevOps": [
        ("Docker", ["docker"]), ("Kubernetes", ["kubernetes", "k8s"]), ("Git", ["git"]), ("CI/CD", ["ci/cd", "ci cd"]),
        ("Terraform", ["terraform"]), ("Linux", ["linux"]), ("Jenkins", ["jenkins"]), ("Deploy", ["deploy"]),
    ],
    "Gestão": [
        ("Gestão de estoque", ["gestao de estoque"]), ("Gestão de equipes", ["gestao de equipes", "lideranca de equipe"]),
        ("Scrum", ["scrum"]), ("Kanban", ["kanban"]), ("Atendimento ao cliente", ["atendimento ao cliente"]),
    ],
    "Gastronomia": [
        ("Confeitaria", ["confeitaria", "confeiteira", "confeiteiro"]), ("Produção de bolos", ["producao de bolos", "bolos"]),
        ("Panificação", ["panificacao"]), ("Cozinha", ["cozinha", "culinaria"]),
    ],
}
CATEGORIAS_TI = {"Linguagens", "Cloud", "Dados & ML", "Banco de dados", "Web & APIs", "DevOps"}

_IDIOMAS = {
    "Inglês": "ingles", "Espanhol": "espanhol", "Francês": "frances", "Alemão": "alemao",
    "Italiano": "italiano", "Mandarim": "mandarim", "Japonês": "japones", "Libras": "libras",
}

# --------------------------------------------------------------------------- #
# Expressões regulares
# --------------------------------------------------------------------------- #
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TELEFONE_RE = re.compile(r"(?<![\d\w])(?:\+?55[\s.-]?)?(?:\(?\d{2}\)?[\s.-]?)?9?\s?\d{4}[\s.-]?\d{4}(?!\d)")
LINK_RE = re.compile(
    r"(?:https?://|www\.)\S+|(?<![\w.])(?:[a-z]{2,3}\.)?(?:linkedin\.com|github\.com|gitlab\.com|behance\.net)/\S+",
    re.IGNORECASE,
)
ROTULO_NOME_RE = re.compile(r"(?i)\b(?:nome(?:\s+completo)?|candidat[oa]|name)\s*[:\-–]\s*([^\n.;|,]+)")

_PARTICULAS = {"de", "da", "do", "dos", "das", "e", "di", "du", "van", "von", "del", "la"}
_PALAVRA_NOME_RE = re.compile(r"^(?:[A-ZÀ-Ý][a-zà-ÿ'’\-]+|[A-ZÀ-Ý'’\-]{2,})$")
_NAO_NOME = re.compile(
    r"(?i)\b(curr[ií]culo|curriculum|vitae|resume|cv|resumo|perfil|objetivo|contato|experi[eê]ncia|"
    r"forma[cç][aã]o|habilidades|dados pessoais|endere[cç]o)\b"
)

_CARGOS = (
    r"pessoa desenvolvedora|desenvolvedor[a]?|programador[a]?|engenheir[oa]|analista|cientista|arquitet[oa]|"
    r"designer|gerente|coordenador[a]?|consultor[a]?|tecnic[oa]|estagiari[oa]|especialista|administrador[a]?|"
    r"confeiteir[oa]|cozinheir[oa]|padeir[oa]|professor[a]?|assistente|auxiliar|vendedor[a]?|contador[a]?|"
    r"enfermeir[oa]|advogad[oa]|medic[oa]|front-?end|back-?end|full-?stack|devops|tech lead|product manager|"
    r"product owner|scrum master|data scientist|software engineer|developer"
)
_CARGO_RE = re.compile(rf"(?<![a-z0-9])(?:{_CARGOS})(?![a-z0-9])")
_CARGO_ROTULO_RE = re.compile(
    r"(?im)^\s*(?:cargo(?: pretendido)?|objetivo|titulo|posicao|area de atuacao|perfil)\s*[:\-–]\s*(\S.*)$"
)
_PARADA_CARGO = re.compile(r"[.,;:\n(|·•]|\s(?:com|ha|desde|que|atuando|atuo|onde|para)\s|\s(?:de|em)\s+\d")
_SENIORIDADE_RE = re.compile(r"(?<![a-z0-9])(junior|jr|pleno|senior|sr|estagiari[oa]|trainee)(?![a-z0-9])")
_SENIORIDADE_ROTULO = {
    "junior": "Júnior", "jr": "Júnior", "pleno": "Pleno", "senior": "Sênior", "sr": "Sênior",
    "estagiario": "Estágio", "estagiaria": "Estágio", "trainee": "Trainee",
}
_ANOS_RE = re.compile(r"(?<!\d)(\d{1,2})\s*\+?\s*anos?(?!\s+de\s+idade)(?![a-z])")
_PERIODO_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})\s*(?:-|–|a|ate)\s*((?:19|20)\d{2}|atual|presente|hoje|o momento)")
_FORMACAO_RE = re.compile(
    r"(?<![a-z])(bacharelado|bacharel|graduacao|graduad[oa]|licenciatura|tecnologo|tecnico em|mestrado|mestre|"
    r"doutorado|doutor[a]?|mba|pos-graduacao|pos graduacao|especializacao|engenharia de|ciencia da computacao|"
    r"sistemas de informacao)(?![a-z])"
)

_CAB_RESUMO = r"(?:resumo(?: profissional)?|sobre(?: mim)?|perfil(?: profissional)?|objetivo(?: profissional)?|apresentacao|sumario|summary|about me)"
_CAB_SECAO = (
    r"(?:experiencias?(?: profissional| profissionais)?|historico profissional|formacao(?: academica)?|educacao|"
    r"habilidades|competencias|conhecimentos(?: tecnicos)?|idiomas|contatos?|cursos|certificacoes|certificados|"
    r"projetos|informacoes adicionais|dados pessoais|skills|experience|education|languages)"
)
_RESUMO_RE = re.compile(rf"^\s*{_CAB_RESUMO}\s*(?:[:\-–]\s*(.*))?$")
_SECAO_RE = re.compile(rf"^\s*(?:{_CAB_SECAO}|{_CAB_RESUMO})\s*(?:[:\-–].*)?$")
_SECAO_FORMACAO_RE = re.compile(r"^\s*(?:formacao(?: academica)?|educacao|education)\s*[:\-–]?\s*$")


# --------------------------------------------------------------------------- #
# Modelo de dados
# --------------------------------------------------------------------------- #
@dataclass
class PerfilCandidato:
    nome: str | None = None
    cargo: str | None = None
    senioridade: str | None = None
    area: str | None = None
    emails: list[str] = field(default_factory=list)
    telefones: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    anos_experiencia: int | None = None
    origem_experiencia: str = ""
    habilidades: dict[str, list[str]] = field(default_factory=dict)
    habilidades_negadas: list[str] = field(default_factory=list)
    formacao: list[str] = field(default_factory=list)
    idiomas: list[str] = field(default_factory=list)
    resumo: str = ""
    resumo_extraido_de_secao: bool = False

    @property
    def lista_habilidades(self) -> list[str]:
        return [h for itens in self.habilidades.values() for h in itens]


# --------------------------------------------------------------------------- #
# Funções auxiliares
# --------------------------------------------------------------------------- #
def _limpar_espacos(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def _telefones(texto: str) -> list[str]:
    achados = []
    for m in TELEFONE_RE.finditer(texto):
        digitos = re.sub(r"\D", "", m.group(0))
        if 10 <= len(digitos) <= 13 and m.group(0).strip() not in achados:
            achados.append(m.group(0).strip())
    return achados


def _links(texto: str) -> list[str]:
    return list(dict.fromkeys(m.group(0).rstrip(".,;)") for m in LINK_RE.finditer(texto)))


def _formatar_nome(nome: str) -> str:
    nome = _limpar_espacos(nome.strip(" \t•·-–|:"))
    if nome.isupper():
        nome = " ".join(p.lower() if p.lower() in _PARTICULAS else p.capitalize() for p in nome.split())
    return nome


def _parece_nome(linha: str) -> bool:
    linha = linha.strip(" \t•·-–|:")
    if not linha or len(linha) > 60 or "@" in linha or "/" in linha or any(ch.isdigit() for ch in linha):
        return False
    if _NAO_NOME.search(linha) or _CARGO_RE.search(normalizar(linha)):
        return False
    palavras = linha.split()
    if not 2 <= len(palavras) <= 5:
        return False
    return all(p.lower() in _PARTICULAS or _PALAVRA_NOME_RE.match(p) for p in palavras)


def extrair_nome(texto: str) -> str | None:
    """Nome por rótulo ("Nome: ...") ou pela primeira linha com cara de nome."""
    m = ROTULO_NOME_RE.search(texto)
    if m and _limpar_espacos(m.group(1)):
        return _formatar_nome(m.group(1))
    for linha in [ln for ln in texto.splitlines() if ln.strip()][:5]:
        candidato = re.split(r"\s[|•·–-]\s", linha.strip())[0]
        if _parece_nome(candidato):
            return _formatar_nome(candidato)
    return None


def extrair_habilidades(texto: str) -> dict[str, list[str]]:
    norm = normalizar(texto)
    ocupados: list[tuple[int, int]] = []
    encontrados: dict[str, list[str]] = {}
    termos = [(var, cat, rot) for cat, itens in TAXONOMIA.items() for rot, vars_ in itens for var in vars_]
    for var, cat, rot in sorted(termos, key=lambda t: len(t[0]), reverse=True):
        for m in re.finditer(rf"(?<![a-z0-9]){re.escape(var)}(?![a-z0-9+#])", norm):
            if any(m.start() < f and m.end() > i for i, f in ocupados):
                continue
            ocupados.append((m.start(), m.end()))
            lista = encontrados.setdefault(cat, [])
            if rot not in lista:
                lista.append(rot)
    # Mantém a ordem da taxonomia para exibição estável.
    return {cat: [r for r, _ in TAXONOMIA[cat] if r in encontrados[cat]] for cat in TAXONOMIA if cat in encontrados}


def _inferir_area(habilidades: dict[str, list[str]]) -> str | None:
    if not habilidades:
        return None
    ti = {c: len(v) for c, v in habilidades.items() if c in CATEGORIAS_TI}
    outras = {c: len(v) for c, v in habilidades.items() if c not in CATEGORIAS_TI}
    if ti and sum(ti.values()) >= sum(outras.values()):
        foco = max(ti, key=lambda c: ti[c])
        return f"Tecnologia · foco em {foco}"
    return max(outras, key=lambda c: outras[c])


def extrair_cargo(texto: str, nome: str | None) -> str | None:
    norm = normalizar(texto)
    # 1) Rótulo explícito: "Cargo: ...", "Objetivo: ..."
    m = _CARGO_ROTULO_RE.search(norm)
    if m:
        trecho = texto[m.start(1) : m.end(1)]
        return _limpar_espacos(re.split(r"[.;|]", trecho)[0])[:80] or None
    # 2) Linha curta no topo contendo um cargo (ex.: "Cientista de Dados Sênior")
    for linha in [ln for ln in texto.splitlines() if ln.strip()][:6]:
        ln_norm = normalizar(linha)
        if nome and normalizar(nome) in ln_norm:
            continue
        parte = re.split(r"\s[|•·]\s", linha.strip())[0]
        if len(parte) <= 80 and _CARGO_RE.search(normalizar(parte)) and not EMAIL_RE.search(parte):
            if len(parte.split()) <= 8 and not parte.rstrip().endswith("."):
                return _limpar_espacos(parte.strip(" -–:"))
    # 3) Primeira menção de cargo no início do texto, estendida até um delimitador.
    m = _CARGO_RE.search(norm[:600])
    if not m:
        return None
    resto = norm[m.end() : m.end() + 80]
    parada = _PARADA_CARGO.search(resto)
    fim = m.end() + (parada.start() if parada else len(resto))
    palavras = texto[m.start() : fim].split()[:5]
    return _limpar_espacos(" ".join(palavras)).strip(" -–") or None


def extrair_senioridade(texto: str, anos: int | None) -> str | None:
    m = _SENIORIDADE_RE.search(normalizar(texto))
    if m:
        return _SENIORIDADE_ROTULO.get(m.group(1), m.group(1).capitalize())
    if anos is None:
        return None
    if anos < 2:
        return "Júnior (inferido pelos anos)"
    if anos <= 5:
        return "Pleno (inferido pelos anos)"
    return "Sênior (inferido pelos anos)"


def extrair_experiencia(texto: str) -> tuple[int | None, str]:
    norm = normalizar(texto)
    anos = [int(a) for a in _ANOS_RE.findall(norm) if 0 < int(a) < 60]
    if anos:
        return max(anos), "declarado no texto"
    periodos = _PERIODO_RE.findall(norm)
    if periodos:
        atual = date.today().year
        inicios = [int(i) for i, _ in periodos]
        fins = [atual if not f.isdigit() else int(f) for _, f in periodos]
        total = max(fins) - min(inicios)
        if 0 < total < 60:
            return total, "estimado pelas datas"
    return None, ""


def extrair_formacao(texto: str) -> list[str]:
    linhas = texto.splitlines()
    itens: list[str] = []
    for i, linha in enumerate(linhas):
        if _SECAO_FORMACAO_RE.match(normalizar(linha)):
            for prox in linhas[i + 1 : i + 6]:
                if not prox.strip():
                    if itens:
                        break
                    continue
                if _SECAO_RE.match(normalizar(prox)):
                    break
                itens.append(_limpar_espacos(prox.strip(" •-–")))
            break
    if not itens:
        for frase in dividir_frases(texto):
            if _FORMACAO_RE.search(normalizar(frase)):
                itens.append(_limpar_espacos(frase)[:120])
    return list(dict.fromkeys(itens))[:4]


def extrair_idiomas(texto: str) -> list[str]:
    norm = normalizar(texto)
    return [rot for rot, var in _IDIOMAS.items() if re.search(rf"(?<![a-z]){var}(?![a-z])", norm)]


def extrair_resumo(texto: str, texto_anonimo: str) -> tuple[str, bool]:
    """Resumo da seção "Resumo/Sobre/Perfil"; senão, as primeiras frases do texto anonimizado."""
    linhas = texto.splitlines()
    for i, linha in enumerate(linhas):
        m = _RESUMO_RE.match(normalizar(linha))
        if not m:
            continue
        partes = []
        if m.group(1):
            partes.append(linha[m.start(1) :].strip())
        for prox in linhas[i + 1 :]:
            if _SECAO_RE.match(normalizar(prox)):
                break
            if not prox.strip():
                if partes:
                    break
                continue
            partes.append(prox.strip())
        resumo = _limpar_espacos(" ".join(partes))
        if len(resumo) >= 20:
            return resumo[:700], True
    frases = [f for f in dividir_frases(texto_anonimo) if len(f) > 15]
    resumo = ""
    for frase in frases:
        if resumo and len(resumo) + len(frase) > 320:
            break
        resumo = f"{resumo} {frase}".strip()
    return resumo, False


# --------------------------------------------------------------------------- #
# RN06 — anonimização
# --------------------------------------------------------------------------- #
def anonimizar(texto: str, nome: str | None = None) -> str:
    """Remove nome, e-mail, telefone e links do texto que será pontuado (RN06).

    É determinística: dois currículos que só diferem no nome resultam em
    strings idênticas — condição para o teste de viés do RN07 dar diferença zero.
    """
    t = ROTULO_NOME_RE.sub(" ", texto)
    if nome:
        t = re.sub(rf"(?<!\w){re.escape(nome)}(?!\w)", " ", t, flags=re.IGNORECASE)
        for parte in nome.split():
            if len(parte) >= 3 and parte.lower() not in _PARTICULAS:
                t = re.sub(rf"(?<!\w)(?:{re.escape(parte)}|{re.escape(parte.upper())})(?!\w)", " ", t)
    t = EMAIL_RE.sub(" ", t)
    t = LINK_RE.sub(" ", t)
    for tel in _telefones(t):
        t = t.replace(tel, " ")
    linhas = []
    for linha in t.splitlines():
        linha = re.sub(r"[ \t]+", " ", linha)
        linha = re.sub(r"\s+([.,;:])", r"\1", linha)
        linha = re.sub(r"^[\s.;,|:–\-·•]+", "", linha)
        linha = re.sub(r"(?:\s*[|•·]\s*)+$", "", linha).strip()
        if linha:
            linhas.append(linha)
    return "\n".join(linhas)


def texto_com_nome(texto: str, nome: str | None) -> str:
    """Texto como um sistema "ingênuo" pontuaria: com o nome dentro (RN07)."""
    if nome and normalizar(nome) not in normalizar(texto):
        return f"Nome: {nome}. {texto}"
    return texto


# --------------------------------------------------------------------------- #
# Função principal
# --------------------------------------------------------------------------- #
def extrair_perfil(texto: str, nome_informado: str | None = None) -> PerfilCandidato:
    """Extrai todos os campos do perfil a partir do texto bruto do currículo."""
    nome = nome_informado or extrair_nome(texto)
    anonimo = anonimizar(texto, nome)
    habilidades = extrair_habilidades(anonimo)
    variantes = {rot: vars_ for itens in TAXONOMIA.values() for rot, vars_ in itens}
    negadas = termos_negados(anonimo, {h: variantes[h] for h in [x for v in habilidades.values() for x in v]})
    anos, origem = extrair_experiencia(anonimo)
    resumo, de_secao = extrair_resumo(texto, anonimo)
    return PerfilCandidato(
        nome=nome,
        cargo=extrair_cargo(texto, nome),
        senioridade=extrair_senioridade(anonimo, anos),
        area=_inferir_area(habilidades),
        emails=list(dict.fromkeys(EMAIL_RE.findall(texto))),
        telefones=_telefones(texto),
        links=_links(texto),
        anos_experiencia=anos,
        origem_experiencia=origem,
        habilidades=habilidades,
        habilidades_negadas=negadas,
        formacao=extrair_formacao(anonimo),
        idiomas=extrair_idiomas(anonimo),
        resumo=resumo,
        resumo_extraido_de_secao=de_secao,
    )
