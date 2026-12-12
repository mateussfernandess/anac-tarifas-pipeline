"""CLI do pipeline: ingest | synth | build | run."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import aggregate, ingest, report, synthetic, transform
from .config import get_settings

log = logging.getLogger("anac_tarifas")


def _months(values: list[str]) -> list[int]:
    """Aceita '1 2 3' ou intervalos '1-3'."""
    out: list[int] = []
    for v in values:
        if "-" in v:
            a, b = map(int, v.split("-"))
            out.extend(range(a, b + 1))
        else:
            out.append(int(v))
    return sorted(set(out))


def cmd_ingest(args, s) -> list[Path]:
    return [ingest.download_month(s, args.ano, m, force=args.force) for m in _months(args.meses)]


def cmd_synth(args, s) -> list[Path]:
    paths = synthetic.generate_files(s.raw_dir, args.ano, _months(args.meses), n_rows=args.linhas, seed=args.seed)
    log.info("Amostra sintética gravada: %s", [str(p) for p in paths])
    return paths


def cmd_build(args, s, source_label: str | None = None) -> Path:
    paths = sorted(s.raw_dir.glob("tarifas_*.csv"))
    log.info("Lendo %d arquivo(s) bruto(s)", len(paths))
    clean_df = transform.load_and_clean(paths)
    log.info("Base limpa: %d linhas, %d assentos", len(clean_df), clean_df["assentos"].sum())
    aggs = aggregate.build_aggregates(clean_df)
    db = aggregate.save(clean_df, aggs, s.processed_dir)
    log.info("DuckDB + CSVs em %s", db.parent)
    label = source_label or getattr(args, "fonte", None) or "dados em data/raw"
    out = report.write_report(clean_df, aggs, Path(args.saida), label)
    log.info("Painel: %s", out)
    return out


def cmd_run(args, s) -> Path:
    # Limpa arquivos brutos antigos para não misturar fontes
    for p in s.raw_dir.glob("tarifas_*.csv"):
        p.unlink()
    if args.fonte == "anac":
        cmd_ingest(args, s)
        label = "Microdados públicos de tarifas aéreas domésticas — ANAC"
    else:
        cmd_synth(args, s)
        label = "AMOSTRA SINTÉTICA (empresas fictícias, valores aleatórios)"
    return cmd_build(args, s, source_label=label)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(prog="anac-tarifas", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_period(sp):
        sp.add_argument("--ano", type=int, default=2024)
        sp.add_argument("--meses", nargs="+", default=["1"], help="ex.: 1 2 3 ou 1-3")

    sp = sub.add_parser("ingest", help="baixa meses da ANAC para data/raw")
    add_period(sp); sp.add_argument("--force", action="store_true")
    sp = sub.add_parser("synth", help="gera amostra sintética em data/raw")
    add_period(sp); sp.add_argument("--linhas", type=int, default=5000); sp.add_argument("--seed", type=int, default=42)
    sp = sub.add_parser("build", help="limpa, agrega e gera o painel a partir de data/raw")
    sp.add_argument("--saida", default="reports/painel.html")
    sp = sub.add_parser("run", help="pipeline ponta a ponta")
    add_period(sp)
    sp.add_argument("--fonte", choices=["anac", "sintetico"], default="sintetico")
    sp.add_argument("--saida", default="reports/painel.html")
    sp.add_argument("--linhas", type=int, default=5000); sp.add_argument("--seed", type=int, default=42)
    sp.add_argument("--force", action="store_true")

    args = p.parse_args(argv)
    s = get_settings()
    try:
        {"ingest": cmd_ingest, "synth": cmd_synth, "build": cmd_build, "run": cmd_run}[args.cmd](args, s)
    except Exception as exc:  # noqa: BLE001
        log.error("Falha: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
