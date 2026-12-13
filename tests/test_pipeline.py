import pytest

from anac_tarifas import cli, ingest, synthetic, transform


def test_build_url():
    assert ingest.build_url("https://x/y/", 2024, 3) == "https://x/y/2024/202403.CSV"
    with pytest.raises(ValueError):
        ingest.build_url("https://x", 2024, 13)


def test_validate_header_rejeita_html():
    ingest.validate_header(b"ANO;MES;EMPRESA;ORIGEM;DESTINO;TARIFA;ASSENTOS\r\n2024;1;")
    with pytest.raises(ValueError):
        ingest.validate_header(b"<html><head>")


def test_sintetico_mesmo_schema_e_deterministico(tmp_path):
    paths = synthetic.generate_files(tmp_path, 2024, [1, 2], n_rows=200, seed=7)
    assert [p.name for p in paths] == ["tarifas_202401.csv", "tarifas_202402.csv"]
    df = transform.load_and_clean(paths)
    assert len(df) == 400  # nenhum registro sintético é inválido
    assert set(df["empresa"]) <= set(synthetic.AIRLINES)
    a = synthetic.generate(2024, [1], n_rows=50, seed=1)
    b = synthetic.generate(2024, [1], n_rows=50, seed=1)
    assert a.equals(b)


def test_cli_run_sintetico_ponta_a_ponta(tmp_path, monkeypatch):
    monkeypatch.setenv("ANAC_DATA_DIR", str(tmp_path / "data"))
    out = tmp_path / "painel.html"
    rc = cli.main(["run", "--fonte", "sintetico", "--meses", "1-2", "--linhas", "300", "--saida", str(out)])
    assert rc == 0
    html = out.read_text(encoding="utf-8")
    assert "Tarifas aéreas domésticas" in html and "AMOSTRA SINTÉTICA" in html
    assert (tmp_path / "data" / "processed" / "tarifas.duckdb").exists()


def test_periodo_label_destaca_recorte():
    import pandas as pd
    from anac_tarifas.report import periodo_label

    assert periodo_label(pd.Series(["2024-03-01", "2024-01-01", "2024-02-01"])) == "jan/2024 – mar/2024"
    assert periodo_label(pd.Series(["2023-12-01", "2024-01-01"])) == "dez/2023 – jan/2024"
    assert periodo_label(pd.Series(["2024-07-01", "2024-07-01"])) == "jul/2024"


def test_painel_mostra_recorte_no_cabecalho(tmp_path, monkeypatch):
    monkeypatch.setenv("ANAC_DATA_DIR", str(tmp_path / "data"))
    out = tmp_path / "painel.html"
    assert cli.main(["run", "--fonte", "sintetico", "--meses", "1-2", "--linhas", "200", "--saida", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    assert '<div class="recorte"><span class="label">Recorte</span><strong>jan/2024 – fev/2024</strong>' in html
