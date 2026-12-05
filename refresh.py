#!/usr/bin/env python3
"""Pull the Countdown to Christmas 2026 campaign for the budget rebalance tracker and write data.json.

Separate from the main Christmas ads dashboard (../2026-12-02 - Christmas 2026 Ads Dashboard).
Meta: ad set status, schedule, lifetime budget, spend, plus the account's budget/status change log.
Hyros: last-click sales and revenue per ad set (same source as the main dashboard).

FB_TOKEN and HYROS_API_KEY come from the environment only. Stdlib only. data.json holds ad set
names, ids, schedule, budget and counts: nothing personal (no actor names from the change log).
"""
import json, os, sys, time, datetime as dt, urllib.request, urllib.parse, urllib.error
from zoneinfo import ZoneInfo

CAMPAIGN = "120257432978580602"
ACCOUNT = "act_1246959949464564"
GRAPH = "https://graph.facebook.com/v21.0"
HYROS = "https://api.hyros.com/v1/api/v1.0/attribution"
LAUNCH = dt.date(2026, 12, 1)
FB, HK = os.environ.get("FB_TOKEN", "").strip(), os.environ.get("HYROS_API_KEY", "").strip()
if not FB or not HK:
    sys.exit("FB_TOKEN and HYROS_API_KEY must be set")

# The original plan, as launched 2026-12-02 (confirmed against Meta's change log): 12 classes at $400,
# 13 All Classes Gift at $800, 14 Eggnog 40 at $400 = $6,000. This is the total the tracker protects.
PLAN = {
    "120257432984750602": 400,  # 01 Herbal Cold and Flu Remedies
    "120257433037700602": 400,  # 02 Traditional Sourdough
    "120257433037750602": 400,  # 03 Backyard Chickens
    "120257433038530602": 400,  # 04 Dehydrating
    "120257433038770602": 400,  # 05 Pressure Canning
    "120257433039360602": 400,  # 06 Artisanal Cheeses
    "120257433039440602": 400,  # 07 Herbal First Aid
    "120257433040080602": 400,  # 08 Raising Pastured Meat Chickens
    "120257433040710602": 400,  # 09 Everyday Bread Baking
    "120257433040780602": 400,  # 10 Vegetable Fermentation
    "120257433040980602": 400,  # 11 Bulk Pantry
    "120257433041150602": 400,  # 12 Survival Gardening
    "120257433041220602": 800,  # 13 All Classes Gift
    "120257433041470602": 400,  # 14 Eggnog 40
}

# Paused ad sets Phil plans to turn back on: they count their full lifetime budget, not just what they spent.
# Phil 2026-12-05 (later): the original 13 All Classes Gift stays paused; 13 All Classes Gift - Copy
# (120257494257840602, Dec 14-23) was set active in its place, so nothing is marked as coming back.
COMING_BACK = []

# Ad sets 11-12 are unpublished drafts; the API cannot see drafts, so their planned schedule comes from the
# launch log. Live data replaces a row once published.
DRAFTS = [
    ("120257433040980602", "12-21-26 | Christmas 2026 | 11 Bulk Pantry", "2026-12-21T05:19:00-08:00", "2026-12-27T23:59:00-08:00"),
    ("120257433041150602", "12-23-26 | Christmas 2026 | 12 Survival Gardening", "2026-12-23T05:19:00-08:00", "2026-12-29T23:59:00-08:00"),
]


def get(url, headers=None, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read()[:300]
            if i == tries - 1 or e.code in (400, 401, 403):
                sys.exit(f"HTTP {e.code} from {url.split('?')[0]}: {body!r}")
        except Exception as e:
            if i == tries - 1:
                sys.exit(f"{type(e).__name__} from {url.split('?')[0]}: {e}")
        time.sleep(3 * (i + 1))


def graph(path, max_pages=50, **p):
    p["access_token"] = FB
    out, url, n = [], f"{GRAPH}/{path}?" + urllib.parse.urlencode(p), 0
    while url and n < max_pages:
        r = get(url)
        out += r.get("data", [])
        url, n = r.get("paging", {}).get("next"), n + 1
    return out


def hyros(ids, start, end):
    out = {}
    for i in range(0, len(ids), 20):
        q = urllib.parse.urlencode({"startDate": start, "endDate": end, "attributionModel": "last_click",
                                    "level": "facebook_adset", "fields": "sales,revenue", "ids": ",".join(ids[i:i + 20])})
        for r in get(f"{HYROS}?{q}", {"API-Key": HK, "Accept": "application/json"}).get("result", []):
            out[str(r["id"])] = (int(float(r.get("sales") or 0)), float(r.get("revenue") or 0))
    return out


def ts(v):  # 2026-12-02T05:19:00-0800 -> 2026-12-02T05:19:00-08:00
    return v[:-2] + ":" + v[-2:] if v and v[-5] in "+-" and ":" not in v[-5:] else v


sets = graph(f"{CAMPAIGN}/adsets", fields="id,name,effective_status,start_time,end_time,lifetime_budget", limit=100)
spend = {r["adset_id"]: float(r.get("spend") or 0) for r in graph(
    f"{CAMPAIGN}/insights", level="adset", date_preset="maximum", limit=100, fields="adset_id,spend")}

rows = [{
    "id": s["id"], "name": s["name"], "status": s.get("effective_status"),
    "start_time": ts(s.get("start_time")), "end_time": ts(s.get("end_time")),
    "budget": int(s.get("lifetime_budget") or 0) / 100,  # API gives cents
    "spent": spend.get(s["id"], 0.0), "plan": PLAN.get(s["id"], 0),
} for s in sets]
live = {r["id"] for r in rows}
for i, n, st, en in DRAFTS:
    if i not in live:
        rows.append({"id": i, "name": n, "status": "DRAFT", "start_time": st, "end_time": en,
                     "budget": float(PLAN[i]), "spent": 0.0, "plan": PLAN[i]})

today = dt.datetime.now(ZoneInfo("America/Los_Angeles")).date()
tot = hyros([r["id"] for r in rows], LAUNCH.isoformat(), today.isoformat())
for r in rows:
    r["hyros_sales"], r["hyros_revenue"] = tot.get(r["id"], (0, 0.0))

# Budget and on/off changes on these ad sets since launch, oldest first.
ids, log = {r["id"] for r in rows}, []
for e in graph(f"{ACCOUNT}/activities", since="2026-12-01", limit=500, max_pages=10,
               fields="event_time,event_type,object_id,object_name,extra_data"):
    if e.get("object_id") not in ids:
        continue
    x = json.loads(e.get("extra_data") or "{}")
    if e["event_type"] == "update_ad_set_budget":
        log.append({"time": ts(e["event_time"]), "id": e["object_id"], "kind": "budget",
                    "old": (x.get("old_value") or {}).get("old_value", 0) / 100,
                    "new": (x.get("new_value") or {}).get("new_value", 0) / 100})
    elif e["event_type"] == "update_ad_set_run_status" and {x.get("old_value"), x.get("new_value")} == {"Active", "Inactive"}:
        log.append({"time": ts(e["event_time"]), "id": e["object_id"], "kind": "status",
                    "old": x.get("old_value"), "new": x.get("new_value")})
log.sort(key=lambda r: r["time"])

out = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
       "plan_total": sum(PLAN.values()), "coming_back": COMING_BACK, "adsets": rows, "log": log}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json"), "w"), indent=1)
print(f"{len(rows)} ad sets, {len(log)} changes logged, plan ${out['plan_total']:,}, "
      f"budgets ${sum(r['budget'] for r in rows):,.2f}, spent ${sum(r['spent'] for r in rows):,.2f}")
