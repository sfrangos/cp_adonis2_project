import logging

from etl.build_patient_claims_view import build_patient_view
from etl.etl_merge_medical_billing import ERROR_FILE, build_fresh_consolidated

logger = logging.getLogger(__name__)


def run_pipeline() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(name)s  %(levelname)s  %(message)s",
    )
    logger.info("Pipeline started")
    consolidated_path = build_fresh_consolidated()
    patient_view_path = build_patient_view()
    logger.info("Pipeline complete")
    logger.info("Consolidated output: %s", consolidated_path)
    logger.info("Erroneous output: %s", ERROR_FILE)
    logger.info("Patient view output: %s", patient_view_path)


if __name__ == "__main__":
    run_pipeline()
