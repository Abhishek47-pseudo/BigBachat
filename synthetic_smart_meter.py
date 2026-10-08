"""Synthetic smart meter generator calibrated to the India (CEEW Mathura) EDA report.

Usage: python synthetic_smart_meter.py --meters 38 --start 2019-05-01 --end 2019-12-31 --out synthetic_smart_meter.csv
Output columns: timestamp, meter_id, kwh
"""
import argparse
import numpy as np
import pandas as pd

# Monthly mean kWh/meter/hour (report: June 0.584 peak, Dec 0.152 low)
MONTH_MEAN = {1: 0.17, 2: 0.19, 3: 0.26, 4: 0.40, 5: 0.52, 6: 0.584,
              7: 0.50, 8: 0.46, 9: 0.42, 10: 0.30, 11: 0.20, 12: 0.152}
# Hourly shape: midday dip (~0.26), late-night peak (~0.53). Normalised to mean 1.
HOUR_RAW = np.array([0.50, 0.44, 0.40, 0.37, 0.35, 0.36, 0.40, 0.42, 0.36, 0.30, 0.26, 0.25,
                     0.26, 0.28, 0.30, 0.32, 0.36, 0.42, 0.52, 0.60, 0.68, 0.74, 0.78, 0.76])
HOUR_SHAPE = HOUR_RAW / HOUR_RAW.mean()
DOW_FACTOR = np.array([0.97, 0.99, 1.03, 1.00, 1.00, 1.00, 1.01])  # near-flat weekly profile


def generate(n_meters, start, end, outage_rate=0.0122, seed=42):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end + " 23:00:00", freq="1h")
    month_m = idx.month.map(MONTH_MEAN).to_numpy()
    base = month_m * HOUR_SHAPE[idx.hour] * DOW_FACTOR[idx.dayofweek]

    # Shared daily weather shock (heat/cool days) -> correlated across meters
    days = idx.normalize()
    uniq = days.unique()
    shock = pd.Series(np.exp(rng.normal(0, 0.12, len(uniq))), index=uniq)
    base = base * shock.reindex(days).to_numpy()

    frames = []
    for m in range(n_meters):
        scale = rng.lognormal(0, 0.35)                      # household size
        ar = np.zeros(len(idx)); e = rng.normal(0, 0.18, len(idx))
        for t in range(1, len(idx)):
            ar[t] = 0.6 * ar[t - 1] + e[t]                  # autocorrelated noise
        kwh = base * scale * np.exp(ar)
        # Rare spikes (~0.2% outliers)
        spikes = rng.random(len(idx)) < 0.002
        kwh[spikes] *= rng.uniform(1.8, 2.5, spikes.sum())
        kwh = np.clip(kwh, 0.029, None)
        # Outage blocks of 1-6h; NaN to mimic telemetry gaps
        mask = np.zeros(len(idx), bool)
        while mask.mean() < outage_rate:
            s = rng.integers(0, len(idx)); mask[s:s + rng.integers(1, 7)] = True
        kwh[mask] = np.nan
        frames.append(pd.DataFrame({"timestamp": idx, "meter_id": f"MH_{m+1:03d}", "kwh": kwh.round(4)}))
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--meters", type=int, default=38)
    p.add_argument("--start", default="2019-05-01")
    p.add_argument("--end", default="2019-12-31")
    p.add_argument("--out", default="synthetic_smart_meter.csv")
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    df = generate(a.meters, a.start, a.end, seed=a.seed)
    df.to_csv(a.out, index=False)
    s = df.kwh
    print(f"Saved {len(df)} rows to {a.out}")
    print(f"mean={s.mean():.4f} std={s.std():.4f} max={s.max():.4f} missing={s.isna().mean():.2%}")
    print("Monthly mean:", df.groupby(df.timestamp.dt.month).kwh.mean().round(3).to_dict())
