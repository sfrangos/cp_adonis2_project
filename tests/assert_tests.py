import shutil
from pathlib import Path

import etl.etl_merge_medical_billing as etl_merge
from etl.billing_validators import DEFAULT_RECORD_VALIDATOR


def _sample_valid_row() -> dict:
    return {
        "source_schema": "schema_rmg",
        "provider_id": "NPI-1376592048",
        "record_id": "RMG-0001",
        "claim_lifecycle_id": "CLM-LIFE-NPI-1376592048-RMG-0001",
        "claim_tracking_id": None,
        "patient_id": "PT-1001",
        "patient_name": "James Carter",
        "date_of_birth": "1984-03-12",
        "service_date": "2026-04-01",
        "department": "Family Medicine",
        "service_description": "Follow-up visit",
        "cpt_code": "99213",
        "icd10_code": "I10",
        "insurance_provider": "BlueCross BlueShield",
        "charge_amount": 175.0,
        "insurance_due": 130.0,
        "patient_responsibility": 45.0,
        "insurance_paid": 0.0,
        "patient_paid": 0.0,
        "remaining_balance": 175.0,
        "payment_status": "Pending",
    }


def test_validator_accepts_valid_row() -> None:
    errors = DEFAULT_RECORD_VALIDATOR.validate(_sample_valid_row())
    assert errors == [], f"Expected no errors, got: {errors}"


def test_validator_rejects_missing_id_and_bad_date() -> None:
    row = _sample_valid_row()
    row["patient_id"] = None
    row["date_of_birth"] = "04/31/1989"
    errors = DEFAULT_RECORD_VALIDATOR.validate(row)
    assert any("patient identifier" in err for err in errors), errors
    assert any("date_of_birth" in err for err in errors), errors


def test_validator_rejects_numeric_type_mismatch() -> None:
    row = _sample_valid_row()
    row["charge_amount"] = "not-a-number"
    errors = DEFAULT_RECORD_VALIDATOR.validate(row)
    assert any("charge_amount" in err for err in errors), errors


def test_default_input_files_skips_processed() -> None:
    temp_dir = Path(__file__).resolve().parent / "_tmp_assert_inputs"
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    try:
        (temp_dir / "a.json").write_text("{}", encoding="utf-8")
        (temp_dir / "b.json.processed").write_text("{}", encoding="utf-8")
        (temp_dir / "c.txt").write_text("x", encoding="utf-8")
        (temp_dir / "d.json").write_text("{}", encoding="utf-8")

        files = etl_merge._default_input_files(input_folder=temp_dir)
        assert files == ["a.json", "d.json"], files
    finally:
        if temp_dir.exists():
            shutil.rmtree(temp_dir)


def test_lifecycle_dedupe_key_prefers_lifecycle_id() -> None:
    row = _sample_valid_row()
    key = etl_merge._lifecycle_dedupe_key(row)
    assert key == ("claim_lifecycle_id", "CLM-LIFE-NPI-1376592048-RMG-0001"), key


def run_all_assert_tests() -> None:
    test_validator_accepts_valid_row()
    test_validator_rejects_missing_id_and_bad_date()
    test_validator_rejects_numeric_type_mismatch()
    test_default_input_files_skips_processed()
    test_lifecycle_dedupe_key_prefers_lifecycle_id()
    print("All assert tests passed.")


if __name__ == "__main__":
    run_all_assert_tests()
