import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FOLDER = BASE_DIR / "billing_output_files"
CONSOLIDATED_FILE = OUTPUT_FOLDER / "medical_billing_consolidated.json"
OUTPUT_FILE = OUTPUT_FOLDER / "medical_billing_patient_view.json"


def _patient_key(row: Dict[str, Any]) -> Tuple[Any, Any, Any]:
    pid = row.get("patient_id")
    if pid is None:
        return (row.get("internal_billing_id"), None, None)
    return (pid, row.get("patient_name"), row.get("date_of_birth"))


def build_patient_view(
    consolidated_path: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    source = consolidated_path or CONSOLIDATED_FILE
    target = output_path or OUTPUT_FILE
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()

    logger.info("Building patient view from %s", source.name)
    payload = json.loads(source.read_text(encoding="utf-8"))
    rows: List[Dict[str, Any]] = payload.get("consolidated_billing_entries", [])

    claims_by_patient: Dict[Tuple[Any, Any, Any], List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        claims_by_patient[_patient_key(row)].append(
            {
                "internal_billing_id": row.get("internal_billing_id"),
                "claim_lifecycle_id": row.get("claim_lifecycle_id"),
                "record_version": row.get("record_version"),
                "source_schema": row.get("source_schema"),
                "source_file": row.get("source_file"),
                "source_native_id_field": row.get("source_native_id_field"),
                "source_native_id": row.get("source_native_id"),
                "claim_id": row.get("record_id"),
                "service_date": row.get("service_date"),
                "provider_name": row.get("provider_name"),
                "department": row.get("department"),
                "service_description": row.get("service_description"),
                "claim_status": row.get("payment_status"),
                "charge_amount": row.get("charge_amount"),
                "insurance_paid": row.get("insurance_paid"),
                "patient_responsibility": row.get("patient_responsibility"),
            }
        )

    patients = []
    for (patient_id, patient_name, date_of_birth), claims in claims_by_patient.items():
        patients.append(
            {
                "patient_id": patient_id,
                "patient_name": patient_name,
                "date_of_birth": date_of_birth,
                "total_claims": len(claims),
                "claims": sorted(claims, key=lambda c: (c.get("service_date") or "", c.get("claim_id") or "")),
            }
        )

    output = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": str(source),
        "total_patients": len(patients),
        "total_claims": len(rows),
        "patients": sorted(
            patients,
            key=lambda p: ((p.get("patient_name") or ""), (p.get("patient_id") or "")),
        ),
    }

    target.write_text(json.dumps(output, indent=2), encoding="utf-8")
    logger.info("Patient view complete: %d patients, %d claims", len(patients), len(rows))
    return target


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    path = build_patient_view()
    print(f"Wrote patient-driven JSON to: {path}")
