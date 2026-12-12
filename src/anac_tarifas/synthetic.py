"""Gerador de amostra SINTÉTICA no mesmo schema dos microdados da ANAC.

Útil para rodar o pipeline offline / em CI. Os códigos de empresa são
fictícios (XPA, XPB, XPC, XPD) e os valores são aleatórios — não
representam nenhuma companhia real.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import RAW_COLUMNS

# Aeroportos (códigos ICAO públicos) e um "peso" de demanda arbitrário
AIRPORTS = {
    "SBGR": 10, "SBSP": 9, "SBBR": 8, "SBRJ": 7, "SBGL": 6, "SBCF": 6,
    "SBPA": 5, "SBSV": 5, "SBRF": 5, "SBFZ": 4, "SBCT": 4, "SBKP": 4,
    "SBFL": 3, "SBBE": 3, "SBEG": 3, "SBGO": 3,
}
# Empresas fictícias: (código, fator de preço)
AIRLINES = {"XPA": 1.00, "XPB": 1.12, "XPC": 0.92, "XPD": 1.25}


def generate(ano: int, meses: list[int], n_rows: int = 5000, seed: int = 42) -> pd.DataFrame:
    """Gera um DataFrame com as colunas brutas (strings já no formato da ANAC)."""
    rng = np.random.default_rng(seed)
    codes = list(AIRPORTS)
    probs = np.array(list(AIRPORTS.values()), dtype=float)
    probs /= probs.sum()

    origem = rng.choice(codes, size=n_rows, p=probs)
    destino = rng.choice(codes, size=n_rows, p=probs)
    same = origem == destino
    while same.any():  # evita rotas origem == destino
        destino[same] = rng.choice(codes, size=same.sum(), p=probs)
        same = origem == destino

    empresa = rng.choice(list(AIRLINES), size=n_rows)
    mes = rng.choice(meses, size=n_rows)
    # "Distância" pseudo-aleatória por rota (determinística pelo par)
    dist = np.array([300 + (sum(map(ord, o + d)) * 37 % 2500) for o, d in zip(origem, destino)])
    sazonal = 1 + 0.15 * np.isin(mes, [1, 7, 12])
    fator = np.array([AIRLINES[e] for e in empresa])
    base = (120 + dist * 0.35) * fator * sazonal
    tarifa = np.round(base * rng.lognormal(0, 0.35, n_rows), 2)
    assentos = rng.integers(1, 120, n_rows)

    df = pd.DataFrame({
        "ANO": ano,
        "MES": mes,
        "EMPRESA": empresa,
        "ORIGEM": origem,
        "DESTINO": destino,
        "TARIFA": [f"{v:.2f}".replace(".", ",") for v in tarifa],
        "ASSENTOS": assentos,
    })
    return df[RAW_COLUMNS].sort_values(["MES", "EMPRESA", "ORIGEM", "DESTINO"]).reset_index(drop=True)


def write_raw(df: pd.DataFrame, raw_dir: Path, ano: int, mes: int) -> Path:
    """Grava no mesmo formato do arquivo da ANAC (';' e latin-1)."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"tarifas_{ano}{mes:02d}.csv"
    df.to_csv(path, sep=";", index=False, encoding="latin-1")
    return path


def generate_files(raw_dir: Path, ano: int, meses: list[int], n_rows: int = 5000, seed: int = 42) -> list[Path]:
    df = generate(ano, meses, n_rows=n_rows * len(meses), seed=seed)
    return [write_raw(df[df["MES"] == m], raw_dir, ano, m) for m in meses]
