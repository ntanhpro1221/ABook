"""Reopening must validate semantic provenance beyond the stored hashes."""
import json

import pytest

from abook.database import ProjectDB
from test_database_safety import (
    _accepted_critic_contract,
    _allocate_analysis_candidate,
    _source_kind_override_evidence,
    _v29_v28_seq10_sleep_paralysis_db,
)


@pytest.mark.parametrize("mutation", ["missing_semantic", "forged_semantic_raw"])
def test_rehashed_semantic_override_tampering_is_rejected_on_reopen(tmp_path, mutation):
    db, source_rows, envelope, clearance = _v29_v28_seq10_sleep_paralysis_db(tmp_path)
    candidate = _allocate_analysis_candidate(
        db, source_rows, candidate=envelope, deterministic_issues=clearance,
    )
    candidate_id = int(candidate["id"])
    attempt = db.reserve_analysis_critic_attempt(
        candidate_id, expected_state="allocated", max_attempts=2,
        intent={"candidate_hash": str(candidate["candidate_hash"])},
        contract=_accepted_critic_contract(envelope),
    )
    db.complete_analysis_critic_attempt(
        candidate_id, 1,
        expected_intent_hash=str(attempt["intent_hash"]),
        expected_contract_hash=str(attempt["contract_hash"]),
        result_state="critic_accepted", outcome={"accepted": True},
        evidence=_source_kind_override_evidence(envelope, clearance, corrected_emotion="neutral"),
        commit_envelope=envelope,
    )
    snapshot = ProjectDB(db.path).analysis_candidate_acceptance_envelope(candidate_id)
    assert snapshot["critic_evidence"]["segments"][0]["host_semantic_override"]
    with db.connect() as conn:
        stored_attempt = conn.execute(
            "SELECT * FROM analysis_critic_attempts WHERE analysis_candidate_id=? AND attempt_number=1",
            (candidate_id,),
        ).fetchone()
        stored_candidate = conn.execute(
            "SELECT * FROM analysis_candidates WHERE id=?", (candidate_id,),
        ).fetchone()
        evidence = json.loads(stored_attempt["evidence_json"])
        item = evidence["segments"][0]
        if mutation == "missing_semantic":
            del item["host_semantic_override"]
        else:
            item["host_semantic_override"]["raw_field_deltas"] = ["emotion:afraid->neutral"]
        evidence_json, evidence_hash = db._canonical_analysis_json(evidence, "tampered evidence")
        _, completion_hash = db._canonical_analysis_json({
            "commit_envelope_hash": stored_candidate["commit_envelope_hash"],
            "contract_hash": stored_attempt["contract_hash"],
            "evidence_hash": evidence_hash,
            "intent_hash": stored_attempt["intent_hash"],
            "outcome_hash": stored_attempt["outcome_hash"],
        }, "tampered completion")
        conn.execute(
            "UPDATE analysis_critic_attempts SET evidence_json=?,evidence_hash=?,completion_hash=? "
            "WHERE analysis_candidate_id=? AND attempt_number=1",
            (evidence_json, evidence_hash, completion_hash, candidate_id),
        )
    reopened = ProjectDB(db.path)
    with pytest.raises(RuntimeError, match="exact delivery/confidence.*semantic_override"):
        reopened.analysis_candidate_acceptance_envelope(candidate_id)
    assert {row["status"] for row in reopened.list_segments()} == {"pending"}
