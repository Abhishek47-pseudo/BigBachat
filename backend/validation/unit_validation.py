"""
Unit and Dimensional Validation Framework for BigBachat.
Enforces physical consistency between Energy (kWh, MWh), Power (kW, MW),
time intervals (hours, minutes), and sample-to-feeder scaling.
"""

from typing import Union, Tuple, Optional
import math


class DimensionalMismatchError(ValueError):
    """Raised when an operation attempts to combine or equate incompatible physical dimensions."""
    pass


class InvalidMeasurementError(ValueError):
    """Raised when a physical measurement is outside plausible physical bounds."""
    pass


class UnitValidator:
    """Enforces mathematical and dimensional consistency across energy metrics."""

    @staticmethod
    def energy_to_average_power(energy_kwh: float, interval_hours: float = 1.0) -> float:
        """
        Convert Energy (kWh) over interval Delta t (hours) to average active Power (kW).
        P (kW) = E (kWh) / Delta t (h).
        """
        if interval_hours <= 0:
            raise DimensionalMismatchError(f"Interval duration must be strictly positive, got {interval_hours} hours.")
        if energy_kwh < 0:
            raise InvalidMeasurementError(f"Energy cannot be negative, got {energy_kwh} kWh.")
        
        return round(energy_kwh / interval_hours, 4)

    @staticmethod
    def power_to_energy(power_kw: float, duration_hours: float = 1.0) -> float:
        """
        Convert average active Power (kW) maintained over Delta t (hours) to Energy (kWh).
        E (kWh) = P (kW) * Delta t (h).
        """
        if duration_hours <= 0:
            raise DimensionalMismatchError(f"Duration must be strictly positive, got {duration_hours} hours.")
        if power_kw < 0:
            raise InvalidMeasurementError(f"Power cannot be negative, got {power_kw} kW.")

        return round(power_kw * duration_hours, 4)

    @staticmethod
    def kw_to_mw(power_kw: float) -> float:
        """Convert Kilowatts (kW) to Megawatts (MW). 1 MW = 1000 kW."""
        if power_kw < 0:
            raise InvalidMeasurementError(f"Power cannot be negative, got {power_kw} kW.")
        return power_kw / 1000.0

    @staticmethod
    def mw_to_kw(power_mw: float) -> float:
        """Convert Megawatts (MW) to Kilowatts (kW). 1 MW = 1000 kW."""
        if power_mw < 0:
            raise InvalidMeasurementError(f"Power cannot be negative, got {power_mw} MW.")
        return power_mw * 1000.0

    @staticmethod
    def sample_to_feeder_demand(
        mean_household_kwh: float,
        feeder_customer_count: float,
        interval_hours: float = 1.0,
        baseload_mw: float = 0.0
    ) -> Tuple[float, float]:
        """
        Transform sample per-household energy consumption to feeder grid demand.
        Returns:
            (feeder_energy_mwh, feeder_power_mw)
        Formulas:
            feeder_energy_kwh = mean_household_kwh * feeder_customer_count
            feeder_energy_mwh = feeder_energy_kwh / 1000.0
            feeder_power_mw   = (feeder_energy_mwh / interval_hours) + baseload_mw
        """
        if interval_hours <= 0:
            raise DimensionalMismatchError(f"Interval must be > 0, got {interval_hours}")
        if feeder_customer_count <= 0:
            raise ValueError(f"Customer count must be > 0, got {feeder_customer_count}")
        if mean_household_kwh < 0:
            raise InvalidMeasurementError(f"Mean household consumption cannot be negative, got {mean_household_kwh}")

        total_household_kwh = mean_household_kwh * feeder_customer_count
        feeder_energy_mwh = total_household_kwh / 1000.0
        feeder_power_mw = (feeder_energy_mwh / interval_hours) + baseload_mw
        return round(feeder_energy_mwh, 4), round(feeder_power_mw, 4)

    @staticmethod
    def validate_dimensional_consistency(
        val: float,
        unit: str,
        expected_dimension: str
    ) -> bool:
        """
        Validate that a measurement matches its expected physical dimension:
        - 'energy': kWh, MWh, Wh, GWh
        - 'power': kW, MW, W, GW
        - 'voltage': V, kV
        - 'temperature': degC, C, degF
        """
        dimension_map = {
            "energy": {"kwh", "mwh", "wh", "gwh"},
            "power": {"kw", "mw", "w", "gw"},
            "voltage": {"v", "kv"},
            "temperature": {"degc", "c", "degf"},
        }
        allowed = dimension_map.get(expected_dimension.lower())
        if not allowed:
            raise ValueError(f"Unknown expected dimension: {expected_dimension}")

        if unit.lower() not in allowed:
            raise DimensionalMismatchError(
                f"Unit '{unit}' does not belong to dimension '{expected_dimension}'. Expected one of {allowed}."
            )

        if val < 0 and expected_dimension in {"energy", "power"}:
            raise InvalidMeasurementError(f"Value {val} {unit} violates non-negativity constraint.")

        return True
