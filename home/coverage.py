"""How much catchment information do we have for the schools that matter?
Categories (mutually exclusive, applied in this order):
  Faith school / Grammar : not analysed (user is not interested), counted separately
  Distance (usable)      : non-faith, non-selective, has a published distance and yearly figures are consistent (max <= 3x min)
  Distance (volatile)    : has a distance but yearly figures vary > 3x -> treat as rough
  Undersubscribed        : no distance because everyone who applied got a place -> effectively open
  Own admission rules    : council says school sets its own criteria, no distance published
  No information         : nothing found
"""
import pandas as pd

UNDER = ("undersub", "not oversub", "all applicants", "all offered", "everyone", "places left", "vacanc",
         "accommodated", "all categories offered", "all preferences", "all on time")


def classify(df: pd.DataFrame) -> pd.Series:
    vol = (df.catchment_max_m / df.catchment_safe_m > 3) & (df.catchment_n_years > 1)
    note = df.catchment_note.fillna("").str.lower()
    out = pd.Series("No information", index=df.index)
    out[note.str.contains("own admission")] = "Own admission rules"
    out[note.apply(lambda n: any(k in n for k in UNDER))] = "Undersubscribed (open)"
    out[df.catchment_m.notna()] = "Distance (usable)"
    out[df.catchment_m.notna() & vol] = "Distance (volatile)"
    out[df.faith_grouping.fillna("Non-faith") != "Non-faith"] = "Faith school"
    out[df.admissions == "Selective"] = "Grammar"
    return out


ORDER = ["Distance (usable)", "Distance (volatile)", "Undersubscribed (open)", "Own admission rules",
         "No information", "Faith school", "Grammar"]


def coverage(df: pd.DataFrame, min_pct: float = 50) -> pd.DataFrame:
    d = df[df.pct_a8_2526 >= min_pct].copy()
    d["status"] = classify(d)
    t = d.groupby(["borough", "status"]).size().unstack(fill_value=0).reindex(columns=ORDER, fill_value=0)
    t.insert(0, "Schools", t.sum(axis=1))
    t.loc["All GM"] = t.sum()
    return t


if __name__ == "__main__":
    from .config import PROCESSED
    pd.set_option("display.width", 220)
    print(coverage(pd.read_parquet(PROCESSED / "gm_secondary.parquet")))
