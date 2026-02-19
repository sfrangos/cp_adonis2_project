import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from etl.billing_normalizers import DEFAULT_NORMALIZER_REGISTRY
from etl.billing_validators import DEFAULT_RECORD_VALIDATOR

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FOLDER = BASE_DIR / "billing_input_files"
OUTPUT_FOLDER = BASE_DIR / "billing_output_files"
OUTPUT_FILE = OUTPUT_FOLDER / "medical_billing_consolidated.json"
ERROR_FILE = OUTPUT_FOLDER / "medical_billing_erroneous.json"


def _default_input_files(input_folder: Path | None = None) -> List[str]:
    folder = input_folder or INPUT_FOLDER
    candidates = []
    for path in folder.iterdir():
        if not path.is_file():
            continue
        if path.name.endswith(".processed"):
            continue
        if path.suffix.lower() != ".json":
            continue
        candidates.append(path.name)
    return sorted(candidates)


def _mark_file_processed(source_path: Path) -> Path:
    processed_path = source_path.with_name(f"{source_path.name}.processed")
    if processed_path.exists():
        processed_path.unlink()
    source_path.rename(processed_path)
    return processed_path


def _source_id_field_name(source_schema: str) -> str:
    if source_schema == "schema_svp":
        return "claim_entry_id"
    return "entry_id"


def _compute_internal_billing_id(row: Dict[str, Any]) -> str:
    key_parts = (
        str(row.get("source_schema") or ""),
        str(row.get("provider_id") or ""),
        str(row.get("record_id") or ""),
    )
    digest = hashlib.sha256("|".join(key_parts).encode("utf-8")).hexdigest()[:20]
    return f"mbid_{digest}"


def _enrich_row(row: Dict[str, Any]) -> Dict[str, Any]:
    enriched = dict(row)
    enriched["source_native_id_field"] = _source_id_field_name(enriched["source_schema"])
    enriched["source_native_id"] = enriched.get("record_id")
    enriched["internal_billing_id"] = _compute_internal_billing_id(enriched)
    enriched["record_version"] = 1
    return enriched


def _lifecycle_dedupe_key(row: Dict[str, Any]) -> Tuple[Any, ...]:
    if row.get("claim_lifecycle_id"):
        return ("claim_lifecycle_id", row["claim_lifecycle_id"])
    if row.get("claim_tracking_id"):
        return ("claim_tracking_id", row["claim_tracking_id"])
    return ("fallback", row.get("source_schema"), row.get("provider_id"), row.get("record_id"))


def build_fresh_consolidated(
    input_files: List[str] | None = None,
    output_path: Path | None = None,
    error_output_path: Path | None = None,
) -> Path:
    files = input_files or _default_input_files()
    if not files:
        raise ValueError(f"No JSON input files found in: {INPUT_FOLDER}")
    target = output_path or OUTPUT_FILE
    error_target = error_output_path or ERROR_FILE
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    if error_target.exists():
        error_target.unlink()

    logger.info("Processing %d input file(s)", len(files))

    merged_rows: List[Dict[str, Any]] = []
    index_by_key: Dict[Tuple[Any, ...], int] = {}
    input_stats: List[Dict[str, Any]] = []
    replacements = 0
    erroneous_entries: List[Dict[str, Any]] = []

    for load_order, filename in enumerate(files, start=1):
        source_path = INPUT_FOLDER / filename
        if not source_path.exists():
            raise FileNotFoundError(f"Input file not found: {source_path}")

        normalized_rows = [
            _enrich_row(row)
            for row in DEFAULT_NORMALIZER_REGISTRY.normalize_file_rows(source_path, load_order)
        ]
        valid_rows: List[Dict[str, Any]] = []
        for row in normalized_rows:
            row_errors = DEFAULT_RECORD_VALIDATOR.validate(row)
            if row_errors:
                erroneous_entries.append(
                    {
                        "source_file": filename,
                        "source_schema": row.get("source_schema"),
                        "record_id": row.get("record_id"),
                        "claim_lifecycle_id": row.get("claim_lifecycle_id"),
                        "claim_tracking_id": row.get("claim_tracking_id"),
                        "errors": row_errors,
                        "record": dict(row),
                    }
                )
            else:
                valid_rows.append(row)

        before_count = len(merged_rows)

        for row in valid_rows:
            key = _lifecycle_dedupe_key(row)
            if key in index_by_key:
                merged_rows[index_by_key[key]] = row
                replacements += 1
            else:
                index_by_key[key] = len(merged_rows)
                merged_rows.append(row)

        input_stats.append(
            {
                "load_order": load_order,
                "source_file": filename,
                "records_read": len(normalized_rows),
                "records_valid": len(valid_rows),
                "records_erroneous": len(normalized_rows) - len(valid_rows),
                "records_after_file": len(merged_rows),
                "new_or_replaced_from_file": len(merged_rows) - before_count,
            }
        )
        processed_path = _mark_file_processed(source_path)
        input_stats[-1]["processed_file"] = processed_path.name
        logger.info(
            "Processed %s: %d valid, %d erroneous",
            filename, len(valid_rows), len(normalized_rows) - len(valid_rows),
        )

    output_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "etl_summary": {
            "loaded_sequentially": True,
            "input_file_sequence": files,
            "input_stats": input_stats,
            "dedupe_rule": "latest file wins by claim_lifecycle_id or claim_tracking_id",
            "total_records_loaded": len(merged_rows),
            "replacements_applied": replacements,
            "erroneous_records_filtered": len(erroneous_entries),
            "target_schema_version": "2.0",
        },
        "consolidated_billing_entries": merged_rows,
    }
    target.write_text(json.dumps(output_payload, indent=2), encoding="utf-8")

    error_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_folder": str(INPUT_FOLDER),
        "total_erroneous_records": len(erroneous_entries),
        "erroneous_records": erroneous_entries,
    }
    error_target.write_text(json.dumps(error_payload, indent=2), encoding="utf-8")

    logger.info(
        "ETL complete: %d consolidated, %d erroneous, %d dedup replacements",
        len(merged_rows), len(erroneous_entries), replacements,
    )
    return target


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    out = build_fresh_consolidated()
    print(f"ETL complete. Wrote consolidated output to: {out}")
