"""Ingestão: download dos microdados mensais de tarifas domésticas da ANAC."""

from __future__ import annotations

import logging
import urllib.request
from pathlib import Path

from .config import RAW_COLUMNS, Settings

log = logging.getLogger(__name__)

EXPECTED_HEADER = ";".join(RAW_COLUMNS)


def build_url(base_url: str, ano: int, mes: int) -> str:
    """Monta a URL do arquivo mensal, ex.: .../2024/202401.CSV"""
    if not 1 <= mes <= 12:
        raise ValueError(f"Mês inválido: {mes}")
    return f"{base_url.rstrip('/')}/{ano}/{ano}{mes:02d}.CSV"


def raw_path(raw_dir: Path, ano: int, mes: int) -> Path:
    return raw_dir / f"tarifas_{ano}{mes:02d}.csv"


def validate_header(first_bytes: bytes) -> None:
    """Garante que o conteúdo é o CSV esperado (e não uma página HTML de aviso)."""
    head = first_bytes.decode("latin-1").lstrip("﻿").splitlines()[0].strip() if first_bytes else ""
    if head.upper() != EXPECTED_HEADER:
        raise ValueError(f"Cabeçalho inesperado: {head[:80]!r} (esperado {EXPECTED_HEADER!r})")


def download_month(settings: Settings, ano: int, mes: int, force: bool = False) -> Path:
    """Baixa um mês para data/raw. Reaproveita o arquivo se já existir."""
    dest = raw_path(settings.raw_dir, ano, mes)
    if dest.exists() and not force:
        log.info("Já existe, pulando: %s", dest)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = build_url(settings.base_url, ano, mes)
    log.info("Baixando %s", url)
    req = urllib.request.Request(url, headers={"User-Agent": "anac-tarifas-pipeline/0.1"})
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=settings.timeout) as resp, open(tmp, "wb") as fh:
        first = resp.read(256)
        validate_header(first)
        fh.write(first)
        while chunk := resp.read(1 << 20):
            fh.write(chunk)
    tmp.replace(dest)
    log.info("Salvo em %s (%.1f MB)", dest, dest.stat().st_size / 1e6)
    return dest
