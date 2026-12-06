"""Download the full DfE school performance-tables CSV (KS4, 3 years, every school) and trim it.
Run:  .venv/bin/python -m home.fetch_ks4
Source: DfE 'Explore education statistics' public API, dataset 'Performance tables schools data'
        https://explore-education-statistics.service.gov.uk/data-catalogue  (Key stage 4 performance)
Writes data/raw/ks4.csv (full, ~76 MB, NOT committed to git) and data/raw/ks4_trimmed.csv (~2 MB, committed).
"""
import gzip
import requests
from .config import RAW
from .trim_ks4 import trim

DATASET = "19e39901-a96c-be76-b9c2-6af54ae076d2"
URL = f"https://api.education.gov.uk/statistics/v1/data-sets/{DATASET}/csv"


def fetch(dst=RAW / "ks4.csv"):
    RAW.mkdir(parents=True, exist_ok=True)
    r = requests.get(URL, timeout=300)
    r.raise_for_status()
    body = r.content
    if body[:2] == b"\x1f\x8b":  # the API serves a gzip file
        body = gzip.decompress(body)
    dst.write_bytes(body)
    print(f"downloaded {len(body)/1e6:.0f} MB -> {dst}")
    return dst


if __name__ == "__main__":
    trim(fetch())
