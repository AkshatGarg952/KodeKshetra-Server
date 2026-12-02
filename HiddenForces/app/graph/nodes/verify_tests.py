from __future__ import annotations

import logging
from typing import List, Tuple

from ...clients.code_runner import run_on_inputs_sync
from ...config import get_settings
from ...schemas.graph_state import GraphState, VerificationStats
from ...schemas.test_case import VerifiedTestCase
from ...services.constraint_validator import validate_input_against_spec
from ...services.dedupe import input_fingerprint

logger = logging.getLogger(__name__)

BatchItem = Tuple[int, str]


def verify_tests_node(state: dict) -> dict:
    gs = GraphState.model_validate(state)
    settings = get_settings()
    spec = gs.problem_spec
    solutions = gs.solutions

    stats = VerificationStats(total_candidates=len(gs.candidate_tests))
    verified: List[VerifiedTestCase] = list(gs.verified_tests)
    seen_fps = {input_fingerprint(v.input_text) for v in verified}

    if spec is None or solutions is None:
        return {
            "status": "failed",
            "status_message": "cannot verify without spec and solutions",
            "verification_stats": stats.model_dump(),
        }

    small_batch: List[BatchItem] = []
    ref_only_batch: List[BatchItem] = []

    for idx, candidate in enumerate(gs.candidate_tests):
        ok, _reason = validate_input_against_spec(candidate.input_text, spec)
        if not ok:
            stats.constraint_rejected += 1
            continue

        fp = input_fingerprint(candidate.input_text)
        if fp in seen_fps:
            stats.duplicate_rejected += 1
            continue
        seen_fps.add(fp)

        if len(candidate.input_text) <= settings.brute_force_max_input_size:
            small_batch.append((idx, candidate.input_text))
        else:
            ref_only_batch.append((idx, candidate.input_text))

    time_limit = float(gs.metadata.get("timeLimit") or 2)
    memory_limit = int(gs.metadata.get("memoryLimit") or 256_000)

    def process_batch(batch: List[BatchItem], *, run_brute: bool) -> None:
        if not batch:
            return
        inputs = [item[1] for item in batch]
        try:
            ref_out = run_on_inputs_sync(
                solutions.reference_code,
                inputs,
                language=solutions.language,
                time_limit=time_limit,
                memory_limit=memory_limit,
            )
            brute_out: List = [None] * len(inputs)
            if run_brute and solutions.brute_force_code:
                brute_out = run_on_inputs_sync(
                    solutions.brute_force_code,
                    inputs,
                    language="python",
                    time_limit=max(time_limit, 2.0),
                    memory_limit=memory_limit,
                )
        except Exception as exc:
            stats.execution_rejected += len(batch)
            logger.warning("batch_execution_failed", extra={"request_id": gs.request_id, "error": str(exc)})
            return

        for i, (idx, input_text) in enumerate(batch):
            expected = ref_out[i] if i < len(ref_out) else None
            if expected is None:
                stats.execution_rejected += 1
                continue

            if run_brute and solutions.brute_force_code:
                bf = brute_out[i] if i < len(brute_out) else None
                if bf is not None and bf != expected:
                    stats.disagreement_count += 1
                    stats.execution_rejected += 1
                    continue

            candidate = gs.candidate_tests[idx]
            verified.append(
                VerifiedTestCase(
                    category=candidate.category,
                    input_text=input_text,
                    expected_output=str(expected),
                    rationale=candidate.rationale,
                )
            )
            stats.valid_count += 1

    process_batch(small_batch, run_brute=True)
    process_batch(ref_only_batch, run_brute=False)

    status = "completed" if verified else "partial"
    status_message = ""
    if stats.disagreement_count > 0:
        status = "partial"
        status_message = "reference and brute-force disagree on some inputs"

    return GraphState(
        **{
            **gs.model_dump(),
            "verified_tests": verified,
            "verification_stats": stats,
            "status": status,
            "status_message": status_message,
        }
    ).model_dump()