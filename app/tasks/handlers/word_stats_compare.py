import json
from json import JSONDecodeError
from uuid import UUID

from app.models.job import JobDB, JobStatus, JobType
from app.tasks.exceptions import PermanentJobError


def extract_word_stats_compare_params(payload: dict | None) -> tuple[UUID, UUID]:
    if payload is None:
        raise PermanentJobError("WORD_STATS_COMPARE requires payload")

    left_job_id = _extract_uuid(payload=payload, field_name="left_job_id")
    right_job_id = _extract_uuid(payload=payload, field_name="right_job_id")

    if left_job_id == right_job_id:
        raise PermanentJobError("WORD_STATS_COMPARE requires different left_job_id and right_job_id")

    return left_job_id, right_job_id


def validate_word_stats_source_job(job: JobDB | None, side_name: str) -> tuple[str, set[str]]:
    if job is None:
        raise PermanentJobError(f"{side_name} source job not found")
    if job.job_type != JobType.WORD_STATS.value:
        raise PermanentJobError(f"{side_name} source job must have type WORD_STATS")
    if job.status != JobStatus.DONE:
        raise PermanentJobError(f"{side_name} source job must have status DONE")
    if job.result is None:
        raise PermanentJobError(f"{side_name} source job has empty result")

    try:
        parsed_result = json.loads(job.result)
    except JSONDecodeError as exc:
        raise PermanentJobError(f"{side_name} source job result must be a dict") from exc

    if not isinstance(parsed_result, dict):
        raise PermanentJobError(f"{side_name} source job result must be a dict")

    top_words = parsed_result.get("top_words")
    if not isinstance(top_words, dict):
        raise PermanentJobError(f"{side_name} source job result.top_words must be a dict")

    url = parsed_result.get("url")
    if not isinstance(url, str) or not url.strip():
        raise PermanentJobError(f"{side_name} source job result.url must be a non-empty string")

    if not all(isinstance(word, str) for word in top_words.keys()):
        raise PermanentJobError(f"{side_name} source job result.top_words keys must be strings")

    return url, set(top_words.keys())


def compare_word_stats_results(
    left_job_id: UUID,
    right_job_id: UUID,
    left_url: str,
    right_url: str,
    left_words: set[str],
    right_words: set[str],
) -> dict:
    common_words = sorted(left_words & right_words)
    left_only = sorted(left_words - right_words)
    right_only = sorted(right_words - left_words)

    return {
        "left_job_id": str(left_job_id),
        "right_job_id": str(right_job_id),
        "left_url": left_url,
        "right_url": right_url,
        "common_words": common_words,
        "left_only": left_only,
        "right_only": right_only,
    }


def _extract_uuid(payload: dict, field_name: str) -> UUID:
    raw_value = payload.get(field_name)
    if raw_value is None:
        raise PermanentJobError(f"WORD_STATS_COMPARE requires payload.{field_name}")

    try:
        return UUID(str(raw_value))
    except (ValueError, TypeError) as exc:
        raise PermanentJobError(
            f"WORD_STATS_COMPARE requires payload.{field_name} as UUID"
        ) from exc
