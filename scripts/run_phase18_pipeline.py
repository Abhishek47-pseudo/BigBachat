"""
Full Phase 18 Pipeline Execution Script for BigBachat.
Runs ingestion, validation, provenance tracking, multi-region synthesis, and report generation.
"""

import os
import sys
import pandas as pd

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath("backend"))

from schemas.canonical_data import DatasetProvenanceRecord
from validation.unit_validation import UnitValidator
from validation.data_quality import DataQualityEngine
from services.ingestion_service import IngestionService
from services.dataset_registry import DatasetRegistry
from services.multi_region_service import MultiRegionService
from services.data_quality_reporter import DataQualityReporter


def main():
    print("=" * 60)
    print("Executing BigBachat Phase 18: Data Integrity & Pipeline Reliability")
    print("=" * 60)

    # 1. Initialize services
    ingestion = IngestionService(snapshot_dir="data/snapshots")
    registry = DatasetRegistry(registry_file="data/dataset_registry.json")
    
    # 2. Ingest and validate original Mathura CEEW dataset
    raw_path = "plots/india/hourly_mathura2019.csv"
    if not os.path.exists(raw_path):
        print(f"Raw CEEW file not found at {raw_path}. Falling back to data/cleaned_hourly_demand.csv")
        raw_path = "data/cleaned_hourly_demand.csv"

    print(f"\n[Step 1] Ingesting & Auditing Dataset: {raw_path}")
    validated_df, provenance, quality_report = ingestion.ingest_csv(
        filepath=raw_path,
        region="Mathura",
        feeder_customer_count=14500.0,
        baseload_mw=1200.0
    )

    # Save cleaned canonical output
    canonical_output_path = "data/cleaned_hourly_demand.csv"
    validated_df.to_csv(canonical_output_path, index=False)
    print(f"Saved canonical dataset to: {canonical_output_path} ({len(validated_df)} records)")

    # 3. Register dataset in Dataset Registry
    version_id = registry.register_dataset(
        record=provenance,
        file_path=canonical_output_path,
        notes="Phase 18 canonical validated dataset with explicit kWh/MW feeder scaling"
    )
    print(f"[Step 2] Registered dataset in provenance registry under version: {version_id}")

    # 4. Multi-Region Expansion
    print("\n[Step 3] Multi-Region Dataset Expansion & Covariates Enrichment")
    os.makedirs("data/regional", exist_ok=True)
    
    regional_dfs = []
    # Enrich Mathura with covariates
    mathura_enriched = MultiRegionService.enrich_with_covariates(validated_df, region="Mathura")
    regional_dfs.append(mathura_enriched)
    mathura_enriched.to_csv("data/regional/demand_mathura.csv", index=False)

    for region in ["Delhi", "Mumbai", "Bengaluru"]:
        reg_df = MultiRegionService.generate_regional_synthetic_series(region=region, periods=168)
        reg_path = f"data/regional/demand_{region.lower()}.csv"
        reg_df.to_csv(reg_path, index=False)
        regional_dfs.append(reg_df)
        print(f"Generated regional demand profile for {region}: {reg_path} ({len(reg_df)} records)")

    combined_regional = pd.concat(regional_dfs, ignore_index=True)
    combined_regional.to_csv("data/regional/multi_region_demand.csv", index=False)
    print(f"Saved unified multi-region dataset to data/regional/multi_region_demand.csv ({len(combined_regional)} records)")

    # 5. Generate Automated Quality Audit Reports
    print("\n[Step 4] Generating Automated Data Quality Audit Report")
    metrics_obj = quality_report["metrics"]
    from schemas.canonical_data import DataQualityMetrics
    metrics = DataQualityMetrics(**metrics_obj)
    
    report_dict = DataQualityReporter.generate_report(
        metrics=metrics,
        provenance=provenance,
        output_json_path="data/data_quality_report.json",
        output_md_path="docs/data_quality_report.md"
    )

    print(f"Data Quality Report successfully generated:")
    print(f"  - Overall Quality Score: {report_dict['quality_scores']['overall_quality_index']}/100")
    print(f"  - Completeness: {report_dict['quality_scores']['completeness']}%")
    print(f"  - Physical Validity: {report_dict['quality_scores']['validity']}%")
    print(f"  - Inference Ready: {report_dict['inference_ready']}")
    print(f"  - Saved JSON: data/data_quality_report.json")
    print(f"  - Saved Markdown: docs/data_quality_report.md")

    print("\n" + "=" * 60)
    print("Phase 18 Pipeline Execution Successfully Completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
