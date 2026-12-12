from pathlib import Path

import pytest

from anac_tarifas import aggregate, transform

FIXTURE = Path(__file__).parent / "fixtures" / "tarifas_mini.csv"


@pytest.fixture
def raw_df():
    return transform.read_raw(FIXTURE)


@pytest.fixture
def clean_df(raw_df):
    return transform.clean(raw_df)


@pytest.fixture
def aggs(clean_df):
    return aggregate.build_aggregates(clean_df)
