"""Shrink the raw DfE KS4 file (72 MB) to only the rows/columns the pipeline uses.
Run:  .venv/bin/python -m home.trim_ks4      ->  data/raw/ks4_trimmed.csv  (a few MB, safe to commit)
Kept rows : every school's 'Total' row (needed for national percentiles)
            + 'Disadvantaged' pupil rows for 2025/26, Greater Manchester schools only (for the gap measure)
"""
import pandas as pd
from .config import GM_BOROUGHS, RAW

KEEP = ["time_period", "school_urn", "school_name", "la_name", "establishment_type_group", "breakdown_topic",
        "disadvantage_status", "pupil_count", "attainment8_average", "engmath_95_percent", "engmath_97_percent",
        "engmath_94_percent", "progress8_average", "progress8_lower_95_ci", "progress8_upper_95_ci", "progress8_pupil_count"]


def trim(src=RAW / "ks4.csv", dst=RAW / "ks4_trimmed.csv"):
    k = pd.read_csv(src, low_memory=False, usecols=KEEP)
    total = k.breakdown_topic == "Total"
    dis = ((k.breakdown_topic == "Disadvantage status") & (k.disadvantage_status == "Disadvantaged")
           & (k.time_period == 202526) & k.la_name.isin(GM_BOROUGHS))
    out = k[total | dis]
    out.to_csv(dst, index=False)
    print(f"{len(k):,} rows -> {len(out):,} rows; {src.stat().st_size/1e6:.0f} MB -> {dst.stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    trim()
