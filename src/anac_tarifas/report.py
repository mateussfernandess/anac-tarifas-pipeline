"""Painel HTML estático (autocontido, sem JS nem CDN) gerado a partir dos agregados."""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

import pandas as pd

CSS = """
.viz-root{color-scheme:light;--surface-1:#ffffff;--surface-2:#f6f6f4;--text-primary:#191919;
--text-secondary:#666666;--grid:#e4e4e0;--series-1:#257de0;
font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--surface-2);
color:var(--text-primary);margin:0;padding:24px}
@media (prefers-color-scheme: dark){.viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#111111;
--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#2c2c2c;--series-1:#338ced}}
.wrap{max-width:1100px;margin:0 auto}
h1{font-size:1.6rem;margin:0 0 4px}h2{font-size:1.1rem;margin:0 0 12px}
.sub{color:var(--text-secondary);margin:0 0 20px;font-size:.9rem}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:16px}
.card{background:var(--surface-1);border-radius:10px;padding:16px 18px;margin-bottom:16px}
.kpi .label{color:var(--text-secondary);font-size:.8rem}.kpi .value{font-size:1.6rem;font-weight:600;margin-top:4px}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:16px}
svg text{fill:var(--text-primary);font-size:12px}svg .muted{fill:var(--text-secondary)}
svg rect.bar{fill:var(--series-1)}svg g.row:hover rect.bar{opacity:.8}
svg line.grid{stroke:var(--grid);stroke-width:1}
table{border-collapse:collapse;width:100%;font-size:.85rem}
th,td{padding:6px 8px;text-align:right;border-bottom:1px solid var(--grid)}
th:first-child,td:first-child{text-align:left}th{color:var(--text-secondary);font-weight:500}
details summary{cursor:pointer;color:var(--text-secondary);font-size:.85rem;margin-top:8px}
.note{color:var(--text-secondary);font-size:.8rem}
.head{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px;margin-bottom:20px}
.head .sub{margin:0}.head>div:first-child{flex:1 1 560px}
.recorte{background:var(--surface-1);border:2px solid var(--series-1);border-radius:10px;padding:8px 16px;
text-align:right}
.recorte .label{display:block;color:var(--text-secondary);font-size:.72rem;text-transform:uppercase;
letter-spacing:.06em}
.recorte strong{font-size:1.35rem;white-space:nowrap}
"""

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def periodo_label(competencias: pd.Series) -> str:
    """Rótulo do recorte temporal, ex.: 'jan/2024 – mar/2024' (ou 'jan/2024' se for um mês só)."""
    datas = pd.to_datetime(competencias)
    ini, fim = datas.min(), datas.max()
    fmt = lambda d: f"{MESES[d.month - 1]}/{d.year}"  # noqa: E731
    return fmt(ini) if (ini.year, ini.month) == (fim.year, fim.month) else f"{fmt(ini)} – {fmt(fim)}"


def brl(v: float) -> str:
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def num(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def hbar_svg(labels: list[str], values: list[float], fmt, width: int = 480) -> str:
    """Barras horizontais de série única, com rótulo de valor e tooltip nativo (<title>)."""
    row_h, gap, label_w, value_w = 22, 6, 150, 90
    plot_w = width - label_w - value_w
    vmax = max(values) if values else 1
    h = len(values) * (row_h + gap) + 4
    parts = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img">']
    for i, (lab, val) in enumerate(zip(labels, values)):
        y = i * (row_h + gap)
        w = max(2.0, plot_w * val / vmax) if vmax else 2.0
        lab_e = html.escape(str(lab))
        parts.append(
            f'<g class="row"><title>{lab_e}: {html.escape(fmt(val))}</title>'
            f'<rect x="0" y="{y}" width="{width}" height="{row_h}" fill="transparent"/>'
            f'<text x="{label_w - 8}" y="{y + 15}" text-anchor="end">{lab_e}</text>'
            f'<rect class="bar" x="{label_w}" y="{y + 3}" width="{w:.1f}" height="{row_h - 6}" rx="4"/>'
            f'<text class="muted" x="{label_w + w + 6:.1f}" y="{y + 15}">{html.escape(fmt(val))}</text></g>'
        )
    parts.append("</svg>")
    return "".join(parts)


HEADERS = {
    "mes": "Mês", "empresa_nome": "Empresa", "rota_par": "Rota (par)", "assentos": "Assentos",
    "tarifa_media": "Média", "tarifa_mediana": "Mediana", "tarifa_min": "Mín.", "tarifa_max": "Máx.",
    "faixa": "Faixa (R$)", "pct": "% assentos",
}


def table_html(df: pd.DataFrame, formats: dict[str, callable]) -> str:
    head = "".join(f"<th>{html.escape(HEADERS.get(c, c))}</th>" for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = "".join(
            f"<td>{html.escape(formats.get(c, str)(r[c]))}</td>" for c in df.columns
        )
        rows.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def render(clean_df: pd.DataFrame, aggs: dict[str, pd.DataFrame], source_label: str) -> str:
    total_assentos = int(clean_df["assentos"].sum())
    media = float((clean_df["tarifa"] * clean_df["assentos"]).sum() / total_assentos)
    por_mes = aggs["por_mes"].copy()
    por_mes["mes"] = pd.to_datetime(por_mes["competencia"]).dt.strftime("%m/%Y")
    emp = aggs["por_empresa"].copy()
    emp = emp.sort_values("tarifa_media", ascending=False)
    dist = aggs["distribuicao"]
    rotas = aggs["por_rota"].head(15)

    kpis = [
        ("Assentos comercializados", num(total_assentos)),
        ("Tarifa média ponderada", brl(media)),
        ("Pares de aeroportos (rotas)", num(clean_df["rota_par"].nunique())),
        ("Meses no recorte", str(clean_df["competencia"].nunique())),
    ]
    kpi_html = "".join(
        f'<div class="card kpi"><div class="label">{k}</div><div class="value">{v}</div></div>' for k, v in kpis
    )

    mes_tbl = por_mes[["mes", "assentos", "tarifa_media", "tarifa_mediana"]]
    emp_tbl = emp[["empresa_nome", "assentos", "tarifa_media", "tarifa_mediana"]]
    rot_tbl = rotas[["rota_par", "assentos", "tarifa_media", "tarifa_mediana", "tarifa_min", "tarifa_max"]]
    fmts = {"assentos": num, "tarifa_media": brl, "tarifa_mediana": brl,
            "tarifa_min": brl, "tarifa_max": brl, "pct": lambda v: f"{v:.1f}%"}

    gerado = datetime.now().strftime("%d/%m/%Y %H:%M")
    recorte = html.escape(periodo_label(clean_df["competencia"]))
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tarifas aéreas domésticas — {recorte}</title><style>{CSS}</style></head>
<body class="viz-root"><div class="wrap">
<div class="head"><div>
<h1>✈️ Tarifas aéreas domésticas</h1>
<p class="sub">Fonte: {html.escape(source_label)} · Estatísticas ponderadas por assentos · Gerado em {gerado}</p>
</div><div class="recorte"><span class="label">Recorte</span><strong>{recorte}</strong></div></div>
<div class="kpis">{kpi_html}</div>
<div class="grid2">
  <div class="card"><h2>Tarifa média ponderada por mês</h2>
    {hbar_svg(por_mes["mes"].tolist(), por_mes["tarifa_media"].tolist(), brl)}
    <details><summary>Ver tabela</summary>{table_html(mes_tbl, fmts)}</details></div>
  <div class="card"><h2>Tarifa média ponderada por empresa</h2>
    {hbar_svg(emp["empresa_nome"].tolist(), emp["tarifa_media"].tolist(), brl)}
    <details><summary>Ver tabela</summary>{table_html(emp_tbl, fmts)}</details></div>
</div>
<div class="card"><h2>Distribuição: % dos assentos por faixa de tarifa (R$)</h2>
  {hbar_svg(dist["faixa"].tolist(), dist["pct"].tolist(), lambda v: f"{v:.1f}%", width=900)}
  <details><summary>Ver tabela</summary>{table_html(dist, fmts)}</details></div>
<div class="card"><h2>Top 15 rotas por assentos comercializados</h2>{table_html(rot_tbl, fmts)}</div>
<p class="note">Rotas = par de aeroportos (códigos ICAO) sem direção. Mediana ponderada = primeira tarifa
em que o acumulado de assentos atinge 50%. Valores nominais, sem correção inflacionária.</p>
</div></body></html>"""


def write_report(clean_df: pd.DataFrame, aggs: dict[str, pd.DataFrame], out: Path, source_label: str) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(clean_df, aggs, source_label), encoding="utf-8")
    return out
