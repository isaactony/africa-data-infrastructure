"""Download PeeringDB facilities, internet exchanges and exchange members into data/raw/peeringdb/.

PeeringDB's acceptable use policy allows downloads for Internet research and analysis but not passing the data on
in bulk, so these files stay out of the repository (data/raw is gitignored) and only country-level aggregates are
published.

    python -I ingest/peeringdb.py
"""
import json
import time
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "peeringdb"
API = "https://www.peeringdb.com/api/{}?depth=0"
OBJECTS = ["fac", "ix", "ixlan", "netixlan", "org"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = "research-pipeline (africa-data-infrastructure)"
    for obj in OBJECTS:
        r = session.get(API.format(obj), timeout=300)
        r.raise_for_status()
        rows = r.json()["data"]
        (OUT / f"{obj}.json").write_text(json.dumps(rows))
        print(obj, len(rows), f"{len(r.content) / 1e6:.1f} MB")
        time.sleep(3)  # anonymous API users are rate limited


if __name__ == "__main__":
    main()
