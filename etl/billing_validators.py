import math
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List


class BaseRecordValidator(ABC):
    @abstractmethod
    def validate(self, row: Dict[str, Any]) -> List[str]:
        raise NotImplementedError


class ClaimRecordValidator(BaseRecordValidator):
    _NUMERIC_FIELDS = (
        "charge_amount",
        "insurance_due",
        "patient_responsibility",
        "insurance_paid",
        "patient_paid",
        "remaining_balance",
    )

    def validate(self, row: Dict[str, Any]) -> List[str]:
        errors: List[str] = []

        if not row.get("patient_id"):
            errors.append("Missing required patient identifier (patient_id/member_id).")

        source_schema = row.get("source_schema")
        if source_schema == "schema_rmg" and not row.get("claim_lifecycle_id"):
            errors.append("Missing required tracking ID: claim_lifecycle_id.")
        elif source_schema == "schema_svp" and not row.get("claim_tracking_id"):
            errors.append("Missing required tracking ID: claim_tracking_id.")

        if not self._is_valid_date(row.get("date_of_birth")):
            errors.append("Invalid date_of_birth format or impossible date (expected YYYY-MM-DD).")
        if not self._is_valid_date(row.get("service_date")):
            errors.append("Invalid service_date format or impossible date (expected YYYY-MM-DD).")

        for field in self._NUMERIC_FIELDS:
            if not self._is_number(row.get(field)):
                errors.append(f"Invalid numeric field type: {field}.")

        charge_amount = row.get("charge_amount")
        insurance_due = row.get("insurance_due")
        patient_due = row.get("patient_responsibility")
        insurance_paid = row.get("insurance_paid")
        remaining_balance = row.get("remaining_balance")

        if self._is_number(charge_amount) and charge_amount < 0:
            errors.append("Inconsistent financial value: charge_amount is negative.")
        if self._is_number(insurance_due) and insurance_due < 0:
            errors.append("Inconsistent financial value: insurance_due is negative.")
        if self._is_number(patient_due) and patient_due < 0:
            errors.append("Inconsistent financial value: patient_responsibility is negative.")
        if self._is_number(insurance_due) and self._is_number(insurance_paid) and insurance_paid > insurance_due:
            errors.append("Inconsistent financial value: insurance_paid exceeds insurance_due.")

        if row.get("payment_status") == "Complete" and self._is_number(remaining_balance) and remaining_balance > 0:
            errors.append("Status/balance mismatch: payment_status is Complete while remaining_balance is positive.")

        return errors

    @staticmethod
    def _is_number(value: Any) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    @staticmethod
    def _is_valid_date(value: Any) -> bool:
        if not isinstance(value, str):
            return False
        try:
            datetime.strptime(value, "%Y-%m-%d")
            return True
        except ValueError:
            return False


DEFAULT_RECORD_VALIDATOR = ClaimRecordValidator()
