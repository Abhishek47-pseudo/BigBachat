"""Full pipeline: simulator -> model (forecast + anomaly) -> backend API -> SQLite database.

Live:    python run_simulation.py --live --post http://localhost:3000/api/readings --interval 2
Backfill: python run_simulation.py --post http://localhost:3000/api/readings --days 14 --faults
Offline: python run_simulation.py --faults   (no backend; prints detection stats)
"""
import argparse, json, time, urllib.request
from datetime import datetime, timedelta
from simulator import Fleet
from model import MeterModel

p = argparse.ArgumentParser()
p.add_argument("--post", help="backend ingest URL")
p.add_argument("--meters", type=int, default=10)
p.add_argument("--warmup-days", type=int, default=30, help="silent model training period")
p.add_argument("--days", type=int, default=3, help="simulated days to emit (ignored with --live)")
p.add_argument("--live", action="store_true", help="run forever, one simulated hour per --interval seconds")
p.add_argument("--interval", type=float, default=2.0)
p.add_argument("--faults", action="store_true", help="inject a spike (MH_003) and theft (MH_007) after warmup")
p.add_argument("--household-meter", default="MTR-982314-X", help="Primary household meter ID for live UI dashboard")
p.add_argument("--realtime", action="store_true", help="Align simulated clock with current UTC time")
a = p.parse_args()


def send(batch):
    try:
        req = urllib.request.Request(a.post, json.dumps(batch).encode(), {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read()
    except Exception as e:
        print(f"[Simulator Connection Warning]: {e}")


if a.household_meter:
    meter_ids = [a.household_meter] + [f"MH_{i+1:03d}" for i in range(1, a.meters)]
else:
    meter_ids = None

start_time = (datetime.utcnow() - timedelta(days=a.warmup_days)) if (a.realtime or a.live) else datetime(2019, 5, 1)
fleet, model = Fleet(n_meters=a.meters, start=start_time, meter_ids=meter_ids), MeterModel()
for _ in range(24 * a.warmup_days):
    for r in fleet.tick():
        model.update(r)
print(f"Model warmed up on {a.warmup_days} days (sim time now {fleet.now})")

if a.faults:
    fleet.inject_fault("MH_003", "spike")
    fleet.inject_fault("MH_007", "theft")

hits, total_fault = {}, {}
step = 0
while a.live or step < 24 * a.days:
    if a.live and (a.realtime or True):
        fleet.now = datetime.utcnow()
    batch = []
    for r in fleet.tick():
        res = model.update(r)
        batch.append({**r, **res})
        if r["status"] in ("spike", "theft"):
            total_fault[r["meter_id"]] = total_fault.get(r["meter_id"], 0) + 1
            if res["anomaly"]:
                hits[r["meter_id"]] = hits.get(r["meter_id"], 0) + 1
    if a.post:
        send(batch)
    flagged = [b["meter_id"] for b in batch if b["anomaly"]]
    print(f"{batch[0]['timestamp']}  readings={len(batch)}  flagged={flagged}")
    step += 1
    if a.live:
        time.sleep(a.interval)

if total_fault:
    print("Fault detection (detected/injected hours):", {m: f"{hits.get(m, 0)}/{n}" for m, n in total_fault.items()})
