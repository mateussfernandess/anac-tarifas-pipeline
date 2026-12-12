import pytest

from anac_tarifas import aggregate


def test_por_rota_media_e_mediana_ponderadas(aggs):
    r = aggs["por_rota"].set_index("rota_par").loc["SBGR-SBRJ"]
    assert r["assentos"] == 45
    # (100*10 + 300*30 + 1200,50*5) / 45
    assert r["tarifa_media"] == pytest.approx(355.61, abs=0.01)
    # acumulado: 10 (100), 40 (300) >= 22,5 -> 300
    assert r["tarifa_mediana"] == pytest.approx(300.0)
    assert r["tarifa_min"] == 100.0 and r["tarifa_max"] == 1200.5


def test_por_empresa(aggs):
    e = aggs["por_empresa"].set_index("empresa")
    assert e.loc["AZU", "tarifa_media"] == pytest.approx(250.0)
    assert e.loc["AZU", "tarifa_mediana"] == pytest.approx(300.0)
    assert e.loc["GLO", "tarifa_media"] == pytest.approx(400.1)
    assert e.loc["GLO", "tarifa_mediana"] == pytest.approx(200.0)
    assert e["assentos"].sum() == 65


def test_por_mes_ordenado(aggs):
    m = aggs["por_mes"]
    assert m["competencia"].is_monotonic_increasing
    assert m["assentos"].tolist() == [45, 20]


def test_distribuicao(aggs):
    d = aggs["distribuicao"].set_index("faixa")
    assert d.loc["0-200", "assentos"] == 10
    assert d.loc["200-400", "assentos"] == 50
    assert d.loc["1000-1500", "assentos"] == 5
    assert d["pct"].sum() == pytest.approx(100.0, abs=0.05)
    # faixas em ordem crescente
    assert list(d.index) == ["0-200", "200-400", "1000-1500"]


def test_save_cria_duckdb(clean_df, aggs, tmp_path):
    import duckdb

    db = aggregate.save(clean_df, aggs, tmp_path)
    con = duckdb.connect(str(db), read_only=True)
    assert con.execute("SELECT COUNT(*) FROM tarifas").fetchone()[0] == 4
    assert con.execute("SELECT COUNT(*) FROM agg_por_empresa").fetchone()[0] == 2
    con.close()
    assert (tmp_path / "agg_por_rota.csv").exists()
