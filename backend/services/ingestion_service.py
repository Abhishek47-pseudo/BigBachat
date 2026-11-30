"""
Automated Data Ingestion Service for BigBachat.
Supports batch and streaming ingestion across CSV, JSON, and REST payloads,
with snapshotting, deduplication, incremental ingestion, and retry mechanisms.
"""

import os
import json
import hashlib
import time
from typing import List, Dict, Any, Optional, Tuple, Callable
from datetime import datetime, timezone
import pandas as pd
from schemas.canonical_data import (
    CanonicalMeterReading,
    CanonicalHourlyDemand,
    RecordOrigin,
    IngestionStatus,
    DatasetProvenanceRecord
)
from validation.unit_validation import UnitValidator
from validation.data_quality import DataQualityEngine


class IngestionService:
    """Orchestrates secure, reliable, and reproducible electricity data ingestion."""

    def __init__(self, snapshot_dir: str = "data/snapshots"):
        self.snapshot_dir = snapshot_dir
        os.makedirs(self.snapshot_dir, exist_ok=True)
        self.quality_engine = DataQualityEngine()

    @staticmethod
    def compute_sha256(content_bytes: bytes) -> str:
        """Compute SHA-256 checksum for audit and provenance."""
        return hashlib.sha256(content_bytes).hexdigest()

    def save_snapshot(self, data_bytes: bytes, filename_prefix: str) -> str:
        """Persist immutable raw snapshot with timestamp and return snapshot path."""
        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        snapshot_filename = f"{filename_prefix}_{timestamp_str}.snapshot"
        snapshot_path = os.path.join(self.snapshot_dir, snapshot_filename)
        with open(snapshot_path, "wb") as f:
            f.write(data_bytes)
        return snapshot_path

    def ingest_csv(
        self,
        filepath: str,
        region: str = "Mathura",
        feeder_customer_count: float = 14500.0,
        baseload_mw: float = 1200.0
    ) -> Tuple[pd.DataFrame, DatasetProvenanceRecord, Dict[str, Any]]:
        """
        Ingest and validate CSV file (e.g. CEEW format or standard demand format).
        Returns:
            (canonical_hourly_df, provenance_record, quality_report_dict)
        """
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"File not found: {filepath}")

        with open(filepath, "rb") as f:
            raw_bytes = f.read()

        sha256 = self.compute_sha256(raw_bytes)
        snapshot_path = self.save_snapshot(raw_bytes, f"csv_{region.lower()}")

        df = pd.read_csv(filepath)

        # Handle different column conventions
        if "h" in df.columns and "sum" in df.columns:
            # CEEW format
            df["timestamp"] = pd.to_datetime(df["h"])
            grouped = df.groupby("timestamp").agg(
                mean_kwh=("sum", "mean"),
                total_kwh=("sum", "sum"),
                active_meters=("meter", "nunique")
            ).reset_index()
        elif "timestamp" in df.columns and "kwh" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            grouped = df.groupby("timestamp").agg(
                mean_kwh=("kwh", "mean"),
                total_kwh=("kwh", "sum"),
                active_meters=("meter_id", "nunique" if "meter_id" in df.columns else lambda x: 1)
            ).reset_index()
        elif "timestamp" in df.columns and "mean_kwh" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            grouped = df.copy()
            if "total_kwh" not in grouped.columns:
                grouped["total_kwh"] = grouped["mean_kwh"]
            if "active_meters" not in grouped.columns:
                grouped["active_meters"] = 1
        else:
            raise ValueError(f"Unrecognized CSV column schema in {filepath}: {list(df.columns)}")

        # Validate through Data Quality Engine
        validated_df, metrics, warnings = self.quality_engine.validate_dataframe(
            grouped, timestamp_col="timestamp", value_col="mean_kwh", is_meter_level=True
        )

        # Scale to feeder power demand deterministically
        feeder_powers = []
        feeder_energies = []
        for val in validated_df["mean_kwh"]:
            energy_mwh, power_mw = UnitValidator.sample_to_feeder_demand(
                mean_household_kwh=val,
                feeder_customer_count=feeder_customer_count,
                interval_hours=1.0,
                baseload_mw=baseload_mw
            )
            feeder_energies.append(energy_mwh)
            feeder_powers.append(power_mw)

        validated_df["demand_mw"] = feeder_powers
        validated_df["demand_kwh"] = validated_df["mean_kwh"]
        validated_df["feeder_scaling_factor"] = feeder_customer_count
        validated_df["region"] = region

        # Build provenance record
        provenance = DatasetProvenanceRecord(
            dataset_version="v1.0.0-phase18-canonical",
            source_name=f"CEEW Smart Meter - {region}",
            source_file_or_uri=filepath,
            sha256_hash=sha256,
            ingested_at=datetime.now(timezone.utc),
            transformations_applied=[
                "CEEW interval aggregation to 1-hour uniform steps",
                "Cadence continuity reindex and time interpolation",
                f"Feeder demand transformation (customers={feeder_customer_count}, baseload={baseload_mw}MW)",
                "Physical plausibility bounds clipping"
            ],
            total_rows=len(validated_df),
            date_range_start=str(validated_df["timestamp"].min()),
            date_range_end=str(validated_df["timestamp"].max()),
            scaling_formula=f"demand_mw = ((mean_kwh * {feeder_customer_count}) / 1000.0) + {baseload_mw}"
        )

        quality_report = {
            "metrics": metrics.model_dump(),
            "warnings": warnings,
            "snapshot_path": snapshot_path,
            "status": IngestionStatus.SUCCESS.value
        }

        return validated_df, provenance, quality_report

    def ingest_with_retry(
        self,
        ingest_func: Callable[[], Any],
        max_retries: int = 3,
        backoff_seconds: float = 0.5
    ) -> Any:
        """Execute ingestion callable with exponential backoff on transient errors."""
        last_error = None
        for attempt in range(1, max_retries + 1):
            try:
                return ingest_func()
            except Exception as e:
                last_error = e
                if attempt < max_retries:
                    sleep_time = backoff_seconds * (2 ** (attempt - 1))
                    time.sleep(sleep_time)
        raise RuntimeError(f"Ingestion failed after {max_retries} attempts: {last_error}")

    def ingest_json_records(
        self,
        records: List[Dict[str, Any]],
        region: str = "Mathura"
    ) -> Tuple[List[CanonicalMeterReading], Dict[str, Any]]:
        """Ingest streaming meter readings from JSON or REST API payload."""
        canonical_readings = []
        errors = []
        for idx, rec in enumerate(records):
            try:
                parsed = CanonicalMeterReading(**rec)
                canonical_readings.append(parsed)
            except Exception as e:
                errors.append(f"Record {idx}: {str(e)}")

        report = {
            "total_received": len(records),
            "successfully_parsed": len(canonical_readings),
            "parse_errors": errors,
            "status": IngestionStatus.SUCCESS.value if not errors else (
                IngestionStatus.PARTIAL.value if canonical_readings else IngestionStatus.FAILED.value
            )
        }
        return canonical_readings, report
