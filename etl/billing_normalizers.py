import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List


class BaseClaimNormalizer(ABC):
    source_schema: str

    @abstractmethod
    def can_handle(self, data: Dict[str, Any]) -> bool:
        raise NotImplementedError

    @abstractmethod
    def normalize_rows(self, data: Dict[str, Any], source_file: str, load_order: int) -> List[Dict[str, Any]]:
        raise NotImplementedError


class SchemaRmgNormalizer(BaseClaimNormalizer):
    source_schema = "schema_rmg"

    def can_handle(self, data: Dict[str, Any]) -> bool:
        return "billing_entries" in data

    def normalize_rows(self, data: Dict[str, Any], source_file: str, load_order: int) -> List[Dict[str, Any]]:
        provider = data.get("provider", {})
        rows: List[Dict[str, Any]] = []
        for entry in data.get("billing_entries", []):
            rows.append(
                {
                    "source_file": source_file,
                    "source_schema": self.source_schema,
                    "load_order": load_order,
                    "provider_id": provider.get("provider_id"),
                    "provider_name": provider.get("name"),
                    "provider_type": provider.get("type"),
                    "provider_address": provider.get("address"),
                    "provider_phone": provider.get("phone"),
                    "record_id": entry.get("entry_id"),
                    "claim_lifecycle_id": entry.get("claim_lifecycle_id"),
                    "claim_tracking_id": None,
                    "patient_id": entry.get("patient_id"),
                    "patient_name": entry.get("patient_name"),
                    "date_of_birth": entry.get("date_of_birth"),
                    "service_date": entry.get("service_date"),
                    "department": entry.get("department"),
                    "service_description": entry.get("service_description"),
                    "cpt_code": entry.get("cpt_code"),
                    "icd10_code": entry.get("icd10_code"),
                    "insurance_provider": entry.get("insurance_provider"),
                    "charge_amount": entry.get("charge_amount"),
                    "insurance_due": entry.get("insurance_due"),
                    "patient_responsibility": entry.get("patient_responsibility"),
                    "insurance_paid": entry.get("insurance_paid"),
                    "patient_paid": entry.get("patient_paid"),
                    "remaining_balance": entry.get("remaining_balance"),
                    "payment_status": entry.get("payment_status"),
                }
            )
        return rows


class SchemaSvpNormalizer(BaseClaimNormalizer):
    source_schema = "schema_svp"

    def can_handle(self, data: Dict[str, Any]) -> bool:
        return "claims_payload" in data

    def normalize_rows(self, data: Dict[str, Any], source_file: str, load_order: int) -> List[Dict[str, Any]]:
        provider = data.get("provider_profile", {})
        rows: List[Dict[str, Any]] = []
        for entry in data.get("claims_payload", []):
            rows.append(
                {
                    "source_file": source_file,
                    "source_schema": self.source_schema,
                    "load_order": load_order,
                    "provider_id": provider.get("provider_uid"),
                    "provider_name": provider.get("medical_group_name"),
                    "provider_type": provider.get("facility_type"),
                    "provider_address": provider.get("mailing_address"),
                    "provider_phone": provider.get("contact_number"),
                    "record_id": entry.get("claim_entry_id"),
                    "claim_lifecycle_id": None,
                    "claim_tracking_id": entry.get("claim_tracking_id"),
                    "patient_id": entry.get("member_id"),
                    "patient_name": entry.get("member_full_name"),
                    "date_of_birth": entry.get("dob"),
                    "service_date": entry.get("visit_on"),
                    "department": entry.get("clinic_area"),
                    "service_description": entry.get("service_item_desc"),
                    "cpt_code": entry.get("proc_code_cpt"),
                    "icd10_code": entry.get("dx_code_icd10"),
                    "insurance_provider": entry.get("payer_name"),
                    "charge_amount": entry.get("billed_amt"),
                    "insurance_due": entry.get("insurer_due_amt"),
                    "patient_responsibility": entry.get("member_due_amt"),
                    "insurance_paid": entry.get("insurer_paid_amt"),
                    "patient_paid": entry.get("member_paid_amt"),
                    "remaining_balance": entry.get("open_balance_amt"),
                    "payment_status": entry.get("claim_state"),
                }
            )
        return rows


class ClaimNormalizerRegistry:
    def __init__(self, normalizers: List[BaseClaimNormalizer]) -> None:
        self.normalizers = normalizers

    def normalize_file_rows(self, source_path: Path, load_order: int) -> List[Dict[str, Any]]:
        try:
            data = json.loads(source_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON in input file {source_path.name}: {exc}") from exc
        for normalizer in self.normalizers:
            if normalizer.can_handle(data):
                return normalizer.normalize_rows(data, source_path.name, load_order)
        raise ValueError(f"Unsupported schema in input file: {source_path.name}")


DEFAULT_NORMALIZER_REGISTRY = ClaimNormalizerRegistry(
    normalizers=[SchemaRmgNormalizer(), SchemaSvpNormalizer()]
)
