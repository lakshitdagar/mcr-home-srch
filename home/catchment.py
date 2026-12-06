"""Join council-published 'last distance offered' figures onto the school table.

Input : data/raw/catchment/<borough>.csv  (one or more rows per school)
Output: catchment_m = TYPICAL (median of yearly last-distances), catchment_safe_m = smallest year, catchment_latest_m,
        catchment_max_m, catchment_n_years, catchment_year (latest), catchment_note, catchment_not_distance,
        catchment_source on the school table.
Rule  : latest entry year only; if several rows remain, take the LARGEST (widest effective reach).
"""
import re
import numpy as np
import pandas as pd
from .config import RAW

TO_M = {"miles": 1609.344, "mile": 1609.344, "mi": 1609.344, "km": 1000.0, "m": 1.0, "metres": 1.0, "meters": 1.0}


def _norm(s):
    s = re.sub(r"[^a-z0-9 ]", " ", str(s).lower().replace("&", " and "))
    s = re.sub(r"\b(the|school|academy|high|college|community|and)\b", " ", s)
    return " ".join(s.split())


def load_catchment() -> pd.DataFrame:
    files = sorted((RAW / "catchment").glob("*.csv")) + sorted((RAW / "catchment_history").glob("*.csv"))
    if not files:
        return pd.DataFrame()
    c = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)
    c["entry_year"] = pd.to_numeric(c["entry_year"], errors="coerce")
    c = c[c.entry_year >= 2023]  # use the last four rounds only
    # Bury's 2023 figures are for a different category (catchment areas existed then), so not like-for-like
    c = c[~((c.borough == "Bury") & (c.entry_year == 2023))]
    c = c.drop_duplicates(subset=["urn", "school", "entry_year", "distance_value", "criterion"])
    # Oldham's tables state no unit; Oldham's own 'how to apply' page says distance is straight-line "to the
    # nearest 0.001 mile", so blank units for Oldham are treated as miles.
    c.loc[(c.borough == "Oldham") & c.distance_unit.isna(), "distance_unit"] = "miles"
    # --- rows excluded as not like-for-like (documented) ---
    # Rochdale 2023: mixed methods (relative proximity, walking routes, school-run measures), some negative values.
    c = c[~((c.borough == "Rochdale") & (c.entry_year < 2025))]
    # 'Relative proximity' figures are not raw distances.
    txt = (c["criterion"].fillna("") + " " + c["note"].fillna("")).str.lower()
    c = c[~txt.str.contains("relative proximity")]
    # Oldham Crompton House 2023 sat in a different (faith-points) band from later years.
    c = c[~(c.school.str.contains("Crompton House", na=False) & (c.entry_year == 2023))]
    c["dist"] = pd.to_numeric(c["distance_value"], errors="coerce")
    c.loc[c["dist"] <= 0, "dist"] = np.nan
    c["m"] = c["dist"] * c["distance_unit"].str.lower().str.strip().map(TO_M)
    c["not_distance_based"] = c["not_distance_based"].str.upper().eq("TRUE")
    c["urn"] = pd.to_numeric(c["urn"], errors="coerce")
    return c


def add_catchment(out: pd.DataFrame) -> pd.DataFrame:
    out = out.copy()
    for col in ("catchment_m", "catchment_safe_m", "catchment_latest_m", "catchment_max_m", "catchment_n_years"):
        out[col] = np.nan
    for col in ("catchment_year", "catchment_note", "catchment_source"):
        out[col] = None
    out["catchment_not_distance"] = False
    c = load_catchment()
    if c.empty:
        return out
    # match rows without a valid URN by normalised name within borough
    key = {(b, _norm(n)): u for b, n, u in zip(out.borough, out.school, out.urn)}
    miss = c.urn.isna()
    c["urn"] = c["urn"].astype(float)
    c.loc[miss, "urn"] = [float(key.get((b, _norm(n)), np.nan)) for b, n in zip(c.loc[miss, "borough"], c.loc[miss, "school"])]
    c = c.dropna(subset=["urn"])
    c["urn"] = c.urn.astype(int)
    for urn, g in c.groupby("urn"):
        idx = out.index[out.urn == urn]
        if len(idx) == 0:
            continue
        i = idx[0]
        g_ok = g.dropna(subset=["m"])
        if len(g_ok):
            yearly = g_ok.groupby("entry_year").m.max()  # one value per year (widest reach that year)
            latest = yearly.index.max()
            out.loc[i, ["catchment_m", "catchment_safe_m", "catchment_latest_m", "catchment_max_m"]] = [
                yearly.median(), yearly.min(), yearly[latest], yearly.max()]
            out.loc[i, "catchment_n_years"] = len(yearly)
            out.loc[i, "catchment_year"] = int(latest)
            out.loc[i, "catchment_source"] = g_ok[g_ok.entry_year == latest].source_url.iloc[0]
            out.loc[i, "catchment_note"] = g_ok[g_ok.entry_year == latest].criterion.iloc[0]
        else:
            out.loc[i, "catchment_note"] = "; ".join(g.note.dropna().unique())[:120] or None
        out.loc[i, "catchment_not_distance"] = bool(g.not_distance_based.any())
    return out
