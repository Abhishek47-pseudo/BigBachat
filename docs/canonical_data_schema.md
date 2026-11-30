# 📚 BigBachat Canonical Data Schema & Data Dictionary

This document specifies the canonical data standards, unit definitions, aggregation principles, and provenance requirements across the BigBachat Energy Intelligence platform (Phase 18).

---

## 1. Dimensional Units & Measurement Principles

Energy and power represent distinct physical dimensions and must never be conflated:

| Physical Dimension | Standard Unit | Alternative Units | Relationship |
|---|---|---|---|
| **Energy ($E$)** | Kilowatt-hour ($\text{kWh}$) | $\text{Wh}$, $\text{MWh}$, $\text{GWh}$ | $1\text{ MWh} = 1000\text{ kWh} = 10^6\text{ Wh}$ |
| **Power ($P$)** | Kilowatt ($\text{kW}$) | $\text{W}$, $\text{MW}$, $\text{GW}$ | $1\text{ MW} = 1000\text{ kW} = 10^6\text{ W}$ |
| **Time ($\Delta t$)** | Hour ($\text{h}$) | Minute ($\text{min}$), Second ($\text{s}$) | $1\text{ h} = 60\text{ min} = 3600\text{ s}$ |

### Mathematical Conversion Identity

$$\text{Energy } E \ (\text{kWh}) = \int_{0}^{\Delta t} P(t) \, dt \approx P_{\text{avg}} \ (\text{kW}) \times \Delta t \ (\text{h})$$

For an hourly aggregation interval ($\Delta t = 1.0\text{ h}$):
$$P_{\text{avg}} \ (\text{kW}) \equiv E \ (\text{kWh})$$

For power expressed in Megawatts ($\text{MW}$):
$$P_{\text{avg}} \ (\text{MW}) = \frac{E \ (\text{kWh})}{1000 \times \Delta t \ (\text{h})}$$

---

## 2. Sample vs. Feeder Scaling Transformation

When scaling a sample of smart meters (e.g. 38 household meters in Mathura) to a municipal distribution feeder or zone:

1. **Meter Average:**
   $$\bar{E}_{\text{household}} = \frac{1}{N_{\text{active}}} \sum_{i=1}^{N_{\text{active}}} E_i \quad [\text{kWh}]$$

2. **Feeder Scaling:**
   Let $M$ be the estimated customer base on the feeder/zone. The feeder scaling factor is $S = M$.
   $$\text{Feeder Energy } E_{\text{feeder}} = M \times \bar{E}_{\text{household}} \quad [\text{kWh}]$$
   $$\text{Feeder Power } P_{\text{feeder}} = \frac{M \times \bar{E}_{\text{household}}}{1000 \times \Delta t} \quad [\text{MW}]$$

3. **Explicit Provenance:**
   Every scaled value must declare its `feeder_scaling_factor` ($M$) and scaling formula. Arbitrary offsets (such as undocumented additive constants) must be documented as baseload parameters with verified justifications.

---

## 3. Data Dictionary

### Table: `meter_readings` (Granular Meter Interval Telemetry)

| Field Name | Data Type | Physical Unit | Nullable | Valid Bounds | Description |
|---|---|---|:---:|---|---|
| `meter_id` | String | Identifier | No | Non-empty alphanumeric | Smart meter device ID |
| `timestamp` | Datetime (ISO-8601) | Time | No | Valid datetime | Start timestamp of interval |
| `energy_kwh` | Float | $\text{kWh}$ | No | $[0.0, 50.0]$ | Energy consumed during interval |
| `interval_minutes`| Integer | Minutes | No | $[1, 1440]$ | Sampling duration (typically 15, 30, or 60) |
| `avg_power_kw` | Float | $\text{kW}$ | Yes | $[0.0, 50.0]$ | Average active power during interval |
| `voltage_v` | Float | $\text{V}$ | Yes | $[180.0, 270.0]$ | RMS phase voltage |
| `origin` | Enum | Classification | No | `observed`, `simulated`, `interpolated`, `derived` | Data lineage indicator |
| `region` | String | Jurisdiction | No | e.g. `Mathura`, `Delhi`, `Mumbai` | Geographical location |

### Table: `hourly_demand` (Feeder & System Aggregation)

| Field Name | Data Type | Physical Unit | Nullable | Valid Bounds | Description |
|---|---|---|:---:|---|---|
| `timestamp` | Datetime (ISO-8601) | Time | No | Monotonic 1-hour cadence | Start of the hourly interval |
| `region` | String | Jurisdiction | No | Non-empty string | Target feeder or state grid |
| `sample_active_meters` | Integer | Count | No | $\ge 1$ | Reporting meters in sample |
| `sample_mean_kwh` | Float | $\text{kWh}$ | No | $[0.0, 50.0]$ | Mean household consumption |
| `sample_total_kwh` | Float | $\text{kWh}$ | No | $\ge 0.0$ | Aggregate sample energy |
| `feeder_scaling_factor` | Float | Multiplier | No | $> 0.0$ | Multiplier for feeder population |
| `demand_mw` | Float | $\text{MW}$ | No | $[0.0, 50000.0]$ | Feeder / regional demand in MW |
| `demand_kwh` | Float | $\text{kWh}$ | No | $[0.0, 50.0]$ | Per-meter normalised consumption |
| `is_interpolated` | Boolean | Flag | No | `True`, `False` | Missingness/imputation marker |
| `origin` | Enum | Classification | No | `observed`, `simulated`, `interpolated` | Provenance classification |
| `temperature_c` | Float | $^{\circ}\text{C}$ | Yes | $[-10.0, 55.0]$ | Ambient surface temperature |
| `is_holiday` | Boolean | Flag | Yes | `True`, `False` | Public holiday flag |
| `is_peak_window` | Boolean | Flag | Yes | `True`, `False` | Time-of-Day peak tariff period |

---

## 4. Data Quality Gate Policy

Before any dataset or telemetry stream is consumed by ML models (Forecasting, Anomaly Detection) or Billing Services:
1. **Completeness:** $\ge 95\%$ valid records per 24-hour evaluation block.
2. **Monotonicity:** Consecutive timestamps must follow strict uniform intervals without backwards jumps or unflagged duplicates.
3. **Plausibility:** Zero negative consumption values ($< 0.0\text{ kWh}$ or $< 0.0\text{ MW}$).
4. **Preserved Missingness:** If gaps are interpolated, `is_interpolated` must be explicitly marked `True`.
5. **Quality Index:** Composite Data Quality Score must exceed $80/100$ for automated inference.
