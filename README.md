# ✈️ Quanto custa voar no Brasil? — pipeline de tarifas da ANAC

A ANAC publica, todo mês, **cada tarifa aérea doméstica vendida no país**. É um dado público excelente e pouco usado: meio milhão de linhas por mês, em CSV `latin-1` com vírgula decimal, e uma pegadinha no formato: **cada linha não é uma passagem, é "N assentos vendidos a R$ X"**. Uma média simples sobre esse arquivo mistura uma tarifa vendida 1 vez com outra vendida 300 vezes como se pesassem igual, e o número que sai não corresponde a nada.

Este projeto transforma os microdados num número em que dá para confiar: baixa os arquivos mensais, limpa e tipa com **pandas**, agrega com **SQL no DuckDB** (média e mediana **ponderadas por assento**) e entrega um **painel HTML estático**, com o recorte temporal sempre visível no topo.

![Painel gerado com os microdados públicos da ANAC, recorte jan/2024 – mar/2024](docs/painel-anac-2024T1.png)

> **Recorte da imagem: jan/2024 – mar/2024**, dados reais e públicos da ANAC. São 1.522.691 linhas válidas e 6.787.353 assentos, com tarifa média ponderada de **R$ 609,55**. Depois do download (~48 MB), o processamento leva cerca de 10 s num notebook.

### 🧭 Decisões de arquitetura

- **Ponderar por assento, sempre.** Média e mediana são calculadas sobre assentos, não sobre linhas. A mediana ponderada sai em SQL, com soma acumulada (window function), e os testes conferem os valores calculados à mão.
- **DuckDB em vez de um banco servidor.** O volume é de alguns milhões de linhas por trimestre: cabe num arquivo `.duckdb` local, roda em segundos e não exige infraestrutura nenhuma para quem clonar o repositório.
- **Painel estático, sem servidor e sem JavaScript.** Um único HTML que abre em qualquer navegador, pode ir anexado num e-mail e não quebra daqui a dois anos por causa de uma dependência de front-end.
- **Desconfiar da fonte.** O endereço antigo da ANAC passou a devolver uma página de aviso em HTML no lugar do CSV. O download confere o cabeçalho e falha com uma mensagem clara, em vez de processar lixo em silêncio.
- **Rodar sem internet.** Um gerador sintético no mesmo schema (empresas fictícias, painel marcado "AMOSTRA SINTÉTICA") serve para testes, CI e demonstração offline.

---

## 📌 Sobre os dados

Cada arquivo mensal (`AAAAMM.CSV`, separador `;`, decimal `,`, codificação latin-1) tem o schema:

| Coluna | Descrição |
|---|---|
| `ANO`, `MES` | Competência da venda |
| `EMPRESA` | Código ICAO da companhia aérea (ex.: `AZU`, `GLO`, `TAM`) |
| `ORIGEM`, `DESTINO` | Código ICAO dos aeroportos (ex.: `SBGR`, `SBRJ`) |
| `TARIFA` | Valor da tarifa comercializada (R$) |
| `ASSENTOS` | Quantidade de assentos vendidos **por aquela tarifa** |

Como cada linha representa "N assentos vendidos a R$ X", todas as estatísticas são **ponderadas pelo número de assentos**.

- Fonte: ANAC, dados abertos de tarifas aéreas comercializadas (URL base configurável em `ANAC_BASE_URL`; padrão `https://sas.anac.gov.br/sas/tarifadomestica/`).
- Os dados **não são versionados** no repositório: são baixados (ou gerados) por script em `data/raw/`.

### 🧪 Amostra sintética

Para rodar offline, em CI ou se o download falhar, existe um gerador de **amostra sintética no mesmo schema** (`src/anac_tarifas/synthetic.py`). Ele usa códigos de aeroporto públicos, mas **empresas fictícias** (`XPA`, `XPB`, `XPC`, `XPD`) e valores aleatórios com semente fixa. O painel gerado a partir dela traz o aviso "AMOSTRA SINTÉTICA".

---

## 🏗️ Arquitetura

```mermaid
flowchart LR
    A[(ANAC<br/>dados abertos<br/>CSV mensal)] -->|ingest.py<br/>urllib + validação de cabeçalho| R[data/raw/<br/>tarifas_AAAAMM.csv]
    S[synthetic.py<br/>amostra sintética] -->|mesmo schema| R
    R -->|transform.py<br/>pandas: tipagem, limpeza,<br/>rotas, competência| C[Base limpa<br/>DataFrame]
    C -->|aggregate.py<br/>SQL no DuckDB| G[Agregados<br/>mês · empresa · rota ·<br/>rota×mês×empresa · faixas]
    C --> D[(data/processed/<br/>tarifas.duckdb)]
    G --> D
    G --> CSV[data/processed/<br/>agg_*.csv]
    G -->|report.py| P[reports/painel.html<br/>HTML estático]
```

### Regras de limpeza (`transform.py`)

- Códigos de empresa e aeroporto em maiúsculas e sem espaços.
- `TARIFA` convertida de texto brasileiro (`1.234,56`) para `float`; `ASSENTOS` para inteiro.
- Descarta: tarifa ≤ 0 ou inválida, assentos ≤ 0, mês fora de 1–12, campos vazios e origem = destino.
- Cria `competencia` (1º dia do mês), `rota` (direcional, `SBGR-SBRJ`) e `rota_par` (par sem direção, em ordem alfabética).

### Agregados (`aggregate.py`)

| Tabela | Granularidade | Métricas |
|---|---|---|
| `agg_por_mes` | competência | assentos, média, mediana, mín., máx., receita estimada |
| `agg_por_empresa` | empresa | idem |
| `agg_por_rota` | par de aeroportos | idem |
| `agg_por_rota_mes_empresa` | rota × mês × empresa | idem |
| `agg_distribuicao` | faixa de tarifa (R$) | assentos e % do total |

A **mediana ponderada** é calculada em SQL com soma acumulada (window function): é a primeira tarifa em que o acumulado de assentos atinge 50% do total do grupo.

---

## 🚀 Como rodar

Pré-requisitos: Python 3.10+ (testado com 3.14) e Git.

```bash
# 1. Clonar e entrar na pasta
git clone https://github.com/mateussfernandess/anac-tarifas-pipeline.git
cd anac-tarifas-pipeline

# 2. Criar e ativar o ambiente virtual
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# 3. Instalar o projeto + dependências de desenvolvimento
pip install -e ".[dev]"

# 4. (Opcional) configurar variáveis de ambiente
cp .env.example .env

# 5a. Pipeline com DADOS REAIS da ANAC (jan–mar/2024, ~50 MB de download)
python -m anac_tarifas run --fonte anac --ano 2024 --meses 1-3

# 5b. ...ou com AMOSTRA SINTÉTICA (offline, instantâneo)
python -m anac_tarifas run --fonte sintetico --ano 2024 --meses 1-6

# 6. Abrir o painel
#    reports/painel.html
```

Comandos individuais:

```bash
python -m anac_tarifas ingest --ano 2024 --meses 1 2 3   # só baixa para data/raw
python -m anac_tarifas synth  --ano 2024 --meses 1-3 --linhas 5000 --seed 42
python -m anac_tarifas build  --saida reports/painel.html  # limpa + agrega + painel
```

Consultando a base no DuckDB:

```python
import duckdb
con = duckdb.connect("data/processed/tarifas.duckdb", read_only=True)
con.sql("SELECT * FROM agg_por_empresa").show()
con.sql("""
    SELECT rota_par, competencia, empresa, tarifa_media, tarifa_mediana
    FROM agg_por_rota_mes_empresa
    WHERE rota_par = 'SBRJ-SBSP' ORDER BY competencia, empresa
""").show()
```

### ✅ Testes

```bash
pytest -q
```

Os testes usam uma fixture minúscula (`tests/fixtures/tarifas_mini.csv`) com valores calculáveis à mão e cobrem: conversão de valores em formato brasileiro, regras de descarte, colunas derivadas, média/mediana ponderadas, distribuição por faixa, persistência no DuckDB, validação do download (rejeita página HTML no lugar do CSV), determinismo do gerador sintético e a execução ponta a ponta da CLI.

---

## ⚙️ Configuração

| Variável | Padrão | Uso |
|---|---|---|
| `ANAC_BASE_URL` | `https://sas.anac.gov.br/sas/tarifadomestica` | URL base dos arquivos mensais |
| `ANAC_TIMEOUT` | `120` | Timeout do download (s) |
| `ANAC_DATA_DIR` | `data` | Pasta raiz de dados |

Nenhuma chave de API é necessária: os dados são públicos.

---

## 📁 Estrutura de pastas

```
anac-tarifas-pipeline/
├── src/anac_tarifas/
│   ├── __main__.py      # permite `python -m anac_tarifas`
│   ├── cli.py           # comandos ingest | synth | build | run
│   ├── config.py        # variáveis de ambiente e schema bruto
│   ├── ingest.py        # download dos CSVs mensais da ANAC
│   ├── synthetic.py     # gerador de amostra sintética (mesmo schema)
│   ├── transform.py     # limpeza e normalização (pandas)
│   ├── aggregate.py     # agregados em SQL (DuckDB) + persistência
│   └── report.py        # painel HTML estático
├── tests/
│   ├── fixtures/tarifas_mini.csv
│   ├── test_transform.py
│   ├── test_aggregate.py
│   └── test_pipeline.py
├── data/
│   ├── raw/             # CSVs baixados/gerados (ignorado no git)
│   └── processed/       # tarifas.duckdb + agg_*.csv (ignorado no git)
├── reports/             # painel.html (ignorado no git)
├── docs/                # screenshot do painel usada no README
├── .env.example
├── pyproject.toml
├── requirements.txt
└── LICENSE
```

---

## ⚠️ Limitações

- Valores **nominais** (sem correção pela inflação) e sem distinção de classe/antecedência de compra — o dado público não traz essas informações.
- "Receita estimada" = Σ tarifa × assentos; é uma aproximação (não inclui taxas, bagagem etc.).
- Os nomes das empresas vêm de um mapeamento manual dos códigos ICAO mais frequentes; códigos não mapeados aparecem como o próprio código.
- Rotas são exibidas por código ICAO de aeroporto (sem nome de cidade).
- O servidor da ANAC pode mudar de endereço ou exibir páginas de aviso; o download valida o cabeçalho e falha com mensagem clara nesse caso (use `ANAC_BASE_URL` ou a amostra sintética).

## 🔭 Próximos passos

- [ ] Correção monetária pelo IPCA para comparar períodos longos.
- [ ] Dimensão de aeroportos (cidade/UF/região) a partir de cadastro público para análises regionais.
- [ ] Ingestão incremental de vários anos com armazenamento particionado em Parquet.
- [ ] Painel interativo (filtros por rota/empresa/período) em Streamlit ou Observable.
- [ ] Indicadores de dispersão (P10/P90, IQR) e concentração de mercado por rota (HHI).
- [ ] CI no GitHub Actions rodando `pytest` com a amostra sintética.

---

## 📄 Licença

[MIT](LICENSE) © 2026 Mateus Fernandes.
