"""Build data/processed/gm_secondary.parquet (+ gm_schools_all.parquet) from raw sources.
Run:  .venv/bin/python -m home.build
"""
import glob
import numpy as np
import pandas as pd
from .config import *
from .ofsted import add_ofsted_action
from .geocode import geocode
from .catchment import add_catchment

YEARS = {202526: "2526", 202425: "2425", 202324: "2324"}
NON_MAINSTREAM_KEYS = ("special", "Further education", "Alternative")
INDEPENDENT = ("Independent schools", "Independent special schools", "Non-maintained special schools")


def load_ofsted():
    f = glob.glob(str(RAW / OFSTED_LATEST_GLOB))[0]
    d = pd.read_csv(f, encoding="cp1252", low_memory=False)
    return d[d["Local authority"].isin(GM_BOROUGHS)].copy()


def load_ks4():
    k = pd.read_csv(KS4_CSV, low_memory=False)
    num = ["attainment8_average", "engmath_95_percent", "engmath_97_percent", "pupil_count",
           "progress8_average", "progress8_lower_95_ci", "progress8_upper_95_ci", "progress8_pupil_count"]
    for c in num:
        k[c] = pd.to_numeric(k[c], errors="coerce")
    k = k[~k.establishment_type_group.isin(INDEPENDENT)]
    k["mainstream"] = ~k.establishment_type_group.str.contains("|".join(NON_MAINSTREAM_KEYS), case=False)
    tot = k[k.breakdown_topic == "Total"]
    dis = k[(k.breakdown_topic == "Disadvantage status")]
    return tot, dis


def pct_rank(s):  # national percentile: 100 = best
    return s.rank(pct=True, method="average") * 100


def build():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    of = load_ofsted()
    of = add_ofsted_action(of)
    geo = geocode(of["Postcode"])
    of["postcode_clean"] = of["Postcode"].str.strip().str.upper()
    of = of.merge(geo, left_on="postcode_clean", right_on="postcode", how="left")

    ctx = pd.DataFrame({
        "urn": of["URN"].astype(int), "school": of["School name"], "phase": of["Ofsted phase"],
        "borough": of["Local authority"], "postcode": of["postcode_clean"],
        "lat": of["lat"], "lon": of["lon"], "lsoa": of["lsoa"], "ward": of["ward"],
        "school_type": of["Type of education"], "trust": of["Multi-academy trust name"],
        "pupils_on_roll": of["Total number of pupils"], "sixth_form": of["Sixth form"],
        "admissions": of["Admissions policy"], "faith_grouping": of["Faith grouping"],
        "religious_character": of["Designated religious character"],
        "idaci_quintile": of["The income deprivation affecting children index (IDACI) quintile"],
        "age_low": of["Statutory lowest age"], "age_high": of["Statutory highest age"],
        "ofsted_action": of["ofsted_action"], "ofsted_reason": of["ofsted_reason"],
        "ofsted_framework": np.where(of["Inclusion"].notna() | of["Curriculum and teaching"].notna(), "New (2025+)", "Old (OEIF)"),
        "ofsted_overall_old": of["Latest OEIF overall effectiveness"],
        "ofsted_last_inspected": of["Inspection start date"].fillna(of["Inspection start date of latest OEIF graded inspection"]),
        "ofsted_link": of["Web Link"],
    })
    ctx.to_parquet(PROCESSED / "gm_schools_all.parquet", index=False)

    # ---- secondary performance ----
    tot, dis = load_ks4()
    out = ctx[ctx.phase == "Secondary"].copy()
    for yr, tag in YEARS.items():
        t = tot[tot.time_period == yr].set_index("school_urn")
        t = t[~t.index.duplicated()]
        out[f"a8_{tag}"] = out.urn.map(t.attainment8_average)
        base = t[t.mainstream]  # percentile base: mainstream state-funded schools in England
        out[f"pct_a8_{tag}"] = out.urn.map(pct_rank(base.attainment8_average.where(base.attainment8_average > 0)))
        if tag == "2526":
            print("A8 percentile base:", int(base.attainment8_average.gt(0).sum()), "schools")
        if tag == "2526":
            out["cohort_2526"] = out.urn.map(t.pupil_count)
            out["gr5_em_2526"] = out.urn.map(t.engmath_95_percent)
            out["gr7_em_2526"] = out.urn.map(t.engmath_97_percent)
            out["gr4_em_2526"] = out.urn.map(pd.to_numeric(t.engmath_94_percent, errors="coerce"))
        if tag == "2324":
            out["p8_2324"] = out.urn.map(t.progress8_average)
            out["p8_lo_2324"] = out.urn.map(t.progress8_lower_95_ci)
            out["p8_hi_2324"] = out.urn.map(t.progress8_upper_95_ci)
            out["pct_p8_2324"] = out.urn.map(pct_rank(t[t.mainstream].progress8_average))
    d = dis[(dis.time_period == 202526) & (dis.disadvantage_status == "Disadvantaged")].set_index("school_urn")
    d = d[~d.index.duplicated()]
    out["a8_disadvantaged_2526"] = out.urn.map(d.attainment8_average)
    out["a8_gap_2526"] = out.a8_2526 - out.a8_disadvantaged_2526
    out["a8_trend_2326"] = out.a8_2526 - out.a8_2324

    out = add_catchment(out)
    out = out.sort_values("a8_2526", ascending=False)
    out["gm_rank_a8"] = out.a8_2526.rank(ascending=False, method="min")
    out.to_parquet(PROCESSED / "gm_secondary.parquet", index=False)
    print(f"{len(out)} GM secondary schools; with 2025/26 A8: {out.a8_2526.notna().sum()}; "
          f"geocoded: {out.lat.notna().sum()}; P8: {out.p8_2324.notna().sum()}; catchment distances: {out.catchment_m.notna().sum()}")
    print(out.ofsted_action.value_counts().to_dict())
    return out


if __name__ == "__main__":
    build()
