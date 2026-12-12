import pandas as pd
import pytest

from anac_tarifas import transform


def test_parse_brl_formatos():
    s = pd.Series(["1.234,56", "1234,56", "1234.56", " 99,9 ", "abc", ""])
    out = transform.parse_brl(s)
    assert out.iloc[:4].tolist() == pytest.approx([1234.56, 1234.56, 1234.56, 99.9])
    assert out.iloc[4:].isna().all()


def test_clean_remove_invalidos(clean_df):
    # 9 linhas brutas -> 4 válidas (origem==destino, tarifa 0, tarifa texto,
    # assentos 0 e mês 13 são descartados)
    assert len(clean_df) == 4
    assert (clean_df["tarifa"] > 0).all()
    assert (clean_df["assentos"] > 0).all()
    assert (clean_df["origem"] != clean_df["destino"]).all()


def test_clean_normaliza_codigos(clean_df):
    linha = clean_df[clean_df["destino"] == "SBBR"].iloc[0]
    assert linha["empresa"] == "GLO"
    assert linha["origem"] == "SBGR"
    assert linha["empresa_nome"] == "Gol"


def test_clean_colunas_derivadas(clean_df):
    assert set(clean_df["rota_par"]) == {"SBGR-SBRJ", "SBBR-SBGR"}
    assert {"SBGR-SBRJ", "SBRJ-SBGR"} <= set(clean_df["rota"])
    assert clean_df["competencia"].min() == pd.Timestamp("2024-01-01")
    assert clean_df["tarifa"].max() == pytest.approx(1200.50)


def test_read_raw_falha_sem_colunas(tmp_path):
    p = tmp_path / "ruim.csv"
    p.write_text("A;B\n1;2\n", encoding="latin-1")
    with pytest.raises(ValueError, match="Colunas ausentes"):
        transform.read_raw(p)
