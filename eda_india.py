import os, json
import pandas as pd, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import kagglehub

path = kagglehub.dataset_download("pythonafroz/electricity-smart-meter-data-from-india")
OUT = r"d:\PBL VII\plots\india"
os.makedirs(OUT, exist_ok=True)
CACHE = os.path.join(OUT, "hourly_mathura2019.csv")

# ---- Load raw high-frequency file (Mathura 2019) -> hourly per-meter kWh
if not os.path.exists(CACHE):
    parts, raw_rows, dup_ts, miss = [], 0, 0, 0
    f = os.path.join(path, "CEEW - Smart meter data Mathura 2019.csv")
    for ch in pd.read_csv(f, chunksize=2_000_000):
        raw_rows += len(ch)
        miss += int(ch["t_kWh"].isnull().sum())
        ch["ts"] = pd.to_datetime(ch["x_Timestamp"], errors="coerce")
        dup_ts += int(ch.duplicated(["meter", "ts"]).sum())
        ch["h"] = ch["ts"].dt.floor("h")
        parts.append(ch.groupby(["meter", "h"])["t_kWh"].agg(["sum", "count"]).reset_index())
    h = pd.concat(parts).groupby(["meter", "h"]).sum().reset_index()
    h.to_csv(CACHE, index=False)
    json.dump({"raw_rows": raw_rows, "dup_meter_ts": dup_ts, "missing_kwh": miss},
              open(os.path.join(OUT, "raw_stats.json"), "w"))
h = pd.read_csv(CACHE, parse_dates=["h"])
raw_stats = json.load(open(os.path.join(OUT, "raw_stats.json")))

# System-level demand: mean kWh per meter per hour
sysd = h.groupby("h")["sum"].mean().rename("kWh_per_meter").to_frame()
full = pd.date_range(sysd.index.min(), sysd.index.max(), freq="h")
n_missing_hours = len(full) - len(sysd)
sysd = sysd.reindex(full)
sysd.index.name = "ts"
s = sysd["kWh_per_meter"]

# Aggregated daily (all meters, 2019-2021)
daily = pd.concat([pd.read_csv(os.path.join(path, f)) for f in
                   ["SM Cleaned Data BR Aggregated.csv", "SM Cleaned Data MH Aggregated.csv"]])
daily["Date"] = pd.to_datetime(daily["Date"])
dd = daily.groupby("Date")["t_kWh"].mean()

q1, q3 = s.quantile([.25, .75]); iqr = q3 - q1
out = ((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum()
res = {
    **raw_stats,
    "meters_mathura2019": int(h["meter"].nunique()),
    "hourly_range": [str(s.index.min()), str(s.index.max())],
    "hourly_points": int(len(s)),
    "missing_hours_gaps": int(n_missing_hours),
    "missing_values_hourly_after_reindex": int(s.isnull().sum()),
    "duplicate_hourly_timestamps": int(h.groupby(["meter", "h"]).size().gt(1).sum()),
    "outliers_iqr": int(out),
    "outlier_pct": round(100 * out / s.notna().sum(), 2),
    "stats": s.describe().round(4).to_dict(),
    "skew": round(float(s.skew()), 3),
    "daily_all_range": [str(dd.index.min().date()), str(dd.index.max().date())],
    "daily_all_days": int(len(dd)),
    "daily_dup_meter_date": int(daily.duplicated(["meter", "Date"]).sum()),
    "daily_missing": int(daily.isnull().sum().sum()),
}
d = s.dropna()
res["peak_hour_ts"] = str(d.idxmax()); res["peak_value"] = float(d.max())
res["peak_hour_of_day_avg"] = int(d.groupby(d.index.hour).mean().idxmax())
res["weekday_mean"] = d.groupby(d.index.dayofweek).mean().round(4).to_dict()
res["monthly_mean"] = d.groupby(d.index.month).mean().round(4).to_dict()
json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=2, default=str)
print(json.dumps(res, indent=2, default=str))

def save(n):
    plt.tight_layout(); plt.savefig(os.path.join(OUT, n), dpi=130); plt.close()

plt.figure(figsize=(14, 4)); s.plot(lw=.4); plt.title("Hourly demand (kWh/meter), Mathura 2019"); save("demand_over_time.png")
plt.figure(figsize=(14, 4)); dd.plot(lw=.6); plt.title("Daily mean kWh/meter (BR+MH, 2019-2021)"); save("daily_all.png")
plt.figure(figsize=(8, 4)); d.hist(bins=80); plt.title("Demand distribution"); save("distribution.png")
d.groupby(d.index.hour).mean().plot(figsize=(8, 4), marker="o", title="Daily pattern (avg by hour)"); save("daily_pattern.png")
w = d.groupby(d.index.dayofweek).mean(); w.index = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
w.plot.bar(figsize=(8, 4), title="Weekly pattern"); save("weekly_pattern.png")
d.groupby(d.index.month).mean().plot.bar(figsize=(8, 4), title="Monthly/seasonal pattern"); save("monthly_pattern.png")
dp = d.resample("D").max(); dp.plot(figsize=(14, 4), color="crimson", title="Daily peak hourly demand"); save("peak_demand.png")
hm = d.groupby([d.index.dayofweek, d.index.hour]).mean().unstack()
plt.figure(figsize=(10, 4)); plt.imshow(hm, aspect="auto", cmap="magma"); plt.colorbar(); plt.title("Weekday x hour heatmap"); save("heatmap.png")
