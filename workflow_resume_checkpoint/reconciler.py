"""The reconciler: one verdict per step, and never a guess for the in-flight step."""
from __future__ import annotations
from .models import Journal, Step, Verdict, StepDecision, ResumePlan, ACTION_FOR
from .probes import ReceiverRegistry

def _decide(step: Step, receivers: ReceiverRegistry) -> StepDecision:
    if step.status == "completed":
        v = Verdict.COMPLETED_SKIP; reason = "recorded completed in journal; skip on resume"
    elif step.status == "pending":
        v = Verdict.PENDING; reason = "not started before crash; leave pending in order"
    else:  # in_flight — the ambiguous window
        if not step.probe_available or not step.effect_key:
            v = Verdict.UNKNOWN_NO_LOOKUP; reason = "no idempotency/receiver lookup exists; escalate to human, never guess"
        else:
            landed = receivers.probe(step.effect_key)
            if landed is None:
                v = Verdict.UNKNOWN_NO_LOOKUP; reason = "probe exists but receiver has no lookup record; escalate to human, never guess"
            elif landed:
                v = Verdict.LANDED; reason = "receiver probe confirms effect landed; skip to avoid double-fire"
            elif step.probe_authoritative:
                v = Verdict.NOT_LANDED; reason = "authoritative receiver probe definitively confirms effect absent; safe to retry"
            else:
                # A merely-negative probe does NOT prove absence: the receiver
                # may still be processing. That is an unknown, not a retry.
                v = Verdict.UNKNOWN_NO_LOOKUP; reason = "probe says not found but is not authoritative for this step type; receiver may still be processing; escalate to human, never guess, never auto-retry"
    return StepDecision(step_id=step.step_id, verdict=v.value, action=ACTION_FOR[v], reason=reason)

def reconcile(journal: Journal, receivers: ReceiverRegistry) -> ResumePlan:
    return ResumePlan(run_id=journal.run_id, decisions=tuple(_decide(s, receivers) for s in journal.steps))
