"""Live inference jobs (explicit submission, bounded queue, honest progress)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, status

from cqdp.api.dependencies import Studio, StudioDep
from cqdp.api.errors import InvalidInputError
from cqdp.api.schemas.requests import CompareRequest, GenerateRequest
from cqdp.api.services.jobs import Job
from cqdp.hashing import hash_json

router = APIRouter(prefix="/api", tags=["inference"])


def _check_limits(studio: Studio, question: str, max_new_tokens: int) -> str:
    text = question.strip()
    if not text:
        raise InvalidInputError("the question is empty")
    if len(text) > studio.settings.max_question_chars:
        raise InvalidInputError(
            f"the question is longer than {studio.settings.max_question_chars} characters"
        )
    if max_new_tokens > studio.settings.max_new_tokens_limit:
        raise InvalidInputError(
            f"max_new_tokens is limited to {studio.settings.max_new_tokens_limit} in the Studio"
        )
    return text


def _check_budget(studio: Studio, total: int, confirmed: bool) -> None:
    if total > studio.settings.max_generations_per_job:
        raise InvalidInputError(
            f"this request needs {total} generations; the limit is "
            f"{studio.settings.max_generations_per_job} per job"
        )
    if total > studio.settings.confirm_generations_above and not confirmed:
        raise InvalidInputError(
            f"this request needs {total} CPU generations; confirm it explicitly "
            "(confirm_expensive=true)",
            detail={"generations": total, "requires_confirmation": True},
        )


@router.get("/inference/status", summary="Live model state (verified files, loaded or not)")
def inference_status(studio: StudioDep) -> dict[str, Any]:
    _ = studio.live
    settings = studio.settings
    return {
        "model": studio.models.status(check=True),
        "jobs_active": studio.jobs.busy(),
        "limits": {
            "max_question_chars": settings.max_question_chars,
            "max_new_tokens": settings.max_new_tokens_limit,
            "confirm_generations_above": settings.confirm_generations_above,
            "max_generations_per_job": settings.max_generations_per_job,
        },
    }


@router.post(
    "/inference/generate",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue one live generation (one action, all of its samples)",
)
def generate(body: GenerateRequest, studio: StudioDep) -> dict[str, Any]:
    live = studio.live
    question = _check_limits(studio, body.question, body.max_new_tokens)
    custom = body.custom.model_dump() if body.custom else None
    total = live.samples_for(body.action_id, custom)
    _check_budget(studio, total, body.confirm_expensive)
    request = body.model_dump()
    request["question"] = question
    fingerprint = hash_json(
        {"kind": "generate", **{k: v for k, v in request.items() if k != "confirm_expensive"}}
    )

    def run(job: Job) -> dict[str, Any]:
        result = live.answer(
            job,
            question,
            body.action_id if custom is None else None,
            custom=custom,
            seed=body.seed,
            replicate=body.replicate,
            max_new_tokens=body.max_new_tokens,
            use_cache=body.use_cache,
        )
        output: dict[str, Any] = {"kind": "generate", "question": question, "answers": [result]}
        job.result = output
        live.persist(job)
        return output

    label = "custom" if custom else body.action_id
    job, dedup = studio.jobs.submit(
        "generate", fingerprint, {"question": question, "actions": [label]}, total, run
    )
    return {**job.public(position=studio.jobs.position(job)), "deduplicated": dedup}


@router.post(
    "/inference/compare",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue a live comparison of 2-4 approved actions on one question",
)
def compare(body: CompareRequest, studio: StudioDep) -> dict[str, Any]:
    live = studio.live
    question = _check_limits(studio, body.question, body.max_new_tokens)
    total = sum(live.samples_for(a, None) for a in body.action_ids)
    _check_budget(studio, total, body.confirm_expensive)
    request = body.model_dump()
    request["question"] = question
    fingerprint = hash_json(
        {"kind": "compare", **{k: v for k, v in request.items() if k != "confirm_expensive"}}
    )

    def run(job: Job) -> dict[str, Any]:
        answers = []
        for action_id in body.action_ids:
            answers.append(
                live.answer(
                    job,
                    question,
                    action_id,
                    seed=body.seed,
                    replicate=body.replicate,
                    max_new_tokens=body.max_new_tokens,
                    use_cache=body.use_cache,
                )
            )
        output: dict[str, Any] = {"kind": "compare", "question": question, "answers": answers}
        job.result = output
        live.persist(job)
        return output

    job, dedup = studio.jobs.submit(
        "compare", fingerprint, {"question": question, "actions": body.action_ids}, total, run
    )
    return {**job.public(position=studio.jobs.position(job)), "deduplicated": dedup}


@router.get("/jobs", summary="Jobs of this session (most recent first, without results)")
def jobs(studio: StudioDep) -> dict[str, Any]:
    return {"jobs": studio.jobs.list()}


@router.get("/jobs/{job_id}", summary="One job with its result when completed")
def job(job_id: str, studio: StudioDep) -> dict[str, Any]:
    item = studio.jobs.get(job_id)
    return item.public(position=studio.jobs.position(item))


@router.post("/jobs/{job_id}/cancel", summary="Cancel a queued job or stop a running one")
def cancel(job_id: str, studio: StudioDep) -> dict[str, Any]:
    item = studio.jobs.cancel(job_id)
    return item.public(position=studio.jobs.position(item))
