import io
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components
import json
from shapely.geometry import shape
from home.config import PROCESSED, OVERLAYS, RAW

st.set_page_config(page_title="GM Home Finder", layout="wide")


@st.cache_data
def load(mtime: float):  # mtime in the key so a rebuilt parquet is never served from a stale cache
    return pd.read_parquet(PROCESSED / "gm_secondary.parquet")


@st.cache_data
def load_geo():
    b = json.load(open(RAW / "gm_boroughs.geojson"))
    o = json.load(open(PROCESSED / "gm_outline.geojson"))
    labels = pd.DataFrame([{"name": f["properties"]["LAD24NM"],
                            "lon": shape(f["geometry"]).representative_point().x,
                            "lat": shape(f["geometry"]).representative_point().y} for f in b["features"]])
    return b, o, labels


import re
import requests


@st.cache_data(show_spinner=False, ttl=3600)
def geocode_place(q: str):
    """Postcode -> postcodes.io; anything else (street, address, area) -> OpenStreetMap Nominatim, limited to Greater Manchester.
    Only the text typed into the search box is sent to those services."""
    q = q.strip()
    try:
        if re.fullmatch(r"[A-Za-z]{1,2}\d[A-Za-z\d]?\s*\d[A-Za-z]{2}", q):
            r = requests.get(f"https://api.postcodes.io/postcodes/{q.replace(' ', '')}", timeout=15)
            if r.ok and r.json().get("result"):
                x = r.json()["result"]
                return {"lat": x["latitude"], "lon": x["longitude"], "label": f"{x['postcode']} ({x.get('admin_ward') or x.get('admin_district')})"}
        r = requests.get("https://nominatim.openstreetmap.org/search", timeout=15,
                         params={"q": q, "format": "json", "limit": 1, "countrycodes": "gb", "viewbox": "-2.74,53.69,-1.90,53.32", "bounded": 1},
                         headers={"User-Agent": "gm-home-finder-personal-tool/1.0"})
        if r.ok and r.json():
            x = r.json()[0]
            return {"lat": float(x["lat"]), "lon": float(x["lon"]), "label": x["display_name"][:80]}
    except requests.RequestException:
        return {"error": "Could not reach the geocoding service."}
    return None


def miles_between(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 2 * 3958.8 * np.arcsin(np.sqrt(a))


df = load((PROCESSED / "gm_secondary.parquet").stat().st_mtime)
boroughs_geo, outline_geo, borough_labels = load_geo()

METRICS = {
    "Attainment 8 (2025/26 prov.)": "a8_2526",
    "A8 national percentile (2025/26)": "pct_a8_2526",
    "Attainment 8 (2024/25)": "a8_2425",
    "Attainment 8 (2023/24)": "a8_2324",
    "Progress 8 (2023/24)": "p8_2324",
    "% Grade 5+ Eng & Maths (2025/26)": "gr5_em_2526",
    "% Grade 7+ Eng & Maths (2025/26)": "gr7_em_2526",
    "A8 gap: disadvantaged (2025/26, lower=better)": "a8_gap_2526",
    "A8 change 2023/24 → 2025/26": "a8_trend_2326",
}

# ---------------- sidebar filters ----------------
# Convention: multi-pick filters with nothing selected mean "all".
DEFAULTS = {"q": "", "grammar": "Include", "actions": ["RETAIN", "REVIEW"], "boroughs": [], "a8": (30.0, 80.0),
            "p8": (-1.5, 1.5), "nodata": True, "stype": [], "faith": [], "sixth": "Any", "roll": (200, 1900)}


def reset_filters():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)

sb = st.sidebar
h1, h2 = sb.columns([3, 2], vertical_alignment="center")
h1.subheader("Filters")
h2.button("Reset", on_click=reset_filters, width="stretch")
slot = sb.empty()  # school count shown here once filtering is done

sb.text_input("Search school", key="q", placeholder="e.g. Altrincham", label_visibility="collapsed")
sb.markdown("**Grammar (selective) schools**")
sb.segmented_control("Grammar", ["Include", "Exclude", "Only"], key="grammar", label_visibility="collapsed", width="stretch")
sb.markdown("**Ofsted action**")
sb.pills("Ofsted", ["RETAIN", "REVIEW", "HOLD"], selection_mode="multi", key="actions", label_visibility="collapsed")
sb.markdown("**Borough** <span style='color:gray;font-size:0.8em'>(none = all)</span>", unsafe_allow_html=True)
sb.pills("Borough", sorted(df.borough.unique()), selection_mode="multi", key="boroughs", label_visibility="collapsed")

with sb.expander("Results", expanded=False):
    st.slider("Attainment 8 (2025/26)", 30.0, 80.0, step=0.5, key="a8")
    st.slider("Progress 8 (2023/24)", -1.5, 1.5, step=0.05, key="p8")
    st.checkbox("Keep schools with no result for a measure", key="nodata",
                help="Only matters once you narrow a slider. Un-tick to hide schools lacking the data.")
with sb.expander("School profile", expanded=False):
    st.multiselect("School type", sorted(df.school_type.dropna().unique()), key="stype", placeholder="All types")
    st.markdown("Faith")
    st.pills("Faith", sorted(df.faith_grouping.dropna().unique()), selection_mode="multi", key="faith", label_visibility="collapsed")
    st.markdown("Sixth form")
    st.segmented_control("Sixth form", ["Any", "Has a sixth form", "Does not have a sixth form"], key="sixth",
                         label_visibility="collapsed", width="stretch")
    st.slider("Pupils on roll", 200, 1900, step=50, key="roll")

S = st.session_state
f = df.copy()
if S.q:
    f = f[f.school.str.contains(S.q, case=False, na=False)]
if S.grammar == "Exclude":
    f = f[f.admissions != "Selective"]
elif S.grammar == "Only":
    f = f[f.admissions == "Selective"]
if S.actions:
    f = f[f.ofsted_action.isin(S.actions)]
if S.boroughs:
    f = f[f.borough.isin(S.boroughs)]
if S.stype:
    f = f[f.school_type.isin(S.stype)]
if S.faith:
    f = f[f.faith_grouping.isin(S.faith)]
if S.sixth and S.sixth != "Any":
    f = f[f.sixth_form == S.sixth]


def in_range(col, rng, default):
    if tuple(rng) == tuple(default):  # slider untouched -> no filtering
        return pd.Series(True, index=f.index)
    ok = f[col].between(*rng)
    return ok | (f[col].isna() & S.nodata)


f = f[in_range("a8_2526", S.a8, DEFAULTS["a8"]) & in_range("p8_2324", S.p8, DEFAULTS["p8"])
      & in_range("pupils_on_roll", S.roll, DEFAULTS["roll"])]
slot.markdown(f"**{len(f)}** of {len(df)} schools match")

st.title("Greater Manchester – secondary schools")
st.caption(f"{len(f)} of {len(df)} state-funded secondary schools shown. 2025/26 attainment is provisional; "
           "Progress 8 is from 2023/24 (different cohort – not comparable). Selective schools' scores reflect their intake.")

tab_map, tab_table, tab_b, tab_cov, tab_ov = st.tabs(["Map", "Table", "Boroughs", "Catchment coverage", "Overlays"])

# ---------------- map ----------------
with tab_map:
    place = st.text_input("Find a place on the map", placeholder="Postcode or street, e.g. M20 2RB or Wilmslow Road Didsbury",
                          help="Postcodes use postcodes.io; streets and addresses use OpenStreetMap search, limited to Greater Manchester. "
                               "Only the text you type is sent.")
    here = geocode_place(place) if place.strip() else None
    if here and "error" in here:
        st.warning(here["error"]); here = None
    elif place.strip() and not here:
        st.info("No match inside Greater Manchester. Try a postcode or add the town.")
    c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="bottom")
    mlabel = c1.selectbox("Colour schools by", list(METRICS))
    mcol = METRICS[mlabel]
    invert = mcol == "a8_gap_2526"
    m = f.dropna(subset=["lat", "lon"]).copy()
    v = m[mcol]
    lock = c3.toggle("Lock colours to all schools", value=True,
                     help="On: colour scale is fixed from all 177 schools, so a school keeps its colour as you filter. Off: rescales to the schools currently shown.")
    ref = df[mcol] if lock else v
    lo, hi = ref.quantile(0.05), ref.quantile(0.95)
    n = ((v - lo) / (hi - lo)).clip(0, 1).fillna(0.5)
    n = 1 - n if invert else n
    m["r"] = (230 * (1 - n)).astype(int); m["g"] = (60 + 140 * n).astype(int); m["b"] = 60
    m.loc[v.isna(), ["r", "g", "b"]] = 150
    size_mode = st.radio("Bubble size", ["Pupils on roll", "Catchment (typical last distance offered)"], horizontal=True,
                         help="Catchment mode: radius = the furthest distance a council reports offering a place "
                              "= typical (median) of the yearly last-distance-offered figures we found. Hover shows safe (smallest year) and latest too. Schools with no figure are shown small.")
    catch = size_mode.startswith("Catchment")
    if catch:
        has = m.catchment_m.notna()
        m["radius"] = np.where(has, m.catchment_m, 200)  # no catchment -> small point
        m["alpha"] = np.where(has, 22, 230)  # faint fill so overlapping catchments stay readable
        m["lr"], m["lg"], m["lb"] = (np.where(has, m.r, 214), np.where(has, m.g, 40), np.where(has, m.b, 57))  # red ring if none
        m["lw"] = np.where(has, 2, 2.5)
    else:
        m["radius"] = np.sqrt(m.pupils_on_roll.fillna(600)) * 14
        m["alpha"] = 190
        m["lr"], m["lg"], m["lb"], m["lw"] = 40, 40, 40, 1
    mi = lambda x: f"{x/1609.344:.1f}"
    m["catch_t"] = [(f"typical {mi(t)} mi · safe {mi(sf)} · latest {mi(l)} ({int(n)} yr{'s' if n > 1 else ''})"
                     if pd.notna(t) else "not published")
                    for t, sf, l, n in zip(m.catchment_m, m.catchment_safe_m, m.catchment_latest_m, m.catchment_n_years)]
    m["catch_note_t"] = m.catchment_note.fillna("").map(lambda x: x[:70])
    vol = (m.catchment_max_m / m.catchment_safe_m > 3) & (m.catchment_n_years > 1)
    m["nd_t"] = (np.where(m.catchment_not_distance, " ⚠ not mainly distance-based", "")
                 + np.where(vol, " ⚠ volatile: yearly figures vary >3×, treat as rough", ""))
    m["ofsted_col"] = m.ofsted_action.map({"RETAIN": "#2a9d6f", "REVIEW": "#e0a030", "HOLD": "#d1495b"})
    m["pct_t"] = m.pct_a8_2526.round(0).astype(object).where(m.pct_a8_2526.notna(), "n/a")
    m["rank_t"] = m.gm_rank_a8.astype(object).where(m.gm_rank_a8.notna(), "–").map(lambda x: int(x) if x != "–" else x)
    m["metric"] = v.round(2).astype(object).where(v.notna(), "n/a")
    for c in ["a8_2526", "p8_2324", "gr5_em_2526", "pupils_on_roll"]:
        m[c + "_t"] = m[c].round(2).astype(object).where(m[c].notna(), "n/a")
    m["pupils_on_roll_t"] = m.pupils_on_roll.map(lambda x: f"{int(x):,}" if pd.notna(x) else "n/a")
    b1, b2, b3, b4 = st.columns(4)
    show_b = b1.checkbox("Borough boundaries", True)
    show_o = b2.checkbox("Greater Manchester outline", True)
    show_l = b3.checkbox("Borough names", True)
    hover_in = b4.checkbox("Hover inside catchments", True,
                           help="On: hovering anywhere inside a catchment circle glows it and shows that school (where circles overlap, the smallest "
                                "one wins; a school's centre dot always wins). Off: only the centre dot reacts.")
    ov_choice = c2.selectbox("Overlay layer", ["None"] + sorted(p.stem for p in OVERLAYS.glob("*.csv")))
    overlay_rows = None
    if ov_choice != "None":
        ov = pd.read_csv(OVERLAYS / f"{ov_choice}.csv")
        ov["value"] = ov["value"] if "value" in ov else 1.0
        overlay_rows = ov[["lat", "lon", "value"]].dropna().to_dict("records")
    row = ("<tr><td style='color:#9aa3b5;padding:2px 14px 2px 0'>{}</td>"
           "<td style='text-align:right;font-weight:600'>{}</td></tr>")
    tip_t = (
        "<div style='font-size:15px;font-weight:700;margin-bottom:2px'>{school}</div>"
        "<div style='color:#9aa3b5;margin-bottom:8px'>{borough} · {school_type}</div><table>"
        + row.format("Attainment 8 (25/26)", "{a8_2526_t}") + row.format("National percentile", "{pct_t}")
        + row.format("GM rank", "{rank_t}") + row.format("Progress 8 (23/24)", "{p8_2324_t}")
        + row.format("% grade 5+ Eng &amp; Maths", "{gr5_em_2526_t}") + row.format("Pupils on roll", "{pupils_on_roll_t}")
        + row.format("Catchment (miles)", "{catch_t}") + row.format("Admissions", "{admissions}") + row.format("Faith", "{faith_grouping}")
        + "</table><div style='margin-top:8px;padding:5px 8px;border-radius:6px;background:{ofsted_col};color:#fff;font-size:12px;"
        "font-weight:600'>Ofsted {ofsted_action} · {ofsted_reason}</div>"
        "<div style='margin-top:6px;font-size:11px;color:#9aa3b5'>{catch_note_t}{nd_t}</div>")
    nocatch = (m.catchment_m.isna() if catch else pd.Series(False, index=m.index))
    m["dr"], m["dg"], m["db"] = (np.where(nocatch, 214, 255), np.where(nocatch, 40, 255), np.where(nocatch, 57, 255))
    m["dw"] = np.where(nocatch, 2.5, 1.5)
    if not catch:
        m["lr"], m["lg"], m["lb"] = m.r, m.g, m.b  # ring/glow colour follows the school's colour
    m["lr2"], m["lg2"], m["lb2"] = (m.lr, m.lg, m.lb) if catch else (40, 40, 40)
    m["area"] = m.catchment_m.notna() if catch else True
    for c_ in ["school", "borough", "school_type", "admissions", "faith_grouping", "ofsted_action", "ofsted_reason"]:
        m[c_] = m[c_].fillna("–")
    schools = []
    for _, r_ in m.iterrows():
        d_ = r_.to_dict()
        d_ = {k: ("n/a" if (isinstance(v, float) and np.isnan(v)) else v) for k, v in d_.items()}
        schools.append({
            "lon": float(r_.lon), "lat": float(r_.lat), "r": int(r_.r), "g": int(r_.g), "b": int(r_.b),
            "radius": float(r_.radius), "alpha": int(r_.alpha), "lr": int(r_.lr), "lg": int(r_.lg), "lb": int(r_.lb),
            "lr2": int(r_.lr2), "lg2": int(r_.lg2), "lb2": int(r_.lb2), "lw": float(r_.lw),
            "dr": int(r_.dr), "dg": int(r_.dg), "db": int(r_.db), "dw": float(r_.dw),
            "has": bool(r_.area), "tip": tip_t.format_map(d_)})
    order = [i for i in sorted(range(len(schools)), key=lambda i: -schools[i]["radius"]) if schools[i]["has"]]
    payload = {
        "schools": schools, "order": order, "boroughs": boroughs_geo, "outline": outline_geo,
        "labels": borough_labels.to_dict("records"), "overlay": overlay_rows,
        "showB": bool(show_b), "showO": bool(show_o), "showL": bool(show_l), "hoverInside": bool(hover_in),
        "pin": ({"lat": here["lat"], "lon": here["lon"]} if here else None),
        "view": ({"lat": here["lat"], "lon": here["lon"], "zoom": 12.3} if here else {"lat": 53.5, "lon": -2.3, "zoom": 9.3}),
    }
    from home.map_view import render
    components.html(render(payload), height=670)
    if here:
        st.success(f"Showing: {here['label']}")
        near = m.copy()
        near["miles"] = miles_between(here["lat"], here["lon"], near.lat, near.lon)
        def status(r):
            if pd.isna(r.catchment_m):
                return "no published distance"
            d = r.miles * 1609.344
            return ("inside safe distance" if d <= r.catchment_safe_m else "inside typical" if d <= r.catchment_m
                    else "within widest year" if d <= r.catchment_max_m else "outside")
        near["Catchment check"] = near.apply(status, axis=1)
        near["Typical (mi)"] = (near.catchment_m / 1609.344).round(2)
        near["Safe (mi)"] = (near.catchment_safe_m / 1609.344).round(2)
        t_near = near.sort_values("miles").head(12)[["school", "borough", "miles", "Typical (mi)", "Safe (mi)", "Catchment check",
                                                      "pct_a8_2526", "ofsted_action", "admissions"]]
        t_near = t_near.rename(columns={"school": "School", "borough": "Borough", "miles": "Distance (mi)", "pct_a8_2526": "A8 nat. pct",
                                        "ofsted_action": "Ofsted", "admissions": "Admissions"}).round({"Distance (mi)": 2, "A8 nat. pct": 0})
        st.markdown("**12 nearest schools to this location** (straight-line; respects your sidebar filters)")
        st.dataframe(t_near, hide_index=True, width="stretch")
        st.caption("Catchment check compares the straight-line distance with each school's published last-distance-offered figures. "
                   "A guide only: siblings, faith and other priorities can change who gets in, and councils measure differently.")
    st.caption("Colour = chosen metric (red low → green high, 5th–95th percentile). Size = pupils on roll, or (catchment mode) real distance in miles on the ground. Grey = no data.")
    if catch:
        st.caption(f"Catchment mode: {int(m.catchment_m.notna().sum())} of {len(m)} shown schools have a published distance. "
                   "Small points with a red ring = no figure (everyone got in, faith/grammar not distance-based, or not found). "
                   "Figures are each council's own, for the last oversubscribed category, so councils are not exactly comparable.")

# ---------------- table ----------------
with tab_table:
    cols = {
        "school": "School", "borough": "Borough", "gm_rank_a8": "GM rank (A8)", "a8_2526": "A8 25/26*",
        "pct_a8_2526": "A8 nat. pct", "gr5_em_2526": "% 5+ E&M", "gr7_em_2526": "% 7+ E&M",
        "a8_2425": "A8 24/25", "a8_2324": "A8 23/24", "p8_2324": "P8 23/24", "p8_lo_2324": "P8 lo", "p8_hi_2324": "P8 hi",
        "a8_gap_2526": "Disadv. gap", "cohort_2526": "Cohort", "ofsted_action": "Ofsted", "ofsted_reason": "Ofsted reason",
        "admissions": "Admissions", "faith_grouping": "Faith", "religious_character": "Religious character",
        "school_type": "Type", "trust": "Trust", "sixth_form": "Sixth form", "pupils_on_roll": "Roll",
        "idaci_quintile": "IDACI quintile", "postcode": "Postcode", "ward": "Ward", "urn": "URN",
    }
    shown = st.multiselect("Columns", list(cols.values()), default=list(cols.values())[:16])
    inv = {v: k for k, v in cols.items()}
    t = f[[inv[c] for c in shown]].rename(columns=cols)
    sort_by = st.selectbox("Sort by", shown, index=shown.index("A8 25/26*") if "A8 25/26*" in shown else 0)
    t = t.sort_values(sort_by, ascending=False)
    st.dataframe(t, width="stretch", hide_index=True, height=600,
                 column_config={"A8 nat. pct": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f")})
    st.caption("*Provisional. Progress 8 lo/hi are 95% confidence intervals – a P8 whose interval spans 0 is not distinguishable from average.")
    d1, d2, _ = st.columns([1, 1, 4])
    d1.download_button("Download CSV", t.to_csv(index=False).encode(), "gm_secondary_schools.csv", "text/csv")
    buf = io.BytesIO(); t.to_excel(buf, index=False)
    d2.download_button("Download Excel", buf.getvalue(), "gm_secondary_schools.xlsx")

# ---------------- boroughs ----------------
with tab_b:
    g = f.groupby("borough").agg(
        schools=("urn", "count"), mean_a8=("a8_2526", "mean"), median_a8=("a8_2526", "median"),
        best_a8=("a8_2526", "max"), mean_p8=("p8_2324", "mean"),
        pct_retain=("ofsted_action", lambda s: 100 * (s == "RETAIN").mean()),
        schools_above_nat_median=("pct_a8_2526", lambda s: (s >= 50).sum()),
    ).round(2).sort_values("median_a8", ascending=False).reset_index()
    st.dataframe(g, hide_index=True, width="stretch")
    fig = px.box(f.dropna(subset=["a8_2526"]), x="borough", y="a8_2526", points="all", hover_name="school",
                 category_orders={"borough": g.borough.tolist()}, labels={"a8_2526": "Attainment 8 (2025/26)"})
    st.plotly_chart(fig, width="stretch")

# ---------------- coverage ----------------
with tab_cov:
    from home.coverage import coverage
    pmin = st.slider("Schools at or above this national Attainment 8 percentile", 0, 95, 50, 5)
    cov = coverage(df, pmin)
    nf = cov["Schools"] - cov["Faith school"] - cov["Grammar"]
    cov.insert(1, "Non-faith, non-selective", nf)
    st.dataframe(cov, width="stretch")
    st.caption("Counts schools with 2025/26 results. Faith and grammar schools are listed but not analysed (they don't admit mainly by distance). "
               "Usable = published distance whose yearly figures are within 3× of each other. Volatile = they vary more than that. "
               "Undersubscribed = everyone who applied got a place, so there is no cut-off distance (effectively open).")

# ---------------- overlays help ----------------
with tab_ov:
    st.markdown("""
**Adding non-school metrics later.** Drop a CSV into the `overlays/` folder with columns
`lat, lon, value` (optionally `name`). It will appear in the map's *Overlay layer* dropdown as a heatmap
(e.g. crime incidents, house prices by postcode, commute times).
Every school row also carries `lsoa` and `ward` codes, so area-level datasets (IMD, crime, census) can be joined to schools directly.
""")
    st.write(sorted(p.name for p in OVERLAYS.glob("*.csv")) or "No overlays yet.")
