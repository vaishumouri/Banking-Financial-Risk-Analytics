import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SAMPLE = ROOT / "sample_data" / "Banking_Risk_Analysis_Final_SAMPLE.xlsx"
PREV = ROOT / "sample_data" / "Banking_Risk_Analysis_Final_SAMPLE_PrevMonth.xlsx"


@pytest.fixture(scope="session")
def raw():
    return pd.read_excel(SAMPLE, sheet_name=None)


@pytest.fixture(scope="session")
def validated():
    import validation
    r = validation.validate_workbook(str(SAMPLE))
    assert r.ok, r.errors
    return r


@pytest.fixture(scope="session")
def res(validated):
    import analysis
    return analysis.analyse(validated.data)


@pytest.fixture()
def write_variant(tmp_path, raw):
    """Create a modified copy of the workbook (the original is never touched)."""
    def _write(name="variant.xlsx", drop_sheet=None, drop_col=None, empty_sheet=None, edit=None):
        sheets = {k: v.copy() for k, v in raw.items()}
        if drop_sheet:
            sheets.pop(drop_sheet)
        if drop_col:
            sh, col = drop_col
            sheets[sh] = sheets[sh].drop(columns=[col])
        if empty_sheet:
            sheets[empty_sheet] = sheets[empty_sheet].iloc[0:0]
        if edit:
            edit(sheets)
        p = tmp_path / name
        with pd.ExcelWriter(p) as xw:
            for k, v in sheets.items():
                v.to_excel(xw, sheet_name=k, index=False)
        return p
    return _write
