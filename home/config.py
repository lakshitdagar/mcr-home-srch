from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OVERLAYS = ROOT / "overlays"

# The 10 Greater Manchester boroughs (as named in DfE/Ofsted data)
GM_BOROUGHS = ["Bolton", "Bury", "Manchester", "Oldham", "Rochdale",
               "Salford", "Stockport", "Tameside", "Trafford", "Wigan"]

OFSTED_LATEST_GLOB = "Management_information_-_state-funded_schools_-_latest_inspections*.csv"
# Prefer the small trimmed file (committed to git); fall back to the full raw download if present.
KS4_CSV = RAW / "ks4_trimmed.csv" if (RAW / "ks4_trimmed.csv").exists() else RAW / "ks4.csv"
