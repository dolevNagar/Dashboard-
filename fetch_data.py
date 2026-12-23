#!/usr/bin/env python3
"""מושך נתוני בנק ישראל (SDMX, חינמי, ללא מפתח) ושומר data.json לדשבורד.

סדרות מאומתות (23.12.2026):
  BR/MNT_RIB_BOI_D   - ריבית בנק ישראל, יומי (%)
  EXR/RER_USD_ILS    - שער יציג דולר
  EXR/RER_EUR_ILS    - שער יציג אירו
  PRI/CP_PCHYTY      - אינפלציה שנתית, מדד המחירים לצרכן (% שינוי 12 חודשים)
  PRI/CP_PCH         - שינוי חודשי במדד (%)
רק ספריית תקן - בלי pip install.
"""
import csv
import io
import json
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

BASE = "https://edge.boi.gov.il/FusionEdgeServer/ws/public/sdmxapi/rest/data"
HEADERS = {"User-Agent": "Mozilla/5.0 (boi-dashboard; github-pages)"}
YEARS = 3  # היסטוריה: מספיק לבורר שנתיים + חישוב שינוי שנתי


def fetch_series(dataflow: str, series: str, start: str) -> list[dict]:
    url = f"{BASE}/{dataflow}/{series}?startPeriod={start}&format=csv"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        text = resp.read().decode("utf-8-sig")
    points = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            points.append({"date": row["TIME_PERIOD"], "value": float(row["OBS_VALUE"])})
        except (KeyError, TypeError, ValueError):
            continue
    points.sort(key=lambda p: p["date"])
    if not points:
        raise RuntimeError(f"אין נתונים עבור {dataflow}/{series}")
    return points


def dedupe_unchanged(points: list[dict]) -> list[dict]:
    """ריבית יומית קבועה חודשים - שומרים רק נקודות שינוי + האחרונה."""
    out = [points[0]]
    for p in points[1:]:
        if p["value"] != out[-1]["value"]:
            out.append(p)
    if out[-1]["date"] != points[-1]["date"]:
        out.append(points[-1])
    return out


def main() -> int:
    start = (date.today() - timedelta(days=365 * YEARS)).isoformat()
    start_month = start[:7]
    data = {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Bank of Israel SDMX API (edge.boi.gov.il), CPI via CBS",
        "series": {
            "interest_rate": dedupe_unchanged(fetch_series("BR", "MNT_RIB_BOI_D", start)),
            "usd_ils": fetch_series("EXR", "RER_USD_ILS", start),
            "eur_ils": fetch_series("EXR", "RER_EUR_ILS", start),
            "inflation_yoy": fetch_series("PRI", "CP_PCHYTY", start_month),
            "cpi_monthly": fetch_series("PRI", "CP_PCH", start_month),
        },
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    for name, pts in data["series"].items():
        print(f"{name}: {len(pts)} נקודות, אחרון {pts[-1]['date']} = {pts[-1]['value']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
