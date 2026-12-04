"""
把 Meta / GA4 / Google Ads 的逐月資料存檔，供後端直接讀。
細節見 snapshots_lib.py。

用法：
    python3 meta_snapshot.py                 # 補 2025-01 到上個月，已存在的跳過
    python3 meta_snapshot.py --force         # 整個重抓
    python3 meta_snapshot.py --only meta     # 只抓某一個來源
"""
import os, sys
from snapshots_lib import START, months_between, load, save, last_closed_month_end

ACCOUNT = "629806431400540"


def fetch_meta(a, b):
    from meta_api import _get_insights_one
    token = os.environ.get("META_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("META_ACCESS_TOKEN 沒設")
    return _get_insights_one(ACCOUNT, a, b, "campaign", "1", token, None)


def fetch_ga4(a, b):
    from app import _fetch_ga4_sources_api
    return _fetch_ga4_sources_api(a, b)


def fetch_gads(a, b):
    from google_ads_api import _get_campaign_daily_api
    return _get_campaign_daily_api(a, b)


SOURCES = {
    "meta": ("meta_campaign_daily", fetch_meta, "spend"),
    "ga4":  ("ga4_sources",         fetch_ga4,  "revenue"),
    "gads": ("gads_campaign",       fetch_gads, "cost"),
}


def main():
    force = "--force" in sys.argv
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]

    closed = last_closed_month_end()
    months = months_between(START.isoformat(), closed.isoformat())

    for name, (prefix, fetch, amount_key) in SOURCES.items():
        if only and name != only:
            continue
        print(f"\n【{name}】")
        for ym, first, last in months:
            if not force and load(prefix, ym) is not None:
                print(f"  {ym}  已存在")
                continue
            try:
                rows = fetch(first.isoformat(), last.isoformat())
            except Exception as e:
                print(f"  {ym}  ❌ {str(e)[:70]}")
                continue
            total = sum(r.get(amount_key, 0) or 0 for r in rows)
            save(prefix, ym, rows)
            print(f"  {ym}  {len(rows):>5} 列  {amount_key} {total:>14,.0f}  ✅")


if __name__ == "__main__":
    main()
