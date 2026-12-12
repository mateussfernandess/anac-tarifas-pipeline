"""Agregações em DuckDB (SQL) sobre a base limpa.

Cada linha da ANAC representa "N assentos vendidos a uma tarifa X", então as
estatísticas são PONDERADAS por assentos: média ponderada e mediana ponderada
(primeira tarifa em que a soma acumulada de assentos atinge 50%).
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

# Faixas de tarifa (R$) para a distribuição
BINS = [0, 200, 400, 600, 800, 1000, 1500, 2000, 3000, float("inf")]


def _stats_sql(group_cols: list[str]) -> str:
    g = ", ".join(group_cols)
    return f"""
    WITH ordenado AS (
        SELECT {g}, tarifa, assentos,
               SUM(assentos) OVER (PARTITION BY {g} ORDER BY tarifa
                                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS acum,
               SUM(assentos) OVER (PARTITION BY {g}) AS total
        FROM base
    ),
    mediana AS (
        SELECT {g}, MIN(tarifa) AS tarifa_mediana
        FROM ordenado WHERE acum >= total / 2.0
        GROUP BY {g}
    ),
    resumo AS (
        SELECT {g},
               SUM(assentos)                               AS assentos,
               SUM(tarifa * assentos) / SUM(assentos)      AS tarifa_media,
               MIN(tarifa)                                 AS tarifa_min,
               MAX(tarifa)                                 AS tarifa_max,
               SUM(tarifa * assentos)                      AS receita_estimada
        FROM base GROUP BY {g}
    )
    SELECT r.*, m.tarifa_mediana
    FROM resumo r JOIN mediana m USING ({g})
    ORDER BY assentos DESC, {g}
    """


def stats_by(con: duckdb.DuckDBPyConnection, group_cols: list[str]) -> pd.DataFrame:
    df = con.execute(_stats_sql(group_cols)).df()
    for c in ["tarifa_media", "tarifa_mediana", "tarifa_min", "tarifa_max", "receita_estimada"]:
        df[c] = df[c].astype(float).round(2)
    df["assentos"] = df["assentos"].astype("int64")
    return df


def distribution(con: duckdb.DuckDBPyConnection, bins: list[float] = BINS) -> pd.DataFrame:
    """Assentos por faixa de tarifa (histograma ponderado)."""
    cases = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        label = f"{int(lo)}+" if hi == float("inf") else f"{int(lo)}-{int(hi)}"
        cond = f"tarifa >= {lo}" + ("" if hi == float("inf") else f" AND tarifa < {hi}")
        cases.append(f"WHEN {cond} THEN '{label}'")
    order = {(f"{int(lo)}+" if hi == float("inf") else f"{int(lo)}-{int(hi)}"): i
             for i, (lo, hi) in enumerate(zip(bins[:-1], bins[1:]))}
    sql = f"""
    SELECT CASE {' '.join(cases)} END AS faixa, SUM(assentos) AS assentos
    FROM base GROUP BY 1
    """
    df = con.execute(sql).df()
    df["ordem"] = df["faixa"].map(order)
    df = df.sort_values("ordem").drop(columns="ordem").reset_index(drop=True)
    df["assentos"] = df["assentos"].astype("int64")
    df["pct"] = (df["assentos"] / df["assentos"].sum() * 100).round(2)
    return df


def build_aggregates(clean_df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    con = duckdb.connect()
    con.register("base", clean_df)
    out = {
        "por_mes": stats_by(con, ["competencia"]).sort_values("competencia").reset_index(drop=True),
        "por_empresa": stats_by(con, ["empresa", "empresa_nome"]),
        "por_rota": stats_by(con, ["rota_par"]),
        "por_rota_mes_empresa": stats_by(con, ["rota_par", "competencia", "empresa"]),
        "distribuicao": distribution(con),
    }
    con.close()
    return out


def save(clean_df: pd.DataFrame, aggs: dict[str, pd.DataFrame], processed_dir: Path) -> Path:
    """Persiste base limpa + agregados num arquivo DuckDB e em CSVs."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    db_path = processed_dir / "tarifas.duckdb"
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    con.register("clean_df", clean_df)
    con.execute("CREATE TABLE tarifas AS SELECT * FROM clean_df")
    for name, df in aggs.items():
        con.register(f"tmp_{name}", df)
        con.execute(f"CREATE TABLE agg_{name} AS SELECT * FROM tmp_{name}")
        df.to_csv(processed_dir / f"agg_{name}.csv", index=False)
    con.close()
    return db_path
