"""Unified Check envelope and the issue gate (plan p.29, ADR-0004)."""
import itertools

import pytest
from pydantic import ValidationError

from mep_contracts.checks import (CODE_VERIFICATION_REQUIRED, Check, Conflict, Freshness, Outcome, Verification,
                                  evaluate_gate)


def chk(outcome=Outcome.PASS, verification=Verification.VERIFIED, freshness=Freshness.CURRENT,
        conflict=Conflict.NONE, required=True, reason=None, evidence=("ev:1",), cid="c1"):
    return Check(check_id=cid, object_ids=["circuit-1"], outcome=outcome, verification=verification,
                 freshness=freshness, conflict=conflict, required_for_issue=required, reason_code=reason,
                 evidence_refs=list(evidence))


def test_all_green_required_checks_pass_the_gate():
    assert evaluate_gate([chk(), chk(cid="c2")], approvals_complete=True).passed


def test_gate_never_passes_without_approvals():
    result = evaluate_gate([chk()], approvals_complete=False)
    assert not result.passed and result.blockers[-1].reason == "APPROVALS_MISSING"


def test_gate_with_no_required_checks_does_not_pass_vacuously():
    result = evaluate_gate([chk(required=False)], approvals_complete=True)
    assert not result.passed and result.blockers[0].reason == "NO_REQUIRED_CHECKS"


def test_unverified_source_cannot_be_pass():
    with pytest.raises(ValidationError):
        chk(verification=Verification.UNVERIFIED, reason=CODE_VERIFICATION_REQUIRED)


def test_unverified_source_is_blocked_with_code_verification_required():
    c = chk(outcome=Outcome.BLOCKED, verification=Verification.UNVERIFIED, reason=CODE_VERIFICATION_REQUIRED)
    assert not evaluate_gate([c], approvals_complete=True).passed


def test_not_applicable_needs_applicability_evidence():
    with pytest.raises(ValidationError):
        chk(outcome=Outcome.NOT_APPLICABLE, evidence=())
    assert evaluate_gate([chk(outcome=Outcome.NOT_APPLICABLE)], approvals_complete=True).passed


def test_unsupported_check_is_not_evaluated_and_blocks():
    c = chk(outcome=Outcome.NOT_EVALUATED, reason="ENGINE_DOES_NOT_COVER_CASE")
    assert not evaluate_gate([c], approvals_complete=True).passed


def test_failing_outcomes_need_a_reason():
    for outcome in (Outcome.FAIL, Outcome.BLOCKED, Outcome.NOT_EVALUATED):
        with pytest.raises(ValidationError):
            chk(outcome=outcome)


def test_stale_keeps_history_but_blocks_issue():
    passed = chk()
    stale = passed.mark_stale()
    assert stale.outcome is Outcome.PASS and stale.freshness is Freshness.STALE
    assert not evaluate_gate([stale], approvals_complete=True).passed


def test_one_bad_required_check_blocks_even_if_many_pass():
    checks = [chk(cid=f"ok{i}") for i in range(25)] + [chk(outcome=Outcome.FAIL, reason="VD_LIMIT", cid="bad")]
    result = evaluate_gate(checks, approvals_complete=True)
    assert not result.passed and {b.check_id for b in result.blockers} == {"bad"}


def test_exhaustive_combinations_only_current_verified_unconflicted_pass_or_na_can_pass():
    for outcome, ver, fresh, conflict in itertools.product(Outcome, Verification, Freshness, Conflict):
        reason = None if outcome in (Outcome.PASS, Outcome.NOT_APPLICABLE) and ver is not Verification.UNVERIFIED else "R"
        try:
            c = chk(outcome=outcome, verification=ver, freshness=fresh, conflict=conflict, reason=reason)
        except ValidationError:
            continue  # combinations the envelope forbids (e.g. UNVERIFIED + PASS)
        expected = (outcome in (Outcome.PASS, Outcome.NOT_APPLICABLE) and ver is Verification.VERIFIED
                    and fresh is Freshness.CURRENT and conflict is not Conflict.UNRESOLVED)
        assert evaluate_gate([c], approvals_complete=True).passed is expected, (outcome, ver, fresh, conflict)


def test_unknown_enum_values_are_rejected_on_deserialization():
    data = chk().model_dump(mode="json")
    data["outcome"] = "MOSTLY_PASS"
    with pytest.raises(ValidationError):
        Check.model_validate(data)


def test_serialization_round_trip_between_engines():
    c = chk(outcome=Outcome.BLOCKED, verification=Verification.UNVERIFIED, reason=CODE_VERIFICATION_REQUIRED)
    assert Check.model_validate_json(c.model_dump_json()) == c
