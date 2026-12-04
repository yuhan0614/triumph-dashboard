"""
按日曆月存快照，避開三件事：
  - Meta 只給 37 個月（舊資料會滾掉）
  - 長區間每次都重打 API 很慢
  - Fly 的硬碟是暫時的，快取一部署就歸零（快照放 repo 裡才留得住）

已結束的月份數字不會再變，所以存成檔案直接讀。
"""
import os, json
from datetime import date, datetime, timedelta

SNAP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshots")
START = date(2024, 1, 1)


def month_bounds(y, m):
    first = date(y, m, 1)
    last = date(y + (m == 12), (m % 12) + 1, 1) - timedelta(days=1)
    return first, last


def months_between(since, until):
    a = datetime.strptime(since, "%Y-%m-%d").date()
    b = datetime.strptime(until, "%Y-%m-%d").date()
    out, y, m = [], a.year, a.month
    while date(y, m, 1) <= b:
        first, last = month_bounds(y, m)
        out.append((f"{y}{m:02d}", max(first, a), min(last, b)))
        y, m = (y + (m == 12), (m % 12) + 1)
    return out


def path(prefix, ym):
    return os.path.join(SNAP_DIR, f"{prefix}_{ym}.json")


def load(prefix, ym):
    p = path(prefix, ym)
    if not os.path.exists(p):
        return None
    try:
        with open(p) as f:
            return json.load(f)["data"]
    except Exception:
        return None


def save(prefix, ym, rows):
    os.makedirs(SNAP_DIR, exist_ok=True)
    with open(path(prefix, ym), "w") as f:
        json.dump({"data": rows, "saved": datetime.now().isoformat(timespec="seconds")},
                  f, ensure_ascii=False)


def last_closed_month_end():
    t = date.today()
    return date(t.year, t.month, 1) - timedelta(days=1)


def collect(prefix, since, until, fetch, date_key):
    """月份有快照就讀檔，沒有才呼叫 fetch(first_iso, last_iso)，再依實際日期裁切。"""
    from concurrent.futures import ThreadPoolExecutor
    months = months_between(since, until)

    def one(mb):
        ym, first, last = mb
        lo, hi = first.isoformat(), last.isoformat()
        snap = load(prefix, ym)
        if snap is not None:
            return [r for r in snap if lo <= str(r.get(date_key, ""))[:10] <= hi]
        return fetch(lo, hi)

    if len(months) == 1:
        return one(months[0])
    with ThreadPoolExecutor(max_workers=min(6, len(months))) as ex:
        parts = list(ex.map(one, months))
    return [r for part in parts for r in part]
