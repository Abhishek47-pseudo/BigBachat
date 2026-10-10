"""Stateful smart meter simulator. Call Fleet.tick() to advance simulated time and get readings."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import numpy as np

MONTH_MEAN = {1: .17, 2: .19, 3: .26, 4: .40, 5: .52, 6: .584, 7: .50, 8: .46, 9: .42, 10: .30, 11: .20, 12: .152}
_H = np.array([.50, .44, .40, .37, .35, .36, .40, .42, .36, .30, .26, .25,
               .26, .28, .30, .32, .36, .42, .52, .60, .68, .74, .78, .76])
HOUR_SHAPE = _H / _H.mean()



@dataclass
class Meter:
    meter_id: str
    scale: float
    ar: float = 0.0
    outage_left: int = 0          # hours remaining in a power cut
    fault: str | None = None      # injected anomaly: "spike" | "theft" | None


@dataclass
class Fleet:
    n_meters: int = 38
    start: datetime = datetime(2019, 5, 1)
    seed: int = 42
    outage_prob: float = 0.002    # chance per meter-hour of starting an outage
    meter_ids: list[str] | None = None
    meters: list = field(init=False)
    now: datetime = field(init=False)

    def __post_init__(self):
        self.rng = np.random.default_rng(self.seed)
        self.now = self.start
        if self.meter_ids:
            self.meters = [Meter(mid, float(self.rng.lognormal(0, .25))) for mid in self.meter_ids]
        else:
            self.meters = [Meter(f"MH_{i+1:03d}", float(self.rng.lognormal(0, .25))) for i in range(self.n_meters)]
        self._shock_day, self._shock = None, 1.0

    def inject_fault(self, meter_id, fault):
        next(m for m in self.meters if m.meter_id == meter_id).fault = fault

    def clear_fault(self, meter_id):
        self.inject_fault(meter_id, None)

    def tick(self):
        """Advance one hour; returns list of reading dicts."""
        t = self.now
        if self._shock_day != t.date():
            self._shock_day, self._shock = t.date(), float(np.exp(self.rng.normal(0, .12)))
        base = MONTH_MEAN[t.month] * HOUR_SHAPE[t.hour] * self._shock
        out = []
        for m in self.meters:
            if m.outage_left == 0 and self.rng.random() < self.outage_prob:
                m.outage_left = int(self.rng.integers(1, 7))
            if m.outage_left > 0:
                m.outage_left -= 1
                out.append({"timestamp": t.isoformat(), "meter_id": m.meter_id, "kwh": None, "status": "outage"})
                continue
            m.ar = .6 * m.ar + self.rng.normal(0, .15)
            kwh = base * m.scale * np.exp(m.ar)
            if m.fault == "spike":
                kwh *= 3
            elif m.fault == "theft":
                kwh *= .25
            kwh = float(min(max(kwh, .029), 3.0))
            out.append({"timestamp": t.isoformat(), "meter_id": m.meter_id, "kwh": round(kwh, 4), "status": m.fault or "ok"})
        self.now += timedelta(hours=1)
        return out
