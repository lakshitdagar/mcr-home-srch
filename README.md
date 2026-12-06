# mcr-home-srch: Greater Manchester school explorer

Interactive map and tables for shortlisting areas to live in, starting with **state secondary schools** in the 10 Greater Manchester boroughs:
GCSE results (Attainment 8, Progress 8, national percentile), Ofsted action (RETAIN / REVIEW / HOLD), admissions and faith, and an
estimate of each school's **catchment distance** from the councils' published "last distance offered" figures (2023–2026).

## Run it
```bash
python3 -m venv .venv && source .venv/bin/activate     # Python 3.10+
pip install -r requirements.txt
streamlit run app.py
```
The processed data (`data/processed/`) is committed, so the app runs straight away.

## Rebuild the data from sources
```bash
python -m home.fetch_ks4     # downloads the full DfE GCSE file (~76 MB, git-ignored) and trims it to data/raw/ks4_trimmed.csv (~2 MB)
python -m home.build         # joins GCSE + Ofsted + catchment distances + postcodes -> data/processed/
python docs/build_explainer.py   # regenerates docs/metrics_explainer.html
```
| Source | Where | In git |
|---|---|---|
| DfE school performance tables (KS4) | public API, via `home.fetch_ks4` | trimmed file only |
| Ofsted state-funded schools: latest inspections (management information) | gov.uk "Ofsted: state-funded schools inspections and outcomes", file `...latest_inspections_as_at_30_Sep_2026.csv` in `data/raw/` | yes |
| Council "last distance offered" tables | each council's website (see `source_url` in the CSVs) | `data/raw/catchment*/` |
| Postcode → coordinates | postcodes.io (cached in `data/processed/postcodes.csv`) | cache only |
| Borough boundaries | ONS Open Geography Portal | `data/raw/gm_boroughs.geojson` |

## Read more
Open `docs/metrics_explainer.html` in a browser for how every metric is built, the data limits, and a glossary.
The app's **Catchment coverage** tab shows how much catchment information exists for the schools you care about.

## Caveats
2025/26 attainment is provisional; Progress 8 is only available for 2023/24. Catchment figures come from different council
methods and years, so they are an estimate, not a guarantee of admission.
