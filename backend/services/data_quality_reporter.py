"""
Automated Data Quality Reporter for BigBachat.
Generates comprehensive JSON and Markdown audit reports for ingested datasets,
documenting dimensional integrity, completeness, interpolation, and model-readiness.
"""

import os
import json
from typing import Dict, Any, List
from datetime import datetime, timezone
import pandas as pd
from schemas.canonical_data import DataQualityMetrics, DatasetProvenanceRecord


class DataQualityReporter:
    """Generates data quality audits for regulatory compliance, engineering reviews, and release gates."""

    @staticmethod
    def generate_report(
        metrics: DataQualityMetrics,
        provenance: DatasetProvenanceRecord,
        output_json_path: str = "data/data_quality_report.json",
        output_md_path: str = "docs/data_quality_report.md"
    ) -> Dict[str, Any]:
        """Generate and save audit reports in JSON and Markdown formats."""
        os.makedirs(os.path.dirname(output_json_path), exist_ok=True)
        os.makedirs(os.path.dirname(output_md_path), exist_ok=True)

        report_data = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "dataset_version": provenance.dataset_version,
            "source_name": provenance.source_name,
            "sha256_hash": provenance.sha256_hash,
            "total_records": metrics.total_records,
            "date_range": {
                "start": provenance.date_range_start,
                "end": provenance.date_range_end
            },
            "quality_scores": {
                "completeness": metrics.completeness_score,
                "validity": metrics.validity_score,
                "freshness": metrics.freshness_score,
                "provenance": metrics.provenance_score,
                "overall_quality_index": metrics.overall_quality_score
            },
            "breakdown": {
                "missing_records": metrics.missing_records,
                "interpolated_records": metrics.interpolated_records,
                "anomalous_or_clipped": metrics.anomalous_or_out_of_bounds
            },
            "scaling_specification": {
                "formula": provenance.scaling_formula,
                "energy_unit": "kWh (meter level), MWh (feeder level)",
                "power_unit": "kW (meter level), MW (feeder level)"
            },
            "inference_ready": metrics.is_inference_ready
        }

        # 1. Write JSON report
        with open(output_json_path, "w") as f:
            json.dump(report_data, f, indent=2)

        # 2. Write Markdown report
        md_content = f"""# 📋 BigBachat Automated Data Quality & Provenance Audit Report

**Generated At:** `{report_data['generated_at']}`  
**Dataset Version:** `{provenance.dataset_version}`  
**Source:** `{provenance.source_name}`  
**SHA-256 Checksum:** `{provenance.sha256_hash}`  

---

## 1. Executive Quality Summary

| Metric | Score | Status | Requirement |
|---|:---:|:---:|:---:|
| **Completeness Score** | `{metrics.completeness_score}%` | {'✅ PASS' if metrics.completeness_score >= 80 else '❌ FAIL'} | $\\ge 80\\%$ |
| **Physical Validity Score** | `{metrics.validity_score}%` | {'✅ PASS' if metrics.validity_score >= 95 else '❌ FAIL'} | $\\ge 95\\%$ |
| **Freshness Compliance** | `{metrics.freshness_score}%` | {'✅ PASS' if metrics.freshness_score >= 70 else '⚠️ WARN'} | $\\ge 70\\%$ |
| **Provenance Traceability** | `{metrics.provenance_score}%` | {'✅ PASS' if metrics.provenance_score >= 80 else '❌ FAIL'} | $\\ge 80\\%$ |
| **Composite Quality Index** | **`{metrics.overall_quality_score}/100`** | {'✅ PASS' if metrics.overall_quality_score >= 80 else '❌ FAIL'} | $\\ge 80/100$ |

**ML Inference & Training Gate:** {'🟢 **APPROVED (Inference-Ready)**' if metrics.is_inference_ready else '🔴 **BLOCKED (Requires Remediation)**'}

---

## 2. Dataset Records & Timeline

- **Total Ingested Records:** `{metrics.total_records}`
- **Timeline Coverage:** `{provenance.date_range_start}` to `{provenance.date_range_end}`
- **Detected Missing Gaps:** `{metrics.missing_records}`
- **Interpolated Records (Preserved):** `{metrics.interpolated_records}`
- **Out-of-Bounds Clipped Records:** `{metrics.anomalous_or_out_of_bounds}`

---

## 3. Dimensional Scaling & Provenance

- **Sample Scaling Formula:** `{provenance.scaling_formula}`
- **Physical Dimensions Enforced:**
  - Meter Energy: $\\text{{kWh}}$ over interval $\\Delta t = 1.0\\text{{ h}}$
  - Meter Power: $\\text{{kW}} \\equiv \\text{{kWh}} / 1.0\\text{{ h}}$
  - Feeder Power: $\\text{{MW}} = (\\text{{mean\\_kwh}} \\times M) / 1000 + \\text{{baseload\\_mw}}$
- **Transformations Applied:**
{chr(10).join([f"  1. {t}" for t in provenance.transformations_applied])}
"""
        with open(output_md_path, "w") as f:
            f.write(md_content)

        return report_data
