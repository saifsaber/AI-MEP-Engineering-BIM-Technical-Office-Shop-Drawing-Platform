"""Unified Check envelope, approvals and the issue gate (plan pp.28–29, 111; ADR-0004)."""
import itertools
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from mep_contracts.checks import (CODE_VERIFICATION_REQUIRED, Approval, Check, Conflict, Freshness, GateKind, Outcome,
                                  Verification, evaluate_gate)

ENG, PKG = GateKind.ENGINEERING_COMPLIANCE, GateKind.PACKAGE_COMPLETENESS
REV, BASE = "r7", "baseline-demo-3"
SNAP = "sha256:" + "a" * 64
T0 = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)


def chk(outcome=Outcome.PASS, verification=Verification.VERIFIED, freshness=Freshness.CURRENT,
        conflict=Conflict.NONE, required=True, reason=None, evidence=("ev:1",), cid="c1", gate=ENG,
        revision=REV, baseline=BASE, snapshot=SNAP, objects=("circuit-1",)):
    return Check(check_id=cid, object_ids=list(objects), outcome=outcome, verification=verification,
                 freshness=freshness, conflict=conflict, required_for_issue=required, gate=gate, reason_code=reason,
                 evidence_refs=list(evidence), input_revision=revision, baseline_set_id=baseline,
                 input_snapshot_hash=snapshot)


def approval(gate=ENG, revision=REV, baseline=BASE, snapshot=SNAP, aid="appr-1"):
    return Approval(approval_id=aid, gate=gate, approved_by="eng-1", approved_at=T0, revision_id=revision,
                    baseline_set_id=baseline, input_snapshot_hash=snapshot)


def gate(checks, approvals=None, which=ENG, revision=REV, baseline=BASE, snapshot=SNAP):
    return evaluate_gate(checks, gate=which, revision_id=revision, baseline_set_id=baseline,
                         input_snapshot_hash=snapshot, approvals=[approval()] if approvals is None else approvals)


def reasons(result):
    return {b.reason for b in result.blockers}


def test_all_green_required_checks_pass_the_gate():
    result = gate([chk(), chk(cid="c2")])
    assert result.passed and (result.gate, result.revision_id, result.baseline_set_id) == (ENG, REV, BASE)


def test_gate_never_passes_without_approvals():
    result = gate([chk()], approvals=[])
    assert not result.passed and reasons(result) == {"APPROVALS_MISSING"}


def test_gate_with_no_required_checks_does_not_pass_vacuously():
    result = gate([chk(required=False, gate=None)])
    assert not result.passed and reasons(result) == {"NO_REQUIRED_CHECKS"}


def test_the_two_gates_are_separate_and_never_averaged():
    # A failing package-completeness check does not block engineering compliance, and vice versa; each gate needs
    # its own approval.
    package_fail = chk(cid="pkg", gate=PKG, outcome=Outcome.FAIL, reason="COVER_LETTER_MISSING")
    assert gate([chk(), package_fail]).passed
    pkg = gate([chk(), package_fail], which=PKG, approvals=[approval(gate=PKG)])
    assert not pkg.passed and {b.check_id for b in pkg.blockers} == {"pkg"}
    assert reasons(gate([chk(gate=PKG)], which=PKG)) == {"APPROVALS_MISSING"}  # an ENG approval does not count


def test_checks_for_another_revision_or_baseline_block_the_gate():
    assert reasons(gate([chk(revision="r6")])) == {"REVISION_MISMATCH"}
    assert reasons(gate([chk(revision=None)])) == {"REVISION_MISMATCH"}
    assert reasons(gate([chk(baseline="baseline-demo-2")])) == {"BASELINE_MISMATCH"}
    assert reasons(gate([chk(baseline=None)])) == {"BASELINE_MISMATCH"}


def test_checks_must_match_the_approved_input_snapshot():
    other = "sha256:" + "b" * 64
    assert reasons(gate([chk()], approvals=[approval(snapshot=other)], snapshot=other)) == {
        "INPUT_SNAPSHOT_MISMATCH"}
    assert reasons(gate([chk(snapshot=None)])) == {"INPUT_SNAPSHOT_MISMATCH"}


def test_required_check_evidence_cannot_be_mutated_after_validation():
    check = chk()
    with pytest.raises(TypeError):
        check.object_ids.clear()
    with pytest.raises(TypeError):
        check.evidence_refs.append("different")
    assert gate([check]).passed


def test_approval_is_invalidated_when_inputs_baseline_or_revision_change():
    a = approval()
    assert a.invalidated_by(REV, BASE, SNAP) == []
    assert a.invalidated_by(REV, BASE, "sha256:" + "b" * 64) == ["INPUTS_CHANGED"]
    assert a.invalidated_by(REV, "baseline-demo-4", SNAP) == ["BASELINE_CHANGED"]
    assert a.invalidated_by("r8", BASE, SNAP) == ["REVISION_CHANGED"]
    # The gate re-evaluated on new inputs reports why the old approval no longer counts.
    result = gate([chk()], snapshot="sha256:" + "b" * 64)
    assert not result.passed and reasons(result) == {"APPROVAL_INVALIDATED_INPUTS_CHANGED", "APPROVALS_MISSING",
                                                   "INPUT_SNAPSHOT_MISMATCH"}
    assert {b.approval_id for b in result.blockers} == {"appr-1", None}
    # An older approval does not block once a valid one exists.
    assert gate([chk()], approvals=[approval(revision="r6", aid="old"), approval()]).passed


def test_unverified_source_cannot_be_pass():
    with pytest.raises(ValidationError):
        chk(verification=Verification.UNVERIFIED, reason=CODE_VERIFICATION_REQUIRED)


def test_unverified_source_maps_to_blocked_with_code_verification_required():
    c = chk(outcome=Outcome.BLOCKED, verification=Verification.UNVERIFIED, reason=CODE_VERIFICATION_REQUIRED)
    assert not gate([c]).passed
    with pytest.raises(ValidationError):  # any other reason
        chk(outcome=Outcome.BLOCKED, verification=Verification.UNVERIFIED, reason="SOMETHING_ELSE")
    with pytest.raises(ValidationError):  # no reason
        chk(outcome=Outcome.BLOCKED, verification=Verification.UNVERIFIED)
    with pytest.raises(ValidationError):  # any other outcome
        chk(outcome=Outcome.FAIL, verification=Verification.UNVERIFIED, reason=CODE_VERIFICATION_REQUIRED)


def test_unresolved_conflict_maps_to_blocked():
    with pytest.raises(ValidationError):
        chk(conflict=Conflict.UNRESOLVED)
    c = chk(outcome=Outcome.BLOCKED, conflict=Conflict.UNRESOLVED, reason="RULE_CONFLICT")
    assert "CONFLICT_UNRESOLVED" in reasons(gate([c]))


def test_required_checks_name_their_gate_and_objects():
    with pytest.raises(ValidationError):
        chk(gate=None)
    with pytest.raises(ValidationError):
        chk(objects=())
    chk(required=False, gate=None, objects=())  # informational checks may omit both


def test_not_applicable_needs_applicability_evidence():
    with pytest.raises(ValidationError):
        chk(outcome=Outcome.NOT_APPLICABLE, evidence=())
    assert gate([chk(outcome=Outcome.NOT_APPLICABLE)]).passed


def test_unsupported_check_is_not_evaluated_and_blocks():
    c = chk(outcome=Outcome.NOT_EVALUATED, reason="ENGINE_DOES_NOT_COVER_CASE")
    assert reasons(gate([c])) == {"OUTCOME_NOT_EVALUATED"}


def test_failing_outcomes_need_a_reason():
    for outcome in (Outcome.FAIL, Outcome.BLOCKED, Outcome.NOT_EVALUATED):
        with pytest.raises(ValidationError):
            chk(outcome=outcome)


def test_stale_keeps_history_but_blocks_issue():
    passed = chk()
    stale = passed.mark_stale()
    assert stale.outcome is Outcome.PASS and stale.freshness is Freshness.STALE
    assert reasons(gate([stale])) == {"STALE"}


def test_one_bad_required_check_blocks_even_if_many_pass():
    checks = [chk(cid=f"ok{i}") for i in range(25)] + [chk(outcome=Outcome.FAIL, reason="VD_LIMIT", cid="bad")]
    result = gate(checks)
    assert not result.passed and {b.check_id for b in result.blockers} == {"bad"}


def test_exhaustive_combinations_envelope_and_gate():
    """All 5 x 3 x 2 x 3 = 90 combinations: the envelope forbids exactly the ADR-0004 contradictions, and of the
    rest only CURRENT + VERIFIED + no unresolved conflict + PASS/justified NOT_APPLICABLE passes the gate."""
    for outcome, ver, fresh, conflict in itertools.product(Outcome, Verification, Freshness, Conflict):
        if ver is Verification.UNVERIFIED:
            reason = CODE_VERIFICATION_REQUIRED
        elif conflict is Conflict.UNRESOLVED or outcome not in (Outcome.PASS, Outcome.NOT_APPLICABLE):
            reason = "R"
        else:
            reason = None
        forbidden = ((ver is Verification.UNVERIFIED and outcome is not Outcome.BLOCKED)
                     or (conflict is Conflict.UNRESOLVED and outcome is not Outcome.BLOCKED))
        try:
            c = chk(outcome=outcome, verification=ver, freshness=fresh, conflict=conflict, reason=reason)
        except ValidationError:
            assert forbidden, (outcome, ver, fresh, conflict)
            continue
        assert not forbidden, (outcome, ver, fresh, conflict)
        expected = (outcome in (Outcome.PASS, Outcome.NOT_APPLICABLE) and ver is Verification.VERIFIED
                    and fresh is Freshness.CURRENT and conflict is not Conflict.UNRESOLVED)
        assert gate([c]).passed is expected, (outcome, ver, fresh, conflict)


def test_unknown_enum_values_are_rejected_on_deserialization():
    data = chk().model_dump(mode="json")
    data["outcome"] = "MOSTLY_PASS"
    with pytest.raises(ValidationError):
        Check.model_validate(data)


def test_serialization_round_trip_between_engines():
    c = chk(outcome=Outcome.BLOCKED, verification=Verification.UNVERIFIED, reason=CODE_VERIFICATION_REQUIRED)
    assert Check.model_validate_json(c.model_dump_json()) == c
    a = approval()
    assert Approval.model_validate_json(a.model_dump_json()) == a
