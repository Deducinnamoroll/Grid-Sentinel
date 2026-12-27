"""
model_versions.py -- which version of each live model made a logged forecast.

Every new row in Dataset/predictions/*.csv gets:
  model_version  the label below, for the model that made it
  logged_on      the date (IST) the row was written

Together they give each version's own record while the models keep changing.
logged_on separates rows written on schedule from rows backfilled later
(--from / --date). Rows from before 2026-12-24 have neither.

When a change alters a live model's output (inputs, settings, a correction),
raise that model's number here, add a line to the history in
Pipeline/docs/model_versions_notes.md, commit, and tag the commit with the new
label (git tag -a national-v2 -m "..."). The daily retrain is not a new version.
"""

import pandas as pd

MODEL_VERSIONS = {
    "national": "national-v2",
    "regional": "regional-v2",
    "states": "states-v2",
    "risk": "risk-v2",
}


def stamp(model: str) -> dict:
    """The two label columns for a row written now."""
    return {
        "model_version": MODEL_VERSIONS[model],
        "logged_on": pd.Timestamp.now(tz="Asia/Kolkata").strftime("%Y-%m-%d"),
    }
