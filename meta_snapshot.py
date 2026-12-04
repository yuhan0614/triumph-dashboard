"""
把 Meta 的「廣告活動 × 逐日」按月存檔，避開 Meta 只給 37 個月的滾動限制。
快照進 repo，部署不會掉；後端查到已存檔的月份直接讀檔，不打 API。

用法：
    python3 meta_snapshot.py            # 補 2025-01 到上個月，已存在的跳過
    python3 meta_snapshot.py --force    # 整個重抓
    python3 meta_snapshot.py 2026-03    # 只抓某個月
"""
import os, json, sys
from datetime import date, datetime, timedelta

SNAP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshots")
START = date(2025, 1, 1)
ACCOUNT = "629806431400540"


def month_path(ym):
    return os.path.join(SNAP_DIR, f"meta_campaign_daily_{ym}.json")


def load_month(ym):
    p = month_path(ym)
    if not os.path.exists(p):
        return None
    try:
        with open(p) as f:
            return json.load(f)["data"]
    except Exception:
        return None


def month_bounds(y, m):
    first = date(y, m, 1)
    last = date(y + (m == 12), (m % 12) + 1, 1) - timedelta(days=1)
    return first, last


def months_between(since, until):
    """回傳 [(ym, first, last)]，涵蓋 since~until 的每個日曆月。"""
    a = datetime.strptime(since, "%Y-%m-%d").date()
    b = datetime.strptime(until, "%Y-%m-%d").date()
    out, y, m = [], a.year, a.month
    while date(y, m, 1) <= b:
        first, last = month_bounds(y, m)
        out.append((f"{y}{m:02d}", max(first, a), min(last, b)))
        y, m = (y + (m == 12), (m % 12) + 1)
    return out


def _fetch(first, last):
    from meta_api import get_insights
    token = os.environ.get("META_ACCESS_TOKEN")
    if not token:
        raise SystemExit("META_ACCESS_TOKEN 沒設")
    return get_insights(ACCOUNT, first.isoformat(), last.isoformat(),
                        "campaign", "1", token, None)


def main():
    os.makedirs(SNAP_DIR, exist_ok=True)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv

    today = date.today()
    last_closed = date(today.year, today.month, 1) - timedelta(days=1)

    if args:
        y, m = map(int, args[0].split("-"))
        targets = [(f"{y}{m:02d}",) + month_bounds(y, m)]
    else:
        targets = [(ym, f, l) for ym, f, l in
                   months_between(START.isoformat(), last_closed.isoformat())]

    for ym, first, last in targets:
        if last > last_closed:
            print(f"  {ym}  跳過（當月未結束）")
            continue
        if not force and load_month(ym) is not None:
            print(f"  {ym}  已存在")
            continue
        rows = _fetch(first, last)
        spend = sum(r.get("spend", 0) for r in rows)
        with open(month_path(ym), "w") as f:
            json.dump({"data": rows, "saved": datetime.now().isoformat(timespec="seconds")},
                      f, ensure_ascii=False)
        print(f"  {ym}  {len(rows):>5} 列  NT${spend:,.0f}  ✅")


if __name__ == "__main__":
    main()
