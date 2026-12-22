"""Download UCI Online Retail II and extract the Excel workbook.

Source: UCI Machine Learning Repository, dataset 502 "Online Retail II"
https://archive.ics.uci.edu/dataset/502/online+retail+ii
Licence: Creative Commons Attribution 4.0 International (CC BY 4.0)
https://creativecommons.org/licenses/by/4.0/
Donor: Daqing Chen.

Run: python -m ecommerce_sql_analytics.download
"""

from __future__ import annotations

import hashlib
import json
import shutil
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
WORKBOOK_NAME = "online_retail_II.xlsx"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(raw_dir: Path = RAW_DIR, force: bool = False) -> Path:
    """Fetch the zip, extract the workbook, write a manifest. Returns the workbook path."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    workbook = raw_dir / WORKBOOK_NAME
    if workbook.exists() and not force:
        print(f"Already present: {workbook}")
        return workbook

    zip_path = raw_dir / "online_retail_ii.zip"
    if not zip_path.exists() or force:
        print(f"Downloading {URL}")
        with urllib.request.urlopen(URL, timeout=120) as resp, zip_path.open("wb") as out:
            shutil.copyfileobj(resp, out)

    if not zipfile.is_zipfile(zip_path):
        raise RuntimeError(f"Not a zip file: {zip_path}")

    with zipfile.ZipFile(zip_path) as zf:
        members = [m for m in zf.infolist() if m.filename.lower().endswith(".xlsx")]
        if len(members) != 1:
            raise RuntimeError(f"Expected one .xlsx in archive, found {len(members)}")
        member = members[0]
        # Refuse path tricks: write only the fixed file name, never the archive path.
        with zf.open(member) as src, workbook.open("wb") as dst:
            shutil.copyfileobj(src, dst)

    manifest = {
        "source_url": URL,
        "dataset": "UCI Online Retail II (id 502)",
        "licence": "CC BY 4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "donor": "Daqing Chen",
        "downloaded_on": date.today().isoformat(),
        "zip_sha256": sha256_of(zip_path),
        "workbook": WORKBOOK_NAME,
        "workbook_sha256": sha256_of(workbook),
    }
    (raw_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Workbook ready: {workbook} (sha256 {manifest['workbook_sha256'][:12]}...)")
    return workbook


if __name__ == "__main__":
    download()
