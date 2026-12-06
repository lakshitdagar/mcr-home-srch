"""Generates docs/metrics_explainer.html with real data baked into the charts.
Run: .venv/bin/python docs/build_explainer.py"""
import random
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
d = pd.read_parquet(ROOT / "data/processed/gm_secondary.parquet")
allc = pd.read_parquet(ROOT / "data/processed/gm_schools_all.parquet")

# ---------- chart 1: A8 strip plot ----------
random.seed(4)
a = d.dropna(subset=["a8_2526"])
W, H, L, R = 720, 150, 30, 15
x = lambda v: L + (v - 30) / (82 - 30) * (W - L - R)
dots = ""
for _, r in a.iterrows():
    gram = r.admissions == "Selective"
    cy = 70 + random.uniform(-38, 38)
    dots += f'<circle cx="{x(r.a8_2526):.1f}" cy="{cy:.1f}" r="{5 if gram else 3.6}" class="{"g" if gram else "n"}"><title>{r.school} · A8 {r.a8_2526} · {r.borough}</title></circle>'
med = a.a8_2526.median()
ticks = "".join(f'<line x1="{x(t)}" x2="{x(t)}" y1="118" y2="124" class="ax"/><text x="{x(t)}" y="138" class="tk">{t}</text>' for t in range(30, 81, 10))
strip = f'''<svg viewBox="0 0 {W} {H}" role="img" aria-label="Attainment 8 distribution">
<line x1="{L}" x2="{W-R}" y1="118" y2="118" class="ax"/>{ticks}
<line x1="{x(med)}" x2="{x(med)}" y1="14" y2="118" class="med"/><text x="{x(med)+5}" y="22" class="tk">GM median {med:.1f}</text>
{dots}</svg>'''

# ---------- chart 2: P8 caterpillar ----------
p = d.dropna(subset=["p8_2324"]).sort_values("p8_2324").reset_index(drop=True)
W2, H2 = 720, 200
yy = lambda v: 100 - v * 55
cat = f'<line x1="0" x2="{W2}" y1="{yy(0)}" y2="{yy(0)}" class="ax"/><text x="4" y="{yy(0)-4}" class="tk">0 = average progress</text>'
step = (W2 - 20) / len(p)
for i, r in p.iterrows():
    cx = 10 + i * step
    cls = "up" if r.p8_lo_2324 > 0 else "dn" if r.p8_hi_2324 < 0 else "mid"
    cat += f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{yy(r.p8_lo_2324):.1f}" y2="{yy(r.p8_hi_2324):.1f}" class="ci {cls}"/><circle cx="{cx:.1f}" cy="{yy(r.p8_2324):.1f}" r="1.8" class="pt {cls}"><title>{r.school}: P8 {r.p8_2324:+.2f} [{r.p8_lo_2324:+.2f}, {r.p8_hi_2324:+.2f}]</title></circle>'
n_up, n_dn = int((p.p8_lo_2324 > 0).sum()), int((p.p8_hi_2324 < 0).sum())
n_mid = len(p) - n_up - n_dn
cater = f'<svg viewBox="0 0 {W2} {H2}" role="img" aria-label="Progress 8 with confidence intervals">{cat}</svg>'

# ---------- chart 3: Ofsted action bar ----------
vc = d.ofsted_action.value_counts()
tot = vc.sum(); xs = 0; bar = ""
for k, c in (("RETAIN", "up"), ("REVIEW", "mid2"), ("HOLD", "dn")):
    w = vc.get(k, 0) / tot * 700
    bar += f'<rect x="{xs}" y="0" width="{w}" height="34" class="b {c}"/><text x="{xs+(8 if w>90 else 3)}" y="22" class="bl">{(k + " · " if w>90 else "")}{vc.get(k,0)}</text>'
    xs += w
obar = f'<svg viewBox="0 0 700 34" role="img" aria-label="Ofsted action counts">{bar}</svg>'

# ---------- chart 4: inspection years ----------
yrs = d.ofsted_last_inspected.dropna().astype(str).str[-4:].astype(int).value_counts().sort_index()
yrs = yrs.reindex(range(int(yrs.index.min()), 2027), fill_value=0)
mx = yrs.max(); bw = 700 / len(yrs); ib = ""
for i, (y, c) in enumerate(yrs.items()):
    h = c / mx * 90
    ib += f'<rect x="{i*bw+6:.1f}" y="{110-h:.1f}" width="{bw-12:.1f}" height="{h:.1f}" rx="3" class="{"n" if y < 2025 else "g"}" style="opacity:1"/><text x="{i*bw+bw/2:.1f}" y="124" class="tk" text-anchor="middle">{y}</text><text x="{i*bw+bw/2:.1f}" y="{104-h:.1f}" class="tk" text-anchor="middle">{c}</text>'
insp = f'<svg viewBox="0 0 700 130" role="img" aria-label="Inspection years">{ib}</svg><div class="legend"><span><i style="background:var(--acc)"></i>old framework era</span><span><i style="background:var(--warn)"></i>2025+ (new report cards)</span></div>'
k = pd.read_csv(ROOT / "data/raw/ks4.csv", low_memory=False, usecols=["time_period", "breakdown_topic", "establishment_type_group", "attainment8_average"])
k = k[(k.breakdown_topic == "Total") & (k.time_period == 202526) & ~k.establishment_type_group.str.contains("ndependent|special|Further|Alternative|Non-maint", case=False)]
natmed = pd.to_numeric(k.attainment8_average, errors="coerce").median()

# ---------- chart 5: catchment yearly spread ----------
import sys; sys.path.insert(0, str(ROOT))
from home.catchment import load_catchment
cc = load_catchment().dropna(subset=["m"])
yearly = cc.groupby(["urn", "entry_year"]).m.max().unstack() / 1609.344
names = d.set_index("urn").school
pick = [u for u in ["Fairfield", "Mossley Hollins", "St Damian", "Bramhall", "Cheadle Hulme High", "Hazel Grove", "Ladybridge", "Atherton"]
        for u in d.urn[d.school.str.contains(u)].tolist()[:1] if u in yearly.index]
Wc, rowh = 720, 34
xs = lambda v: 150 + v / 8 * (Wc - 170)
sv = ""
for r, u in enumerate(pick):
    vals = yearly.loc[u].dropna(); y = 24 + r * rowh
    sv += f'<text x="0" y="{y+4}" class="tk" style="font-size:12px;fill:var(--ink)">{names[u][:24]}</text>'
    sv += f'<line x1="{xs(vals.min())}" x2="{xs(vals.max())}" y1="{y}" y2="{y}" class="ci mid" style="stroke-width:6;opacity:.35"/>'
    for yr, v in vals.items():
        sv += f'<circle cx="{xs(v):.1f}" cy="{y}" r="{4 + (yr-2023)}" class="n" style="opacity:{0.35+0.2*(yr-2023):.2f}"><title>{int(yr)}: {v:.2f} miles</title></circle>'
    sv += f'<rect x="{xs(vals.median())-2:.1f}" y="{y-11}" width="4" height="22" rx="2" fill="var(--warn)"/>'
axis = "".join(f'<line x1="{xs(t)}" x2="{xs(t)}" y1="8" y2="{24+len(pick)*rowh-14}" class="ax"/><text x="{xs(t)}" y="{24+len(pick)*rowh}" class="tk" text-anchor="middle">{t} mi</text>' for t in range(0, 9, 2))
catch = f'<svg viewBox="0 0 {Wc} {24+len(pick)*rowh+6}" role="img" aria-label="Yearly last distance offered">{axis}{sv}</svg>'
n_catch = int(d.catchment_m.notna().sum()); n_multi = int((d.catchment_n_years > 1).sum())
top = d[d.pct_a8_2526 >= 50]; n_top = len(top); n_top_c = int(top.catchment_m.notna().sum())

# ---------- numbers ----------
N = dict(gm_all=len(allc), sec=len(d), a8=int(d.a8_2526.notna().sum()), p8=len(p), gram=int((d.admissions == "Selective").sum()),
         natmed=natmed, catch=n_catch, multi=n_multi, top=n_top, topc=n_top_c, inspn=int(yrs.sum()), unk=int((d.admissions == "Unknown").sum()), lo=a.a8_2526.min(), hi=a.a8_2526.max(), med=med,
         newfw=int((d.ofsted_framework.str.startswith("New")).sum()))

html = (ROOT / "docs/template.html").read_text()
for k, v in dict(CATCH=catch, INSP=insp, STRIP=strip, CATER=cater, OBAR=obar, N_UP=n_up, N_DN=n_dn, N_MID=n_mid, **{f"N_{k.upper()}": (f"{v:.1f}" if isinstance(v, float) else v) for k, v in N.items()}).items():
    html = html.replace("{{" + k + "}}", str(v))
(ROOT / "docs/metrics_explainer.html").write_text(html)
print("written", len(html) // 1024, "KB")
