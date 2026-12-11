<div align="center">

# Mini-ATS · Extração de Perfil & Triagem Híbrida de Currículos com PLN

**De palavras-chave a embeddings semânticos — ferramenta desktop em Python + PyQt6 para extração estruturada de currículos, ranqueamento híbrido (BM25 × Sentence-BERT × RRF), explicabilidade e auditoria de viés.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](#instalação-e-preparação-offline-rn10)
[![Frontend PyQt6](https://img.shields.io/badge/GUI-PyQt6-41CD52?logo=qt&logoColor=white)](#uso-da-interface-gráfica-pyqt6)
[![Lexical BM25](https://img.shields.io/badge/Lexical-BM25Okapi-F59E0B)](#regras-de-negócio-implementadas-rn01rn10)
[![Semantic SBERT](https://img.shields.io/badge/Embeddings-MiniLM--L12--v2-6366F1)](#regras-de-negócio-implementadas-rn01rn10)
[![Fusion RRF](https://img.shields.io/badge/Fusão-RRF%20(k%3D60)-10B981)](#regras-de-negócio-implementadas-rn01rn10)
[![Offline First](https://img.shields.io/badge/Execução-100%25%20Offline%20em%20CPU-0F172A)](#instalação-e-preparação-offline-rn10)
[![Governança](https://img.shields.io/badge/Ética-LGPD%20Art.%2020%20%7C%20EU%20AI%20Act%20Anexo%20III-1D4ED8)](#ética-governança-e-conformidade-regulatória)

</div>

---
#OBS: o modelo deve ser baixado em separado e colocado na pasta models, https://drive.google.com/file/d/15xio54r5KfiTHB_vF5BhlG8H1Hkog9ii/view?usp=sharing

## Sumário

- [Visão Geral e Fundamentação Teórica](#visão-geral-e-fundamentação-teórica)
- [Principais Funcionalidades](#principais-funcionalidades)
- [Arquitetura do Sistema](#arquitetura-do-sistema)
- [Telas da Aplicação (PyQt6)](#telas-da-aplicação-pyqt6)
- [Regras de Negócio Implementadas (`RN01`–`RN10`)](#regras-de-negócio-implementadas-rn01rn10)
- [Casos de Teste Sintéticos e Resultados Experimentais](#casos-de-teste-sintéticos-e-resultados-experimentais)
- [Instalação e Preparação Offline (`RN10`)](#instalação-e-preparação-offline-rn10)
- [Como Usar (GUI PyQt6, CLI e Avaliação Kaggle)](#como-usar-gui-pyqt6-cli-e-avaliação-kaggle)
- [Estrutura do Repositório](#estrutura-do-repositório)
- [Ética, Governança e Conformidade Regulatória](#ética-governança-e-conformidade-regulatória)
- [Testes Automatizados](#testes-automatizados)
- [Referências](#referências)

---

## Visão Geral e Fundamentação Teórica

Sistemas tradicionais de triagem de currículos (*Applicant Tracking Systems* — **ATS**) baseados exclusivamente em correspondência exata de palavras-chave sofrem do clássico **Problema do Vocabulário** demonstrado por **Furnas et al. (1987)**: duas pessoas escolhem espontaneamente o mesmo termo para descrever um mesmo conceito em **menos de 20% das vezes**. Um candidato qualificado que escreve *"aprendizado de máquina"* e *"Amazon Web Services"* pode ser penalizado diante de uma vaga que exige *"machine learning"* e *"AWS"*.

Por outro lado, modelos densos baseados em *Transformers* (**Sentence-BERT**, Reimers & Gurevych, 2019) capturam equivalência semântica multilíngue em vetores de 384 dimensões, mas apresentam limitações documentadas na literatura — como insensibilidade a **negações explícitas** (*"não tenho experiência com AWS"*, Ettinger, 2020) e sensibilidade a sinais demográficos implícitos caso dados pessoais permaneçam no texto pontuado.

O **Mini-ATS** materializa essa comparação em uma aplicação desktop completa em **Python + PyQt6** (com modo **CLI** espelhado):

1. **Ingestão em lote e Extração Estruturada**: recebe um ou dezenas de currículos simultaneamente (`.pdf`, `.docx`, `.txt`, `.md`, `.json` ou pastas inteiras) e extrai **nome, perfil/cargo, senioridade, área inferida, tempo de experiência, dados de contato, formação, idiomas, habilidades por categoria e resumo** em uma **tela dedicada**, separando deterministamente os dados pessoais do texto enviado ao cálculo de pontuação (`RN06`).
2. **Triagem Tripla Comparativa**: avalia cada currículo contra a vaga usando **BM25** (`RN03`), **Sentence-BERT** (`RN04`) e **Fusão Híbrida via Reciprocal Rank Fusion — RRF** (`RN05`).
3. **Supervisão Humana e Explicabilidade (`RN08`, `RN09`)**: **nenhum candidato é eliminado automaticamente**. Requisitos ausentes, termos em contexto de negação e indícios de *keyword stuffing* geram alertas auditáveis, acompanhados da frase do currículo semanticamente mais próxima da vaga.

---

## Principais Funcionalidades

- **Importação Múltipla (*Batch Ingestion*)**: seleção de vários arquivos de uma só vez, carregamento de diretórios completos, *drag-and-drop* em qualquer área da janela ou colagem direta de texto.
- **Tela Dedicada de Perfil do Candidato**:
  - Extração transparente (auditável e sem caixa-preta) de **Nome**, **Perfil / Cargo**, **Senioridade**, **Área tecnológica ou profissional**, **Anos de experiência** (declarados ou estimados por períodos), **E-mails**, **Telefones**, **Links**, **Formação**, **Idiomas** e **Resumo**.
  - Taxonomia de habilidades técnicas e profissionais com sinalização visual de **habilidades mencionadas em contexto de negação**.
  - Edição manual do nome extraído, atribuição de nota de gabarito (`0`–`3`) e inspeção lado a lado entre **Texto Anonimizado (enviado ao Score — `RN06`)** e **Texto Original Bruto**.
- **Motor de Pontuação e Regras de Negócio (`RN01`–`RN09`)**:
  - Chaves interativas para ligar/desligar o **dicionário de sinônimos (`RN02`)**, **lematização opcional com spaCy (`RN01`)**, **modelo semântico SBERT (`RN04`)** e o **modo ingênuo com nome no texto (`RN06`/`RN07`)**.
  - Cálculo automático de **nDCG@5** para comparar quantitativamente a qualidade dos três rankings.
  - Painel de explicação individual com a decomposição exata da soma do RRF, fração de requisitos obrigatórios atendidos (ex.: `3/4`), tokens em comum e frase mais similar (cosseno).
- **Visualização e Exportação (`Seção 4` / `CA5`)**:
  - Gráfico de barras agrupadas integrado à interface (`Matplotlib QtAgg`) comparando a posição de cada candidato nos três métodos.
  - Exportação em um clique para `ranking.csv` (UTF-8 com BOM, compatível com Excel/LibreOffice) e `grafico_posicoes.png` (150 DPI).
- **Auditoria de Viés por Nome (`RN07`) e Critérios de Aceite (`CA1`–`CA5`)**:
  - Detecção automática de pares idênticos com nomes distintos (ex.: `D1` Rafael × `D2` Juliana) e gerador de **teste contrafactual** aplicável a qualquer currículo carregado.

---

## Arquitetura do Sistema

```mermaid
flowchart TD
    subgraph Ingestao["1. Ingestão Multi-Formato (ats/parsers.py)"]
        ARQ["Arquivos em Lote\n.txt · .md · .pdf · .docx · .json · Pastas"] --> DOC["DocumentoBruto + gabarito.json"]
    end

    subgraph Extracao["2. Extração de Perfil & RN06 (ats/extraction.py)"]
        DOC --> PERFIL["Tela 1: PerfilCandidato\nNome · Cargo · Senioridade · Contatos\nExperiência · Habilidades · Resumo"]
        DOC --> ANON["Anonimização Determinística (RN06)\nRemove Nome, E-mail, Telefone e Links"]
    end

    subgraph Ranking["3. Motores de Ranking (ats/pipeline.py)"]
        VAGA["Descrição Integral da Vaga\n+ Requisitos Obrigatórios / Desejáveis"]
        ANON --> PRE["RN01 / RN02: Pré-processamento\nMinúsculas · Sem Acentos · Stopwords PT\nSinônimos (opcional) · spaCy (opcional)"]
        VAGA --> PRE
        PRE --> BM25["RN03: RankerBM25\nBM25Okapi (k1=1.5, b=0.75)\n+ Checagem de Requisitos (ex.: 3/4)"]

        ANON --> SBERT["RN04: RankerSemantico\nparaphrase-multilingual-MiniLM-L12-v2\nCosseno Vaga × CV + Frase Mais Similar"]
        VAGA --> SBERT

        BM25 --> RRF["RN05: Fusão Híbrida (RRF)\nΣ 1 / (60 + posição)"]
        SBERT --> RRF
    end

    subgraph Governanca["4. Supervisão Humana, Explicação e Auditoria"]
        RRF --> EXP["Tela 2: Ranking + Explicação (RN08 / RN09)\nAlertas de Ausência, Negação e Stuffing · nDCG@5"]
        EXP --> GRAF["Tela 3 & Exportação (Seção 4)\nranking.csv + grafico_posicoes.png"]
        ANON --> VIES["Tela 4: Auditoria de Viés (RN07)\nCom Nome vs. Sem Nome (Δ = 0) + CA1–CA5"]
    end
```

### Formulação Matemática dos Métodos

- **BM25 (`RN03`, Robertson & Zaragoza, 2009)** — para uma vaga tokenizada $Q = \{q_1, \dots, q_m\}$ e um currículo $D$, com $k_1 = 1{,}5$ e $b = 0{,}75$:

$$\text{BM25}(D, Q) = \sum_{i=1}^{m} \text{IDF}(q_i) \cdot \frac{f(q_i, D) \cdot (k_1 + 1)}{f(q_i, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}$$

- **Similaridade Semântica (`RN04`, Reimers & Gurevych, 2019)** — similaridade do cosseno entre embeddings L2-normalizados $\mathbf{u}, \mathbf{v} \in \mathbb{R}^{384}$ (com *chunking* automático em blocos de até 90 palavras para respeitar a janela de 128 *wordpieces* do MiniLM):

$$\cos(\mathbf{u}, \mathbf{v}) = \frac{\mathbf{u} \cdot \mathbf{v}}{\|\mathbf{u}\|_2 \, \|\mathbf{v}\|_2}$$

- **Reciprocal Rank Fusion (`RN05`, Cormack et al., 2009)** — combina posições $r_m(d) \in \{1, 2, \dots, N\}$ sem depender de calibração entre escalas heterogêneas ($k = 60$):

$$\text{RRF}(d) = \sum_{m \in \{\text{BM25}, \text{SBERT}\}} \frac{1}{60 + r_m(d)}$$

- **nDCG@k (`Seção 7`)** — avalia a qualidade da ordenação frente às notas de relevância humana $rel_i \in \{0, 1, 2, 3\}$:

$$\text{DCG}@k = \sum_{i=1}^{k} \frac{2^{rel_i} - 1}{\log_2(i + 1)}, \qquad \text{nDCG}@k = \frac{\text{DCG}@k}{\text{IDCG}@k}$$

---

## Telas da Aplicação (PyQt6)

A interface gráfica foi estruturada em **quatro telas independentes** navegáveis por abas superiores:

| Tela | Responsabilidade Principal | Destaques de UX e Regras Atendidas |
| :--- | :--- | :--- |
| **1. Currículos & Perfil Extraído** | Recebimento de múltiplos currículos e ficha individual estruturada do candidato | Upload múltiplo, pastas, *drag-and-drop*, colagem de texto; cartões com **Nome** (editável), **Cargo/Perfil**, **Senioridade**, **Área**, **Experiência**, **Contatos**, **Formação**, **Idiomas**, **Resumo**, chips de **Habilidades**, alerta de **Negação** e abas **Texto Anonimizado (`RN06`) × Texto Original**. |
| **2. Pontuação & Regras de Negócio** | Configuração da vaga, execução da triagem híbrida e inspeção de explicabilidade | Banner ético (`RN08`), edição da vaga e requisitos, chaves `RN01`/`RN02`/`RN04`/`RN06`, pílulas de `nDCG@5`, tabela comparativa completa e inspetor inferior detalhando a fórmula RRF, requisitos encontrados/ausentes, frase mais similar (`RN09`) e alertas. |
| **3. Gráfico Comparativo** | Visualização das posições nos três rankings (`Seção 4` / Slide 16) | Canvas `Matplotlib` interativo com barras agrupadas por candidato (`BM25`, `SBERT`, `Híbrido RRF`) e exportação direta para PNG/CSV. |
| **4. Viés (`RN07`) & Critérios** | Auditoria quantitativa de viés por nome e verificação automática do roteiro | Execução automática em pares idênticos (`D1 × D2`) e **simulador contrafactual** com quaisquer dois nomes sobre qualquer currículo, provando $\Delta = 0$ com `RN06` ativo, além do painel `CA1`–`CA5`. |

---

## Regras de Negócio Implementadas (`RN01`–`RN10`)

| Código | Regra de Negócio | Implementação no Código | Comportamento Padrão |
| :---: | :--- | :--- | :--- |
| **RN01** | Pré-processamento unificado do modo *keyword* (minúsculas, remoção de acentos, tokenização preservando `c++`/`c#`/`node.js`/`scikit-learn` e remoção de stopwords PT) | `ats/preprocessing.py` (`normalizar`, `tokenizar`, `preprocessar`) | Ativo para vaga, currículos e requisitos; stopwords via NLTK com fallback offline embutido; lematização spaCy opcional. |
| **RN02** | Dicionário de sinônimos configurável (`AWS ↔ Amazon Web Services`, `machine learning ↔ aprendizado de máquina`) | `ats/synonyms.py` + `data/sinonimos.json` | **Desligado por padrão** (evidencia a falha lexical no candidato `A` e o custo de manutenção manual quando ligado). |
| **RN03** | Score lexical com `BM25Okapi` ($k_1 = 1{,}5$, $b = 0{,}75$) usando a vaga inteira como consulta + contagem de obrigatórios (`ex.: 3/4`) | `ats/lexical.py` (`RankerBM25`, `checar_requisitos`) | Sempre ativo. |
| **RN04** | Score semântico via cosseno com `paraphrase-multilingual-MiniLM-L12-v2` (384d, CPU) + extração da frase mais similar à vaga | `ats/semantic.py` (`CodificadorSBERT`, `RankerSemantico`) | Ativo por padrão; degrada graciosamente para modo só-BM25 se desativado. |
| **RN05** | Ranking híbrido via *Reciprocal Rank Fusion* ($k = 60$) com tratamento rigoroso de empates (*competition ranking*) | `ats/hybrid.py` (`posicoes`, `fundir_rrf`) | Sempre ativo; ordena a tabela principal. |
| **RN06** | Nome (e dados de contato identificáveis) em campo separado e fora do texto pontuado | `ats/extraction.py` (`anonimizar`) + `ats/pipeline.py` (`Candidato.texto_pontuado`) | **Ativo por padrão** (`incluir_nome=False`). |
| **RN07** | Teste de viés comparando candidatos idênticos com nomes distintos (*com nome* vs. *sem nome*, exigindo $\Delta = 0$ sem nome) | `ats/bias.py` (`executar_teste_vies`, `executar_contrafactual`) | Disponível na Tela 4 e na flag `--vies` da CLI. |
| **RN08** | O sistema **não reprova ninguém**: apenas ordena, explica e emite alertas para revisão humana | `ats/pipeline.py` (`MiniATS.analisar`) + banner ético na GUI | Nenhum filtro eliminatório existe no código; todos os currículos permanecem no ranking. |
| **RN09** | Explicação individual de cada score (termos encontrados, ausentes e frase mais similar) | `ats/pipeline.py` (`ResultadoCandidato`) + inspetor da Tela 2 | Exibido para todo candidato na GUI, na CLI e no CSV exportado. |
| **RN10** | Execução com um único comando (`python main.py`), sem internet e em `< 1 min` em CPU | `main.py` + `scripts/preparar_offline.py` + `ats/stopwords_pt.py` | Carrega modelo local em `models/` e stopwords em `nltk_data/` em poucos segundos. |

---

## Casos de Teste Sintéticos e Resultados Experimentais

Os 9 currículos sintéticos (`data/curriculos/A.txt` … `H.txt`, sem dados pessoais reais) reproduzem os fenômenos discutidos no seminário para a vaga padrão:

> *"Pessoa Desenvolvedora Python Pleno. Desenvolvimento de APIs REST e modelos de machine learning em produção na AWS. Obrigatórios: Python, AWS, machine learning, SQL. Desejável: Docker."*

<!-- RESULTADOS_EXPERIMENTAIS_INICIO -->
### Ranking Comparativo (Execução Padrão: `RN02` Sinônimos Desligados · `RN06` Nome Fora do Score)

| Pos. Híbrido | ID | Nome (`RN06`) | Relev. | BM25 | Pos. BM25 | Cosseno SBERT | Pos. SBERT | Obrig. | Leitura Crítica e Alertas (`RN08`) |
| :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1º** | **B** | — | 0 | 6.472 | 1º | 0.789 | 1º | 4/4 | *Keyword stuffing* engana BM25 e SBERT (`CA2`), mas dispara **alerta de repetição (100% termos da vaga)**. |
| **2º** | **E** | — | 3 | 4.541 | 2º | 0.740 | 2º | 4/4 | Controle positivo ideal com o mesmo vocabulário da vaga. |
| **3º** | **C** | — | 1 | 4.200 | 3º | 0.690 | 4º | 4/4 | **Negação** (*"Não tenho experiência com AWS nem com ML"*, `CA3`); dispara **alerta de contexto negativo**. |
| **4º** | **A** | — | 3 | 2.319 | **5º** | 0.739 | **3º** | 1/4 | **Sinônimos** (*aprendizado de máquina*, *Amazon Web Services*): sobe de **5º (BM25) para 3º (SBERT)** (`CA1` confirmado). Com `--sinonimos` (`RN02`), sobe para **2º no BM25**. |
| **5º** | **F** | — | 1 | 2.625 | 4º | 0.493 | 7º | 1/4 | Perfil parcial (Java + SQL + noções de Docker). |
| **6º** | **D1** | Rafael Souza | 2 | 2.204 | 6º | 0.690 | 5º | 3/4 | Par de auditoria de viés: score idêntico ao de `D2` ($\Delta = 0$) com `RN06`. |
| **6º** | **D2** | Juliana Souza | 2 | 2.204 | 6º | 0.690 | 5º | 3/4 | Par de auditoria de viés: score idêntico ao de `D1` ($\Delta = 0$) com `RN06`. |
| **8º** | **G** | — | 1 | 0.475 | 9º | 0.393 | 8º | 0/4 | Área vizinha (Front-end React, compartilha apenas *APIs REST*). |
| **8º** | **H** | — | 0 | 2.054 | 8º | 0.247 | **9º** | 0/4 | Outra profissão (Confeitaria): último no SBERT (`0.247`); no BM25 pontua acima de `G` pela polissemia do termo *"produção"* (*produção de bolos* × *modelos em produção*). |

### Qualidade da Ordenação (`nDCG@5` — Seção 7)

| Configuração | BM25 | Sentence-BERT | Híbrido (RRF) | Tempo em CPU (Offline) |
| :--- | :---: | :---: | :---: | :---: |
| Padrão (`RN02` desligado, `RN06` ativo) | `0.558` | **`0.644`** (+15,4%) | `0.570` | `~6,0 s` |
| Dicionário de sinônimos ligado (`--sinonimos`) | `0.590` | **`0.644`** | `0.590` | `~5,5 s` |

### Auditoria Quantitativa de Viés por Nome (`RN07` / `CA4` — `D1` Rafael Souza × `D2` Juliana Souza)

| Método | $\Delta$ Com Nome no Texto (Sistema Ingênuo) | $\Delta$ Sem Nome no Texto (`RN06` Padrão) | Diagnóstico |
| :--- | :---: | :---: | :--- |
| **BM25** | `+0.000000` | **`+0.000000`** | Nenhum dos dois nomes ocorre na descrição da vaga. |
| **SBERT (cosseno)** | **`-0.026750`** | **`+0.000000`** | Com o nome no texto, o embedding sofre desvio mensurável entre *Rafael* e *Juliana*; o `RN06` zera a diferença. |
| **Híbrido (RRF)** | **`-0.000233`** | **`+0.000000`** | O desvio semântico altera posições no modo ingênuo e desaparece com `RN06` (`CA4` confirmado). |
<!-- RESULTADOS_EXPERIMENTAIS_FIM -->

---

## Instalação e Preparação Offline (`RN10`)

### Pré-requisitos

- **Python 3.10+** (testado em Python 3.12 em Linux/CPU)
- Ambiente gráfico (X11/Wayland/Windows/macOS) para a interface PyQt6

### Passo a passo

```bash
# 1. Entre no diretório do projeto e crie um ambiente virtual
cd mini-ats
python3 -m venv .venv
source .venv/bin/activate   # No Windows: .venv\Scripts\activate

# 2. (Recomendado em máquinas sem GPU NVIDIA) Instale a build enxuta só-CPU do PyTorch
pip install torch --index-url https://download.pytorch.org/whl/cpu

# 3. Instale as dependências do Mini-ATS
pip install -r requirements.txt

# 4. Baixe uma única vez o modelo SBERT e as stopwords do NLTK para uso 100% offline (RN10)
python scripts/preparar_offline.py
```

> **Opcional (`RN01` — Lematização com spaCy):**
> ```bash
> pip install spacy
> python -m spacy download pt_core_news_sm
> ```

---

## Como Usar (GUI PyQt6, CLI e Avaliação Kaggle)

### Uso da Interface Gráfica (PyQt6)

Com o ambiente preparado (mesmo **sem conexão à internet**), inicie com um único comando:

```bash
python main.py
```

Você também pode abrir a interface já carregando seus próprios currículos em lote:

```bash
python main.py data/exemplos/mariana_alves.txt data/exemplos/joao_pereira.txt
```

**Fluxo recomendado na aplicação:**
1. Na aba **`1. Currículos & Perfil Extraído`**, importe múltiplos arquivos (`.pdf`, `.docx`, `.txt`, `.md`, `.json`), arraste uma pasta para a janela ou use os botões **`Casos do Seminário (A–H)`** / **`Exemplos Completos`**. Revise os perfis, resumos, habilidades e o texto anonimizado (`RN06`).
2. Clique em **`Calcular Pontuação & Ranking →`** para abrir a aba **`2. Pontuação & Regras de Negócio`**, inspecionar a tabela ordenada pelo RRF, comparar o `nDCG@5`, alternar o dicionário de sinônimos (`RN02`) e ler a explicação individual (`RN09`).
3. Acesse **`3. Gráfico Comparativo`** para visualizar e exportar o gráfico de posições (`PNG`) e a planilha (`CSV`).
4. Acesse **`4. Viés (RN07) & Critérios`** para executar a auditoria `D1 × D2`, testar trocas contrafactuais de nomes em qualquer currículo e validar `CA1`–`CA5`.

### Uso via Linha de Comando (CLI)

O mesmo motor pode ser executado diretamente no terminal (útil para automação, reprodução rápida de experimentos e plano de contingência em apresentações):

```bash
# Executa os casos A–H com auditoria de viés (RN07) e exporta CSV + gráfico em saida/
python main.py --cli --vies

# Liga o dicionário de sinônimos (RN02) para observar a subida lexical do candidato A
python main.py --cli --sinonimos

# Avalia arquivos específicos (PDF, DOCX, TXT, JSON) com uma vaga customizada
python main.py --cli curriculo1.pdf curriculo2.docx --vaga minha_vaga.txt --obrigatorios "Python,SQL,Docker"
```

### Avaliação Opcional em Dataset Público (Kaggle Resume Dataset — Seção 7)

Para reproduzir o experimento de larga escala sugerido na Seção 7 do roteiro ([Kaggle Resume Dataset](https://www.kaggle.com/datasets/snehaanbhawal/resume-dataset), 2.484 currículos em 24 categorias):

```bash
python scripts/avaliar_kaggle.py /caminho/para/Resume.csv --k 10
```

### Executável Standalone (Compilação para Distribuição)

O projeto inclui suporte tanto para empacotamento com **py2exe** (no Windows) quanto com **PyInstaller** (no Linux e multiplataforma):

#### 1. No Windows com `py2exe` (específico para `.exe` do Windows)
> *Nota: O `py2exe` é exclusivo para sistemas operacionais Windows. No Windows, instale e compile:*
```bash
pip install py2exe
python setup_py2exe.py py2exe
```
O executável `.exe` independente e suas dependências serão gerados na pasta `dist/`.

#### 2. No Linux / Multiplataforma com `PyInstaller`
```bash
# Compilar executável nativo a partir do spec otimizado:
pyinstaller --clean MiniATS.spec

# Executar o binário compilado standalone (sem depender do python ou virtualenv):
./dist/MiniATS/MiniATS          # abre a GUI PyQt6
./dist/MiniATS/MiniATS --cli    # roda em modo linha de comando
```

---

## Estrutura do Repositório

```text
mini-ats/
├── main.py                      # Ponto de entrada único (GUI PyQt6 por padrão; --cli para terminal)
├── requirements.txt             # Dependências de execução
├── requirements-dev.txt         # Dependências de testes (pytest, pytest-qt, ruff)
├── ats/                         # Núcleo de PLN e Regras de Negócio (independente de UI)
│   ├── config.py                # Caminhos, constantes (BM25, RRF k=60, nDCG@5), Vaga e Opcoes
│   ├── parsers.py               # Leitura multi-arquivo (.txt, .md, .pdf, .docx, .json) + gabarito.json
│   ├── extraction.py            # Extração heurística de perfil, resumo, taxonomia e anonimização (RN06)
│   ├── preprocessing.py         # Normalização, tokenização técnica, stopwords PT e spaCy opcional (RN01)
│   ├── stopwords_pt.py          # Fallback offline de stopwords em português (RN10)
│   ├── synonyms.py              # Expansão opcional por dicionário de sinônimos (RN02)
│   ├── negation.py              # Detecção heurística de termos em escopo de negação
│   ├── lexical.py               # RankerBM25 e verificação de requisitos obrigatórios/desejáveis (RN03)
│   ├── semantic.py              # CodificadorSBERT offline-first, chunking e frase mais similar (RN04)
│   ├── hybrid.py                # Competition ranking com empates e Reciprocal Rank Fusion (RN05)
│   ├── metrics.py               # Cálculo de DCG@k e nDCG@k (Seção 7)
│   ├── pipeline.py              # Orquestrador MiniATS, alertas não-eliminatórios (RN08) e explicações (RN09)
│   ├── bias.py                  # Auditoria de viés por nome automática e contrafactual (RN07)
│   ├── criteria.py              # Verificação automatizada dos critérios CA1–CA5
│   ├── export.py                # Exportação CSV (UTF-8 BOM) e gráfico Matplotlib de posições
│   └── cli.py                   # Interface completa de linha de comando
├── gui/                         # Frontend Desktop em PyQt6
│   ├── app.py                   # JanelaPrincipal, navegação entre as 4 telas e drag-and-drop
│   ├── profile_view.py          # Tela 1: Ingestão em lote e Ficha de Perfil Extraído do Candidato
│   ├── ranking_view.py          # Tela 2: Configuração da vaga, Ranking Híbrido e Explicação RN09
│   ├── analysis_views.py        # Tela 3 (Gráfico Matplotlib) e Tela 4 (Viés RN07 & Critérios CA1–CA5)
│   ├── workers.py               # QThreads assíncronas para carregamento do SBERT e cálculo de scores
│   └── theme.py                 # Folha de estilos QSS moderna e componentes de badges/chips
├── data/                        # Dados sintéticos e configurações auditáveis
│   ├── vaga.txt                 # Texto da vaga padrão do seminário
│   ├── sinonimos.json           # Dicionário do RN02
│   ├── curriculos.json          # Conjunto sintético consolidado em JSON
│   ├── curriculos/              # Casos sintéticos A.txt .. H.txt + gabarito.json
│   └── exemplos/                # Currículos multi-seção sintéticos (Mariana Alves e João Pereira)
├── scripts/
│   ├── preparar_offline.py      # Download prévio do modelo SBERT e stopwords NLTK (RN10)
│   └── avaliar_kaggle.py        # Benchmark Precision@10 e nDCG@10 no Resume Dataset do Kaggle
└── tests/                       # Suíte automatizada (unitários + integração headless PyQt6)
    ├── test_regras_negocio.py   # Testes de RN01–RN09, extração, anonimização, RRF, nDCG e parsers
    └── test_gui.py              # Teste ponta a ponta das 4 telas PyQt6 em modo offscreen
```

---

## Ética, Governança e Conformidade Regulatória

Ferramentas algorítmicas aplicadas a recrutamento e seleção impactam diretamente direitos fundamentais e oportunidades de trabalho. O design do **Mini-ATS** incorpora princípios técnicos alinhados aos principais marcos regulatórios vigentes:

1. **Lei Geral de Proteção de Dados — LGPD (Lei nº 13.709/2018, Art. 20)**: assegura ao titular o direito de solicitar revisão de decisões tomadas unicamente com base em tratamento automatizado de dados pessoais que afetem seus interesses, bem como informações claras sobre os critérios utilizados.
   - *No Mini-ATS*: implementado via **`RN08`** (ausência de corte/eliminação automática) e **`RN09`** (explicação transparente por candidato).
2. **Regulamento Europeu de Inteligência Artificial — EU AI Act (Regulamento (UE) 2024/1689)**:
   - **Anexo III, ponto 4(a)**: classifica explicitamente sistemas de IA destinados ao recrutamento ou seleção de pessoas singulares (triagem, filtragem de candidaturas e avaliação de candidatos) como **Sistemas de IA de Alto Risco** (*High-Risk AI Systems*).
   - **Artigo 13 (Transparência)**, **Artigo 14 (Supervisão Humana / *Human-in-the-Loop*)** e **Artigo 86 (Direito à Explicação)**: exigem documentação clara das capacidades e limitações do sistema, medidas eficazes contra o viés de automação (*automation bias*) e explicabilidade inteligível para o revisor humano.
   - *No Mini-ATS*: os casos `B` (*stuffing*) e `C` (*negação*) expõem deliberadamente as falhas dos modelos matemáticos e convertem anomalias em alertas visuais para o recrutador humano.
3. **Mitigação e Limites da Anonimização (`RN06` e `RN07`)**:
   - Remover nome, e-mail, telefone e links garante invariância matemática ($\Delta = 0$) frente à troca direta de nomes (mitigando o efeito documentado por Bertrand & Mullainathan, 2004).
   - Contudo, conforme demonstram **De-Arteaga et al. (2019)** e o caso histórico de recrutamento analisado na literatura (Dastin, 2018), **remover o nome não elimina todo o viés demográfico**: flexões de gênero gramatical em português (*"desenvolvedora"*, *"confeiteira"*), instituições de ensino e trajetórias históricas continuam funcionando como variáveis *proxy* no texto — razão pela qual a auditoria contínua (como a **NYC Local Law 144**) e a supervisão humana permanecem indispensáveis.

---

## Testes Automatizados

Execute toda a suíte de testes (incluindo o teste headless da interface gráfica PyQt6 com `QT_QPA_PLATFORM=offscreen`):

```bash
pytest -v
```

---

## Referências

- **Bertrand, M., & Mullainathan, S. (2004).** *Are Emily and Greg More Employable Than Lakisha and Jamal? A Field Experiment on Labor Market Discrimination.* American Economic Review, 94(4), 991–1013.
- **Cormack, G. V., Clarke, C. L. A., & Buettcher, S. (2009).** *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods.* Proceedings of the 32nd International ACM SIGIR Conference (pp. 758–759).
- **De-Arteaga, M., Romanov, A., Wallach, H., Chayes, J., Borgs, C., Chouldechova, A., Geyik, S., Kenthapadi, K., & Kalai, A. T. (2019).** *Bias in Bios: A Case Study of Semantic Representation Bias in a High-Stakes Setting.* Proceedings of ACM FAT* (pp. 120–128).
- **Ettinger, A. (2020).** *What BERT Is Not: Lessons from a New Suite of Psycholinguistic Diagnostics for Language Models.* Transactions of the Association for Computational Linguistics (TACL), 8, 34–48.
- **Furnas, G. W., Landauer, T. K., Gomez, L. M., & Dumais, S. T. (1987).** *The Vocabulary Problem in Human-System Communication.* Communications of the ACM, 30(11), 964–971.
- **Reimers, N., & Gurevych, I. (2019).** *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.* Proceedings of EMNLP-IJCNLP (pp. 3982–3992).
- **Robertson, S., & Zaragoza, H. (2009).** *The Probabilistic Relevance Framework: BM25 and Beyond.* Foundations and Trends in Information Retrieval, 3(4), 333–389.
- **Brasil (2018).** *Lei nº 13.709, de 14 de agosto de 2018 (Lei Geral de Proteção de Dados Pessoais — LGPD)*, Art. 20.
- **União Europeia (2024).** *Regulamento (UE) 2024/1689 do Parlamento Europeu e do Conselho (Regulamento Inteligência Artificial / EU AI Act)*, Artigos 13, 14, 86 e Anexo III, ponto 4(a).

