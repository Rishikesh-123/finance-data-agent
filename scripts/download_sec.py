"""Step 1 of the pipeline: download raw SEC company-facts JSON, one file per company.

Run:  python scripts/download_sec.py
Needs SEC_USER_AGENT in .env (SEC blocks requests without a contact).
Output: data/raw/<TICKER>.json, untouched, so the ETL can always be rerun from source.
"""
import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import COMPANIES, RAW_DIR  # noqa: E402

URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"


def main() -> None:
    load_dotenv()
    agent = os.getenv("SEC_USER_AGENT")
    if not agent:
        sys.exit("Set SEC_USER_AGENT in .env first (see .env.example).")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for ticker, cik in COMPANIES.items():
        resp = requests.get(URL.format(cik=cik), headers={"User-Agent": agent}, timeout=30)
        resp.raise_for_status()
        out = RAW_DIR / f"{ticker}.json"
        out.write_text(json.dumps(resp.json()))
        print(f"{ticker}: saved {out.stat().st_size / 1e6:.1f} MB")
        time.sleep(0.2)  # SEC allows at most 10 requests per second


if __name__ == "__main__":
    main()
