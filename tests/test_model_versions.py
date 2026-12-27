"""The version labels on logged forecasts (ML/model_versions.py)."""

import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ML"))
from model_versions import MODEL_VERSIONS, stamp  # noqa: E402


@pytest.mark.parametrize("model", ["national", "regional", "states", "risk"])
def test_stamp(model):
    s = stamp(model)
    assert re.fullmatch(rf"{model}-v\d+", s["model_version"])
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", s["logged_on"])


@pytest.mark.parametrize(
    "script, log, model, keys",
    [
        ("Study1/predict.py", "FORECAST_LOG", "national", ["target_date"]),
        ("Study1/predict_regional.py", "LOG", "regional", ["target_date", "region"]),
    ],
)
def test_new_rows_are_labelled_and_old_rows_kept(tmp_path, script, log, model, keys):
    """Run on a log with no label columns and its last day missing: that day
    comes back labelled, older rows keep their forecast and stay unlabelled,
    and a second run (nothing new) changes nothing."""
    name = {"FORECAST_LOG": "study1_forecast.csv", "LOG": "study1_regional_forecast.csv"}[log]
    old = pd.read_csv(ROOT / "Dataset/predictions" / name)
    made = old["prediction_made_date"].max()
    old = old[old["prediction_made_date"] < made].drop(
        columns=["model_mw", "model_version", "logged_on"], errors="ignore"
    )
    out = tmp_path / name
    old.to_csv(out, index=False)
    path = ROOT / "ML" / script
    code = (
        f"import sys, pathlib; sys.path.insert(0, {str(path.parent)!r}); sys.argv = ['x', '--date', {made!r}]\n"
        f"import {path.stem} as m; m.{log} = pathlib.Path({str(out)!r}); m.main()"
    )
    subprocess.run([sys.executable, "-W", "ignore", "-c", code], check=True, capture_output=True)
    new = pd.read_csv(out)
    fresh = new["prediction_made_date"] == made
    assert fresh.any() and (new.loc[fresh, "model_version"] == MODEL_VERSIONS[model]).all()
    assert new.loc[fresh, "logged_on"].notna().all()
    assert new.loc[~fresh, ["model_version", "logged_on"]].isna().all().all()
    both = old.merge(new, on=keys, suffixes=("", "_new"))
    assert len(both) == len(old) and (both["predicted_mw"] - both["predicted_mw_new"]).abs().max() < 1e-6
    subprocess.run([sys.executable, "-W", "ignore", "-c", code], check=True, capture_output=True)
    pd.testing.assert_frame_equal(pd.read_csv(out), new)  # last float digit may move on re-reading
