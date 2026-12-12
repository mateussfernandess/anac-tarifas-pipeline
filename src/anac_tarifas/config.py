"""Configuração via variáveis de ambiente (com valores padrão seguros)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BASE_URL = "https://sas.anac.gov.br/sas/tarifadomestica"

# Schema bruto publicado pela ANAC (CSV ';', decimal ',', latin-1)
RAW_COLUMNS = ["ANO", "MES", "EMPRESA", "ORIGEM", "DESTINO", "TARIFA", "ASSENTOS"]


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Carrega um .env simples (CHAVE=valor) sem dependências externas."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Settings:
    base_url: str
    timeout: int
    data_dir: Path

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"


def get_settings() -> Settings:
    _load_dotenv()
    return Settings(
        base_url=os.getenv("ANAC_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
        timeout=int(os.getenv("ANAC_TIMEOUT", "120")),
        data_dir=Path(os.getenv("ANAC_DATA_DIR", "data")),
    )
