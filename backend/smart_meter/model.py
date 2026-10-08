"""Per-meter model: learns hour-of-week baseline (online), forecasts next hour, flags anomalies."""
from collections import defaultdict
from datetime import datetime
import math


class MeterModel:
    def __init__(self, alpha=0.05, z_thresh=4.0, warmup=3):
        self.alpha, self.z, self.warmup = alpha, z_thresh, warmup
        self.mean = defaultdict(lambda: None)   # (meter, hour-of-week) -> EWMA mean
        self.var = defaultdict(float)
        self.n = defaultdict(int)

    @staticmethod
    def _slot(ts):
        d = datetime.fromisoformat(ts)
        return d.weekday() * 24 + d.hour

    def forecast(self, meter_id, ts):
        return self.mean[(meter_id, self._slot(ts))]

    def update(self, r):
        """Feed one reading; returns {'forecast', 'anomaly': bool, 'reason'}."""
        if r["kwh"] is None:
            return {"forecast": None, "anomaly": True, "reason": "outage"}
        k = (r["meter_id"], self._slot(r["timestamp"]))
        mu, x = self.mean[k], r["kwh"]
        res = {"forecast": mu, "anomaly": False, "reason": None}
        if mu is None:
            self.mean[k] = x
        else:
            sd = math.sqrt(self.var[k]) or 0.05 * mu + 1e-3
            sd = max(sd, 0.15 * mu)  # floor: noise is ~15% multiplicative
            if self.n[k] >= self.warmup and abs(x - mu) / sd > self.z:
                res.update(anomaly=True, reason="spike" if x > mu else "low_usage")
            else:  # don't learn from anomalies
                d = x - mu
                self.mean[k] = mu + self.alpha * d
                self.var[k] = (1 - self.alpha) * (self.var[k] + self.alpha * d * d)
        self.n[k] += 1
        return res
