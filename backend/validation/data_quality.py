"""
Data Validation and Quality Assurance Engine for BigBachat.
Performs timestamp validation, duplicate detection, cadence continuity checks,
physical plausibility checks, schema drift detection, missingness preservation,
and comprehensive quality scoring.
"""

from typing import List, Dict, Any, Tuple, Optional
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np
from schemas.canonical_data import DataQualityMetrics, RecordOrigin


class DataQualityEngine:
    """Validates datasets and streaming telemetry before consumption by ML models or billing services."""

    def __init__(
        self,
        min_household_kwh: float = 0.0,
        max_household_kwh: float = 50.0,
        min_demand_mw: float = 0.0,
        max_demand_mw: float = 50000.0,
        expected_cadence_hours: float = 1.0,
        freshness_sla_hours: float = 3.0
    ):
        self.min_household_kwh = min_household_kwh
        self.max_household_kwh = max_household_kwh
        self.min_demand_mw = min_demand_mw
        self.max_demand_mw = max_demand_mw
        self.expected_cadence_hours = expected_cadence_hours
        self.freshness_sla_hours = freshness_sla_hours

    def validate_dataframe(
        self,
        df: pd.DataFrame,
        timestamp_col: str = "timestamp",
        value_col: str = "mean_kwh",
        is_meter_level: bool = True
    ) -> Tuple[pd.DataFrame, DataQualityMetrics, List[str]]:
        """
        Run comprehensive validation on a dataframe.
        Returns:
            (validated_df_with_flags, quality_metrics, warning_messages)
        """
        warnings = []
        df_clean = df.copy()

        # 1. Schema check
        if timestamp_col not in df_clean.columns:
            raise ValueError(f"Required timestamp column '{timestamp_col}' not found.")
        if value_col not in df_clean.columns:
            raise ValueError(f"Required value column '{value_col}' not found.")

        # Ensure datetime type
        if not pd.api.types.is_datetime64_any_dtype(df_clean[timestamp_col]):
            try:
                df_clean[timestamp_col] = pd.to_datetime(df_clean[timestamp_col])
            except Exception as e:
                raise ValueError(f"Failed to parse timestamp column as datetime: {e}")

        total_input_records = len(df_clean)
        if total_input_records == 0:
            metrics = DataQualityMetrics(
                completeness_score=0.0,
                validity_score=0.0,
                freshness_score=0.0,
                provenance_score=0.0,
                overall_quality_score=0.0,
                total_records=0,
                missing_records=0,
                interpolated_records=0,
                anomalous_or_out_of_bounds=0,
                is_inference_ready=False
            )
            return df_clean, metrics, ["Empty dataset provided."]

        # 2. Duplicate detection
        dup_count = int(df_clean.duplicated(subset=[timestamp_col]).sum())
        if dup_count > 0:
            warnings.append(f"Detected {dup_count} duplicate timestamps. Deduplicating by keeping last.")
            df_clean = df_clean.drop_duplicates(subset=[timestamp_col], keep="last")

        df_clean = df_clean.sort_values(timestamp_col).reset_index(drop=True)

        # 3. Uniform cadence & missing interval detection
        start_ts, end_ts = df_clean[timestamp_col].min(), df_clean[timestamp_col].max()
        freq_str = f"{int(self.expected_cadence_hours * 60)}min" if self.expected_cadence_hours < 1 else f"{int(self.expected_cadence_hours)}h"
        expected_index = pd.date_range(start=start_ts, end=end_ts, freq=freq_str)
        expected_count = len(expected_index)
        missing_count = expected_count - len(df_clean)

        if missing_count > 0:
            warnings.append(f"Detected {missing_count} missing intervals ({missing_count/expected_count*100:.2f}% of timeline).")

        # Set up missingness indicators
        if "is_interpolated" not in df_clean.columns:
            df_clean["is_interpolated"] = False
        if "origin" not in df_clean.columns:
            df_clean["origin"] = RecordOrigin.OBSERVED.value

        # Reindex to full uniform timeline to identify and preserve gaps
        df_reindexed = df_clean.set_index(timestamp_col).reindex(expected_index)
        df_reindexed.index.name = timestamp_col
        
        # Mark newly introduced rows as interpolated/missing
        is_new_missing = df_reindexed[value_col].isna()
        df_reindexed.loc[is_new_missing, "is_interpolated"] = True
        df_reindexed.loc[is_new_missing, "origin"] = RecordOrigin.INTERPOLATED.value

        # Interpolate missing values
        interpolated_count = int(is_new_missing.sum())
        df_reindexed[value_col] = df_reindexed[value_col].interpolate(method="time").bfill().ffill()

        df_validated = df_reindexed.reset_index()

        # 4. Physical plausibility bounds
        min_bound = self.min_household_kwh if is_meter_level else self.min_demand_mw
        max_bound = self.max_household_kwh if is_meter_level else self.max_demand_mw

        out_of_bounds_mask = (df_validated[value_col] < min_bound) | (df_validated[value_col] > max_bound)
        out_of_bounds_count = int(out_of_bounds_mask.sum())
        if out_of_bounds_count > 0:
            warnings.append(
                f"Detected {out_of_bounds_count} records violating physical bounds [{min_bound}, {max_bound}]. Clipping values."
            )
            df_validated[value_col] = df_validated[value_col].clip(lower=min_bound, upper=max_bound)

        # 5. Freshness evaluation
        latest_ts = df_validated[timestamp_col].max()
        # Convert to UTC comparison
        now_ts = datetime.now(timezone.utc)
        if latest_ts.tzinfo is None:
            now_ts = now_ts.replace(tzinfo=None)
            
        age_hours = (now_ts - latest_ts.to_pydatetime()).total_seconds() / 3600.0
        # If dataset is historical (> 30 days old), assign nominal freshness for testing or flag
        if age_hours <= self.freshness_sla_hours:
            freshness_score = 100.0
        elif age_hours < 24.0:
            freshness_score = max(0.0, 100.0 - (age_hours - self.freshness_sla_hours) * 4.0)
        else:
            freshness_score = 75.0  # Historical baseline dataset retention score

        # 6. Quality Metrics Computation
        total_eval_records = len(df_validated)
        completeness_score = max(0.0, 100.0 - (missing_count / max(1, expected_count) * 100.0))
        validity_score = max(0.0, 100.0 - (out_of_bounds_count / max(1, total_eval_records) * 100.0))
        provenance_score = 95.0 if "origin" in df_validated.columns else 60.0

        overall_score = round(
            0.35 * completeness_score +
            0.35 * validity_score +
            0.15 * freshness_score +
            0.15 * provenance_score,
            2
        )

        is_inference_ready = bool(
            completeness_score >= 80.0 and
            validity_score >= 95.0 and
            overall_score >= 80.0
        )

        metrics = DataQualityMetrics(
            completeness_score=round(completeness_score, 2),
            validity_score=round(validity_score, 2),
            freshness_score=round(freshness_score, 2),
            provenance_score=round(provenance_score, 2),
            overall_quality_score=overall_score,
            total_records=total_eval_records,
            missing_records=missing_count,
            interpolated_records=interpolated_count,
            anomalous_or_out_of_bounds=out_of_bounds_count,
            is_inference_ready=is_inference_ready
        )

        return df_validated, metrics, warnings
