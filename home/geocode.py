"""Postcode -> lat/long + LSOA/ward via postcodes.io (free, bulk). Cached on disk."""
import pandas as pd
import requests
from .config import PROCESSED

CACHE = PROCESSED / "postcodes.csv"


def geocode(postcodes) -> pd.DataFrame:
    pcs = sorted({str(p).strip().upper() for p in postcodes if isinstance(p, str)})
    cache = pd.read_csv(CACHE) if CACHE.exists() else pd.DataFrame(columns=["postcode"])
    todo = [p for p in pcs if p not in set(cache["postcode"])]
    rows = []
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        r = requests.post("https://api.postcodes.io/postcodes", json={"postcodes": chunk}, timeout=60)
        r.raise_for_status()
        for item in r.json()["result"]:
            x = item["result"] or {}
            rows.append({"postcode": item["query"], "lat": x.get("latitude"), "lon": x.get("longitude"),
                         "lsoa": x.get("codes", {}).get("lsoa"), "lsoa_name": x.get("lsoa"),
                         "ward": x.get("admin_ward")})
    if rows:
        cache = pd.concat([cache, pd.DataFrame(rows)], ignore_index=True)
        PROCESSED.mkdir(parents=True, exist_ok=True)
        cache.to_csv(CACHE, index=False)
    return cache
