"""
Dataset Provenance & Versioning Registry for BigBachat.
Tracks dataset versions, cryptographic signatures, lineage transformations,
and distinguishes observed, simulated, interpolated, and derived records.
"""

import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from schemas.canonical_data import DatasetProvenanceRecord, RecordOrigin


class DatasetRegistry:
    """Central registry for dataset lineage, versioning, and reproducibility."""

    def __init__(self, registry_file: str = "data/dataset_registry.json"):
        self.registry_file = registry_file
        os.makedirs(os.path.dirname(self.registry_file), exist_ok=True)
        self.registry: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if os.path.exists(self.registry_file):
            try:
                with open(self.registry_file, "r") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save(self) -> None:
        with open(self.registry_file, "w") as f:
            json.dump(self.registry, f, indent=2, default=str)

    def register_dataset(
        self,
        record: DatasetProvenanceRecord,
        file_path: Optional[str] = None,
        notes: str = ""
    ) -> str:
        """Register a new or updated dataset version."""
        entry = record.model_dump()
        entry["local_path"] = file_path
        entry["notes"] = notes
        entry["registered_at"] = datetime.now(timezone.utc).isoformat()
        
        self.registry[record.dataset_version] = entry
        self._save()
        return record.dataset_version

    def get_dataset(self, version: str) -> Optional[Dict[str, Any]]:
        """Retrieve metadata for a specific dataset version."""
        return self.registry.get(version)

    def list_datasets(self) -> List[Dict[str, Any]]:
        """List all registered dataset versions."""
        return list(self.registry.values())

    def verify_dataset_integrity(self, version: str, current_sha256: str) -> bool:
        """Verify that current file hash matches registered provenance hash."""
        entry = self.get_dataset(version)
        if not entry:
            raise KeyError(f"Dataset version {version} not registered.")
        return entry.get("sha256_hash") == current_sha256

    @staticmethod
    def audit_record_distribution(df_or_records: Any) -> Dict[str, int]:
        """
        Count breakdown of records by origin (OBSERVED, INTERPOLATED, SIMULATED, DERIVED).
        """
        import pandas as pd
        if isinstance(df_or_records, pd.DataFrame):
            if "origin" in df_or_records.columns:
                return df_or_records["origin"].value_counts().to_dict()
            elif "is_interpolated" in df_or_records.columns:
                interp = int(df_or_records["is_interpolated"].sum())
                return {
                    RecordOrigin.OBSERVED.value: len(df_or_records) - interp,
                    RecordOrigin.INTERPOLATED.value: interp
                }
        return {RecordOrigin.OBSERVED.value: len(df_or_records)}
