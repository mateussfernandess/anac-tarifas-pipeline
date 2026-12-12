"""Limpeza e normalização dos microdados brutos."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import RAW_COLUMNS

# Códigos ICAO de empresas aéreas (informação pública). Códigos ausentes
# aparecem com o próprio código como nome.
AIRLINE_NAMES = {
    "AZU": "Azul",
    "GLO": "Gol",
    "TAM": "LATAM",
    "PTB": "Passaredo",
    "ABJ": "Abaeté",
    "XPA": "Fictícia A (sintético)",
    "XPB": "Fictícia B (sintético)",
    "XPC": "Fictícia C (sintético)",
    "XPD": "Fictícia D (sintético)",
}


def read_raw(path: Path | str) -> pd.DataFrame:
    """Lê um CSV bruto no formato da ANAC, mantendo tudo como texto."""
    df = pd.read_csv(path, sep=";", encoding="latin-1", dtype=str, keep_default_na=False)
    df.columns = [c.strip().upper().lstrip("﻿") for c in df.columns]
    missing = set(RAW_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Colunas ausentes em {path}: {sorted(missing)}")
    return df[RAW_COLUMNS]


def parse_brl(series: pd.Series) -> pd.Series:
    """Converte '1.234,56' / '1234,56' / '1234.56' em float (NaN se inválido)."""
    s = series.astype(str).str.strip().str.replace(r"[R$\s]", "", regex=True)
    has_comma = s.str.contains(",", regex=False)
    s = s.where(~has_comma, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce")


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Tipa, normaliza e filtra registros inválidos.

    Regras:
    - códigos de empresa/aeroporto em maiúsculas e sem espaços;
    - TARIFA em reais (float) e ASSENTOS inteiro;
    - descarta tarifa <= 0, assentos <= 0, campos vazios e origem == destino;
    - cria `competencia` (1º dia do mês), `rota` (direcional) e
      `rota_par` (par de aeroportos sem direção, em ordem alfabética).
    """
    df = pd.DataFrame({
        "ano": pd.to_numeric(raw["ANO"], errors="coerce"),
        "mes": pd.to_numeric(raw["MES"], errors="coerce"),
        "empresa": raw["EMPRESA"].astype(str).str.strip().str.upper(),
        "origem": raw["ORIGEM"].astype(str).str.strip().str.upper(),
        "destino": raw["DESTINO"].astype(str).str.strip().str.upper(),
        "tarifa": parse_brl(raw["TARIFA"]),
        "assentos": pd.to_numeric(raw["ASSENTOS"], errors="coerce"),
    })
    valid = (
        df["ano"].notna()
        & df["mes"].between(1, 12)
        & (df["empresa"] != "")
        & (df["origem"] != "")
        & (df["destino"] != "")
        & (df["origem"] != df["destino"])
        & (df["tarifa"] > 0)
        & (df["assentos"] > 0)
    )
    df = df[valid].copy()
    df["ano"] = df["ano"].astype(int)
    df["mes"] = df["mes"].astype(int)
    df["assentos"] = df["assentos"].astype(int)
    df["competencia"] = pd.to_datetime(dict(year=df["ano"], month=df["mes"], day=1))
    df["empresa_nome"] = df["empresa"].map(AIRLINE_NAMES).fillna(df["empresa"])
    df["rota"] = df["origem"] + "-" + df["destino"]
    pares = df[["origem", "destino"]].to_numpy()
    df["rota_par"] = ["-".join(sorted(p)) for p in pares]
    return df.reset_index(drop=True)


def load_and_clean(paths: list[Path]) -> pd.DataFrame:
    if not paths:
        raise FileNotFoundError("Nenhum arquivo bruto encontrado em data/raw")
    return clean(pd.concat([read_raw(p) for p in paths], ignore_index=True))
